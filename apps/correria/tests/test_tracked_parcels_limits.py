"""Os limites do rastreio de encomendas: o segundo em que dá para perguntar de novo, quando o CPF vai junto e o que a recusa diz da conta. O
PacoteVício é de mentira; chaves, códigos e lojas inventados."""
import os
import time
import unittest
import unittest.mock as mock

from tests.base import import_server, temp_folder
import_server()
from integrations import tracked_parcels as P  # noqa: E402
from services import tracking as T  # noqa: E402

NOON = time.mktime((2026, 12, 26, 12, 0, 0, 0, 0, -1))
CODE, OTHER = "AA123456785BR", "AA000000014BR"
QUOTA = {"limite": 1000, "resta": 500, "volta": NOON + 86_400}
DAY = 86_400


class Courier:
    """As respostas saem da fila; um erro é levantado. Guarda com que documento cada pergunta foi."""
    def __init__(self):
        self.answers, self.asked, self.names = [], [], ({"lume": "Lume Entregas"}, ["lume"], None)

    def track(self, key, code, courier, document):
        self.asked.append(document)
        r = self.answers.pop(0) if self.answers else ({"status": "in_transit"}, None)
        if isinstance(r, Exception):
            raise r
        return r

    def couriers(self, key):
        self.asked.append("catalogo")
        return self.names


class TestTrackedParcels(unittest.TestCase):
    def setUp(self):
        self.t, self.api, self.doc, self.log = [NOON], Courier(), {"ligado": True, "encomendas": []}, []
        self.p = P.TrackedParcels(os.path.join(temp_folder(self), "pacotevicio.json"), lambda: self.doc, self.doc.update, self.doc.update, log=lambda *a: self.log.append(a), now=lambda: self.t[0], api=self.api)
        self.account()

    def account(self, **k):
        self.p._save_account(**{"chave": "chave-inventada", "documento": "", "cota": None, "espera": 0, "motivo": "", "todos": False, "erro": "", "nomes": {}, "pedem_cpf": None, "catalogo": 0, **k})

    def parcel(self, n=1, code=CODE, **k):
        return {**T.new(f"r{n}", code, "Livro", "2026-12-20"), "lida": 0, **k}

    def error(self, code, **k):
        return P.TrackingError(code, **k)

    def test_when_it_is_ready(self):
        for on, key, ready in ((True, "k", True), (True, "", False), (False, "k", False)):
            self.doc["ligado"] = on
            self.account(chave=key)
            self.assertEqual(self.p.is_ready(), ready)

    def test_what_is_kept_of_the_account(self):
        kept = {"chave": "k", "documento": "12345678909", "motivo": "offline", "erro": "invalid_api_key", "cota": QUOTA}
        self.account(**kept)
        self.assertEqual({k: self.p.account()[k] for k in kept}, kept)
        self.account(cota={"limite": 1, "resta": 1})
        self.assertIsNone(self.p.account()["cota"], "sem o dia em que volta, não é uma cota")
        os.remove(self.p.account_path)
        self.assertEqual({k: self.p.account()[k] for k in kept}, {**dict.fromkeys(kept, ""), "cota": None})

    def test_the_quota_on_the_screen(self):
        for quota, on, shown in ((QUOTA, True, True), ({**QUOTA, "volta": NOON}, True, False), ({**QUOTA, "volta": NOON + 1}, True, True), ({**QUOTA, "limite": 0}, True, False), (QUOTA, False, False)):
            self.doc["ligado"] = on
            self.account(cota=quota)
            self.assertEqual(self.p.quota(), quota if shown else None)

    def test_when_the_list_of_couriers_is_read(self):
        for more, reads in (({"catalogo": NOON}, True), ({"catalogo": NOON + 1}, False), ({"espera": NOON}, True), ({"espera": NOON + 1}, False)):
            self.account(**more)
            self.api.asked.clear()
            self.p.read_catalog()
            self.assertEqual(bool(self.api.asked), reads, more)
        for self.api.names, days in ((({"lume": "Lume"}, [], None), 7), (({}, [], None), 1)):
            self.account()
            self.p.read_catalog()
            self.assertEqual(self.p.account()["catalogo"], NOON + days * DAY)

    def test_who_asks_again_with_the_document(self):
        waiting = lambda: [self.parcel(1, falta="document_required", proxima=9, lida=9), self.parcel(2, OTHER, proxima=9, lida=9)]  # noqa: E731
        for document, again in (("12345678909", [0, 9]), ("", [9, 9])):
            self.doc["encomendas"] = waiting()
            self.p.save_document(document)
            self.assertEqual([x["proxima"] for x in self.doc["encomendas"]], again, document)

    def test_a_broken_row_is_left_out(self):
        self.doc["encomendas"] = [self.parcel(), {"id": "r2"}, {"codigo": OTHER}, "solta"]
        self.assertEqual([x["id"] for x in self.p.parcels()], ["r1"])

    def test_what_an_email_brings(self):
        self.p.adopt([{"numero": CODE, "de": "Loja Lume", "site": "lojalume.exemplo"}, {"numero": "Pedido 77"}, {"de": "sem número"}, {"rastreio": OTHER, "chegou": "2026-12-25"}])
        self.assertEqual([(x["codigo"], x["de"], x["site"]) for x in self.doc["encomendas"]], [(CODE, "Loja Lume", "lojalume.exemplo")])

    def test_when_it_may_ask(self):
        for wait, everyone, by_hand, may in ((0, True, False, True), (1, False, True, True), (1, False, False, False), (1, True, True, False)):
            self.account(espera=NOON + wait, todos=everyone, motivo="offline")
            if may:
                self.p._may_ask(by_hand)
            else:
                self.assertRaises(ValueError, self.p._may_ask, by_hand)

    def test_the_name_of_the_courier(self):
        self.account(nomes={"lume": "Lume Entregas"})
        for courier, before, name in (("lume", "", "Lume Entregas"), ("nova", "nova", "O de antes"), ("nova", "lume", "")):
            p = self.parcel(transportadora=courier, transportadora_nome="O de antes")
            self.p._name(p, before)
            self.assertEqual(p["transportadora_nome"], name, (courier, before))

    def test_when_the_document_goes_along(self):
        mine = "12345678909"
        for error, document, asks, sent in (("document_required", mine, None, ["", mine]), ("document_required", "", None, [""]), ("offline", mine, None, [""]), ("document_required", mine, ["lume"], [mine])):
            self.account(documento=document, pedem_cpf=asks)
            self.api.asked, self.api.answers = [], [self.error(error)]
            try:
                self.p._ask(self.parcel(transportadora="lume" if asks else ""))
            except P.TrackingError:
                pass
            self.assertEqual(self.api.asked, sent, (error, document, asks))

    def test_an_hour_later_when_nobody_answers(self):
        p = self.parcel()
        self.api.answers = [self.error("offline")]
        self.assertRaises(P.TrackingError, self.p._ask, p)
        self.assertEqual((p["proxima"], p["falta"]), (NOON + 3600, "sem_resposta"))

    def test_what_a_refusal_says_of_the_account(self):
        fresh = {"limite": 2000, "resta": 9, "segundos": 100}
        for error, before, quota, wait, everyone in (
                (self.error("offline", quota=fresh), None, {"limite": 2000, "resta": 9, "volta": NOON + 100}, 900, False),
                (self.error("offline", quota=fresh), QUOTA, {"limite": 2000, "resta": 9, "volta": NOON + 100}, 900, False),
                (self.error("offline"), QUOTA, QUOTA, 900, False), (self.error("offline", wait=30), None, None, 30, True),
                (self.error("rate_limit_exceeded"), None, None, 60, True), (self.error("invalid_api_key"), None, None, 21_600, False),
                (self.error("quota_exceeded"), QUOTA, {**QUOTA, "resta": 0}, DAY, True),
                (self.error("quota_exceeded"), None, {"limite": 0, "resta": 0, "volta": NOON + DAY}, DAY, True),
                (self.error("quota_exceeded", wait=500), None, {"limite": 0, "resta": 0, "volta": NOON + 500}, 500, True)):
            self.account(cota=before)
            self.p._note(error)
            a = self.p.account()
            self.assertEqual((a["cota"], a["espera"], a["motivo"], a["todos"]), (quota, NOON + wait, error.code, everyone), (error.code, before))

    def test_two_touches_in_a_minute(self):
        for seconds, asks in ((59, 0), (60, 1)):
            self.doc["encomendas"], self.api.asked = [self.parcel(lida=NOON - seconds)], []
            self.p.refresh("r1")
            self.assertEqual(len(self.api.asked), asks, seconds)

    def round(self, **account):
        self.account(**account)
        asked = []
        with mock.patch.object(self.p, "refresh", lambda pid, by_hand: asked.append(pid)), mock.patch.object(T, "is_awake", lambda m: self.awake):
            n = self.p.round()
        self.assertEqual(n, len(asked))
        return asked

    def test_which_ones_each_minute(self):
        self.awake, today = True, "2026-12-26"
        self.doc["encomendas"] = [self.parcel(1, dia=today, proxima=1), self.parcel(2, OTHER, dia=today, proxima=NOON, situacao="saiu"), self.parcel(3, "X1", dia=today, proxima=NOON + 1)]
        self.assertEqual(self.round(), ["r2", "r1"], "a que saiu para entrega vem antes")
        self.assertEqual(self.round(espera=NOON), ["r2", "r1"])
        for why in ({"espera": NOON + 1}, {"chave": ""}, {"cota": {**QUOTA, "resta": 100}}):
            self.assertEqual(self.round(**why), [], why)
        self.awake = False
        self.assertEqual(self.round(), [], "de noite, nada")

    def test_it_stops_when_the_account_has_to_wait(self):
        today, tries = "2026-12-26", []
        self.doc["encomendas"] = [self.parcel(n, f"X{n}", dia=today, proxima=n) for n in (1, 2)]
        for wait, tried in ((1, 1), (0, 2)):
            def refused(pid, by_hand, wait=wait):
                tries.append(pid)
                self.account(espera=NOON + wait)
                raise ValueError("recusou")
            self.account()
            tries.clear()
            with mock.patch.object(self.p, "refresh", refused), mock.patch.object(T, "is_awake", lambda m: True):
                self.p.round()
            self.assertEqual(len(tries), tried, wait)


if __name__ == "__main__":
    unittest.main()

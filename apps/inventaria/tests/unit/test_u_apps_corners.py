"""Os aplicativos do celular: o que conta como uso, quando dois pacotes são o mesmo app, o que a IA lê nos prints e o andamento de um lote. Apps inventados."""
import base64
import unittest
import unittest.mock as mock

from _boot import UnitBase

from data import files
from integrations import web_pages
from services import app_sensors, jobs, news, phone_apps as P
import settings

APP, OTHER = "com.exemplo.fica", "com.exemplo.sai"
PNG = b"\x89PNG\r\n\x1a\n"


def at(day, hour="10:00:00"):
    return f"2026-11-{day:02d}T{hour}-03:00"


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(ai=True, news=True, news_apps=True)

    def apps(self, **apps):
        files.write_json_atomic(settings.APPS_FILE, {"apps": {k.replace("_", "."): v for k, v in apps.items()}})

    def kept(self):
        return files.read_json(settings.APPS_FILE)


class Use(Base):
    def test_a_day_counts_once(self):
        """Dois usos no mesmo dia são um dia; o uso sem a data não conta um dia."""
        seen = {}
        for when in (at(1), at(1, "11:00:00"), at(2), ""):
            P._app_seen(seen, APP, when, "", [])
        self.assertEqual((seen[APP]["vezes"], seen[APP]["dias"], seen[APP]["ultimo"]), (4, 2, at(2)))

    def collected(self, history, read_at="", now=None, force=False, **kept):
        """Uma leitura do histórico de um celular: (os apps que ficaram, quantas vezes o Home Assistant foi perguntado)."""
        files.write_json_atomic(settings.APPS_FILE, {"lido_em": read_at, "lido": {"sensor.a": at(1, "00:00:00")}, **kept})
        asked = []
        house = [{"entity": "sensor.a", "on": True, "pessoas": ["Ana"]}]
        clock = mock.Mock(wraps=P.time, time=lambda: now or P._ts(at(4)))
        with mock.patch.object(app_sensors, "read_house", lambda: (house, {})), mock.patch.object(P, "time", clock), \
                mock.patch.object(P.home_assistant, "ha_request", lambda *a, **k: asked.append(a) or [[{"state": p, "last_changed": w} for p, w in history]]):
            return P.apps_collect(force)["apps"], len(asked)

    def test_every_ten_minutes(self):
        """A tela lê o histórico de novo depois de dez minutos certos."""
        start = P._ts(at(4))
        self.assertEqual([self.collected([], read_at=at(4), now=start + s)[1] for s in (599, 600)], [0, 1])

    def test_the_example_is_only_for_the_tests(self):
        """Sem o Home Assistant numa casa de verdade, não aparece nenhum app inventado; com ele, vale o de verdade."""
        for mocked, token in ((False, None), (True, "t")):
            with mock.patch.object(settings, "AI_MOCK", mocked), mock.patch.object(settings, "SUPERVISOR_TOKEN", token):
                self.assertEqual(self.collected([(APP, at(2))])[0].keys(), {APP})

    def test_the_deleted_one_comes_back_when_used(self):
        """O uso do instante em que foi apagado não o traz de volta; o de depois, sim."""
        for when, back in ((at(2), False), (at(2, "10:00:01"), True)):
            self.assertEqual(APP in self.collected([(APP, when)], apagados={APP: at(2)})[0], back)


class SameApp(Base):
    def joined(self, a, b, **news_):
        self.apps(**{APP.replace(".", "_"): {"nome": "Música", **a}, OTHER.replace(".", "_"): {"nome": "musica", **b}})
        files.write_json_atomic(settings.NEWS_FILE, news_)
        self.assertTrue(P.apps_dedupe())
        (pkg, app), = self.kept()["apps"].items()
        return pkg, app

    def test_who_stays(self):
        """Fica o usado por último; entre os que só a IA achou, o adicionado por último; e o visto no celular ganha do da IA."""
        self.assertEqual(self.joined({"ultimo": at(1)}, {"ultimo": at(2)})[0], OTHER)
        self.assertEqual(self.joined({"ultimo": at(2)}, {"ultimo": at(1)})[0], APP)
        self.assertEqual(self.joined({"origem": "ia", "adicionado": at(1)}, {"origem": "ia", "adicionado": at(2)})[0], OTHER)
        self.assertEqual(self.joined({"origem": "ia", "adicionado": at(3)}, {"ultimo": at(1)})[0], OTHER)

    def test_what_is_added_up(self):
        """As vezes se somam, os dias são os de quem tem mais, e o primeiro uso é o mais antigo dos dois."""
        app = self.joined({"ultimo": at(4), "vezes": 3, "dias": 2, "primeiro": at(2)}, {"ultimo": at(3), "vezes": 2, "dias": 5, "primeiro": at(1)})[1]
        self.assertEqual((app["vezes"], app["dias"], app["primeiro"], app["ultimo"]), (5, 5, at(1), at(4)))
        for a, b, total in (({"vezes": 3, "dias": 3}, {}, (3, 3)), ({}, {"vezes": 2, "dias": 2}, (2, 2))):
            app = self.joined({"ultimo": at(4), **a}, {"ultimo": at(3), **b})[1]
            self.assertEqual((app["vezes"], app["dias"]), total)
        for a, b, first in (({"primeiro": at(1)}, {"primeiro": at(2)}, at(1)), ({}, {"primeiro": at(2)}, at(2)), ({"primeiro": at(2)}, {}, at(2))):
            self.assertEqual(self.joined({"ultimo": at(4), **a}, {"ultimo": at(3), **b})[1]["primeiro"], first)

    def test_the_choice_of_the_person(self):
        """A escolha que a pessoa fez ganha da que a IA fez; entre duas da pessoa, a do que ficou."""
        mine, ai = {"conferir": False, "manual": True}, {"conferir": True}
        for stays, leaves, wins in ((ai, mine, mine), (mine, {"conferir": True, "manual": True}, mine), (mine, ai, mine), ({"conferir": False}, ai, {"conferir": False})):
            self.joined({"ultimo": at(4)}, {"ultimo": at(3)}, apps_triagem={APP: stays, OTHER: leaves})
            self.assertEqual(news.news_read()["apps_triagem"], {APP: wins})


class Screen(Base):
    def test_what_the_ai_did_not_say(self):
        """O app que a IA ainda não viu, ou que ela esqueceu, aparece sem escolha."""
        self.apps(com_exemplo_fica={"nome": "Um"}, com_exemplo_sai={"nome": "Dois"}, com_exemplo_novo={"nome": "Três"})
        files.write_json_atomic(settings.NEWS_FILE, {"apps_triagem": {APP: {"conferir": False}, OTHER: {"conferir": False, "faltou": True}}})
        self.assertEqual({x["nome"]: x["conferir"] for x in P.apps_overview(collect=False)["lista"]}, {"Um": False, "Dois": None, "Três": None})

    def test_the_phones(self):
        """Os celulares ligados; um guardado de antes, sem dizer, conta como ligado; e o torto não derruba."""
        files.write_json_atomic(settings.APPS_FILE, {"celulares": ["torto", {"nome": "Da Ana", "on": True}, {"nome": "Do Beto", "on": False}, {"nome": "Antigo"}]})
        r = P.apps_overview(collect=False)
        self.assertEqual((r["celulares"], [c["nome"] for c in r["da_casa"]]), (["Da Ana", "Antigo"], ["Da Ana", "Do Beto"]))
        files.write_json_atomic(settings.APPS_FILE, {})
        self.assertEqual(P.apps_overview(collect=False)["da_casa"], [])

    def test_looking_up_one(self):
        """Com o Home Assistant ou com a IA de mentira a busca começa; sem nenhum dos dois, diz o que falta."""
        self.apps(com_exemplo_fica={"nome": "Um"})
        for token, mocked, ok in (("t", False, True), (None, True, True), (None, False, False)):
            with mock.patch.object(settings, "SUPERVISOR_TOKEN", token), mock.patch.object(settings, "AI_MOCK", mocked), mock.patch.object(P.threading, "Thread"), mock.patch.object(P.web_photos, "search_entity", lambda: ""):
                if ok:
                    self.assertIn(P.app_news_job_start({"pacote": APP})["id"], web_pages.WEB_JOBS)
                else:
                    self.assertApiError(503, P.app_news_job_start, {"pacote": APP})


class Prints(Base):
    def test_the_ones_it_already_has(self):
        """Pelo pacote ou pelo nome, o que já está na lista vem marcado."""
        read = P._read_apps({"apps": [{"nome": "Outro nome", "pacote": APP}, {"nome": "MUSICA"}, {"nome": "Novo"}]}, {APP: {"nome": ""}, OTHER: {"nome": "Música"}})
        self.assertEqual([x["ja"] for x in read], [True, True, False])

    def test_the_size_of_a_print(self):
        """Até 8 MB justos."""
        send = lambda size: P._prints({"fotos": [base64.b64encode(PNG + b"\0" * (size - 8)).decode()]})  # noqa: E731
        self.assertEqual(len(send(8 * 1024 * 1024)), 1)
        self.assertApiError(400, send, 8 * 1024 * 1024 + 1)

    def test_the_text_in_pieces(self):
        """Uma linha que cabe justa fica no mesmo pedaço; a que passa vai para o seguinte."""
        with mock.patch.object(P, "LETTERS_PER_READ", 10):
            self.assertEqual(P._text_parts("abcde\nfghij"), ["abcde\nfghij"])
            self.assertEqual(P._text_parts("abcde\nfghijk"), ["abcde", "fghijk"])

    def test_without_the_folder(self):
        """Sem a pasta das mídias, a IA do Home Assistant não recebe a foto; a do CorrerIA recebe."""
        with mock.patch.object(settings, "MEDIA_ROOT", "/nao/existe"), mock.patch.object(P, "_one_read", lambda *a: []), mock.patch.object(P, "_prints", lambda body: [(PNG, "image/png")]):
            for central, ok in ((True, True), (False, False)):
                with mock.patch.object(P.central_ai, "is_central", lambda e, central=central: central):
                    if ok:
                        self.assertEqual(P._read_apps_with_ai({}, lambda *a: "", "x", {}), ({"apps": []}, {}))
                    else:
                        self.assertApiError(500, P._read_apps_with_ai, {}, lambda *a: "", "x", {})


class Batch(UnitBase):
    def test_which_one_it_is_on(self):
        """O andamento conta a partir de um."""
        said = []
        web_pages.WEB_JOBS["j"] = job = {"kind": "x", "stage": "busy"}
        jobs._several("j", ["a", "b"], lambda x, it: said.append(job["msg"]), "Avaliando", "avaliado", "", lambda x: {"name": x}, lambda e: False)
        self.assertEqual(said, ["Avaliando 1 de 2: a", "Avaliando 2 de 2: b"])


if __name__ == "__main__":
    unittest.main()

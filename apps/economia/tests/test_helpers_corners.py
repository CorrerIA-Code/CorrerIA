"""Peças pequenas do servidor nos cantos: o que foi dito em voz alta, as fontes sem a IA, a foto de um item, o limite do mês, as fichas de alergia e a ordem
dos cartões. Tudo inventado; nenhum pedido sai daqui."""
import base64
import importlib
import os
import tempfile
import unittest
from datetime import datetime
from unittest import mock

from support import clean, server


def noon(day):
    """O meio-dia de um dia, no relógio da casa, com o fuso: cai nesse dia em qualquer lugar."""
    return datetime.fromisoformat(day + "T12:00:00").astimezone().isoformat()


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)

    def setUp(self):
        self.log.clear()

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def clock(self, module, *times):
        """O relógio anda por estes números; o último fica."""
        left = list(times)
        self.swap(module.time, "time", lambda: left.pop(0) if len(left) > 1 else left[0])


class Speech(Base):
    def setUp(self):
        super().setUp()
        self.P = importlib.import_module("ai.speech")

    def test_how_long_it_took(self):
        kept = []
        self.swap(self.P.central_ai, "transcribe", lambda *a, **k: {"texto": "café", "uso": None})
        self.swap(self.P.usage, "records_usage", lambda *a: kept.append(a[5]))
        self.clock(self.P, 100.0, 102.5)
        self.assertEqual((self.P.hub_text("gemini", b""), kept), ("café", [2.5]))

    def test_what_the_log_says(self):
        """64.000 bytes são dois segundos de voz."""
        self.swap(self.P.options, "is_ai_enabled", lambda *a: True)
        for name, said in (("Lume", "Lume"), (None, "fala para texto")):
            self.swap(self.P, "VOICE_PT", mock.Mock(text=lambda pcm, voice, name=name: {"texto": "café", "nome": name}))
            self.clock(self.P, 100.0, 103.0)
            self.P.spoken_text(b"x" * 64_000)
            self.assertEqual(self.log[-1], f"Falar: 2.0 s de áudio, texto em 3.0 s ({said})")


class WithoutAi(Base):
    def setUp(self):
        super().setUp()
        self.W = importlib.import_module("search.without_ai")
        self.asked, self.known, self.stored = [], [], []
        W, found = self.W, lambda name: lambda *a, **k: self.asked.append(name) or [({"id": "online", "redes": [{"nome": name}]}, {"Café": {}})]
        self.swap(W.options, "option", lambda name, cfg: False)
        self.swap(W.serpapi, "serpapi_shopping_enabled", lambda cfg: True)
        self.swap(W.serpapi, "search_serpapi_shopping", lambda *a, **k: [({"id": "online", "redes": [{"nome": "Mar"}]}, {"Café": {}})])
        for module, on, search, name in ((W.shopee, "shopee_enabled", "search_shopee", "Shopee"), (W.aliexpress, "aliexpress_enabled", "search_aliexpress", "AliExpress")):
            self.swap(module, on, lambda cfg: True)
            self.swap(module, search, found(name))
        for on in ("serpapi_amazon_enabled", "serpapi_ml_enabled"):
            self.swap(W.serpapi, on, lambda cfg: True)
        self.swap(W.serpapi, "search_serpapi_store", lambda mkt, *a, **k: found({"amazon": "Amazon", "mercadolivre": "Mercado Livre"}[mkt])())
        self.swap(W.weekly, "flyer_stores", lambda cfg, cats, already: self.known.append(already))
        self.swap(W.weekly, "search_flyers", lambda cfg, stores, only_stored: self.stored.append(only_stored) or ([], {}))

    def test_the_online_stores_only_when_asked(self):
        self.W.search_scripts({}, ["mercados"], ["Café"])
        self.assertEqual(self.asked, [])
        self.W.search_scripts({}, ["online"], ["Café"])
        self.assertEqual(self.asked, ["Amazon", "Mercado Livre", "Shopee", "AliExpress"])
        self.assertEqual(self.known[-1]["online"], ["AliExpress", "Amazon", "Mar", "Mercado Livre", "Shopee"], "a que já respondeu não é perguntada de novo")

    def test_the_flyers(self):
        for read in (True, False):
            self.W.search_scripts({}, ["mercados"], ["Café"], read_flyers=read)
        self.assertEqual(self.stored, [False, True])


class Photos(Base):
    def setUp(self):
        super().setUp()
        self.P = importlib.import_module("services.purchase_photos")

    def test_the_largest_photo(self):
        """Uma foto de 400.000 bytes entra, mesmo com o começo «data:»; a de 450.000 é grande demais antes de ser aberta."""
        photo = lambda size: "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff" + b"x" * (size - 3)).decode()  # noqa: E731
        self.assertEqual(len(self.P.le(photo(400_000))), 400_000)
        for size, why in ((450_000, "grande demais"), (400_001, "Não consegui ler")):
            with self.assertRaisesRegex(ValueError, why):
                self.P.le(photo(size))

    def test_two_days_of_waiting(self):
        """A que nenhum item usa espera dois dias redondos pelo Desfazer."""
        now = 1_000_000
        with tempfile.TemporaryDirectory() as folder:
            for name, age in (("usada", 900_000), ("no-prazo", 172_800), ("vencida", 172_801)):
                file = os.path.join(folder, name + ".jpg")
                open(file, "wb").close()
                os.utime(file, (now - age, now - age))
            self.assertEqual(self.P.clean(folder, {"usada"}, now), 2)
            self.assertEqual(sorted(os.listdir(folder)), ["no-prazo.jpg", "usada.jpg"])


class MonthLimit(Base):
    def test_the_numbers_and_the_line(self):
        limit = importlib.import_module("services.spending_limit")
        self.assertEqual([limit._num(v) for v in (0, 100, 1e10, 2e10, -1, True, "9")], [0, 100, 1e10, None, None, None, None])
        for spent, end in ((99.5, "sobram 0.5 até 30/06."), (99, "sobram 1 até 30/06."), (100, "acabou, e o mês vai até 30/06."), (102, "já passou 2, e o mês vai até 30/06.")):
            self.assertEqual(limit.text({"nome": "Mercado", "limite": 100, "gasto": spent}, "2026-06-30", lambda v: f"{v:g}"), f"Limite por mês no GerencIA (Mercado): {spent:g} de 100; {end}")


class Allergy(Base):
    def setUp(self):
        super().setUp()
        self.G = importlib.import_module("services.allergy")
        self.asked, self.room = [], 1
        self.swap(self.G.dates, "today_br", lambda: "2026-06-20")
        self.swap(self.G.barcodes, "_open_facts_read", lambda e, fields: self.asked.append(e) or {})
        self.swap(self.G.barcodes, "FACTS", mock.Mock(room=lambda: self.room))
        self.S.write_json(self.G.ALLERGENS_FILE, {})

    def test_how_long_a_card_is_good(self):
        """90 dias, contados de 20 de junho, é 22 de março; quinze, 5 de junho."""
        for at, card, good in (("2026-03-22", {"altos": []}, True), ("2026-03-21", {"altos": []}, False), ("2026-06-05", {}, True), ("2026-06-04", {}, False)):
            self.assertEqual(self.G._allerg_valid({"em": at, "p": card}), good, at)

    def test_five_minutes_after_a_failure(self):
        """Nesse meio tempo nada é perguntado, e a tela não diz que falta algum; depois, um por vez, e falta o outro."""
        self.swap(self.G, "_ALLERG", {"mudo": 10_000.0})
        for now, asked, missing in ((10_299, 0, 0), (10_300, 1, 1)):
            self.clock(self.G, float(now))
            self.assertEqual(self.G.allergens(["789", "790"])[1], missing, now)
            self.assertEqual(len(self.asked), asked, now)
        self.swap(self.G, "_ALLERG", {"mudo": 0.0})
        self.swap(self.G.barcodes, "_open_facts_read", lambda e, fields: None)
        self.assertEqual(self.G.allergens(["791", "792"])[1], 0, "a base não respondeu agora: não há o que esperar")


class Options(Base):
    def test_limits_of_the_options(self):
        """Zero é sem limite; e cabem até 50 cartões numa ordem."""
        options = importlib.import_module("services.options")
        self.assertEqual([options.read_limit_ok(v) for v in (0, 1, -1, True, "3")], [True, True, False, False, False])
        key = next(iter(options.charts.CARDS)) + "_ocultos"
        options.write_card_order({key: ["não existe"] * 50})
        with self.assertRaises(ValueError):
            options.write_card_order({key: ["não existe"] * 51})

    def test_how_far_back_the_history_goes(self):
        numbers = importlib.import_module("services.number_options")
        for days, since in ((30, "2026-05-21"), (0, "")):
            self.swap(numbers, "number", lambda key, days=days: days)
            self.assertEqual(numbers.history_since("2026-06-20"), since)


class UsageSensor(Base):
    def setUp(self):
        super().setUp()
        self.U = importlib.import_module("ai.usage")
        self.sent, self.removed = [], []
        self.swap(self.U.dates, "today_br", lambda: "2026-06-20")
        self.swap(self.U.home_assistant, "ha_token", lambda: "x")
        self.swap(self.U.home_assistant, "ha_api", lambda method, path, *a: self.sent.append((method, path)))
        self.swap(self.U.sensors, "publishes_list_sensors", lambda *a: None)
        self.swap(self.U, "remove_usage_of_sensor", lambda *a: self.removed.append(1))
        self.swap(self.U.options, "enabled_sensors", lambda cfg: True)
        self.ai = True
        self.swap(self.U.options, "is_ai_enabled", lambda *a: self.ai)
        self.swap(self.U, "_sensor_day", {"dia": "", "ligado": True, "uso": True})

    def test_only_with_the_ai_on(self):
        self.U.publishes_usage_sensor()
        self.assertEqual(self.sent, [("POST", "/states/" + self.U.SENSOR_USAGE)])
        self.ai = False
        self.U.publishes_usage_sensor()
        self.assertEqual(self.sent[1:], [("DELETE", "/states/" + self.U.SENSOR_USAGE)], "sem a IA, ele sai do Home Assistant")

    def test_the_error_of_the_day(self):
        """Uma linha por dia no Registro."""
        def broken(*_):
            raise OSError("fora do ar")
        self.swap(self.U.home_assistant, "ha_api", broken)
        for _ in range(2):
            self.U.publishes_usage_sensor()
            self.assertEqual(self.log, ["sensor de uso da IA: fora do ar"])


class Web(Base):
    def setUp(self):
        super().setUp()
        self.W = importlib.import_module("integrations.web")
        self.read = []

    def answer(self, body, left=None):
        def read(most=None):
            self.read.append(most)
            return body[:most]
        r = mock.MagicMock(read=read, length=left, headers={"Content-Type": "application/pdf; x"}, status=200, geturl=lambda: "https://sol.example/")
        r.__enter__.return_value = r
        return r

    def test_an_answer_cut_short(self):
        """Parar no limite pedido não é resposta cortada; antes dele, é."""
        self.assertEqual(self.W._read_it(self.answer(b"abcdef", 3), 3), b"abc")
        with self.assertRaisesRegex(OSError, "faltaram 3 bytes"):
            self.W._read_it(self.answer(b"ab", 3), 3)

    def test_the_largest_file(self):
        """Lê um byte a mais que o limite, para saber se passou dele."""
        for size, fits in ((10, True), (11, False)):
            self.swap(self.W, "_data_opener", mock.Mock(open=lambda *a, size=size, **k: self.answer(b"x" * size)))
            if fits:
                self.assertEqual(self.W.download("https://sol.example/a.pdf", 10), (b"x" * 10, "application/pdf"))
            else:
                with self.assertRaisesRegex(ValueError, "grande demais"):
                    self.W.download("https://sol.example/a.pdf", 10)
        self.assertEqual(self.read, [11, 11])

    def test_four_megas_of_a_page(self):
        self.swap(self.W, "_opener", mock.Mock(open=lambda *a, **k: self.answer("café".encode())))
        self.assertEqual(self.W.answer_page("https://sol.example/")[:3], ("café", 200, "https://sol.example/"))
        self.assertEqual(self.read, [4_194_305])


class OpenMap(Base):
    def setUp(self):
        super().setUp()
        self.O = importlib.import_module("integrations.overpass")
        self.swap(self.O, "TEST_SERVERS", ["https://um.example", "https://dois.example"])
        self.swap(self.O.time, "monotonic", lambda: 10_000.0)

    def test_half_an_answer(self):
        """A que passou do tempo traz o que achou e o erro; a que não traz a lista também não vale."""
        for body, ok in ((b'{"elements": [{"id": 1}]}', True), (b'{"elements": [{"id": 1}], "remark": "runtime error: timed out"}', False), (b'{"elements": "torto"}', False)):
            self.swap(self.O.web, "_read_it", lambda r, most, body=body: body)
            self.swap(self.O.urllib.request, "urlopen", mock.MagicMock())
            if ok:
                self.assertEqual(self.O._ask("https://um.example", "q"), [{"id": 1}])
            else:
                with self.assertRaisesRegex(ValueError, "pela metade"):
                    self.O._ask("https://um.example", "q")

    def test_the_server_that_failed_goes_last(self):
        """Por um tempo; passado ele, volta para a vez dele."""
        asked = []
        self.swap(self.O, "_ask", lambda server, query: asked.append(server) or [{"id": 1}])
        for ago, first in ((self.O.REST - 1, "https://dois.example"), (self.O.REST, "https://um.example")):
            self.swap(self.O, "_failed", {"https://um.example": 10_000.0 - ago})
            self.O.ask("q")
            self.assertEqual(asked[-1], first, ago)


class BrokenDatabase(Base):
    def test_one_try_at_mending(self):
        """O banco que não abre é refeito uma vez; se continua sem abrir, a cópia do ruim fica guardada e vale o de reserva."""
        documents, done = importlib.import_module("data.documents"), []

        def broken(doc):
            raise ValueError("torto")
        self.swap(documents, "DATABASE", mock.Mock(read=broken, file=__file__))
        self.swap(documents.config, "_redo_database", lambda e: done.append("refeito"))
        self.swap(documents.config, "_store_bad", lambda file, why: done.append("guardado"))
        self.assertEqual(documents._read_from_database("ofertas", "x", {"reserva": 1}), {"reserva": 1})
        self.assertEqual(done, ["refeito", "guardado"])

    def test_the_keys_that_did_not_open(self):
        """Só o arquivo das chaves estragado ganha uma cópia ao lado; os outros se refazem sozinhos."""
        files, kept = importlib.import_module("data.files"), []
        self.swap(files.config, "_store_bad", lambda path, why: kept.append(path))
        with tempfile.TemporaryDirectory() as folder:
            keys, other = os.path.join(folder, "chaves.json"), os.path.join(folder, "mapa.json")
            self.swap(files.settings, "SECRETS", keys)
            for file in (keys, other):
                with open(file, "w", encoding="utf-8") as f:
                    f.write("{torto")
                self.assertEqual(files.read_json(file, {}), {})
            self.assertEqual(kept, [keys])


class Texts(Base):
    def test_how_long_a_link_can_be(self):
        text = importlib.import_module("helpers.text_economia")
        for size, ok in ((599, True), (600, False)):
            link, bare = "https://sol.example/".ljust(size, "x"), "sol.example/".ljust(size, "x")
            self.assertEqual((text.url_ok(link), text.source_ok(link), text.source_ok(bare)), (ok, link if ok else None, "https://" + bare if ok else None), size)

    def test_the_day_of_a_moment(self):
        """O que já é só um dia fica como está; o instante vira o dia da casa."""
        dates = importlib.import_module("helpers.dates")
        self.assertEqual([dates.day_of(v) for v in ("2026-06-18", noon("2026-06-18"), "torto", None)], ["2026-06-18", "2026-06-18", "", ""])

    def test_every_limit_at_once(self):
        """Os limites de todos os tipos podem vir juntos; um tipo que não existe, não."""
        quota, kept = importlib.import_module("integrations.google_quota"), {}
        self.assertEqual(quota._keep(kept, "mapa", ("dia", "mes"), {"dia": 10, "mes": 100}), "")
        self.assertEqual(kept, {"mapa": {"dia": 10, "mes": 100}})
        self.assertEqual(quota._keep(kept, "mapa", ("dia", "mes"), {"dia": 10, "ano": 5}), "Não entendi o limite.")


if __name__ == "__main__":
    unittest.main()

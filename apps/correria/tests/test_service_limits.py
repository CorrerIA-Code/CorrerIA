"""O tamanho que cada serviço de fora aceita: a tabela, o que ela recusa e o número novo valendo na hora em cada um."""
import datetime
import importlib
import re
import unittest
import unittest.mock as mock

importlib.import_module("tests.test_server")  # abre o servidor de teste, com o app no caminho

from data import tables
from ai import provider_apis, web_research
from integrations import air_quality, alexa, cloud_calendars, ha_alerts, notebook, sheet_rows, tavily, telegram, whatsapp
from services import service_limits as L
from shared import key_domains


def lower(**changes):
    """A tabela com estes números: lower(alexa={"letras": 300})."""
    data = {service: {**fields, **changes.get(service, {})} for service, fields in tables.OTHERS.data(L.TABLE).items()}
    return mock.patch.object(tables, "service_limit", lambda service, field: data[service][field])


class TestTable(unittest.TestCase):
    def test_a_limit_that_makes_no_sense_does_not_enter(self):
        good = tables.OTHERS.data(L.TABLE)
        L.check_table(good)
        for service, fields in L.RANGES.items():
            for field, (low, high) in fields.items():
                for value in (0, low - 1, high + 1, -1, None, str(low), float(low), True):
                    with self.subTest(service=service, field=field, value=value), self.assertRaisesRegex(ValueError, f"{service}.{field}"):
                        L.check_table({**good, service: {**good[service], field: value}})
        for bad in ([], None, {}, {**good, "telegram": []}, {k: v for k, v in good.items() if k != "alexa"}):
            with self.assertRaises(ValueError):
                tables.OTHERS.valid[L.TABLE](bad)

    def test_a_service_with_one_more_field_still_enters(self):
        good = tables.OTHERS.data(L.TABLE)
        L.check_table({**good, "outro": {"letras": 1}, "alexa": {**good["alexa"], "novo": 0}})


class TestUsed(unittest.TestCase):
    def test_the_page_of_each_service_is_the_one_of_the_table(self):
        """O serviço que baixa o teto recusa o pedido maior: o número novo vale na hora, sem uma versão nova."""
        asked = []

        class Account:
            def ask_for(self, method, url, *a, **k):
                asked.append(url)
                return {"items": []}
        with lower(por_pagina={"google_agenda": 40, "google_tarefas": 30, "github": 20}):
            cloud_calendars.google_calendars(Account())
            cloud_calendars.google_lists(Account())
            self.assertIn("per_page=20", ha_alerts.address("falhas"))
        self.assertEqual([re.search(r"maxResults=(\d+)", u)[1] for u in asked], ["40", "30"])
        self.assertIn("per_page=100", ha_alerts.address("falhas"))

    def test_the_new_number_is_used_at_once(self):
        wa, bot = whatsapp.WhatsApp("1", "t"), telegram.Bot("1:x", "http://127.0.0.1:9")
        self.assertEqual((wa._size("letras"), wa._size("letras_com_botoes"), bot.max_text), (4000, 1024, 4096))
        with lower(whatsapp={"letras": 2096, "letras_com_botoes": 600}, telegram={"letras": 2000}, alexa={"letras": 300, "letras_por_fala": 120, "letras_do_item": 60}):
            self.assertEqual((wa._size("letras"), wa._size("letras_com_botoes"), bot.max_text), (2000, 600, 2000))
            self.assertTrue(all(len(p) <= 120 for p in alexa._parts("Uma frase inventada. " * 40)))
            with self.assertRaisesRegex(alexa.AlexaError, "grande demais para a Alexa falar"):
                alexa.Alexa._speech("x" * 301)
            with self.assertRaisesRegex(alexa.AlexaError, "grande demais para a lista"):
                alexa.Alexa._item_text("x" * 61)

    def test_the_buttons_the_search_and_the_cell(self):
        wa, sent = whatsapp.WhatsApp("1", "t"), []
        wa._ask_for = lambda method, path, body: sent.append(body["interactive"]["action"]["buttons"]) or {}
        four = [(str(i), f"Botão inventado {i}") for i in range(4)]
        with lower(whatsapp={"botoes": 4, "letras_do_botao": 10}):
            wa.buttons("5511999990000", "Oi", four)
        wa.buttons("5511999990000", "Oi", four)
        self.assertEqual([[len(b["reply"]["title"]) for b in buttons] for buttons in sent], [[10] * 4, [17] * 3])
        with lower(planilhas={"letras_por_celula": 6_000}):
            self.assertEqual(len(sheet_rows._txt("x" * 9_000)), 5_001)
        asked, search = [], tavily.Tavily.__new__(tavily.Tavily)
        search._find = lambda body: asked.append((len(body["query"]), body["max_results"]))
        with lower(tavily={"letras": 100, "paginas": 7}):
            search.pages("x" * 900, datetime.date(2026, 12, 1))
        search.pages("x" * 900, datetime.date(2026, 12, 1))
        self.assertEqual(asked, [(100, 7), (400, 20)])

    def test_the_notebook_says_the_number(self):
        with lower(notebook={"texto_bytes": 1_500_000, "arquivo_mb": 0}):
            nb = notebook.Notebook.__new__(notebook.Notebook)
            with self.assertRaisesRegex(notebook.NotebookError, r"^O texto passa de 1,5 MB"):
                nb.do_send("T", "x" * 1_500_001)
            with self.assertRaisesRegex(notebook.NotebookError, r"^O arquivo passa de 0 MB"):
                nb.do_send("T", b"x")

    def test_a_search_is_split_by_the_sites_that_fit(self):
        sites, asked = [f"s{i}.exemplo.com" for i in range(5)], []
        with lower(tavily={"sites": 2}, chatgpt={"sites": 4}), mock.patch.object(web_research, "_once", lambda ask, subject, some, since: asked.append(len(some)) or {"text": "", "pages": ["x"], "cited": []}):
            for who, sizes in (("tavily", [2, 2, 1]), ("chatgpt", [4, 1]), ("claude", [5])):
                with self.subTest(who), mock.patch.object(web_research, "who_searches", lambda who=who: who):
                    asked.clear()
                    web_research.research(None, "mods", sites, None)
                    self.assertEqual(asked, sizes)


class TestAddresses(unittest.TestCase):
    def test_the_services_with_a_key_answer_where_the_table_says(self):
        """O Tavily, a OpenAI e a qualidade do ar: sem o endereço dos testes, o da tabela, de agora."""
        opened = []

        def opens(req, timeout=0):
            opened.append(req.full_url)
            raise OSError("sem rede")
        new = {"tavily": "https://api.tavily.com/nova", "openai": "https://api.openai.com/nova", "open_meteo_air": "https://ar.open-meteo.com"}
        for module, name in ((tavily, "API"), (provider_apis, "OPENAI_API"), (air_quality, "API")):
            patch = mock.patch.object(module, name, "")
            patch.start()
            self.addCleanup(patch.stop)
        with mock.patch.object(tables, "address", new.get), mock.patch.object(key_domains, "_opener", lambda _service: mock.Mock(open=opens)), mock.patch.object(provider_apis, "snooze", lambda s: None):
            for call in (lambda: tavily._ask("k", "/usage"), lambda: provider_apis.openai_request("k", "GET", "/models", attempts=0), lambda: air_quality.fetch(-23.5, -46.6, opens)):
                with self.assertRaises(Exception):
                    call()
        self.assertEqual([url.split("?")[0] for url in opened], ["https://api.tavily.com/nova/usage", "https://api.openai.com/nova/v1/models", "https://ar.open-meteo.com/v1/air-quality"])

    def test_no_table_takes_a_key_to_another_site(self):
        check, good = tables.OTHERS.valid["service-addresses"], tables.OTHERS.data("service-addresses")
        for name in ("tavily", "openai", "open_meteo_air"):
            for bad in ("https://tavily.com.exemplo.org", "http://api.openai.com", ""):
                with self.subTest(name=name, bad=bad), self.assertRaises(ValueError):
                    check({**good, name: bad})


if __name__ == "__main__":
    unittest.main()

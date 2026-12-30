"""As tabelas que mudam por fora (data/tables.py) e o cartão Tabelas de Configurações › Dados: a nova chega sem versão nova, e a errada não entra."""
import datetime
import http.server
import importlib
import json
import os
import threading
import unittest
import unittest.mock as mock

from tests import test_screen as T, test_screen_ticket as I
from tests.test_screen_database import TheDatabase

importlib.import_module("tests.support")  # põe as pastas de teste no lugar
from data import tables
from shared import internet

TOMORROW = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()  # mais nova que a que vem com o módulo, seja de que dia for
ROWS = "() => [...document.querySelectorAll('#tabelas .export-line')].map((l) => [l.querySelector('b').textContent.trim(), l.querySelector('span').textContent.trim(), l.querySelector('a').href])"


class Site(http.server.BaseHTTPRequestHandler):
    tables = {}

    def do_GET(self):
        name = self.path.strip("/").removesuffix(".json")
        self.send_response(200 if name in self.tables else 404)
        self.end_headers()
        self.wfile.write(json.dumps({"name": name, "updated": TOMORROW, "source": "https://exemplo.test/", "data": self.tables.get(name)}).encode())

    def log_message(self, *a):
        pass


class TestTables(unittest.TestCase):
    def setUp(self):
        site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=site.serve_forever, daemon=True).start()
        self.addCleanup(site.server_close)
        self.addCleanup(site.shutdown)
        for target, name, value in ((tables.TABLES, "base", f"http://127.0.0.1:{site.server_address[1]}"), (tables.TABLES, "clock", lambda: 1830000000), (internet, "LOCAL_TEST_NETWORK", True)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.forget)

    @staticmethod
    def forget():
        for name in tables.TABLES.valid:
            path = os.path.join(tables.TABLES.saved, f"{name}.json")
            if os.path.exists(path):
                os.remove(path)
        tables.TABLES._tables.clear()
        tables.TABLES._tried.clear()

    def test_a_new_table_arrives(self):
        before = tables.amazon()
        Site.tables = {"amazon-app": {**before, "versao": "9.9.9.0"}}
        done = tables.LIMITS.refresh_now()
        self.assertEqual((done["changed"], done["tables"][0]["conferida"]), (["Entrada na Amazon, para o Kindle"], TOMORROW))
        self.assertEqual(tables.amazon()["versao"], "9.9.9.0")

    def test_a_wrong_table_changes_nothing(self):
        before = tables.amazon()
        Site.tables = {"amazon-app": {**before, "versao": "9.9\r\nX: 1"}}
        done = tables.LIMITS.refresh_now()
        self.assertEqual((done["changed"], done["failed"], tables.amazon()), ([], len(tables.TABLES.valid), before))


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class TestTablesCard(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = I.Ticket.setUp
    home, open_, default_value, data = I.Ticket.home, TheDatabase.open_, TheDatabase.default_value, TheDatabase.data

    def test_what_it_shows_and_update_now(self):
        self.home(I.movie(1, "Rio Lua"))
        shown = [[t["nome"], (f"Conferida em {'/'.join(reversed(t['conferida'].split('-')))}." if t["conferida"] else "O Google não publica este número.") + " Ver a fonte", t["fonte"]] for t in tables.LIMITS.for_screen()]
        self.assertEqual([row[0] for row in shown], ["Entrada na Amazon, para o Kindle", "Entrada nas lojas de jogos", "Classificação indicativa", "Streamings do Brasil", "Lojas dos jogos grátis", "Limites do Google", "Limite da OMDb"])
        for width, theme in ((390, "dark"), (320, "light"), (1280, "light")):
            with self.subTest(width=width):
                pg = self.data(width, theme)
                pg.wait_for_selector("#tabelas .export-line")
                self.assertEqual(pg.evaluate(ROWS), shown)
                self.default_value(pg, "Dados com as tabelas")
                if width == 390:
                    for answer, said in (({"changed": [], "failed": 0}, "As tabelas já estão em dia"), ({"changed": [], "failed": 1}, "Não consegui buscar agora. Continua valendo a tabela que está aqui."),
                                         ({"changed": [shown[0][0]], "failed": 0}, f"Tabela nova: {shown[0][0]}")):
                        with mock.patch.object(tables.LIMITS, "refresh_now", lambda answer=answer: {**answer, "tables": [dict(t, conferida="2027-01-02") for t in tables.LIMITS.for_screen()]}):
                            pg.click("[data-a=tables-refresh]")
                            pg.wait_for_function("(t) => document.body.textContent.includes(t)", arg=said)
                    self.assertIn("Conferida em 02/01/2027.", pg.inner_text("#tabelas"))
                pg.close()


if __name__ == "__main__":
    unittest.main()

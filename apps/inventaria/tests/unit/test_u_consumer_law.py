"""Os prazos do Código do Consumidor vêm da tabela consumer-law: a errada não entra, e a nova vale na hora, nas contas e na tela."""
import http.server
import json
import os
import threading
import unittest
import unittest.mock as mock
from datetime import date

from _boot import UnitBase

from data import tables
from services import return_period
from shared import internet

DAY = date(2026, 11, 4)
LAW = {"desistir": 7, "reclamar_duravel": 90, "reclamar_nao_duravel": 30}


class Site(http.server.BaseHTTPRequestHandler):
    table = {}

    def do_GET(self):
        self.send_response(200 if self.path == "/consumer-law.json" else 404)
        self.end_headers()
        self.wfile.write(json.dumps(self.table).encode())

    def log_message(self, *a):
        pass


class TestConsumerLaw(UnitBase):
    def setUp(self):
        super().setUp()
        site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=site.serve_forever, daemon=True).start()
        self.addCleanup(site.server_close)
        self.addCleanup(site.shutdown)
        self.all = tables.LIMITS.tables
        for target, name, value in ((self.all, "base", f"http://127.0.0.1:{site.server_address[1]}"), (self.all, "clock", lambda: 1830000000), (internet, "REDE_LOCAL_TESTE", True)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.forget)

    def forget(self):
        path = os.path.join(self.all.saved, "consumer-law.json")
        if os.path.exists(path):
            os.remove(path)
        self.all._tables.clear()
        self.all._tried.clear()

    def publish(self, data):
        Site.table = {"name": "consumer-law", "updated": "2027-12-01", "source": "https://exemplo.test/lei", "data": data}
        return tables.LIMITS.refresh_now()

    def test_the_law_of_today(self):
        self.assertEqual(tables.law(), LAW)
        self.assertEqual([t["nome"] for t in tables.LIMITS.for_screen()], ["Prazos do Código do Consumidor", "Limites do Google"])

    def test_a_new_law_counts_at_once(self):
        self.assertEqual(return_period.prazo("2026-10-27", "", DAY), ("defeito", "2027-01-25", 82))
        done = self.publish({**LAW, "desistir": 14, "reclamar_duravel": 120})
        self.assertEqual((done["changed"], done["failed"], done["tables"][0]["conferida"]), (["Prazos do Código do Consumidor"], 1, "2027-12-01"), "a do Google não veio, e a da lei vale")
        self.assertEqual(return_period.prazo("2026-10-27", "", DAY), ("devolver", "2026-11-10", 6))
        self.assertEqual(return_period.prazo("2026-10-01", "", DAY), ("defeito", "2027-01-29", 86))

    def test_a_wrong_table_changes_nothing(self):
        for data in ({**LAW, "desistir": 0}, {**LAW, "desistir": "7"}, {**LAW, "reclamar_duravel": True}, {**LAW, "reclamar_duravel": 99999}, {"desistir": 7}, [], None):
            with self.subTest(data=data):
                done = self.publish(data)
                self.assertEqual((done["changed"], done["failed"], tables.law()), ([], 2, LAW))


if __name__ == "__main__":
    unittest.main()

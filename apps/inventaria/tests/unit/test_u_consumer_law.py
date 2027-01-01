"""Os prazos do Código do Consumidor e a consulta da nota de cada estado vêm de tabela: a errada não entra, e a nova vale na hora, nas contas e na tela."""
import copy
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
from shared import internet, nfce, payment_codes, receipt_portals

DAY = date(2026, 11, 4)
LAW = {"desistir": 7, "reclamar_duravel": 90, "reclamar_nao_duravel": 30}


class Site(http.server.BaseHTTPRequestHandler):
    table = {}

    def do_GET(self):
        self.send_response(200 if self.path == f"/{self.table['name']}.json" else 404)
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
        for target, name, value in ((self.all, "base", f"http://127.0.0.1:{site.server_address[1]}"), (self.all, "clock", lambda: 4099896000), (internet, "LOCAL_TEST_NETWORK", True)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.forget)

    def forget(self):
        for name in self.all.valid:
            path = os.path.join(self.all.saved, f"{name}.json")
            if os.path.exists(path):
                os.remove(path)
        self.all._tables.clear()
        self.all._tried.clear()
        receipt_portals.use_table(self.all.data("receipt-portals"))
        payment_codes.use_table(self.all.data("payment-codes"))

    def publish(self, data, name="consumer-law"):
        Site.table = {"name": name, "updated": "2099-12-01", "source": "https://exemplo.test/lei", "data": data}
        return tables.LIMITS.refresh_now()

    def test_the_law_of_today(self):
        self.assertEqual(tables.law(), LAW)
        self.assertEqual([t["nome"] for t in tables.LIMITS.for_screen()], ["Prazos do Código do Consumidor", "Consulta da nota em cada estado", "Formas de pagamento da nota", "Códigos fiscais dos produtos", "Limites do Google"])

    def test_a_state_that_moved_counts_at_once(self):
        key = "42" + "2612" + "12345678000190" + "65" + "002000012345" + "1000123456"
        portals = copy.deepcopy(self.all.data("receipt-portals"))
        self.assertEqual(nfce.normalize_destination(key)["url"], portals["estados"]["SC"]["consulta"])
        portals["estados"]["SC"]["consulta"] = "https://nota.sef.sc.gov.br/nova"
        self.assertEqual(self.publish(portals, "receipt-portals")["changed"], ["Consulta da nota em cada estado"])
        self.assertEqual(nfce.normalize_destination(key)["url"], "https://nota.sef.sc.gov.br/nova")

    def test_a_new_payment_code_counts_at_once(self):
        self.assertEqual(payment_codes.read("98")["rotulo"], "Outra forma")
        codes = copy.deepcopy(self.all.data("payment-codes"))
        codes["formas"].append({"codigo": "98", "meio": "outro", "nome": "Moeda nova"})
        self.assertEqual(self.publish(codes, "payment-codes")["changed"], ["Formas de pagamento da nota"])
        self.assertEqual(payment_codes.read("98")["rotulo"], "Moeda nova")

    def test_a_new_law_counts_at_once(self):
        self.assertEqual(return_period.due_date("2026-10-27", "", DAY), ("defeito", "2027-01-25", 82))
        done = self.publish({**LAW, "desistir": 14, "reclamar_duravel": 120})
        self.assertEqual((done["changed"], done["failed"], done["tables"][0]["conferida"]), (["Prazos do Código do Consumidor"], len(self.all.valid) - 1, "2099-12-01"), "as outras não vieram, e a da lei vale")
        self.assertEqual(return_period.due_date("2026-10-27", "", DAY), ("devolver", "2026-11-10", 6))
        self.assertEqual(return_period.due_date("2026-10-01", "", DAY), ("defeito", "2027-01-29", 86))

    def test_a_wrong_table_changes_nothing(self):
        for data in ({**LAW, "desistir": 0}, {**LAW, "desistir": "7"}, {**LAW, "reclamar_duravel": True}, {**LAW, "reclamar_duravel": 99999}, {"desistir": 7}, [], None):
            with self.subTest(data=data):
                done = self.publish(data)
                self.assertEqual((done["changed"], done["failed"], tables.law()), ([], len(self.all.valid), LAW))


if __name__ == "__main__":
    unittest.main()

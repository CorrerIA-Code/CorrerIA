"""O que se pagou, nos cantos: o preço de antes sem a loja, o primeiro dia que ainda fica e o Desfazer. Preços inventados, hoje 20/06/2026."""
import importlib
import unittest
from unittest import mock

from support import clean, server, strip

TODAY = "2026-06-20"


class Spending(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.P = importlib.import_module("services.spending")

    def setUp(self):
        self.asked = []
        self.swap(self.P.dates, "today_br", lambda: TODAY)
        self.swap(self.P, "history_since", lambda today: self.asked.append(today) or "2026-06-01")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def paid(self, rows):
        self.S.write_json(self.P.PAID_ALL, rows)
        strip(self.S, self.P.EXPENSES)

    def test_the_price_with_no_store(self):
        """O registro de antes, só com o dia e o preço, continua valendo; o estragado sai."""
        self.paid({"cafe": ["estragado", ["2026-06-10", 9], ["2026-06-12"]]})
        self.assertEqual(self.P.paid_for("Café"), [["2026-06-10", 9]])
        self.assertEqual(self.P.note_paid("Café", TODAY, 10, "Sol"), ([TODAY, 10.0, "Sol"], []))
        self.assertEqual(self.P.paid_for("Café"), [["2026-06-10", 9], [TODAY, 10.0, "Sol"]])

    def test_the_first_time(self):
        """Sem o registro de gastos, ele começa dos preços pagos, a partir do primeiro dia que ainda fica."""
        self.paid({"cafe": ["ab", ["2026-05-31", 8, "Sol"], ["2026-06-01", 9], ["2026-06-02", 7, "Lua"]]})
        days = {"2026-06-01": [{"loja": "", "total": 9.0, "fonte": "item", "produto": "cafe"}], "2026-06-02": [{"loja": "Lua", "total": 7.0, "fonte": "item", "produto": "cafe"}]}
        self.assertEqual(self.P.expenses_read()["dias"], days)
        self.P.expenses_read("2026-01-10")
        self.assertEqual(self.asked, [TODAY, "2026-01-10"])

    def test_the_last_day_that_stays(self):
        self.paid({})
        self.P.expense_record("2026-06-01", "Sol", 10, "compra")
        self.P.expense_record("2026-05-31", "Sol", 10, "compra")
        self.assertEqual(sorted(self.P.expenses_read()["dias"]), ["2026-06-01"])

    def test_undoing_what_was_already_cleared(self):
        self.paid({})
        done = self.P.store_paid({"data": TODAY, "itens": [{"produto": "Café", "preco": 10, "qtd": 2}]})
        self.assertEqual(self.P.expenses_read()["dias"][TODAY][0]["total"], 20)
        self.S.write_json(self.P.PAID_ALL, {"cha": [[TODAY, 5]]})
        self.P.paid_undo(done["id"])
        self.assertEqual((self.P.expenses_read()["dias"], self.S.read_json(self.P.PAID_ALL, {})), ({}, {"cha": [[TODAY, 5]]}))


if __name__ == "__main__":
    unittest.main()

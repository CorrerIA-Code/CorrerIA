"""Os avisos no celular e os sensores, no limite de quantos cabem e de quando saem. Casa de teste, hoje 04/11/2026."""
import unittest
import unittest.mock as mock
from datetime import date, datetime

from _boot import UnitBase, server as S

from data import files
from services import warranty as W

TODAY = date(2026, 11, 4)
TV, SOUND = "sal-007", "sal-009"


class Warranties(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(garantia=True, garantia_aviso=True, devolver_aviso=True)

    def test_six_names_fit(self):
        """Seis nomes cabem no aviso; o sétimo vira «mais 1»."""
        items = [{"id": str(n), "name": f"Item {n}", "warranty": "2026-11-05", "devolver": "2026-11-05"} for n in range(1, 8)]
        self.assertEqual(W.warranty_notice(items[:6], TODAY)["message"], "6 garantias acabam amanhã: Item 1, Item 2, Item 3, Item 4, Item 5 e Item 6.")
        self.assertEqual(W.warranty_notice(items, TODAY)["message"], "7 garantias acabam amanhã: Item 1, Item 2, Item 3, Item 4, Item 5, Item 6 e mais 1.")
        self.assertTrue(W.return_notice(items[:6], TODAY)["message"].endswith("Item 5 até amanhã e Item 6 até amanhã."))
        self.assertTrue(W.return_notice(items, TODAY)["message"].endswith("Item 6 até amanhã e mais 1."))

    def test_the_order_of_the_same_day(self):
        """Os que acabam no mesmo dia vão por ordem alfabética."""
        self.item(TV).update(arrived="2026-10-29", name="Zebra")
        self.item(SOUND).update(arrived="2026-10-29", name="Abajur")
        self.assertEqual([(n, it["name"]) for n, it in W.return_logo(TODAY, 1)], [(1, "Abajur"), (1, "Zebra")])

    def test_what_was_already_said(self):
        """A garantia que acaba hoje continua anotada como avisada; a de ontem sai da lista."""
        files.write_json_atomic(W.WARRANTIES_FILE, {"dia": "2026-11-03", "avisadas": {TV: "2026-11-04", SOUND: "2026-11-03"}})
        self.item(TV)["warranty"] = "2026-11-04"
        with mock.patch.object(W, "warranty_for", lambda: ["person.ana"]), mock.patch.object(W, "send_warranty_notice") as sent:
            self.assertEqual(W.warranties_tick(datetime(2026, 11, 4, 23, 59)), 0)
        self.assertFalse(sent.called)
        self.assertEqual(files.read_json(W.WARRANTIES_FILE), {"dia": "2026-11-04", "avisadas": {TV: "2026-11-04"}})


if __name__ == "__main__":
    unittest.main()

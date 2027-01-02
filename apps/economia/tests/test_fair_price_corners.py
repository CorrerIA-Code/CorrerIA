"""O «Esse preço está bom?» nos cantos: os dias que contam, a resposta pela metade e o limite do Bom. Produtos inventados, hoje 20/06/2026."""
import importlib
import unittest
from unittest import mock

from support import clean, server

TODAY = "2026-06-20"


class FairPrice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.P = importlib.import_module("services.fair_price")

    def setUp(self):
        self.swap(self.P.dates, "today_br", lambda: TODAY)
        self.swap(self.P, "good_price_mode", lambda cfg: "ia")
        self.swap(self.P.usage, "task_ai", lambda what: "ai_task.x")
        self.swap(self.P, "_GOOD_PRICE", {**self.P._GOOD_PRICE, "erro": "", "espera_ate": 0})
        self.S.write_json(self.P.GOOD_PRICE_FILE, {})
        self.S.write_json(self.P.price_history.DAY_PRICES, {})

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_the_last_hundred_and_eighty_days(self):
        days = {"2025-12-22": [10, "Sol"], "2025-12-21": [99, "Sol"], TODAY: [12, "Sol"], "2026-06-01": "torto"}
        self.S.write_json(self.P.price_history.DAY_PRICES, {"cafe": {"nome": "Café", "dias": days}, "cafe sol": {"nome": "Café Sol"}, "cafe lua": "torto"})
        self.assertEqual(sorted(self.P._product_hist("Café")), [10, 12])

    def says(self, price=23, **answer):
        self.swap(self.P.requests, "call_ai_task", lambda *a, **k: answer)
        self.S.write_json(self.P.GOOD_PRICE_FILE, {})
        return self.P.good_price({}, "Café Sol 500 g", price)

    def test_eight_per_cent_less(self):
        for price, verdict in ((23, "bom"), (23.01, "normal"), (26.99, "normal"), (27, "caro")):
            self.assertEqual(self.says(price, min=20, max=30, tipico=25)["veredito"], verdict, price)

    def test_half_an_answer(self):
        self.assertEqual(self.says(min=20, tipico=25)["texto"], "R$ 23,00: abaixo do comum na web (em geral R$ 25,00).")
        self.assertEqual(self.says(max=30, min=20)["web"]["tipico"], 25, "sem o típico, o meio dos dois")
        for half in ({"min": 20}, {"max": 30}, {}):
            self.assertEqual(self.says(**half), {"ok": False, "msg": "A busca não achou o preço desse produto."})

    def test_up_to_four_sources(self):
        pages = [{"url": f"https://loja{i}.example/cafe", "titulo": f"Loja {i}"} for i in range(6)]
        self.assertEqual([f["titulo"] for f in self.says(tipico=25, fontes=[pages[0], *pages])["fontes"]], ["Loja 0", "Loja 1", "Loja 2", "Loja 3"])


if __name__ == "__main__":
    unittest.main()

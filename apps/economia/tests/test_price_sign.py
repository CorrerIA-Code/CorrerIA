"""De onde veio cada preço: o encarte com o dia até quando vale, o da internet e o do site, no que se guarda e no que a ferramenta diz (erro 35)."""
import unittest

from support import server


class PriceSign(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = server()[0]

    def test_the_flyer_keeps_its_last_day(self):
        raw = self.S.flyer_raw({"nome": "Mercado Lume", "site": "https://lume.example"}, {"validade": "2099-11-24", "lista": [{"produto": "Café 500 g", "precos": [{"preco": 15.9}]}]})
        got = self.S.normalize("mercados", raw, {"lista": [{"produto": "Café 500 g"}]})
        item = got[1]["Café 500 g"]
        self.assertEqual([(v["via"], v["ate"]) for v in item["vistos"].values()], [("encarte", "2099-11-24")])

    def test_what_each_one_says(self):
        says = lambda **v: self.S.price_sign(v, "2026-11-20")  # noqa: E731
        self.assertEqual([says(via="encarte", ate="2026-11-24"), says(via="encarte", ate="2026-11-19"), says(via="encarte"), says(via="web"), says(via="site"), self.S.price_sign(None)],
                         ["encarte até 24/11", "encarte vencido", "encarte", "da internet, confira na loja", "", ""])


if __name__ == "__main__":
    unittest.main()

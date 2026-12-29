"""A taxa que vale numa oferta, pela Selic: com o juro de 2020, o de hoje, o de 2003 e sem a Selic. E a oferta recusada, que vai para o Registro."""
import unittest
from datetime import date

from tests.base import importar_servidor

importar_servidor()
from services import offer_range, rate_opportunities as O  # noqa: E402

DAY, PAGE = date(2026, 11, 2), "https://banco.exemplo/cdb"
BCB = {"fonte": "bcb"}


def offer(indexer, rate, text):
    return {"emissor": "Banco Sol", "produto": "cdb", "indexador": indexer, "taxa": rate, "trecho": text}


class TestRange(unittest.TestCase):
    def fits(self, selic, indexer, rate):
        low, high = offer_range.of({**BCB, "selic": selic})[0][indexer]
        return low <= rate <= high

    def test_real_offers_of_each_time_fit(self):
        for selic, indexer, rates in ((2, "cdi_pct", (70, 100, 220, 400)), (2, "pre", (1.9, 4.5, 9.8)), (2.75, "ipca_mais", (0.2, 4.5, 6.8)),
                                      (13.75, "cdi_pct", (60, 100, 130, 220)), (13.75, "pre", (9.5, 13.2, 16)), (13.75, "ipca_mais", (0.8, 6.5, 11)),
                                      (26.5, "cdi_pct", (70, 100, 120)), (26.5, "pre", (13, 24, 38)), (26.5, "ipca_mais", (8, 14, 21)),
                                      (45, "pre", (28, 45, 80))):
            for rate in rates:
                with self.subTest(selic=selic, indexer=indexer, rate=rate):
                    self.assertTrue(self.fits(selic, indexer, rate))

    def test_a_wrong_reading_does_not_fit(self):
        for selic in (2, 13.75, 26.5):
            for indexer, rate in (("cdi_pct", 13.2), ("cdi_pct", 1000), ("pre", 110), ("pre", 0.3), ("ipca_mais", 100), ("ipca_mais", 0), ("cdi_mais", 110)):
                with self.subTest(selic=selic, indexer=indexer, rate=rate):
                    self.assertFalse(self.fits(selic, indexer, rate))

    def test_today_is_close_to_the_old_numbers(self):
        self.assertEqual({k: (round(a, 1), round(b)) for k, (a, b) in offer_range.of({**BCB, "selic": 13.75})[0].items()},
                         {"cdi_pct": (50, 251), "cdi_mais": (0, 15), "pre": (3.4, 38), "ipca_mais": (0.5, 20)})

    def test_without_the_selic_every_time_fits(self):
        wide, selic = offer_range.of()
        self.assertIsNone(selic)
        for lost in ({}, None, "x", {**BCB}, {**BCB, "selic": None}, {**BCB, "selic": 0}, {**BCB, "selic": 900}, {"fonte": "padrao", "selic": 13.75}):
            self.assertEqual(offer_range.of(lost), (wide, None), lost)
        self.assertEqual({k: (round(a, 2), round(b)) for k, (a, b) in wide.items()}, {"cdi_pct": (50, 550), "cdi_mais": (0.01, 15), "pre": (0.5, 100), "ipca_mais": (0.07, 51)})
        self.assertEqual(offer_range.of({"fonte": "manual", "selic": "10"})[1], 10, "a que a pessoa escreveu vale")


class TestRefused(unittest.TestCase):
    TEXT = "CDB Banco Sol 420% do CDI. CDB Banco Sol 110% do CDI."
    OFFERS = {"ofertas": [offer("cdi_pct", 420, "CDB Banco Sol 420% do CDI"), offer("cdi_pct", 110, "CDB Banco Sol 110% do CDI"), offer("cdi_pct", 999, "não está na página")]}

    def clean(self, indices):
        logs = []
        offers, refused = O.limpar_ofertas(self.OFFERS, self.TEXT, PAGE, DAY, indices=indices, log=logs.append)
        return [o["taxa"] for o in offers], refused, logs

    def test_the_log_says_which_and_why(self):
        self.assertEqual(self.clean({**BCB, "selic": 13.75}), ([110], 2, ["Ofertas: fora da faixa, 420% do CDI em banco.exemplo. Vale de 50,00 a 250,91, com a Selic em 13,75%."]))
        self.assertEqual(self.clean({**BCB, "selic": 2}), ([420, 110], 1, []), "com a Selic de 2020, a mesma oferta entra")
        self.assertEqual(self.clean({}), ([420, 110], 1, []))
        logs = []
        self.assertEqual(O.limpar_ofertas({"ofertas": [offer("pre", 130, "130% ao ano")]}, "130% ao ano", PAGE, DAY, log=logs.append), ([], 1))
        self.assertIn("sem a Selic do Banco Central", logs[0])

    def test_the_search_on_the_internet_too(self):
        logs, found = [], {"onde": "Banco Sol", "fonte": PAGE, "data": DAY.isoformat(), **offer("pre", 60, "CDB prefixado: 60% ao ano")}
        self.assertEqual(O.limpar_busca({"ofertas": [found]}, ["Banco Sol"], DAY, indices={**BCB, "selic": 13.75}, log=logs.append), ([], 1))
        self.assertIn("60,00% ao ano em banco.exemplo", logs[0])
        self.assertEqual(len(O.limpar_busca({"ofertas": [found]}, ["Banco Sol"], DAY, indices={**BCB, "selic": 26.5})[0]), 1)


if __name__ == "__main__":
    unittest.main()

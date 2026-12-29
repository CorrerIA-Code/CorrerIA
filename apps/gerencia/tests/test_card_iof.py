"""O IOF da compra no exterior com o cartão (services/card_iof.py): a alíquota do dia da compra, a tabela que muda por fora e quem usa."""
import unittest
import unittest.mock as mock

from tests.base import importar_servidor
S = importar_servidor()
from assistant import energy  # noqa: E402
from data import tables  # noqa: E402
from services import card_iof, subscription_tips  # noqa: E402

PLAN = {"plano": "Mensal", "moeda": "USD", "mensal": 10, "anual": 100}


class CardIofTest(unittest.TestCase):
    def test_the_rate_of_the_day_of_the_purchase(self):
        self.assertEqual([card_iof.rate(d) for d in ("2020-01-01", "2025-05-22", "2025-05-23", "2025-07-01", "2025-07-17", "2026-12-29")], [3.38, 3.38, 3.5, 3.38, 3.5, 3.5])

    def test_a_new_rate_arrives_without_a_new_version(self):
        self.addCleanup(card_iof.use_table, tables.TABLES.data(card_iof.TABLE))
        with mock.patch.object(tables.TABLES, "data", lambda name: {"exterior": [{"desde": "2025-07-17", "aliquota": 3.5}, {"desde": "2026-06-01", "aliquota": 20}]}):
            tables.TABLES.changed(card_iof.TABLE)
        self.assertEqual((energy._iof_txt("2026-05-31"), energy._iof_txt("2026-06-01")), ("3,5%", "20%"))
        self.assertEqual([subscription_tips.casar(63, [PLAN], 5, day)[0] is not None for day in ("2026-05-31", "2026-06-01")], [False, True], "a mesma cobrança, com o IOF do dia dela")

    def test_a_bad_table_does_not_enter(self):
        good = {"desde": "2026-01-01", "aliquota": 3.5}
        card_iof.check_table({"exterior": [good]})
        for bad in ([], {}, {"exterior": []}, {"exterior": [{**good, "aliquota": "3,5"}]}, {"exterior": [{**good, "aliquota": 90}]}, {"exterior": [{**good, "desde": "2026-1-1"}]}, {"exterior": [good, good]},
                    {"exterior": [good, {**good, "desde": "2025-01-01"}]}, {"exterior": [{**good, "aliquota": True}]}):
            with self.assertRaises(ValueError):
                card_iof.check_table(bad)


if __name__ == "__main__":
    unittest.main()

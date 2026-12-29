"""Os índices de partida (services/starting_rates.py): vêm da tabela, com o mês deles, e saem quando o Banco Central responde."""
import unittest
import unittest.mock as mock

from tests.base import importar_servidor

S = importar_servidor()
from integrations import central_bank  # noqa: E402
from services import starting_rates as R  # noqa: E402

NEW = {"mes": "2027-03", "cdi": 12.9, "selic": 13.0, "ipca": 4.1, "tr": 0.15}


class StartingRates(unittest.TestCase):
    def setUp(self):
        before = dict(S.settings.INDICES_PADRAO)
        self.addCleanup(S.settings.INDICES_PADRAO.update, before)

    def test_the_table(self):
        R.check_table(NEW)
        for wrong in (None, {}, {**NEW, "mes": "03/2027"}, {**NEW, "cdi": "12.9"}, {**NEW, "selic": 900}, {**NEW, "tr": True}):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                R.check_table(wrong)

    def test_a_house_that_never_reached_the_bank_follows_the_table(self):
        R.use_table(NEW)
        house = {"fonte": "padrao", "cdi": 13.65, "selic": 13.75, "ipca": 4.58, "tr": 0.17}
        R.renew(house)
        self.assertEqual((house["cdi"], house["mes"]), (12.9, "2027-03"))
        typed = {"fonte": "manual", "cdi": 11.0}
        R.renew(typed)
        self.assertEqual(typed, {"fonte": "manual", "cdi": 11.0}, "o que a pessoa digitou não muda")

    def test_the_bank_answered_and_the_month_leaves(self):
        with mock.patch.object(central_bank, "bcb_ultimo", return_value=(10.0, "28/12/2026")), mock.patch.object(central_bank.store, "ler", return_value={"indices": dict(S.settings.INDICES_PADRAO)}), \
                mock.patch.object(central_bank.store, "salvar"):
            got = central_bank.atualizar_indices()["indices"]
        self.assertEqual((got["fonte"], got["cdi"], "mes" in got), ("bcb", 10.0, False))


if __name__ == "__main__":
    unittest.main()

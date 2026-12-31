"""Os nomes que a tela sugere (programas de milhas, níveis de conta, clubes de loja): a tabela que vai com os módulos e a que não entra."""
import json
import os
import unittest

from shared import suggested_names

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", "suggested-names.json"), encoding="utf-8") as f:
    TABLE = json.load(f)["data"]


class SuggestedNamesTest(unittest.TestCase):
    def test_the_table_of_today(self):
        suggested_names.check_table(TABLE)
        self.assertNotIn("TudoAzul", TABLE["milhas"], "é o Azul Fidelidade desde 2024")

    def test_a_bad_table_does_not_enter(self):
        for bad in ([], {}, {**TABLE, "milhas": []}, {**TABLE, "niveis": ["Black", "black"]}, {**TABLE, "niveis": ["<b>Black</b>"]}, {**TABLE, "milhas": [3]}, {**TABLE, "garantia_meses": 0}, {**TABLE, "garantia_meses": "12"}, {**TABLE, "clubes": []},
                    {**TABLE, "clubes": [{"redes": ["Loja"], "nome": "Clube"}]}, {**TABLE, "clubes": [{"redes": ["lua"], "nome": "Clube"}]}, {**TABLE, "clubes": [{"redes": [], "nome": "Clube"}]},
                    {**TABLE, "clubes": [{"redes": ["loja"], "nome": None}]}, {**TABLE, "clubes": [{"redes": ["loja"], "nome": "A1"}, {"redes": ["loja"], "nome": "B1"}]}):
            with self.assertRaises(ValueError):
                suggested_names.check_table(bad)


if __name__ == "__main__":
    unittest.main()

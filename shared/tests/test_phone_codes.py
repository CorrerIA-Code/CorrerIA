"""O telefone com o código do país da casa (phone_codes.py), igual ao do Node."""
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "shared", "python"))
import phone_codes as P  # noqa: E402

with open(os.path.join(ROOT, "shared", "tables", f"{P.TABLE}.json"), encoding="utf-8") as f:
    DATA = json.load(f)["data"]


class PhoneCodesTest(unittest.TestCase):
    def setUp(self):
        P.check_table(DATA)
        P.use_table(DATA)
        self.addCleanup(P.set_country, "BR")

    def test_brazil_as_always(self):
        P.set_country(None)
        for text, whole in (("(11) 98765-0001", "5511987650001"), ("1133334444", "551133334444"), ("55 11 98765-0001", "5511987650001"), ("+1 415 555 0123", "14155550123"), ("123", "123"), ("", ""), (None, "")):
            self.assertEqual(P.whole_phone(text), whole, text)

    def test_another_country(self):
        for country, text, whole in (("PT", "912 345 678", "351912345678"), ("PT", "+351 912 345 678", "351912345678"), ("PT", "351912345678", "351912345678"), ("US", "(415) 555-0123", "14155550123"),
                                     ("US", "14155550123", "14155550123"), ("GB", "07700 900123", "447700900123"), ("US", "5511987650001", "5511987650001"), ("PT", "+5511987650001", "5511987650001")):
            P.set_country(country)
            self.assertEqual(P.whole_phone(text), whole, (country, text))

    def test_what_the_table_does_not_know(self):
        P.set_country("PT")
        self.assertEqual(P.house_dial(), "351")
        P.set_country("ZZ")
        self.assertEqual(P.house_dial(), "55", "o que a tabela não conhece fica como o Brasil")
        for wrong in (None, {}, {"paises": {"BR": "55"}}, {"paises": {**DATA["paises"], "BR": "54"}}, {"paises": {**DATA["paises"], "PT": "<b>"}}):
            with self.assertRaises(ValueError):
                P.check_table(wrong)

    def test_the_same_countries_as_node(self):
        with open(os.path.join(ROOT, "shared", "node", "phone-codes.js"), encoding="utf-8") as f:
            node = f.read()
        self.assertIn(f'TABLE = "{P.TABLE}"', node)
        self.assertTrue(re.search(rf'HOME = "{P.HOME}"', node))


if __name__ == "__main__":
    unittest.main()

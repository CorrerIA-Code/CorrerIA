"""O robô dos dois números oficiais (weekly_numbers.py): a versão do Chrome e os índices de partida."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "tables", "robot"))
import fetch  # noqa: E402
import weekly_numbers as W  # noqa: E402


class WeeklyNumbers(unittest.TestCase):
    def test_chrome(self):
        self.assertEqual(W.chrome(lambda url: json.dumps({"versions": [{"version": "159.0.8154.112"}]})), "159")
        for wrong in ("{}", "<html>", json.dumps({"versions": [{"version": "9.1"}]})):
            with self.subTest(wrong=wrong), self.assertRaises(fetch.WrongPage):
                W.chrome(lambda url, w=wrong: w)

    def test_rates(self):
        self.assertEqual(W.rates("2026-12-29", lambda url: '[{"data":"28/12/2026","valor":"4,82"}]'), {"mes": "2026-12", "cdi": 4.82, "selic": 4.82, "ipca": 4.82, "tr": 4.82})
        with self.assertRaises(fetch.WrongPage):
            W.rates("2026-12-29", lambda url: '[{"valor":"400"}]')

    def test_only_the_month_is_not_a_change(self):
        table = {"updated": "2026-12-01", "data": {"mes": "2026-12", "cdi": 13.65}}
        self.assertIsNone(W.newer(table, {"mes": "2027-01", "cdi": 13.65}, "2027-01-06"))
        self.assertEqual(W.newer(table, {"mes": "2027-01", "cdi": 13.4}, "2027-01-06")["updated"], "2027-01-06")


if __name__ == "__main__":
    unittest.main()

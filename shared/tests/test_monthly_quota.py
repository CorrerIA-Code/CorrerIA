"""A conta do mês de um serviço com limite: ela recomeça no dia em que o plano renova. O dia de hoje é dito em cada caso."""
import unittest

from shared import monthly_quota as Q

FULL = {"mes": 250, "usadas": 250, "restam": 0, "renova": "2027-01-31"}


class MonthlyQuotaTest(unittest.TestCase):
    def test_renews(self):
        self.assertEqual(Q.this_month(FULL, "2027-01-30"), FULL, "ainda no mês dele")
        for today, renews in (("2027-01-31", "2027-02-28"), ("2027-02-10", "2027-02-28"), ("2027-02-28", "2027-03-31"), ("2027-03-31", "2027-04-30"),
                              ("2027-12-31", "2028-01-31"), ("2028-02-01", "2028-02-29")):
            with self.subTest(today):
                self.assertEqual(Q.this_month(FULL, today), {"mes": 250, "usadas": 0, "restam": 250, "renova": renews})
        self.assertEqual(Q.this_month({**FULL, "renova": "2027-01-05"}, "2027-01-20")["renova"], "2027-02-05")

    def test_without_the_day_it_stays(self):
        for account in (None, "x", {}, {"mes": 250, "usadas": 3, "restam": 247}, {**FULL, "renova": None}, {**FULL, "renova": "31/01"}, {"mes": None, "renova": "2020-01-01"}):
            with self.subTest(account):
                self.assertEqual(Q.this_month(account, "2027-05-01"), account)

    def test_the_day_the_service_says(self):
        self.assertEqual([Q.renewal(v, "2027-01-31") for v in ("2027-02-16", "2027-01-31", "2026-12-16", None, "logo", "2027-02-30")], ["2027-02-16"] + [None] * 5)


if __name__ == "__main__":
    unittest.main()

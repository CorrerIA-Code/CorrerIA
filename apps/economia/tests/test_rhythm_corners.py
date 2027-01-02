"""O «Costuma baixar» no limite de cada conta: quantas vezes, de quanto em quanto tempo e o que não é uma baixa. Preços inventados."""
import unittest
from datetime import date, timedelta

from test_price_drops import TODAY, day, series

from services import price_rhythm as B  # noqa: E402


class Rhythm(unittest.TestCase):
    def account(self, days):
        b = B.account(days, TODAY)
        return b and (b["cada"], b["ultima"], b["vezes"])

    def at(self, prices):
        return {day(n): [p, "Mercado Sol"] for n, p in prices.items()}

    def test_seven_prices_are_enough(self):
        """Um normal antes de cada uma das três baixas e um depois: sete preços."""
        self.assertEqual(self.account(self.at({110: 20, 90: 15, 75: 20, 50: 15, 30: 20, 10: 15, 5: 20})), (40, day(10), 3))

    def test_again_within_seven_days(self):
        """Baixo, normal e baixo de novo em sete dias: a mesma promoção."""
        prices = dict.fromkeys(range(0, 200, 3), 20)
        for n in (150, 108, 66, 24):
            prices |= {n: 15, n - 7: 15, n - 3: 20}
        self.assertEqual(self.account(self.at(prices)), (42, day(24), 4))

    def test_every_ten_days_at_least(self):
        self.assertEqual(self.account(series([55, 45, 35, 25, 15], lasts=2)), (10, day(15), 5))
        self.assertIsNone(self.account(series([51, 42, 33, 24, 15], lasts=2)), "de nove em nove dias é o preço que oscila")

    def test_three_in_four_are_regular(self):
        self.assertEqual(self.account(series([190, 160, 130, 100, 40])), (30, day(40), 5))
        self.assertIsNone(self.account(series([200, 180, 160, 100, 40])), "de 20 em 20 e depois de 60 em 60 não é ritmo")

    def test_when_it_stopped(self):
        """Passado o dobro do intervalo sem baixar, já não costuma."""
        self.assertEqual(self.account(series([200, 160, 120, 80])), (40, day(80), 4))
        self.assertIsNone(self.account(series([201, 161, 121, 81])))

    def test_a_normal_that_went_up(self):
        """O preço de antes, visto de novo quando o normal já é maior, não caiu."""
        old = {n: 15 for n in range(200, 260)} | {110: 15}
        now = dict.fromkeys(range(101), 20) | {n - k: 15 for n in (74, 53, 32, 11) for k in (0, 1)}
        self.assertEqual(self.account(self.at({**old, **now})), (21, day(11), 4))

    def test_cheaper_for_good(self):
        """Baixou e o normal virou esse: não voltou, e não conta entre as baixas."""
        prices = dict.fromkeys(range(141, 460), 20) | {n - k: 15 for n in (400, 320, 240, 160) for k in range(5)} | {140: 15} | dict.fromkeys(range(50), 15)
        self.assertEqual(self.account(self.at(prices)), (80, day(160), 4))

    def test_in_months(self):
        """77 dias são dois meses e meio: três."""
        self.assertEqual([B.every(n).replace("\u00a0", " ") for n in (7, 42, 66, 70, 77, 91)], ["toda semana", "a cada 6 semanas", "a cada 9 semanas", "a cada 2 meses", "a cada 3 meses", "a cada 3 meses"])
        self.assertEqual([B._ha(n, 77).replace("\u00a0", " ") for n in (24, 25, 50)], ["há 3 semanas", "há 1 mês", "há 2"])

    def test_without_a_day(self):
        self.assertIsNone(B.account(series([161, 119, 77, 35]), None))
        self.assertEqual(day(1), (date.fromisoformat(TODAY) - timedelta(days=1)).isoformat())


if __name__ == "__main__":
    unittest.main()

"""As tabelas do governo e dos serviços, conferidas no limite: a alíquota que começa hoje, a tabela cheia e a frase curta. Hoje 20/06/2026."""
import importlib
import unittest
from datetime import date, timedelta
from unittest import mock

from support import clean, server

TODAY = "2026-06-20"


class Tables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, _ = server()
        cls.addClassCleanup(clean, folder)
        cls.T = importlib.import_module("services.official_tables")

    def setUp(self):
        p = mock.patch.object(self.T.dates, "today_br", lambda: TODAY)
        p.start()
        self.addCleanup(p.stop)

    def refuses(self, error, check, data):
        with self.assertRaisesRegex(ValueError, error):
            check(data)

    def test_the_rate_that_starts_today(self):
        rows = [{"uf": uf, "desde": TODAY, "icms": "20"} for uf in sorted(self.T.STATES)]
        self.T.check_medicine_icms({"geral": rows, "generico": []})
        late = [*rows[1:], {**rows[0], "desde": "2026-06-21"}]
        self.refuses("^falta um estado", self.T.check_medicine_icms, {"geral": late, "generico": []})

    def test_a_full_table(self):
        uf = sorted(self.T.STATES)[0]
        rows = [{"uf": uf, "desde": (date(2000, 1, 1) + timedelta(days=i)).isoformat(), "icms": "20"} for i in range(self.T.MAX_ROWS + 1)]
        self.T._check_rates(rows[:-1])
        self.refuses("^a lista de alíquotas", self.T._check_rates, rows)

    def test_a_number_between_two(self):
        for value, yes in ((5, True), (10, True), (4, False), (11, False), (True, False), (7.5, False), ("7", False), (None, False)):
            self.assertEqual(self.T._is_between(value, 5, 10), yes, value)
        self.assertFalse(self.T._is_between(True, 0, 10))
        self.assertEqual([self.T._text(t, 5) for t in ("abc", "ab", "abcde", "abcdef", " abc", "a<b>")], [True, False, True, False, False, False])

    def test_what_each_error_means(self):
        """De 1 a 200 códigos em cada serviço, com uma frase de 15 letras ou mais."""
        said, good = "a" * 15, {"10": "a" * 15}
        full = {str(i): said for i in range(201)}
        self.T.check_service_errors({"shopee": good, "aliexpress": {k: full[k] for k in list(full)[:200]}})
        for rows in ({}, full, {"10": "a" * 14}, {"código": said}, [said]):
            self.refuses("^os códigos de erro: aliexpress", self.T.check_service_errors, {"shopee": good, "aliexpress": rows})


if __name__ == "__main__":
    unittest.main()

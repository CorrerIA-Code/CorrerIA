"""O texto sem acento, nas cinco formas (python/text.py), e o dia e a hora de um texto (python/dates.py)."""
import unittest
from datetime import date, datetime, timezone

from shared import text
from shared.dates import day_or_none, moment_or_none


class TextTest(unittest.TestCase):
    def test_the_five_forms(self):
        for f, expected in ((text.fold_keep_spaces, "  pao  de acucar 1,5l nº 2 ™"), (text.fold, "pao de acucar 1,5l nº 2 ™"), (text.fold_words, "pao de acucar 1 5l n 2"),
                            (text.fold_symbols, "pao de acucar 1,5l no 2 TM"), (text.fold_symbols_words, "pao de acucar 1 5l no 2")):
            with self.subTest(f.__name__):
                self.assertEqual(f("  Pão  de Açúcar 1,5L Nº 2 ™"), expected)

    def test_nothing_is_an_empty_text(self):
        for f in (text.fold_keep_spaces, text.fold, text.fold_words, text.fold_symbols, text.fold_symbols_words):
            for nothing in (None, "", 0, False):
                self.assertEqual(f(nothing), "", f.__name__)
            self.assertEqual(f(5), "5")

    def test_the_loose_accent_and_the_emoji(self):
        self.assertEqual(text.fold("Maca\u0303"), "maca", "o til solto, como o Mac escreve")
        self.assertEqual(text.fold("❤\ufe0f Ana"), text.fold("❤ Ana"), "o mesmo coração, com e sem a marca de emoji")


class DatesTest(unittest.TestCase):
    def test_the_day(self):
        for value in ("2026-12-30", "2026-12-30T10:20:00Z", "2026-12-30 10:20"):
            self.assertEqual(day_or_none(value), date(2026, 12, 30))
        for bad in (None, "", "x", "2026-02-30", "30/12/2026", 5, " 2026-12-30"):
            self.assertIsNone(day_or_none(bad), bad)

    def test_the_moment(self):
        self.assertEqual(moment_or_none("2026-12-30T10:20:00Z"), datetime(2026, 12, 30, 10, 20, tzinfo=timezone.utc))
        self.assertEqual(moment_or_none("2026-12-30T10:20:00"), datetime(2026, 12, 30, 10, 20), "sem fuso, como veio")
        for bad in (None, "", "x", "2026-02-30T10:00", 5):
            self.assertIsNone(moment_or_none(bad), bad)


if __name__ == "__main__":
    unittest.main()

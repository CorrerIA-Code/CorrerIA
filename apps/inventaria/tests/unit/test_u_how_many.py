"""A quantidade do item, que é um texto, em número para os outros apps."""
import unittest

from _boot import server as S


class HowMany(unittest.TestCase):
    def test_o_numero_do_comeco(self):
        for text, n in (("2", 2), (" 3 pares", 3), ("1 conj.", 1), ("12un", 12), ("0", 1), ("0,5 kg", 1), ("1/2", 1), ("meio", 1), ("", 1), (None, 1), (4, 4)):
            self.assertEqual(S.how_many(text), n, text)


if __name__ == "__main__":
    unittest.main()

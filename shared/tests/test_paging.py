"""A parte de uma lista que a IA pede (paging.py)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import paging  # noqa: E402


class Page(unittest.TestCase):
    def test_nothing_is_left_behind(self):
        found, seen, args = list(range(450)), [], {}
        while True:
            rows, more = paging.page(args, found, 200)
            seen += rows
            if not more:
                break
            args = {"a_partir_de": more["proximo"]}
        self.assertEqual(seen, found)

    def test_the_edges(self):
        self.assertEqual(paging.page({}, [1, 2], 2), ([1, 2], {}), "coube tudo: não há proximo")
        self.assertEqual(paging.page({"a_partir_de": 9}, [1, 2], 2), ([], {}))
        for bad in (-1, 1.5, "2", True):
            with self.subTest(a_partir_de=bad), self.assertRaisesRegex(ValueError, "a_partir_de"):
                paging.page({"a_partir_de": bad}, [1], 1)


if __name__ == "__main__":
    unittest.main()

"""A ordem e os escondidos dos cartões de uma tela (python/card_order.py), a mesma conta do card-order.js."""
import unittest

from shared.card_order import chart_cards, charts_order, in_saved_order, order_to_store, visible_cards

ALL = ("a", "b", "c", "d")


class CardOrderTest(unittest.TestCase):
    def test_only_the_cards_that_exist_once_each(self):
        self.assertEqual(chart_cards(["c", "old", 3, None, "c", {"id": "a"}, "a"], ALL), ["c", "a"])
        for bad in (None, "a", 3, {"a": 1}):
            self.assertEqual(chart_cards(bad, ALL), [])

    def test_the_saved_order_first_and_the_new_one_at_the_end(self):
        self.assertEqual(charts_order(["c", "a"], ALL), ["c", "a", "b", "d"])
        self.assertEqual(charts_order(None, ALL), list(ALL))

    def test_without_the_hidden_ones_of_that_screen(self):
        home = {"graficos_ordem": ["d"], "graficos_ocultos": ["b"], "agora_ocultos": ["a"]}
        self.assertEqual(visible_cards(home, ALL), ["d", "a", "c"])
        self.assertEqual(visible_cards(home, ALL, "agora"), ["b", "c", "d"])
        for nothing in (None, "x", {}):
            self.assertEqual(visible_cards(nothing, ALL), list(ALL))

    def test_the_usual_order_is_saved_empty(self):
        self.assertEqual(order_to_store(list(ALL), ALL), [])
        self.assertEqual(order_to_store(["a", "b"], ALL), [], "o começo da de sempre também")
        self.assertEqual(order_to_store(["b", "x", "a"], ALL), ["b", "a"])

    def test_in_the_report_the_new_one_goes_to_its_usual_place(self):
        self.assertEqual(in_saved_order(ALL, ["d", "b"]), ["a", "d", "c", "b"])
        self.assertEqual(in_saved_order(ALL, []), list(ALL))
        self.assertEqual(in_saved_order(["a", "c"], ["c", "gone", "a"]), ["c", "a"])


if __name__ == "__main__":
    unittest.main()

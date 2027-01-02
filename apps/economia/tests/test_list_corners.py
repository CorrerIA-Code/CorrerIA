"""A lista de compras nos cantos: de que item se fala, quando o nome vem com plural, com erro ou pela metade, e o que muda de nome ou sai da lista.
Casa inventada (Ana, Beto)."""
import importlib
import unittest
from unittest import mock

from support import clean, server


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.L = importlib.import_module("services.shopping_list")


class WhichItem(Base):
    """O item que a IA disse ter achado e o nome que a pessoa falou."""

    def match(self, said, *names):
        return self.L.match_item({"produto": said}, names)

    def test_the_plural_is_the_same_word(self):
        self.assertEqual(self.match("Ovos brancos", "Ovo"), "Ovo")
        self.assertIsNone(self.match("Pera", "Peru"), "só o s do plural sai, não a última letra")

    def test_three_words_out_of_four(self):
        self.assertEqual(self.match("Molho tomate Sol", "Molho de tomate Sol tradicional"), "Molho de tomate Sol tradicional")
        self.assertIsNone(self.match("Molho tomate", "Molho de tomate Sol tradicional"))

    def test_two_that_match_the_same(self):
        self.assertEqual(self.match("Café moído Sol", "Café Sol", "Café moído"), "Café Sol", "o primeiro da lista")

    def test_without_the_plural(self):
        for word, one in (("bens", "bem"), ("luzes", "luz"), ("flores", "flor"), ("paes", "pao"), ("limoes", "limao"), ("papeis", "papel"), ("gas", "ga"), ("arroz", "arroz"), ("tres", "tre")):
            self.assertEqual(importlib.import_module("matching.same_item").singular(word), one)

    def test_a_typing_mistake(self):
        self.assertTrue(self.L._near_word("kivi", "kiwi"))
        self.assertFalse(self.L._near_word("sal", "sala"), "com três letras, só igual")
        self.assertFalse(self.L._near_word("sala", "sal"))

    def index(self, said, *names):
        return self.L._index_in_list({"lista": [{"produto": n} for n in names]}, said)

    def test_what_was_said_wins_over_what_looks_like_it(self):
        """Com um que tem o nome dito, o parecido não entra na dúvida."""
        self.assertEqual(self.index("ovos", "Ovo de chocolate", "Ovos brancos"), 1)
        self.assertEqual(self.index("leites", "Leito de flores", "Leite Sol"), 1)

    def test_two_with_the_name_ask_the_meaning(self):
        common = importlib.import_module("assistant.common")
        with mock.patch.object(self.L.meaning, "_best_by_meaning", lambda cfg, name, options: options[1][0]):
            self.assertEqual(self.index("café", "Café Sol", "Café Lua"), 1)
        with mock.patch.object(self.L.meaning, "_best_by_meaning", lambda *a: None), self.assertRaisesRegex(common.AmbiguousError, "Café Sol; Café Lua"):
            self.index("café", "Café Sol", "Café Lua")


class Renaming(Base):
    def test_the_lists_that_marked_it_as_bought(self):
        cfg = {"lista": [{"produto": "Café", "ean": "1"}, {"produto": "Pão"}], "listas": [{"id": "a", "nome": "Semanal"}, {"id": "b", "nome": "Festa", "comprados": ["cafe", "pao"]}, "estragada"]}
        self.assertEqual(self.L.rename_item(cfg, "Café", "Café Sol"), {"produto": "Café Sol"})
        self.assertEqual(cfg["listas"], [{"id": "a", "nome": "Semanal"}, {"id": "b", "nome": "Festa", "comprados": ["cafe sol", "pao"]}, "estragada"])

    def test_the_same_purchase_is_not_counted_twice(self):
        cfg = {"historico": [{"produto": "Café", "compras": ["2026-06-01", "2026-06-10"]}]}
        importlib.import_module("services.item_record").goes_to_history(cfg, {"produto": "Café", "compras": ["2026-06-10", "2026-06-18"]}, "2026-06-20")
        self.assertEqual(cfg["historico"], [{"produto": "Café", "compras": ["2026-06-01", "2026-06-10", "2026-06-18"], "saiu": "2026-06-20"}])


class ReadyList(Base):
    def test_only_the_whole_ones_are_offered(self):
        cfg = {"opcoes": {"listas": True}, "listas": [{"nome": "Sem id"}, {"id": "s", "nome": "Semanal"}, {"id": "x"}, "estragada"]}
        with self.assertRaisesRegex(ValueError, r"^lista vale: Semanal\.$"):
            self.L._ready_list({"lista": "Festa"}, cfg)
        self.assertEqual(self.L._ready_list({"lista": "semanal"}, cfg)["id"], "s")


if __name__ == "__main__":
    unittest.main()

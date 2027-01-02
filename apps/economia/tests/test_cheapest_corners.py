"""A loja mais barata nos cantos: o setor do item, o tamanho que se compara e o que fica à parte. Lojas e preços inventados."""
import importlib
import unittest

from support import category, clean, server

OF = {"categorias": [category("mercados", [("merc-sol", "Sol", 1), ("merc-lua", "Lua", 1)]), category("farmacias", [("farm-rio", "Rio", 1)]), category("online", [("onli-mar", "Mar", None)])],
      "lista": [{"produto": "Café", "base": {"quantidade": 0.5, "unidade": "kg"}, "precos": {"farm-rio": 30, "onli-mar": 20},
                 "tamanhos": [{"rede": "merc-sol", "quantidade": 0.25, "preco": 9}, {"rede": "merc-lua", "quantidade": 0.25, "preco": 8}, {"rede": "merc-sol", "quantidade": 1, "preco": 40},
                              {"rede": "merc-sol", "quantidade": "torto", "preco": 1}, {"rede": "farm-rio", "quantidade": 0.25, "preco": 5}]
                 + [{"rede": "onli-mar", "quantidade": 1, "preco": 30 + i} for i in range(3)]}]}


class Cheapest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.C = importlib.import_module("services.cheapest")

    def test_the_size_most_stores_of_the_kind_have(self):
        """O café aparece mais nos mercados (quatro vezes, contra duas nas farmácias); nenhum tem o de 500 g, e o tamanho que dois deles têm é o de 250 g."""
        got = self.C.Prices({}, OF).entry("Café")
        self.assertEqual(got["precos"], {"merc-sol": {"preco": 9}, "merc-lua": {"preco": 8}})
        self.assertEqual(got["base"]["quantidade"], 0.25)

    def test_only_in_the_usual_size(self):
        self.assertEqual(self.C.Prices({}, OF).entry("Café", usual=True)["precos"], {"onli-mar": 20})

    def test_the_kind_the_house_chose(self):
        book = self.C.Prices({}, OF)
        book.departments = {"cafe": "farmacias"}
        self.assertEqual(book.entry("Café")["precos"], {"farm-rio": 30, "onli-mar": 20})

    def test_what_each_line_says(self):
        """O parecido fica marcado, e o preço sem o frete é o que a loja cobra pelo produto."""
        self.S.write_json(self.C.loose.SIMILAR, {"sal": ["Sol"]})
        of = dict(OF, lista=[{"produto": "Sal", "precos": {"merc-sol": 9, "merc-lua": {"preco": 10, "frete": 5}}}])
        rows = self.C.Prices({}, of).ranked("Sal")
        self.assertEqual([(r["rede"], r["preco"], r["sem_frete"], r.get("parecido")) for r in rows], [("merc-lua", 15, 10, None), ("merc-sol", 9, 9, True)])

    def test_the_likes_only_without_the_right_one(self):
        right, like, aside = {"loja": "Sol"}, {"loja": "Lua", "parecido": True}, {"loja": "Mar", "a_parte": "kit"}
        self.assertEqual(self.C.right_ones([aside, like, right]), [right])
        self.assertEqual(self.C.right_ones([aside, like]), [like])


if __name__ == "__main__":
    unittest.main()

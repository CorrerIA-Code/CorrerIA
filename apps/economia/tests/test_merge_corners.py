"""A junção de uma busca com a de antes, nos cantos: o que fica da loja que não respondeu, e o que sai da que foi perguntada. Lojas inventadas."""
import importlib
import unittest
from unittest import mock

from support import clean, server


class Merge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.M = importlib.import_module("search.merge")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_only_the_store_that_left(self):
        ent = {"precos": {"merc-sol": 5, "merc-lua": 6}, "links": {}, "vistos": {}, "a_parte": {}, "tamanhos": [{"rede": "merc-sol"}, {"rede": "merc-lua"}], "similares": [{"rede": "merc-lua"}]}
        self.M._strip_networks(ent, {"merc-sol"})
        self.assertEqual((ent["precos"], ent["tamanhos"], ent["similares"]), ({"merc-lua": 6}, [{"rede": "merc-lua"}], [{"rede": "merc-lua"}]))

    def test_the_store_that_said_nothing(self):
        """A que não respondeu a nada fica com as ofertas; a que só não respondeu por um item, sem elas. De categoria que não está na busca, nada."""
        self.swap(self.M.silent_stores, "SILENT_STORES", set())
        self.swap(self.M.silent_stores, "QUERY", {})
        self.swap(self.M.silent_stores, "LATER", {("", "lua"), ("cafe", "mar")})
        old = {"mercados": {"id": "mercados", "redes": [{"id": "merc-lua", "nome": "Lua"}, {"id": "merc-mar", "nome": "Mar"}],
                            "lojas": [{"rede": "merc-lua", "fontes": ["site"]}, {"rede": "merc-mar"}], "ofertas": [{"rede": "merc-lua"}, {"rede": "merc-mar"}]},
               "farmacias": {"id": "farmacias", "redes": [{"id": "farm-lua", "nome": "Lua"}]}, "petshops": {"id": "petshops", "redes": None}}
        base, stay = self.M._what_stays({"lista": []}, old, ["mercados", "petshops"], [], ["Café"])
        (only, prices), = stay
        self.assertEqual((base, only["id"], prices), ({}, "mercados", {}))
        self.assertEqual((only["redes"], only["lojas"], only["ofertas"]), ([{"id": "merc-lua", "nome": "Lua"}], [{"rede": "merc-lua", "fontes": ["site"]}], [{"rede": "merc-lua"}]))

    def test_a_category_with_holes(self):
        """A categoria sem lojas e sem ofertas guardadas também passa."""
        self.swap(self.M.silent_stores, "LATER", {("", "lua")})
        _, stay = self.M._what_stays({}, {"mercados": {"redes": [{"id": "merc-lua", "nome": "Lua"}], "lojas": None, "ofertas": None}}, ["mercados"], [], [])
        self.assertEqual([(c["lojas"], c["ofertas"]) for c, _ in stay], [([], [])])

    def blend(self, result, **how):
        self.S.write_json(self.S.OFFERS, {"lista": [{"produto": "Café", "precos": {"onli-c": 5}}], "categorias": []})
        return self.M.blend_result(result, {"lista": [{"produto": "Café"}]}, **how)

    def test_the_store_that_was_asked_rules(self):
        """A mesma loja em outra categoria também sai, mesmo a de nome de uma letra."""
        self.assertEqual(self.blend([])["Café"]["precos"], {"onli-c": 5})
        asked = {"id": "mercados", "nome": "Mercados", "_buscados": ["cafe"], "_redes_buscadas": ["merc-c"], "redes": [{"id": "merc-c", "nome": "C"}], "lojas": [], "ofertas": [], "cupons": [], "contas": []}
        self.assertEqual(self.blend([(asked, {})])["Café"]["precos"], {})

    def test_only_what_came_from_outside_during_a_search(self):
        self.swap(self.M, "_BLENDS_IN_SEARCH", [])
        for outside, running, kept in ((True, False, 0), (False, True, 0), (True, True, 1)):
            self.swap(self.M.state, "SEARCH", {"rodando": running})
            self.blend([({"id": "mercados", "redes": [], "lojas": [], "ofertas": [], "cupons": [], "contas": []}, {})], out_of_search=outside)
            self.assertEqual(len(self.M._BLENDS_IN_SEARCH), kept, (outside, running))


if __name__ == "__main__":
    unittest.main()

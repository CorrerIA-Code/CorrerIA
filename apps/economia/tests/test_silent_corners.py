"""As lojas que não respondem, nos cantos: quando a culpa é da internet da casa, quando a loja voltou e o que o aviso diz. Lojas inventadas."""
import importlib
import unittest
from unittest import mock

from support import clean, server


class Silent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.M = importlib.import_module("search.silent_stores")

    def setUp(self):
        self.M.reset_query()
        self.addCleanup(self.M.reset_query)
        self.S.write_json(self.M.SILENT_FILE, {})

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def kept(self):
        return self.S.read_json(self.M.SILENT_FILE, {})

    def test_the_internet_of_the_house(self):
        """Nenhum pedido de agora respondido: se ninguém respondeu, foi a casa. Sem pedido que falhasse e com uma loja que respondeu, conta a outra."""
        for lua, failed, counted in ((False, 0, []), (True, 2, []), (True, 0, ["sol"])):
            self.M.reset_query()
            self.S.write_json(self.M.SILENT_FILE, {})
            self.M.QUERY.update({("cafe", "sol"): False, ("cafe", "lua"): lua})
            self.M.queue.RESPONSES["falhou"] = failed
            self.M.note_silent()
            self.assertEqual(list(self.kept()), counted, (lua, failed))

    def test_the_store_that_came_back(self):
        """Só com um preço que saiu do site dela; o que a IA achou não prova nada."""
        for test, back in (({"exemplo": "Café", "como": "site"}, True), ({"exemplo": "Café", "como": "ia"}, False), ({"como": "site"}, False)):
            self.S.write_json(self.M.SILENT_FILE, {"sol": {"vezes": 2}})
            self.M.responds_again({"Sol": test})
            self.assertEqual("sol" not in self.kept(), back, test)

    def test_the_marketplace_the_ai_looks_at(self):
        """Sem a chave, o marketplace só entra na conta se o site dele tem busca."""
        self.swap(self.M.serpapi, "via_api", set)
        self.S.write_json(self.M.SILENT_FILE, {"amazon": {"desde": "2026-06-01", "vezes": 2}})
        for site, seen in (({"nome": "Amazon"}, {}), ({"nome": "Amazon", "busca": "https://amazon.example/?q="}, {"amazon": "2026-06-01"})):
            self.S.write_json(self.M.stores_direct.SITE_STORES, {"x": site})
            self.assertEqual(self.M.no_response(), seen)
        self.S.write_json(self.M.stores_direct.SITE_STORES, {})

    def test_what_the_notice_says(self):
        for stores, words in ((["Sol"], "Sol não respondeu."), (["Sol", "Lua", "Mar"], "Sol, Lua e Mar não responderam.")):
            self.M.SILENT_STORES[:] = stores
            self.assertEqual(self.M._silent_notice(before=False), [words])
        self.assertTrue(self.M._nobody_replied([({}, {})]))
        self.assertFalse(self.M._nobody_replied([({}, {"Café": {}})]), "veio um preço de algum lugar")
        self.assertFalse(self.M._nobody_replied([({"ofertas": [1]}, {})]))

    def test_the_items_searched_before(self):
        self.S.write_json(self.M.SEARCHED_ONES, {"sal": {"achou": ["Sol"]}})
        self.M._SEARCH["cafe"] = {"achou": []}
        self.M.store_searched({"estado": "ok"})
        self.assertEqual(list(self.S.read_json(self.M.SEARCHED_ONES, {})), ["sal", "cafe"])


if __name__ == "__main__":
    unittest.main()

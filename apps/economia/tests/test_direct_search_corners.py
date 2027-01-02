"""A busca de cada item no site das lojas, nos cantos: quantas perguntas se fazem, quando se desiste e o produto do código de barras. Lojas inventadas."""
import importlib
import unittest
from unittest import mock

from support import CEP, clean, ean13, server

EAN = ean13("789100010010")


def product(name, price=10, ean="", size=None, **more):
    return {"nome": name, "busca_em": name, "curto": name, "preco": price, "de": None, "ean": ean, "tam": size, "secao": "", "marca": "", "link": "https://sol.example/" + name.replace(" ", "-") + "/p", **more}


class DirectSearch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.D = importlib.import_module("search.direct")

    def setUp(self):
        self.asked, self.looser, self.given, self.answers = [], [], [], {}
        self.stores = {"sol": {"nome": "Sol", "site": "https://sol.example", "categoria": "mercados", "da_casa": True}}
        self.D.silent_stores.reset_query()
        for thing, name, new in ((self.D.stores_direct, "all_direct", lambda: self.stores), (self.D.stores_direct, "search_vtex", self.search), (self.D.brands, "_zip_direct", self.zip), (self.D.sections, "filter_section", lambda name, k, cand, *a: (cand, [])),
                                 (self.D.loose, "_home_search", lambda name, res, *a, **k: [c for c in res if name.split()[0].lower() in c["nome"].lower()]), (self.D.loose, "relax_vtex", lambda k, name, reg: self.looser.append(name) or []),
                                 (self.D.loose, "_largest_items", lambda *a: []), (self.D.sections, "vtex_similar", lambda *a: self.looser.append("similares") or []), (self.D.barcodes, "store_matched", lambda *a: None)):
            p = mock.patch.object(thing, name, new)
            p.start()
            self.addCleanup(p.stop)

    def zip(self, cfg, cats, every_one):
        self.given.append(sorted(every_one))
        return [(k, s, "mercados", "r1", "Sol Centro") for k, s in every_one.items()]

    def search(self, k, what, *a):
        self.asked.append(what)
        got = self.answers.get(what, [])
        if isinstance(got, Exception):
            raise got
        return [dict(c) for c in got]

    def find(self, *items, **how):
        return self.D.direct_search({"cep": CEP, "lista": [i if isinstance(i, dict) else {"produto": i} for i in items]}, **how)

    def test_which_stores(self):
        self.stores |= {"mil": {"nome": "Mil", "site": "x", "categoria": "farmacias", "da_casa": True}, "lua": {"nome": "Lua", "site": "x", "categoria": "farmacias"}, "mar": {"nome": "Mar", "site": "x", "da_casa": True}}
        self.find("Café")
        self.assertEqual(self.given, [["lua", "mar", "sol"]])

    def test_no_question_to_spare(self):
        """Achou pelo nome: não pergunta pelo tipo nem corrige o que foi escrito, e sem código de barras não procura por ele."""
        self.answers = {"Café perfumado": [product("Café perfumado")]}
        mock.patch.object(self.D.match, "core_term", lambda a: "café").start()
        mock.patch.object(self.D.vocabulary, "fix_text", lambda name: "Cafe").start()
        self.addCleanup(mock.patch.stopall)
        (cat, found), = self.find("Café perfumado")
        self.assertEqual(self.asked, ["Café perfumado"])
        self.assertEqual((cat["lojas"][0]["endereco"], list(found["Café perfumado"]["precos"])), ("Sol Centro", ["merc-sol"]))

    def test_by_the_kind(self):
        self.answers = {"café": [product("Café Sol")]}
        mock.patch.object(self.D.match, "core_term", lambda a: "café").start()
        mock.patch.object(self.D.vocabulary, "fix_text", lambda name: None).start()
        self.addCleanup(mock.patch.stopall)
        self.assertTrue(self.find("Café perfumado")[0][1]["Café perfumado"]["precos"])
        self.assertEqual(self.asked, ["Café perfumado", "café"])

    def test_by_its_barcode(self):
        """A loja que não trouxe o produto do código é perguntada por ele, e só ele entra."""
        item = {"produto": "Café", "ean": EAN}
        mock.patch.object(self.D.barcodes, "matched", lambda: {"cafe": {"eans": [EAN]}}).start()
        self.addCleanup(mock.patch.stopall)
        self.answers = {"Café": [product("Café Lua", 20)], EAN: [product("Torrado Sol", 9, EAN), product("Torrado Mar", 1, "1")]}
        self.assertEqual(self.find(item)[0][1]["Café"]["precos"]["merc-sol"]["preco"], 9)
        self.assertEqual(self.asked, ["Café", EAN])
        self.asked.clear()
        self.answers["Café"].append(product("Café Sol", 8, EAN))
        self.assertEqual(self.find(item)[0][1]["Café"]["precos"]["merc-sol"]["preco"], 8)
        self.assertEqual(self.asked, ["Café"])

    def test_three_errors(self):
        names = ["Arroz", "Café", "Feijão", "Leite", "Pão"]
        self.answers = dict.fromkeys(names, OSError("caiu"))
        self.find(*names)
        self.assertEqual((self.asked, self.D.silent_stores.SILENT_STORES), (names[:3], ["Sol"]))
        self.asked.clear()
        self.D.silent_stores.reset_query()
        self.answers = {"Arroz": [], "Café": OSError("caiu"), "Feijão": OSError("caiu"), "Leite": OSError("caiu")}
        self.find(*names[:4])
        self.assertEqual(self.D.silent_stores.SILENT_STORES, ["Sol"])

    def test_the_looser_search(self):
        """Só quando pedem, e com até tantos itens por vez."""
        most = self.D.focused.MAX_FOCUSED
        names = [f"Item{i}" for i in range(most + 1)]
        for count, relax, times in ((1, False, 0), (most, True, most), (most + 1, True, 0)):
            self.looser.clear()
            self.find(*names[:count], relax=relax)
            self.assertEqual(len(self.looser), times, (count, relax))
        self.looser.clear()
        with mock.patch.object(self.D.loose, "relax_vtex", lambda k, name, reg: [product(name)]):
            self.find("Café", relax=True)
            self.assertEqual(self.looser, [], "sem pedir similares, ninguém os procura")
            self.find({"produto": "Café", "similares": True}, relax=True)
        self.assertEqual(self.looser, ["similares"])

    def test_the_other_sizes(self):
        """Do mais barato por litro; e o menor preço que existe ainda vale."""
        least = self.S.MIN_PRICE
        cands = [product("Leite 1 L", 5, size=(1, "L")), product("Leite 2 L", 9, size=(2, "L")), product("Leite 5 L", 20, size=(5, "L")), product("Leite 500 ml", 3, size=(.5, "L"))]
        ent, _ = self.D.build_item("Leite 1 L", {"Sol": cands})
        self.assertEqual([t["quantidade"] for t in ent["tamanhos"]], [5, 2, .5])
        self.assertEqual(self.D.build_item("Bala", {"Sol": [product("Bala", least)]})[0]["precos"][0]["preco"], least)


if __name__ == "__main__":
    unittest.main()

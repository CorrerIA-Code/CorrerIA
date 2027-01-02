"""O que se conta à IA quando se pede uma busca: a casa, o tamanho, o raio, as lojas postas à mão e o que não trazer. Casa inventada (Ana, Beto)."""
import importlib
import unittest

from support import CEP, category, clean, server


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.P = importlib.import_module("ai.search_prompts")


class House(Base):
    def test_one_child_and_one_baby(self):
        home, exclude, _, _ = self.P.describe_home({"perfil": {"adultos": 2, "criancas": 1, "bebes": 1}})
        self.assertEqual(home, "2 adulto(s); 1 criança(s) e 1 bebê(s); sem pets")
        self.assertEqual(exclude, ["produtos para animais"])

    def test_the_size_of_the_package(self):
        for q, u, said in ((1.5, "kg", "1.5 kg"), (1, "kg", "1 kg"), (.9, "kg", "900 g"), (1, "L", "1 L"), (.5, "L", "500 ml"), (12, "un", "12 un")):
            self.assertEqual(self.P.fmt_base({"quantidade": q, "unidade": u}), said)


class Around(Base):
    def setUp(self):
        self.S.write_json(self.S.OFFERS, {"categorias": [category("mercados", [("m1", "Mercado Sol", 2), ("m2", "Mercado Lua", 5), ("m3", "Mercado Mar", 5.1)]), category("online", [("o1", "Loja Web", 1)])]})

    def test_up_to_the_radius_and_no_further(self):
        for km, names in ((5, ["Mercado Lua", "Mercado Sol"]), (None, ["Mercado Sol"]), ("torto", ["Mercado Sol"])):
            self.assertEqual(self.P.nearby_stores({"raio_km": km}), names)
            self.assertEqual(self.P.nearby_stores_cat({"raio_km": km}), {n.lower(): "mercados" for n in names})

    def test_the_store_with_this_very_name_wins(self):
        self.assertEqual(self.P.store_category("Farmácia Sol", {"farmacia sol centro": "mercados", "farmacia sol": "farmacias"}), "farmacias")
        self.assertEqual(self.P.store_category("Mercado Sol", {}), "online")


class Asking(Base):
    def cfg(self, **more):
        return {"cep": CEP, "categorias": ["mercados", "online"], "lista": [{"produto": "Café Sol 500 g"}], **more}

    def test_nowhere_to_look(self):
        """Só o Online, sem loja: a do bairro posta à mão não é uma loja online."""
        cfg = {"categorias": ["online"], "online": {"marketplaces": [], "mercados_entrega": False}, "lojas": {"adicionar": [{"nome": "Mercado Sol", "categoria": "mercados"}]}}
        self.assertTrue(self.P.no_place_to_fetch(cfg))
        cfg["lojas"]["adicionar"].append({"nome": "Loja Web", "categoria": "online"})
        self.assertFalse(self.P.no_place_to_fetch(cfg))

    def test_what_the_online_search_is_told(self):
        words = self.P.online_instructions(self.cfg(comida=[{"nome": "", "nao_pode": ["gluten"]}], perfil={"nunca": ["alcool"], "interesses": ["limpeza"]}))
        for piece in ("Não traga: produtos de bebê e infantis, produtos para animais, etiqueta alcool.", "O que ninguém da casa come: glúten.", "devem vir primeiro: limpeza.", "Café Sol 500 g"):
            self.assertIn(piece, words)
        words = self.P.online_instructions(self.cfg(lista=[], perfil={"criancas": 1, "pets": {"gatos": 1}}))
        for piece in ("Não traga: nada a excluir.", "O que ninguém da casa come: nada a evitar.", "devem vir primeiro: nenhum.", "Lista de compras: vazia."):
            self.assertIn(piece, words)

    def test_what_kind_of_store_delivers(self):
        said = self.P.delivery_txt(self.cfg(categorias=["mercados", "farmacias", "online"]))
        kinds = [self.S.CATEGORIES[c]["o_que"].split(",")[0] for c in ("mercados", "farmacias")]
        self.assertIn(f"procure também {kinds[0]}, {kinds[1]} da cidade", said)

    def test_only_the_stores_of_this_search(self):
        words = self.P.instructions_for("mercados", self.cfg(lojas={"adicionar": [{"nome": "Mercado Sol", "categoria": "mercados"}, {"nome": "Farmácia Lua", "categoria": "farmacias"}]}))
        self.assertIn("Mercado Sol", words)
        self.assertNotIn("Farmácia Lua", words)


if __name__ == "__main__":
    unittest.main()

"""O nome e o lugar de uma loja nos cantos: o que sobra do nome, a distância, a mesma loja escrita com um erro, e a loja que a conversa cita pela
metade. Lojas e endereços inventados."""
import importlib
import unittest

from support import category, clean, server


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.N = importlib.import_module("stores.names")
        cls.C = importlib.import_module("assistant.common")


class NameAndPlace(Base):
    def test_what_is_left_of_the_name(self):
        for name, left in (("Mercado Sol - online (parceiro)", "Mercado Sol"), ("(Sol) - online", "(Sol)"), ("- online", "- online"), (None, ""), ("  Sol ", "Sol")):
            self.assertEqual(self.N.store_name(name), left)

    def test_the_shortest_address(self):
        self.assertEqual([self.N.real_address(a) for a in ("Rua 10", "Rua 1", "Não informado", None)], [True, False, False, False])

    def test_the_distance(self):
        """Um grau de latitude são 111,2 km; na latitude 60, um grau de longitude é a metade."""
        for points, km in (((0, 0, 1, 0), 111.2), ((60, 0, 60, 1), 55.6), ((0, 0, 0, 1), 111.2), ((-20, -40, -20, -40), 0)):
            self.assertEqual(self.N.km_between(*points), km)

    def test_the_same_store_with_a_slip(self):
        """Quatro letras iguais em cinco, a cem metros; a duzentos, já são duas lojas."""
        at = lambda lat: {"lat": lat, "lon": -40.0}  # noqa: E731
        for lat, name, same in ((-20.001, "Lumet", True), (-20.0018, "Lumes", False), (-20.001, "Lumas", True), (-20.001, "Luzet", False)):
            self.assertEqual(self.N.same_place(at(-20.0), at(lat), "Lumes", name), same, (lat, name))


class FromTheChat(Base):
    def info(self, *names):
        return {f"merc-{i}": {"nome": n} for i, n in enumerate(names)}

    def test_half_a_name(self):
        info = self.info("Sol Nascente", "Sol Poente", "Lua")
        self.assertEqual(self.C._match_store(info, list(info), "lua"), "merc-2")
        with self.assertRaisesRegex(self.C.AmbiguousError, "nome: Sol Nascente, Sol Poente. Pergunte"):
            self.C._match_store(info, list(info), "sol")

    def test_too_many_with_that_name(self):
        """Oito nomes cabem na frase; do nono em diante, só quantos são."""
        for count, end in ((8, "Sol 8. Pergunte"), (9, "Sol 8 e mais 1. Pergunte"), (10, "Sol 7 e mais 2. Pergunte")):
            info = self.info(*[f"Sol {i}" for i in range(1, count + 1)])
            with self.assertRaises(self.C.AmbiguousError) as e:
                self.C._match_store(info, list(info), "sol")
            self.assertIn(end, str(e.exception))

    def test_the_stores_it_could_be(self):
        of = {"categorias": [category("mercados", [("merc-sol", "Mercado Sol", 1), ("merc-lua", "Lua", 1)])]}
        self.assertEqual(self.C._network_by_name({}, of, "sol"), ("merc-sol", "Mercado Sol"))
        for store, stores, words in (("Mar", of, "Loja não encontrada: Mar. As lojas: Lua, Mercado Sol."), (None, of, "Falta a loja. As lojas: Lua, Mercado Sol."), ("Mar", {}, "Loja não encontrada: Mar. As lojas: nenhuma.")):
            with self.assertRaises(self.C.schema.ToolError) as e:
                self.C._network_by_name({}, stores, store)
            self.assertEqual(str(e.exception), words)

    def test_the_site_of_that_store(self):
        of = {"categorias": [{"id": "mercados", "redes": [{"id": "merc-lua", "nome": "Lua"}, {"id": "merc-sol", "nome": "Sol"}],
                              "lojas": [{"rede": "merc-lua", "site": "https://lua.example"}, {"rede": "merc-sol", "site": "https://sol.example"}]}]}
        self.assertEqual([self.C._store_link(n, {}, of) for n in ("Sol", "Lua", "Mar")], ["https://sol.example", "https://lua.example", None])


if __name__ == "__main__":
    unittest.main()

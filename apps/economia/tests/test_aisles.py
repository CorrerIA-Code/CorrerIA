"""A ordem dos corredores e o Comprar agora fora do Roteiro: a tela e o servidor põem cada item no mesmo corredor, e a loja segue a ordem dela."""
import unittest

from page_functions import HAS_NODE, on_screen
from support import OneServer

WHERE = {"Leite integral 1 L": "frios", "Creme de leite 200 g": "mercearia", "Água sanitária 2 L": "limpeza", "Água com gás 1,5 L": "bebidas", "Papel higiênico folha dupla": "higiene",
         "Banana prata": "hortifruti", "Patinho moído 500 g": "acougue", "Pães de queijo 1 kg": "padaria", "Dipirona 1 g": "farmacia", "Cafés em cápsulas 10 un": "matinais",
         "Molho de tomate": "mercearia", "Fraldas G": "bebe", "Ração para gatos 10 kg": "pet", "Pilhas AA": "casa", "Lenços umedecidos": "bebe", "Parafuso 6 mm": "outros", "": "outros"}
ITEMS = [{"produto": n} for n in ("Detergente 500 ml", "Banana prata", "Leite integral 1 L", "Alface")]
OFFERS = {"categorias": [{"id": "mercados", "redes": [{"id": "merc-sol", "nome": "Mercado Sol"}, {"id": "merc-lua", "nome": "Mercado Lua"}], "lojas": [
    {"rede": r, "nome": n, "endereco": "Rua A", "distancia_km": 1} for r, n in (("merc-sol", "Mercado Sol"), ("merc-lua", "Mercado Lua"))], "ofertas": [], "cupons": []}],
    "lista": [{"produto": "Leite integral 1 L", "precos": {"merc-sol": 5.0}}], "gerado_em": "2026-10-01T10:00:00+00:00"}


class Aisles(OneServer):
    def config(self, **kw):
        return self.S.write_config({"cep": "01001-000", "raio_km": 2, "categorias": ["mercados"], "lista": ITEMS, "correria": True, **kw})

    def uses(self, tool, **a):
        return self.S.use_tool(tool, a, "Claude")

    def setUp(self):
        self.S.write_json(self.S.OFFERS, OFFERS)

    def test_each_item_in_its_aisle(self):
        self.assertEqual({n: self.S.aisle_of(n) for n in WHERE}, WHERE)

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_the_page_says_the_same(self):
        names = [*WHERE, *(w for a in self.S.aisles._TABLE["corredores"] for w in a["palavras"].split())]
        self.assertEqual(on_screen({"cfg": {}, "run": f"{names!r}.map(aisleOf)"})[0], [self.S.aisle_of(n) for n in names])
        for kept in ({}, {"": ["limpeza", "frios"]}, {"merc-sol": ["pet", "nenhum"], "": ["limpeza"]}):
            cfg = {"lojas": {"corredores": kept}}
            self.assertEqual(on_screen({"cfg": cfg, "run": "['', 'merc-sol'].map(aisleOrder)"})[0], [self.S.order(cfg, s) for s in ("", "merc-sol")], kept)

    def test_by_the_assistant(self):
        self.config()
        said = [x for x in self.uses("lista", por_corredor=True).split("\n")[1:] if not x.startswith("Costumam")]
        self.assertEqual([x.split(":")[0] for x in said], ["Hortifrúti", "- Banana prata", "- Alface", "Frios e laticínios", "- Leite integral 1 L", "Limpeza", "- Detergente 500 ml"])
        self.uses("mudar_loja", loja="Mercado Sol", corredores=["Limpeza"])
        self.assertEqual(self.S.load_config()["lojas"]["corredores"], {"merc-sol": ["limpeza"]})
        self.assertIn("\nLimpeza:\n- Detergente", self.uses("lista", por_corredor=True, loja="Mercado Sol").split("Hortifrúti")[0])
        self.assertTrue(self.uses("lista", por_corredor=True, loja="Mercado Lua").index("Hortifrúti") < self.uses("lista", por_corredor=True).index("Limpeza"), "só naquela loja")
        self.uses("mudar_loja", loja="Mercado Sol", corredores=[])
        self.assertEqual(self.S.load_config()["lojas"]["corredores"], {})
        with self.assertRaisesRegex(self.S.ToolError, "Hortifrúti"):
            self.uses("mudar_loja", loja="Mercado Sol", corredores=["Fundos"])

    def test_on_paper(self):
        cfg = self.config(lojas={"corredores": {"": ["limpeza", "frios"]}})
        found = self.S.list_sheet.groups(cfg, OFFERS)
        self.assertEqual([[r[0] for r in rows] for _, _, rows in found], [["Leite integral 1 L"], ["Detergente 500 ml", "Banana prata", "Alface"]])

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_to_buy_in_any_store_or_in_none(self):
        run = "['merc-sol', 'merc-lua', ''].map(id => purchaseItems(id, '').map(x => [x.n, x.v]))"
        sol, lua, none = on_screen({"cfg": {"cep": "01001-000", "categorias": ["mercados"], "lista": ITEMS}, "of": OFFERS, "run": run})[0]
        self.assertEqual(sol, [["Banana prata", 0], ["Alface", 0], ["Leite integral 1 L", 5], ["Detergente 500 ml", 0]], "a loja do Roteiro continua igual")
        self.assertEqual([n for n, _ in lua], ["Banana prata", "Alface", "Leite integral 1 L", "Detergente 500 ml"], "sem nenhum preço, a lista toda para riscar")
        self.assertEqual(none, lua)


if __name__ == "__main__":
    unittest.main()

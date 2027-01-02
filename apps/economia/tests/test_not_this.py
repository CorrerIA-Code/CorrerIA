"""O «Não é este» e o «Aqui eu não compro»: o produto errado sai da conta do item para sempre, também na próxima busca, e o que a casa não compra numa loja passa
para a próxima. O servidor e a tela respondem igual. Casa inventada."""
import json
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario, category

TOMATO, SAUCE, LINK = "Tomate", "Molho de tomate Lume 340 g", "https://mercadosol.exemplo/molho"
PARTS = {"Carne moída": "carne", "Peito de frango": "carne", "Coxinha da asa": "carne", "Peito de peru": "", "Molho de carne": "", "Tomates": "hortifruti", "Tomate pelado": "", "Batata palha": "",
         "Batata doce": "hortifruti", "Maçã gala": "hortifruti", "Limões": "hortifruti", "Água de coco": "", "Pão francês": "padaria", "Pães de queijo": "padaria", "Pão de forma": "", "Losartana 50 mg": "remedio",
         "Dipirona": "remedio", "Vitamina C": "", "Arroz 5 kg": "", "Detergente": "", "": "", "Xampu Lume": ""}


class NotThis(Scenario):
    def house(self, item=None, prices=None, links=None, lojas=None, product=TOMATO):
        return {"cfg": {"raio_km": 2, "categorias": ["mercados"], "lista": [{"produto": product, **(item or {})}], "lojas": lojas or {}},
                "of": {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [category("mercados", [("sol", "Mercado Sol", 0.8), ("lua", "Mercado Lua", 1)])],
                       "lista": [{"produto": product, "precos": prices or {"sol": {"preco": 3, "obs": SAUCE}, "lua": {"preco": 9, "obs": "Tomate italiano"}}, "links": links or {"sol": LINK}}]}}

    def both(self, house):
        """[as lojas na conta], igual nos dois lados."""
        from services import cheapest
        rows = [r["loja"] for r in cheapest.right_ones(cheapest.Prices(house["cfg"], house["of"]).ranked(house["cfg"]["lista"][0]["produto"]))]
        if HAS_NODE:
            self.assertEqual(on_screen({**house, "run": "pricesOf(state.lista[0].produto).map(function(y){ return G[y.id].nome; })"})[0], rows)
        return rows

    def test_o_produto_tirado_nao_volta(self):
        gone = {"recusados": [{"rede": "sol", "nome": SAUCE, "link": LINK}]}
        self.assertEqual(self.both(self.house()), ["Mercado Sol", "Mercado Lua"])
        self.assertEqual(self.both(self.house(gone)), ["Mercado Lua"])
        self.assertEqual(self.both(self.house(gone, {"sol": {"preco": 2, "obs": SAUCE.upper()}, "lua": {"preco": 9, "obs": "Tomate italiano"}}, {"sol": LINK + "?nova=busca"})), ["Mercado Lua"], "o mesmo nome com outro link")
        self.assertEqual(self.both(self.house(gone, {"sol": {"preco": 8, "obs": "Tomate salada"}}, {"sol": LINK + "/outro"})), ["Mercado Sol"], "o produto certo da mesma loja entra")
        self.assertEqual(self.both(self.house(gone, {"lua": {"preco": 2, "obs": SAUCE}}, {})), [], "o mesmo produto noutra loja também não é")

    def test_o_preco_sem_o_nome_do_produto(self):
        gone = {"recusados": [{"rede": "sol", "nome": "", "link": ""}]}
        self.assertEqual(self.both(self.house(gone, {"sol": 3, "lua": 9})), ["Mercado Lua"])
        size = {"recusados": [{"rede": "sol", "nome": "500 g", "link": LINK}]}
        self.assertEqual(self.both(self.house(size, {"sol": {"preco": 3, "obs": "500 g"}, "lua": {"preco": 9, "obs": "500 g"}}, {"sol": LINK + "/outro"})), ["Mercado Sol", "Mercado Lua"], "só o tamanho não diz qual é")

    def test_na_busca_a_loja_fica_com_o_proximo(self):
        from search import direct
        self.config(lista=[{"produto": TOMATO, "recusados": [{"rede": "sol", "nome": SAUCE, "link": LINK}]}])

        def found(name, price, link):
            return {"nome": name, "curto": name, "preco": price, "link": link, "tam": None}
        both = [found(SAUCE, 3, LINK), found("Tomate salada", 8, LINK + "/certo")]
        self.assertEqual([(p["preco"], p["obs"]) for p in direct.build_item(TOMATO, {"sol": list(both)})[0]["precos"]], [(8, "Tomate salada")])
        self.assertEqual([p["preco"] for p in direct.build_item(TOMATO, {"sol": both[:1]})[0]["precos"]], [3], "só com ele, fica guardado: voltar atrás mostra de novo")

    def test_aqui_eu_nao_compro(self):
        house = self.house(None, {"sol": 30, "lua": 35}, {}, {"nao_compro": {"sol": ["carne", "queijo"]}}, "Carne moída")
        self.assertEqual(self.both(house), ["Mercado Lua"])
        from services import cheapest, shopping_account
        book = cheapest.Prices(house["cfg"], house["of"])
        self.assertEqual([(r["loja"], r.get("a_parte"), r.get("parte")) for r in book.ranked("Carne moída")], [("Mercado Lua", None, None), ("Mercado Sol", "nao_compro", "carne")])
        for product, rows in (("Queijo mussarela", ["Mercado Lua"]), ("Arroz 5 kg", ["Mercado Sol", "Mercado Lua"])):
            self.assertEqual(self.both({**self.house(None, {"sol": 30, "lua": 35}, {}, {"nao_compro": {"sol": ["carne", "queijo"]}}, product)}), rows)
        chosen = self.house({"escolha": {"rede": "sol"}}, {"sol": 30, "lua": 35}, {}, {"nao_compro": {"sol": ["carne"]}}, "Carne moída")
        self.assertEqual(shopping_account.take(cheapest.Prices(chosen["cfg"], chosen["of"]), chosen["cfg"]["lista"][0])["rows"][0]["loja"], "Mercado Sol", "a loja que a pessoa escolheu para o item vale")
        self.assertEqual(self.both(self.house(None, None, None, {"nao_compro": "x"})), ["Mercado Sol", "Mercado Lua"], "o que não faz sentido não vale")

    def test_a_parte_do_mercado_de_cada_item(self):
        from matching import store_parts
        self.assertEqual({n: store_parts.part_of(n) for n in PARTS}, PARTS)
        if HAS_NODE:
            self.assertEqual(on_screen({"cfg": {}, "run": f"{json.dumps(list(PARTS))}.map(partOfMarket)"})[0], list(PARTS.values()))

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_os_campos_novos_ficam_na_casa(self):
        item = {"produto": TOMATO, "recusados": [{"rede": "sol", "nome": SAUCE, "link": LINK, "em": "2026-11-02"}, {"nome": "sem loja"}], "desconto": {"pct": 10, "rede": "sol", "como": "app"},
                "faixas": [{"rede": "sol", "n": 3, "preco": 5.99, "em": "2026-11-02"}, {"rede": "sol", "n": 1, "preco": 2}]}
        kept = on_screen({"cfg": {"lista": [item], "historico": [item], "lojas": {"nao_compro": {"sol": ["carne", " "], "lua": []}}}, "run": "[state.lista[0], state.historico[0], state.lojas.nao_compro]"})[0]
        for place in kept[:2]:
            self.assertEqual((place["recusados"], place["desconto"], place["faixas"]), (item["recusados"][:1], item["desconto"], item["faixas"][:1]))
        self.assertEqual(kept[2], {"sol": ["carne"]})


if __name__ == "__main__":
    unittest.main()

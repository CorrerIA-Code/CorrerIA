"""O preço que muda com a quantidade: a faixa da oferta de atacado vai para o preço da loja, a casa anota a da prateleira, e a lista diz quando mais uma se paga.
Casa inventada."""
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario, category

MILK, NOW = "Leite Aurora 1 L", "2026-11-02T10:00:00-03:00"
SAID = ["A partir de 12 unidades", "a partir de 3 un", "Levando 6 caixas", "mínimo 4 unidades", "Acima de R$ 100", "no cartão da loja", "a partir de 1 unidade", "a partir de 2 kg", ""]


class Tiers(Scenario):
    def house(self, qtd=1, prices=None, **item):
        return {"cfg": {"raio_km": 2, "categorias": ["mercados"], "lista": [{"produto": MILK, "qtd": qtd, **item}]},
                "of": {"versao": 2, "gerado_em": NOW, "lista": [{"produto": MILK, "base": {"quantidade": 1, "unidade": "L"}, "precos": prices or {
                    "sol": {"preco": 7.49, "faixas": [{"n": 3, "preco": 4.99}]}, "lua": 7.2}}],
                    "categorias": [category("mercados", [("sol", "Mercado Sol", 0.8), ("lua", "Mercado Lua", 1)])]}}

    def rows(self, house):
        from services import cheapest
        book = cheapest.Prices(house["cfg"], house["of"])
        return book.ranked(MILK, house["cfg"]["lista"][0]["qtd"])

    def test_a_quantidade_muda_o_preco_e_a_loja(self):
        one, two, three = (self.rows(self.house(n))[0] for n in (1, 2, 3))
        self.assertEqual((one["loja"], one["total"], one.get("mais")), ("Mercado Lua", 7.2, None))
        self.assertEqual((two["loja"], two["total"]), ("Mercado Lua", 14.4))
        self.assertEqual((three["loja"], three["total"]), ("Mercado Sol", 14.97))

    def test_a_dica_so_quando_a_unidade_a_mais_se_paga(self):
        prices = {"sol": {"preco": 7.49, "faixas": [{"n": 3, "preco": 4.99}]}}
        self.assertEqual(self.rows(self.house(2, prices))[0]["mais"], {"mais": 1, "cada": 4.99}, "3 dão R$ 14,97, e 2, R$ 14,98")
        self.assertNotIn("mais", self.rows(self.house(1, prices))[0], "não manda estocar")
        prices["sol"]["faixas"][0]["preco"] = 5.99
        self.assertNotIn("mais", self.rows(self.house(2, prices))[0], "a terceira custaria mais R$ 2,99")

    def test_a_faixa_anotada_vale_por_30_dias(self):
        today, prices = self.S.dates.today_br(), {"sol": 7.49, "lua": 7.2}
        self.assertEqual(self.rows(self.house(3, prices, faixas=[{"rede": "sol", "n": 3, "preco": 5, "em": today}]))[0]["total"], 15)
        self.assertEqual(self.rows(self.house(3, prices, faixas=[{"rede": "sol", "n": 3, "preco": 5, "em": "2020-01-01"}]))[0]["loja"], "Mercado Lua")
        self.assertEqual(len(self.rows(self.house(3, prices, faixas=["x", {"rede": "sol"}, {"rede": "sol", "n": "3", "preco": "a", "em": today}]))), 2, "o que não faz sentido fica de fora")

    def test_a_oferta_de_atacado_vai_para_o_preco_da_loja(self):
        from search import merge
        from services import price_tiers
        self.assertEqual([price_tiers.read_units(s) for s in SAID], [12, 3, 6, 4, None, None, None, None, None])
        found = {MILK: {"precos": {"sol": 7.49, "lua": {"preco": 7.2, "obs": "Aurora 1 L"}}, "base": {"quantidade": 1, "unidade": "L"}, "tamanhos": [], "links": {}, "vistos": {}}}

        def offer(network, price, cond, product="Leite Aurora 1 L", kind="atacado"):
            return {"id": network + cond, "rede": network, "produto": product, "preco_oferta": price, "tipo": kind, "condicao": cond}
        cats = [{"id": "mercados", "ofertas": [offer("sol", 5.99, "A partir de 12 unidades"), offer("lua", 8, "a partir de 6 unidades"), offer("sol", 3, "a partir de 2 unidades", "Leite Aurora 200 ml"),
                                               offer("sol", 1, "A partir de 3 unidades", kind="promo"), offer("vida", 2, "a partir de 4 un")]}]
        item = merge.list_items(found, cats)[0]
        self.assertEqual(item["precos"], {"sol": {"preco": 7.49, "faixas": [{"n": 12, "preco": 5.99}]}, "lua": {"preco": 7.2, "obs": "Aurora 1 L"}},
                         "a mais cara do que uma, a de outro tamanho, a que não é de atacado e a da loja sem preço ficam de fora")

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_na_tela(self):
        house = self.house(2, {"sol": {"preco": 7.49, "faixas": [{"n": 3, "preco": 4.99}]}})
        more = self.house(3)
        said, units = on_screen({**house, "run": "nextTierTxt(takeOf(state.lista[0]).y, 2)"}, {**more, "run": "unitsTxt(takeOf(state.lista[0]).y, 3)"})
        self.assertEqual((said.replace("\xa0", " "), units.replace("\xa0", " ")), ("com mais 1, cada um sai R$ 4,99", "3 × R$ 4,99"))


if __name__ == "__main__":
    unittest.main()

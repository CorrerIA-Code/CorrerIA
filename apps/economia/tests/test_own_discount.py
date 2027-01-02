"""O desconto de um produto só e o cupom guardado: o que dá para calcular do que está escrito, em qual item vale e quando sai da conta. O servidor e a tela leem
igual. Casa inventada."""
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario, category

# (o cupom, o que se entende: pct, valor, minimo, produtos; None: só é lembrado)
COUPONS = [
    ({"beneficio": "20% em protetor solar"}, {"pct": 20, "minimo": 0, "produtos": ["protetor solar"]}),
    ({"beneficio": "15% de desconto em vitamina C"}, {"pct": 15, "minimo": 0, "produtos": ["vitamina c"]}),
    ({"beneficio": "R$ 10 acima de R$ 150"}, {"valor": 10, "minimo": 150, "produtos": []}),
    ({"beneficio": "R$ 20 de desconto", "condicao": "Pedidos acima de R$ 1.200,50"}, {"valor": 20, "minimo": 1200.5, "produtos": []}),
    ({"beneficio": "10% em compras acima de R$ 100"}, {"pct": 10, "minimo": 100, "produtos": []}),
    ({"beneficio": "Fralda com 12,5% OFF"}, {"pct": 12.5, "minimo": 0, "produtos": ["fralda"]}),
    ({"beneficio": "Cupom de R$ 5"}, {"valor": 5, "minimo": 0, "produtos": []}),
    ({"beneficio": "5 reais em sabão em pó"}, {"valor": 5, "minimo": 0, "produtos": ["sabao em po"]}),
    ({"beneficio": "20%", "produto": "Café Lume, Chá Lume"}, {"pct": 20, "minimo": 0, "produtos": ["cafe lume", "cha lume"]}),
    ({"beneficio": "20% na primeira compra", "condicao": "Válido até domingo"}, {"pct": 20, "minimo": 0, "produtos": []}),
    ({"beneficio": "30% em café no app"}, {"pct": 30, "minimo": 0, "produtos": ["cafe"]}),
    ({"beneficio": "10% em todo o site"}, {"pct": 10, "minimo": 0, "produtos": []}),
    ({"beneficio": "até 50% em fraldas"}, None), ({"beneficio": "Leve 3 pague 2"}, None), ({"beneficio": "Fralda por R$ 39,90"}, None), ({"beneficio": "2ª unidade com 50%"}, None),
    ({"beneficio": "Frete grátis"}, None), ({"beneficio": "10% e mais R$ 5"}, None), ({"beneficio": "10% de cashback"}, None), ({"beneficio": "10% no Pix"}, None),
    ({"beneficio": "20% em café", "condicao": "A partir de 3 unidades"}, None), ({"beneficio": "Brinde na compra de café"}, None), ({"beneficio": ""}, None),
]


class OwnDiscount(Scenario):
    def house(self, items, prices, coupons=(), **cfg):
        return {"cfg": {"raio_km": 2, "categorias": ["mercados"], "lista": [dict(i) for i in items], "cupons_meus": [{"id": str(k), "rede": "sol", **c} for k, c in enumerate(coupons)], **cfg},
                "of": {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [category("mercados", [("sol", "Mercado Sol", 0.8), ("lua", "Mercado Lua", 1)])],
                       "lista": [{"produto": i["produto"], "precos": p} for i, p in zip(items, prices, strict=True)]}}

    def best(self, house):
        from services import cheapest
        book = cheapest.Prices(house["cfg"], house["of"])
        return [next(({k: r.get(k) for k in ("loja", "total", "meu")} for r in book.ranked(i["produto"], i.get("qtd", 1))), None) for i in house["cfg"]["lista"]]

    def test_o_que_o_cupom_diz(self):
        from services import own_discount
        for coupon, told in COUPONS:
            self.assertEqual(own_discount.read_coupon(coupon), told, coupon)

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_a_tela_le_igual(self):
        import json
        screen = on_screen({"cfg": {}, "run": f"{json.dumps([c for c, _ in COUPONS])}.map(readCoupon)"})[0]
        self.assertEqual(screen, [told for _, told in COUPONS])

    def test_o_desconto_de_um_produto_so(self):
        food = {"produto": "Ração Rex 10 kg"}
        prices = [{"sol": 100, "lua": 95}]
        self.assertEqual(self.best(self.house([{**food, "desconto": {"pct": 10, "rede": "sol", "como": "assinatura"}}], prices)), [{"loja": "Mercado Sol", "total": 90, "meu": "desconto"}])
        self.assertEqual(self.best(self.house([{**food, "qtd": 2, "desconto": {"valor": 7}}], prices)), [{"loja": "Mercado Lua", "total": 176, "meu": "desconto"}], "em todas as lojas, e em cada unidade")
        self.assertEqual(self.best(self.house([{**food, "desconto": {"pct": 200}}], prices)), [{"loja": "Mercado Lua", "total": 95, "meu": None}], "o que não faz sentido não vale")
        self.assertEqual(self.best(self.house([{**food, "desconto": {"pct": 10}}], prices, descontos={"sol": {"pct": 10}}))[0]["total"], 81, "por cima do desconto fixo da loja")

    def test_o_cupom_muda_a_loja_do_item(self):
        items = [{"produto": "Protetor solar Lume FPS 50"}, {"produto": "Arroz 5 kg"}]
        prices = [{"sol": 59.9, "lua": 55}, {"sol": 30, "lua": 29}]
        coupon = {"beneficio": "20% em protetor solar"}
        self.assertEqual(self.best(self.house(items, prices, [coupon])), [{"loja": "Mercado Sol", "total": 47.92, "meu": "cupom"}, {"loja": "Mercado Lua", "total": 29, "meu": None}])
        for gone in ({"usado": "2026-11-01"}, {"valido_ate": "2020-01-01"}, {"beneficio": "Leve 3 pague 2"}):
            self.assertEqual(self.best(self.house(items, prices, [{**coupon, **gone}]))[0]["loja"], "Mercado Lua", gone)

    def test_o_desconto_e_o_cupom_nao_se_somam(self):
        house = self.house([{"produto": "Café Lume", "qtd": 3, "desconto": {"pct": 10}}], [{"sol": 20}], [{"beneficio": "R$ 15 em café lume"}])
        self.assertEqual(self.best(house), [{"loja": "Mercado Sol", "total": 45, "meu": "cupom"}], "os R$ 15 do cupom, uma vez só, e não os R$ 6")

    def test_o_historico_guarda_o_preco_da_loja(self):
        from services import cheapest
        house = self.house([{"produto": "Café Lume", "desconto": {"pct": 50}}], [{"sol": 20}])
        self.assertEqual(cheapest.Prices(house["cfg"], house["of"]).ranked("Café Lume", usual=True)[0]["total"], 20, "senão, o desconto parecia uma baixa")

    def test_o_valor_minimo_na_parada(self):
        from services import cheapest, shopping_account
        items, prices = [{"produto": "Arroz 5 kg"}, {"produto": "Café Lume"}], [{"sol": 30, "lua": 28}, {"sol": 20, "lua": 20}]

        def plan(said):
            house = self.house(items, prices, [{"beneficio": said}], roteiro={"paradas": 1})
            return shopping_account.itinerary(cheapest.Prices(house["cfg"], house["of"]))
        reached = plan("R$ 10 acima de R$ 50")
        self.assertEqual((reached["lojas"], reached["total"], reached["cupons"]["sol"]["vale"]), (["sol"], 40, 10), "com o cupom, o Mercado Sol passa a valer mais")
        self.assertEqual(plan("R$ 10 acima de R$ 60")["lojas"], ["lua"])
        house = self.house(items, prices, [{"beneficio": "R$ 10 acima de R$ 60"}])
        house["of"]["lista"][1]["precos"].pop("lua")
        house["of"]["lista"][0]["precos"].pop("lua")
        short = shopping_account.itinerary(cheapest.Prices(house["cfg"], house["of"]))
        self.assertEqual((short["total"], short["cupons"]["sol"]["vale"], short["cupons"]["sol"]["falta"]), (50, 0, 10))


if __name__ == "__main__":
    unittest.main()

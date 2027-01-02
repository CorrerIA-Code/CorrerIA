"""O carrinho de verdade no site da loja (VTEX). Os itens de uma parada do roteiro vão para o /api/checkout/pub/orderForms/simulation pelo CEP da
casa, com o SKU que o link da última busca diz, e voltam o preço de agora, o que está fora do estoque, o frete de entregar e de retirar, o frete
grátis e as promoções do carrinho."""
import json
import unittest

from support import CEP, FakeStores, clean, server

YES = "/giassi/api/checkout/pub/orderForms/simulation"


def catalog(skus):
    """As rotas do catálogo da loja de mentira: /<slug>/p -> o SKU."""
    return {f"/giassi/api/catalog_system/pub/products/search/{s}/p": (lambda p, sku=sku: [{"items": [{"itemId": sku}]}]) for s, sku in skus.items()}


class Cart(unittest.TestCase):
    def setUp(self):
        self.stores = FakeStores().__enter__()
        self.S, self.folder, self.log = server(self.stores.env())
        self.stores.route_list.update(catalog({"cafe-500g": "101", "leite-1l": "102", "arroz-5kg": "103"}))
        self.request = None

        def yes(p):
            self.request = json.loads(p.body)
            price_values = {"101": (1990, 2290, "available"), "102": (458, 458, "available"), "103": (2599, 2599, "withoutStock")}
            return {"items": [{"id": i["id"], "quantity": i["quantity"], "seller": i["seller"], "price": price_values[i["id"]][1],
                               "listPrice": price_values[i["id"]][1], "sellingPrice": price_values[i["id"]][0], "availability": price_values[i["id"]][2]}
                              for i in self.request["items"]],
                    "logisticsInfo": [{"slas": [{"id": "Receba em Casa", "price": 496, "shippingEstimate": "1bd", "deliveryChannel": "delivery"},
                                                {"id": "Expressa", "price": 990, "shippingEstimate": "3h", "deliveryChannel": "delivery"},
                                                {"id": "r1", "name": "Retire na Loja (08)", "price": 0, "shippingEstimate": "2h", "deliveryChannel": "pickup-in-point"}]}],
                    "ratesAndBenefitsData": {"rateAndBenefitsIdentifiers": [{"name": "Frete Grátis acima de R$ 300"}, {"name": "Leve 3 pague 2 em cafés"},
                                                                           {"name": "Leve 3 pague 2 em cafés"}, {"nome": "sem name"}]}}
        self.stores.route_list[YES] = yes
        self.cfg = {"cep": CEP, "lista": [{"produto": "Café 500 g", "qtd": 2}, {"produto": "Leite 1 L"}, {"produto": "Arroz 5 kg"}, {"produto": "Feijão"}]}
        self.S.write_json(self.S.OFFERS, {"lista": [
            {"produto": "Café 500 g", "links": {"giassi": "https://www.giassi.com.br/cafe-500g/p"}},
            {"produto": "Leite 1 L", "links": {"giassi": "https://www.giassi.com.br/leite-1l/p?x=1", "angeloni": "https://super.angeloni.com.br/outro/p"}},
            {"produto": "Arroz 5 kg", "links": {"giassi": "/arroz-5kg/p"}},
            {"produto": "Feijão", "links": {"giassi": "https://www.giassi.com.br/feijao"}}, "não é item"]})

    def tearDown(self):
        self.stores.__exit__()
        clean(self.folder)

    def items(self, *names):
        return [{"produto": n, "quantidade": 2 if n.startswith("Café") else 1} for n in names]

    def test_o_carrinho_da_parada(self):
        r = self.S.simulate_cart(self.cfg, "giassi", self.items("Café 500 g", "Leite 1 L", "Arroz 5 kg", "Feijão"))
        self.assertEqual(self.request, {"items": [{"id": "101", "quantity": 2, "seller": "giassi01"}, {"id": "102", "quantity": 1, "seller": "giassi01"},
                                                 {"id": "103", "quantity": 1, "seller": "giassi01"}], "postalCode": CEP, "country": "BRA"},
                         "o SKU de cada link, a loja do CEP e a quantidade")
        self.assertEqual(r["loja"], "Giassi")
        self.assertEqual(r["itens"], [{"produto": "Café 500 g", "quantidade": 2, "preco": 19.9, "total": 39.8, "disponivel": True, "de": 22.9},
                                      {"produto": "Leite 1 L", "quantidade": 1, "preco": 4.58, "total": 4.58, "disponivel": True}])
        self.assertEqual((r["fora"], r["sem_produto"], r["subtotal"]), (["Arroz 5 kg"], ["Feijão"], 44.38), "fora do estoque; sem o produto achado")
        self.assertEqual(r["entrega"], {"preco": 4.96, "prazo": "1bd"}, "a entrega mais barata")
        self.assertEqual(r["retirada"], {"preco": 0.0, "prazo": "2h", "onde": "Retire na Loja (08)"})
        self.assertEqual((r["frete_gratis"], r["promocoes"]), ("Frete Grátis acima de R$ 300", ["Leve 3 pague 2 em cafés"]))
        self.assertTrue(r["carrinho_pronto"].endswith("/checkout/cart/add?sku=101&qty=2&seller=giassi01&sku=102&qty=1&seller=giassi01"), "só o que há no estoque")
        self.assertTrue(r["carrinho_pronto"].startswith(r["site"] + "/"))

    def test_o_nome_comprido_acha_o_produto(self):
        long = "Café " + "torrado e moído na hora " * 6 + "500 g"
        self.S.write_json(self.S.OFFERS, {"lista": [{"produto": long, "links": {"giassi": "https://www.giassi.com.br/cafe-500g/p"}}]})
        self.assertEqual([i["produto"] for i in self.S.simulate_cart(self.cfg, "giassi", self.items(long))["itens"]], [long])

    def test_o_vendido_por_peso_custa_a_embalagem(self):
        # A VTEX dá o preço por kg: a bandeja de 2,3 kg a R$ 14,98/kg custa R$ 34,45, como na busca, e não R$ 14,98
        self.stores.route_list[YES] = lambda p: {"items": [
            {"id": "101", "quantity": 2, "sellingPrice": 1498, "listPrice": 1698, "measurementUnit": "kg", "unitMultiplier": 2.3, "availability": "available"},
            {"id": "102", "quantity": 1, "sellingPrice": 458, "listPrice": 458, "measurementUnit": "un", "unitMultiplier": 6, "availability": "available"}]}
        r = self.S.simulate_cart(self.cfg, "giassi", self.items("Café 500 g", "Leite 1 L"))
        self.assertEqual(r["itens"][0], {"produto": "Café 500 g", "quantidade": 2, "preco": 34.45, "total": 68.9, "disponivel": True, "de": 39.05})
        self.assertEqual((r["itens"][1]["preco"], r["subtotal"]), (4.58, 73.48), "o vendido por unidade fica como veio")

    def test_o_nome_da_loja_e_o_id(self):
        self.assertEqual([self.S.store_cart(x) for x in ("giassi", "Giassi", "merc-giassi", "super-angeloni", "Angeloni", "Bistek", "", None)],
                         ["giassi", "giassi", "giassi", "angeloni", "angeloni", None, None, None])

    def test_o_que_nao_da(self):
        S, c = self.S, self.cfg
        cases = [("bistek", c, self.items("Café 500 g"), "não deixa simular"), ("giassi", {"cep": "123"}, self.items("Café 500 g"), "Mais › Configurações › Casa"),
                 ("giassi", c, [], "Nenhum item"), ("giassi", c, "café", "Nenhum item"), ("giassi", c, self.items("Feijão") + [None, {"produto": ""}], "Faça uma busca")]
        for store, cfg, items, sentence in cases:
            with self.assertRaises(self.S.SearchError, msg=sentence) as e:
                S.simulate_cart(cfg, store, items)
            self.assertIn(sentence, str(e.exception))
        self.stores.regions["giassi"] = None
        with self.assertRaises(self.S.SearchError) as e:
            S.simulate_cart(c, "giassi", self.items("Café 500 g"))
        self.assertIn("não entrega no seu CEP", str(e.exception))

    def test_o_site_que_responde_estranho(self):
        S = self.S
        self.stores.route_list[YES] = lambda p: (200, "null")
        with self.assertRaises(self.S.SearchError) as e:
            S.simulate_cart(self.cfg, "giassi", self.items("Café 500 g"))
        self.assertIn("não respondeu ao carrinho", str(e.exception))
        # A página de erro do site no lugar do carrinho («Expecting value: line 1 column 1 (char 0)» na tela)
        self.stores.route_list[YES] = lambda p: (200, "<html>em manutenção</html>")
        with self.assertRaises(S.ToolError) as e:
            S.TOOL_IMPL["carrinho"]({"loja": "Giassi", "produtos": ["Café 500 g"]}, self.cfg, {})
        self.assertEqual(str(e.exception), "O site da loja não respondeu. Tente de novo.")
        self.assertIn("Expecting value", self.log[-1], "o texto do programa só no Registro")
        self.stores.route_list[YES] = lambda p: {"items": ["x", {"id": "101", "price": 1000}], "logisticsInfo": ["x", {"slas": ["x"]}]}
        r = S.simulate_cart(self.cfg, "giassi", self.items("Café 500 g"))
        self.assertEqual((r["itens"][0]["preco"], "entrega" in r, "retirada" in r, "frete_gratis" in r), (10.0, False, False, False), "sem frete, sem o frete")
        self.stores.route_list["/giassi/api/catalog_system/pub/products/search/cafe-500g/p"] = lambda p: [{"items": [{"itemId": "x y"}]}]
        with self.assertRaises(self.S.SearchError):
            S.simulate_cart(self.cfg, "giassi", self.items("Café 500 g"))

    def test_a_rota_e_a_ferramenta(self):
        S = self.S
        S.write_config(dict(S.load_config(), **self.cfg))
        text = S.TOOL_IMPL["carrinho"]({"loja": "Giassi", "produtos": ["Café 500 g"]}, S.load_config(), {})
        self.assertEqual(json.loads(text)["itens"][0]["quantidade"], 2, "a quantidade da lista")
        whole = json.loads(S.TOOL_IMPL["carrinho"]({"loja": "Giassi"}, S.load_config(), {}))
        self.assertEqual((whole["fora"], whole["sem_produto"]), (["Arroz 5 kg"], ["Feijão"]), "sem produtos: a lista toda")
        with self.assertRaises(S.ToolError):
            S.TOOL_IMPL["carrinho"]({"loja": "Bistek"}, S.load_config(), {})
        with self.assertRaises(S.ToolError):
            S.TOOL_IMPL["carrinho"]({"loja": "Giassi", "produtos": ["Feijão"]}, S.load_config(), {})
        self.assertIn("carrinho", [f["nome"] for f in S.CORRERIA_TOOLS])


if __name__ == "__main__":
    unittest.main()

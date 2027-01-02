"""O Buscar item: o «Leite» que trouxe o leite de colônia (COMPOSTOS, cosméticos), a economia contra uma caixa de 12 (o pacote no
tamanho, o preço sem tamanho e o fora do comum à parte), a Shopee que tapava o online da IA, o galão de 5 L que faltava, o «Procurado em» e o
parecido que virou outro tipo de produto (core_kind). Produtos e marcas inventados."""
import datetime

from support import Scenario, prod

CLEANUP = "Limpeza/Desinfetantes"
DRY_MILK = "Laticínios/Leites"


class Matching(Scenario):
    def test_leite_nao_e_leite_de_colonia_nem_condensado(self):
        S = self.S
        ts = ["Leite Integral Vaca Feliz 1 L", "Leite de Colônia Flor 120 ml", "Leite Condensado Vaca Feliz 395 g",
              "Doce de Leite Campo Verde 400 g", "Leite Semidesnatado Campo Verde 1 L"]
        self.assertEqual(S.home_list("Leite", ts), [True, False, False, False, True])
        self.assertFalse(S.combines("Leite", "Leite de Colônia Flor"))
        self.assertFalse(S.combines("Leite", "Leite Condensado Vaca Feliz"))
        self.assertTrue(S.combines("Leite condensado", "Leite Condensado Vaca Feliz 395 g"), "escrito pela pessoa, casa")
        self.assertEqual(S.home_list("Leite condensado", ts), [False, False, True, False, False])

    def test_a_regra_geral_vai_pela_maioria(self):
        S = self.S
        milks = ["Leite Integral Vaca Feliz 1 L", "Leite Desnatado Campo Verde 1 L", "Leite de Cabra Serra Azul 1 L"]
        # "<item> de <x>" ainda é o item ("Leite de cabra" é leite, como o "Macarrão de sêmola")
        self.assertEqual(S.home_list("Leite", milks), [True, True, True])
        self.assertEqual(S.home_list("Leite de cabra", milks), [False, False, True])
        rice = ["Arroz Branco Doce Lar 1 kg", "Arroz Parboilizado Flor 1 kg", "Farofa de Arroz Serra Azul 250 g"]
        self.assertEqual(S.home_list("Arroz", rice), [True, True, False], "a maioria é o arroz sozinho: «<x> de arroz» sai")
        oils = ["Óleo de Soja Sol Dourado 900 ml", "Óleo de Girassol Sol Dourado 900 ml", "Óleo Composto Sol Dourado 500 ml"]
        self.assertEqual(S.home_list("Óleo", oils), [True, True, True], "o óleo se vende assim: fica")

    def test_cosmetico_so_no_item_que_e_disso(self):
        S = self.S
        self.assertFalse(S.combines("Leite", "Leite Hidratante Corporal Flor 200 ml"))
        self.assertFalse(S.combines("Leite", "Leite Flor 200 ml Flor /Perfumaria/Corpo/ /Perfumaria/"), "pela seção da loja")
        self.assertTrue(S.combines("Sabonete", "Sabonete Hidratante Flor 85 g"))
        self.assertTrue(S.combines("Papel higiênico", "Papel Higiênico Nuvem 30 m /Higiene e Beleza/Papel Higiênico/"))

    def test_a_shopee_nao_traz_o_leite_de_colonia(self):
        S = self.S
        S.write_secrets({"shopee": {"app_id": "1", "secret": "s"}})
        self.stores.route_list["/shopee"] = lambda p: {"data": {"productOfferV2": {"nodes": [
            {"productName": "Leite de Colônia Flor 12 unidades", "priceMin": "30.31", "ratingStar": "4.9", "productLink": "https://shopee.com.br/colonia"},
            {"productName": "Leite Integral Vaca Feliz 1L", "priceMin": "5.20", "ratingStar": "4.8", "productLink": "https://shopee.com.br/leite"}]}}}
        cfg = self.config(categorias=["online"], lista=[{"produto": "Leite"}], online={"marketplaces": ["shopee"]})
        S._SEARCH.update({"leite": {"achou": [], "nada": [], "falhou": []}})
        (_, partial), = S.search_shopee(cfg, ["Leite"])
        self.assertEqual({k: S.total_value(v) for k, v in partial["Leite"]["precos"].items()}, {"onli-shopee": 5.2})
        self.assertEqual(S._SEARCH["leite"]["achou"], ["Shopee"])

    def test_o_pacote_no_tamanho(self):
        S = self.S
        self.assertEqual(S.name_size("Leite Integral Vaca Feliz 12x1L"), (12.0, "L"))
        self.assertEqual(S.name_size("Leite Vaca Feliz 1 L caixa com 12 unidades"), (12.0, "L"))
        self.assertEqual(S.name_size("Suco Doce Lar 6 x 200 ml"), (1.2, "L"))
        self.assertEqual(S.name_size("Ovos Campo Verde 12 unidades"), (12.0, "un"))


class TheParts(Scenario):
    def test_o_preco_sem_tamanho_fica_a_parte(self):
        """O desinfetante de 360 ml nos mercados e a Shopee sem tamanho no título: fora das contas, com o porquê."""
        S = self.S
        market = {"Desinfetante Serra Azul": {"precos": {"merc-x": 9.9}, "base": {"quantidade": 0.36, "unidade": "L"}, "tamanhos": [], "links": {}, "vistos": {}}}
        onli = {"Desinfetante Serra Azul": {"precos": {"onli-shopee": {"preco": 38.99, "frete": None, "carrinho": True}}, "base": None,
                                            "tamanhos": [], "links": {}, "vistos": {}}}
        for order in ([market, onli], [onli, market]):
            item_list = S.merge_categories(order)
            it = S.item_offers("Desinfetante Serra Azul", item_list["Desinfetante Serra Azul"])
            self.assertEqual(it["a_parte"], {"onli-shopee": "tamanho"})
            self.assertEqual(set(it["precos"]), {"merc-x", "onli-shopee"})
        # outra medida (em unidades) também não se compara
        unit = {"Desinfetante Serra Azul": {"precos": {"onli-x": 20.0}, "base": {"quantidade": 12, "unidade": "un"}, "tamanhos": [], "links": {}, "vistos": {}}}
        item_list = S.merge_categories([market, unit])
        self.assertEqual(S.item_offers("Desinfetante Serra Azul", item_list["Desinfetante Serra Azul"])["a_parte"], {"onli-x": "tamanho"})
        # só ele: nada à parte (não há com o que comparar)
        item_list = S.merge_categories([onli])
        self.assertNotIn("a_parte", S.item_offers("Desinfetante Serra Azul", item_list["Desinfetante Serra Azul"]))

    def test_o_preco_fora_do_comum_e_kit(self):
        S = self.S
        ent = {"base": {"quantidade": 1, "unidade": "L"}, "precos": {"a": 4.49, "b": 4.99, "c": {"preco": 30.31, "frete": None}},
               "tamanhos": [{"rede": "a", "quantidade": 2, "preco": 8.9}], "links": {}, "vistos": {}}
        self.assertEqual(S.unusual(ent), {"c": "kit"})
        self.assertEqual(S.item_offers("Leite", ent)["a_parte"], {"c": "kit"})
        self.assertEqual(S.unusual({"base": {"quantidade": 1, "unidade": "L"}, "precos": {"a": 4.49}}), {}, "sozinho: sem com o que comparar")
        self.assertEqual(S.unusual({"base": None, "precos": {"a": 4.49}}), {})

    def test_o_preco_baixo_demais_sai_antes(self):
        """O preço errado para baixo ganhava, e o certo é que ficava à parte como kit."""
        S = self.S
        def f(price_values, size_list=(), **x):
            return S.unusual({"base": {"quantidade": 0.5, "unidade": "L"}, "precos": price_values, "tamanhos": [dict(zip(("rede", "quantidade", "preco"), t)) for t in size_list]}, **x)
        self.assertEqual(f({"merc-a": 0.9, "merc-b": 39.9}), {"merc-a": "baixo"}, "30 vezes menor: nenhum kit tem tanto")
        self.assertEqual(f({"merc-a": 3.99, "merc-b": 39.9, "merc-c": 37.5}), {"merc-a": "baixo"}, "duas lojas de rua concordam")
        self.assertEqual(f({"merc-a": 3.99, "merc-b": 39.9}, [("merc-c", 1, 78.0)]), {"merc-a": "baixo"}, "o outro tamanho também é prova")
        self.assertEqual(f({"merc-a": 3.99, "merc-b": 39.9}), {"merc-b": "confira"}, "duas lojas de rua, sem histórico: não dá para saber")
        # o kit do online continua sendo o kit, mesmo com dois deles
        self.assertEqual(f({"merc-a": 4.49, "onli-shopee": {"preco": 53.9, "frete": None}}), {"onli-shopee": "kit"})
        self.assertNotIn("merc-a", f({"merc-a": 4.49, "onli-shopee": {"preco": 53.9}, "onli-ml": {"preco": 54.0}}))
        self.assertEqual(f({"merc-a": 4.49, "merc-b": 4.99, "merc-c": 30.31}), {"merc-c": "kit"}, "há outro preço perto do mais baixo")
        # com o de costume do item, é ele que diz quem foge
        self.assertEqual(f({"merc-a": 9.99, "merc-b": 39.9}, usual=38.0), {"merc-a": "baixo"})
        self.assertEqual(f({"merc-a": 4.49, "merc-b": 53.9}, usual=4.6), {"merc-b": "kit"})
        self.assertEqual(f({"merc-a": 4.49, "merc-b": 53.9, "merc-c": 52.0}, usual=4.6).get("merc-a"), None)
        # todos fogem do de costume: o que o site disse fica (o item mudou); o que a IA leu, não (a vírgula no lugar errado)
        ent = {"base": {"quantidade": 0.5, "unidade": "L"}, "precos": {"merc-a": 9.0}, "tamanhos": [], "links": {}, "vistos": {"merc-a": {"via": "site"}}}
        self.assertNotIn("a_parte", S.item_offers("Azeite", ent, {"azeite": 90.0}))
        self.assertEqual(S.item_offers("Azeite", {**ent, "vistos": {"merc-a": {"via": "web"}}}, {"azeite": 90.0})["a_parte"], {"merc-a": "baixo"})

    def test_o_preco_de_costume_vem_do_historico(self):
        S = self.S
        today = S.today_br()
        d = lambda n: (datetime.date.fromisoformat(today) - datetime.timedelta(days=n)).isoformat()  # noqa: E731
        S.write_json(S.DAY_PRICES, {"azeite 500 ml": {"nome": "Azeite 500 ml", "dias": {d(90): [5, "Giassi"], d(9): [38, "Giassi"], d(5): [40.5, "Giassi"], d(2): [39, "Atacado Norte"], today: [3.99, "Atacado Norte"]}},
                                     "cafe": {"nome": "Café", "dias": {d(3): [20, "Giassi"], d(2): [20, "Giassi"]}}, "ruim": "x", "sem": {"dias": {d(1): []}}})
        self.assertEqual(S.usual_prices(), {"azeite 500 ml": 39}, "a mediana dos últimos 60 dias, sem o de hoje; com menos de 3 dias, nada")
        cfg = self.config(lista=[{"produto": "Azeite 500 ml"}])
        self.offers({"categorias": [], "lista": [{"produto": "Azeite 500 ml", "base": {"quantidade": 0.5, "unidade": "L"}, "precos": {"merc-x": 3.99, "merc-y": 39.9}}]})
        S.blend_result([], cfg)
        self.assertEqual(S.read_json(S.OFFERS)["lista"][0]["a_parte"], {"merc-x": "baixo"}, "a busca usa o de costume")
        S.write_json(S.DAY_PRICES, {"torto": 1})
        self.assertEqual(S.usual_prices(), {})

    def test_a_proxima_busca_guarda_o_sem_tamanho(self):
        S = self.S
        cfg = self.config(lista=[{"produto": "Desinfetante Serra Azul"}])
        self.offers({"categorias": [], "lista": [{"produto": "Desinfetante Serra Azul", "base": {"quantidade": 0.36, "unidade": "L"},
                                                   "precos": {"merc-x": 9.9, "onli-shopee": {"preco": 38.99, "frete": None, "carrinho": True}},
                                                   "a_parte": {"onli-shopee": "tamanho", "merc-x": "kit"}}]})
        S.blend_result([], cfg)
        it = S.read_json(S.OFFERS)["lista"][0]
        self.assertEqual(it["a_parte"], {"onli-shopee": "tamanho"}, "o kit é conta de agora; o sem tamanho fica")


class ProductKind(Scenario):
    ITEM = "Lava-louças em pó Brilhex 3 em 1 com secante 1 kg"

    def test_o_tipo(self):
        S = self.S
        self.assertEqual(S.core_kind(self.ITEM), "Lava-louças em pó")
        self.assertEqual(S.core_kind("Sabão líquido Brilhex 3 L"), "Sabão líquido")
        self.assertEqual(S.core_kind("Amaciante Doce Lar 2 L"), "Amaciante")
        self.assertEqual(S.core_kind(""), "")
        # com o uso depois da forma, o uso manda: a loja escreve «Detergente em Pó para Lava-Louças»
        self.assertEqual(S.kind_words("Sabão em pó para lava louças Brilhex 1 kg"), ["po", "lava", "loucas"])
        self.assertEqual(S.kind_words("Sabão em pó para lava-louças Brilhex"), ["po", "lava", "loucas"])
        self.assertEqual(S.kind_words("Amaciante Doce Lar 2 L"), ["amaciante"])
        self.assertEqual(S.relaxed_terms(self.ITEM)[-1], ("Lava-louças em pó", []), "por último, só o tipo")
        self.assertEqual(S.core_term(self.ITEM), "Lava-louças em pó")
        self.assertEqual(S.core_term("Detergente perfumado Brilhex"), "Detergente Brilhex" if "brilhex" in S.vocab()["marcas"] else "Detergente")

    def test_o_parecido_nunca_e_outro_tipo(self):
        S = self.S
        ts = ["Limpador Cremoso Serra Azul Louças 1 kg", "Lava Louças em Pó Doce Lar 1 kg", "Lava Louças Líquido Doce Lar 500 ml"]
        self.assertEqual(S.home_loose("Lava-louças em pó", ts, [], self.ITEM), [False, True, False])

    def test_pela_loja_o_parecido_e_lava_loucas_e_a_ia_ainda_procura(self):
        S, ha = self.S, self.ha
        sec = "Limpeza/Lava-louças"
        self.stores.catalog["giassi"] = [prod("Limpador Cremoso Serra Azul Louças 1 kg", 86.90, sec), prod("Lava Louças em Pó Doce Lar 1 kg", 39.90, sec)]
        self.stores.catalog["angeloni"] = []
        self.config(categorias=["mercados"], lista=[{"produto": self.ITEM}])
        ha.ai_answers("os itens sem preço", {"lista": []})
        S.search_items([self.ITEM])
        it = S.read_json(S.OFFERS)["lista"][0]
        self.assertEqual({k: S.total_value(v) for k, v in it["precos"].items()}, {"merc-giassi": 39.9}, "o limpador cremoso não é lava-louças em pó")
        self.assertEqual(S.read_json(S.SIMILAR)[S.norm(self.ITEM)], ["Giassi"])
        self.assertEqual(len(ha.ai_calls), 1, "só o parecido: a IA procura nas outras lojas")
        p = S.read_json(S.SEARCHED_ONES)[S.norm(self.ITEM)]
        self.assertEqual((p["achou"], p["nada"], p["ia"]["estado"]), (["Giassi"], ["Angeloni"], "sem_online"))


class Online(Scenario):
    ITEM = "Leite Integral Vaca Feliz 1 L"

    def setUp(self):
        super().setUp()
        milk = prod("Leite Integral Vaca Feliz 1 L", 4.49, DRY_MILK)
        self.stores.catalog["giassi"] = [milk]
        self.stores.catalog["angeloni"] = [dict(milk, link="/leite-ang/p")]
        self.S.write_secrets({"shopee": {"app_id": "1", "secret": "s"}})
        self.stores.route_list["/shopee"] = lambda p: {"data": {"productOfferV2": {"nodes": [
            {"productName": "Leite Integral Vaca Feliz 1L", "priceMin": "5.20", "ratingStar": "4.8", "productLink": "https://shopee.com.br/leite"}]}}}

    def test_a_shopee_nao_tapa_o_online_da_ia(self):
        S, ha = self.S, self.ha
        self.config(categorias=["mercados", "online"], lista=[{"produto": self.ITEM}], online={"marketplaces": ["mercadolivre", "amazon", "shopee"]})
        seen = {}

        def ia(body):  # na hora da IA, o que os sites acharam já está no ofertas.json e o item diz «online»
            seen["precos"] = sorted((S.read_json(S.OFFERS)["lista"][0]["precos"]))
            seen["msg"] = S.SEARCH_ITEMS.get(S.norm(self.ITEM), {}).get("msg")
            return {"lista": [{"item": 1, "produto": self.ITEM, "precos": [
                {"rede": "Mercado Livre", "categoria": "online", "preco": 4.10, "frete": 0, "fonte": "https://www.mercadolivre.com.br/leite/p/MLB123456789"}]}]}
        ha.ai_answers("os itens sem preço", ia)
        S.request_search("itens", [self.ITEM])
        self.waits(lambda: S.SEARCH_ITEMS[S.norm(self.ITEM)]["estado"] == "pronto", 20)
        self.assertEqual(len(ha.ai_calls), 1)
        ins = ha.ai_calls[0]["instructions"]
        self.assertIn("Mercado Livre", ins)
        self.assertIn("Amazon", ins)
        self.assertEqual(seen, {"precos": ["merc-angeloni", "merc-giassi", "onli-shopee"], "msg": "online"})
        it = S.read_json(S.OFFERS)["lista"][0]
        self.assertIn("onli-mercado-livre", it["precos"])
        p = S.read_json(S.SEARCHED_ONES)[S.norm(self.ITEM)]
        self.assertEqual((p["achou"], p["ia"]), (["Giassi", "Angeloni", "Shopee"], {"mkts": ["Mercado Livre", "Amazon"], "estado": "ok"}))

    def test_o_procurado_com_a_ia_desligada_ou_falhando(self):
        from fake_ha import Err
        S, ha = self.S, self.ha
        self.config(categorias=["mercados", "online"], lista=[{"produto": self.ITEM}], usar_ia=False)
        S.search_items([self.ITEM])
        self.assertEqual(S.read_json(S.SEARCHED_ONES)[S.norm(self.ITEM)]["ia"]["estado"], "desligada")
        self.assertEqual(ha.ai_calls, [])
        self.config(categorias=["mercados", "online"], lista=[{"produto": self.ITEM}])
        ha.ai_answers("os itens sem preço", Err(500, "falhou"))
        S.search_items([self.ITEM])
        self.assertEqual(S.read_json(S.SEARCHED_ONES)[S.norm(self.ITEM)]["ia"]["estado"], "falhou")

    def test_as_lojas_novas_desligadas_de_inicio(self):
        S = self.S
        self.assertEqual((S.MARKETPLACES["carrefour"], S.MARKETPLACES["samsclub"]), ("Carrefour", "Sam's Club"))
        self.assertIn("samsclub", S.MKT_SITES)
        self.assertEqual(S.online_mkts(self.config(categorias=["online"])), ["Mercado Livre", "Amazon"])


class Largest(Scenario):
    def test_o_galao_quando_so_vieram_os_pequenos(self):
        S = self.S
        requests = []
        gallon = {"nome": "Desinfetante Pinho Serra Azul 5 L", "busca_em": "Desinfetante Pinho Serra Azul 5 L", "tam": (5.0, "L"), "preco": 39.0,
                 "secao": "limpeza/desinfetantes", "link": "/galao/p"}

        def vtex(key, search_term, reg, count=12, facets=None):
            requests.append(search_term)
            return [gallon, dict(gallon, nome="Desinfetante Pinho Serra Azul 500 ml", busca_em="Desinfetante Pinho Serra Azul 500 ml", tam=(0.5, "L"))]
        S.search_vtex = vtex
        small_items = [{"nome": "Desinfetante Pinho Serra Azul 2 L", "tam": (2.0, "L"), "secao": "limpeza/desinfetantes"},
                    {"nome": "Desinfetante Pinho Serra Azul 1 L", "tam": (1.0, "L"), "secao": "limpeza/desinfetantes"}]
        self.assertEqual(S._largest_items("giassi", "Desinfetante Pinho 2 L", None, small_items), [gallon])
        self.assertEqual(requests, ["Desinfetante Pinho 5 L"])
        self.assertEqual(S._largest_items("giassi", "Desinfetante Pinho", None, small_items + [gallon]), [], "o galão já veio")
        self.assertEqual(S._largest_items("giassi", "Leite", None, [{"nome": "Leite 1 L", "tam": (1.0, "L"), "secao": "laticinios/leites"}]), [], "não é de granel")
        self.assertEqual(len(requests), 1)

    def test_o_contexto_de_cada_marca(self):
        S = self.S
        self.config(lista=[{"produto": "Leite"}])
        S.store_brands("Leite", {"item": "Leite", "em": S.now(), "lojas": ["Giassi"], "fotos": {}, "parecido": False, "linhas": [
            {"chave": "a", "nome": "Leite Vaca Feliz 1 L", "marca": "Vaca Feliz", "preco": 4.0, "loja": "Giassi", "quantidade": 1, "unidade": "L", "por_unidade": 4.0, "lojas": []},
            {"chave": "b", "nome": "Leite Campo Verde 1 L", "marca": "Campo Verde", "preco": 5.0, "loja": "Giassi", "quantidade": 1, "unidade": "L", "por_unidade": 5.0, "lojas": []},
            {"chave": "c", "nome": "Leite Serra Azul", "marca": "Serra Azul", "preco": 6.0, "loja": "Giassi", "lojas": []}]})
        ls = {l["chave"]: l for l in S.item_brands("Leite", taste_list={})["linhas"]}
        self.assertEqual((ls["a"]["contra"], ls["b"]["contra"], "contra" in ls["c"]), (0, 25, False))

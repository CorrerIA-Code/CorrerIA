"""Comparar preço: uma oferta procurada nas outras lojas, como o Buscar item (primeiro os sites, a IA só quando faltam preços), sem entrar na lista.
A loja da própria oferta fica de fora; outro tamanho vale pelo preço por quilo, litro ou unidade; o resultado fica em comparacoes.json e volta no
api/estado."""
from datetime import datetime, timedelta, timezone

from support import Scenario, category, prod
from fake_ha import Err

COFFEE = "Mercearia/Café"


def offer(i, network, product, by, src=None, **kw):
    return dict({"id": i, "rede": network, "produto": product, "preco_oferta": by, "preco_normal": src, "tipo": "promo" if src else "preco", "tags": []}, **kw)


OFFERS = {"versao": 2, "lista": [{"produto": "Leite", "precos": {"merc-x": 5.0}}], "categorias": [
    category("mercados", [("merc-mercado-mar", "Mercado Mar", 2.4), ("merc-giassi", "Giassi", 1.1)], offers=[
        offer("o-cafe", "merc-mercado-mar", "Café Pilão Tradicional 500 g", 21.9, 26.9),
        offer("o-cafe-giassi", "merc-giassi", "Café Pilão Tradicional 500 g", 19.9, 22.9),
        offer("o-cafe-1kg", "merc-mercado-mar", "Café Pilão Tradicional · 1 kg", 42.0, 49.9, tamanho={"quantidade": 1, "unidade": "kg"}),
        offer("o-raro", "merc-mercado-mar", "Geleia de jabuticaba artesanal 300 g", 25.0, 30.0)]),
    category("farmacias", [("farm-farmacia-azul", "Farmácia Azul", 0.8)], offers=[offer("o-protetor", "farm-farmacia-azul", "Enxaguante bucal Menta · 200 ml", 59.9, 79.9)]),
    category("online", [("onli-amazon", "Amazon", None)], offers=[offer("o-cafe-on", "onli-amazon", "Café Pilão Tradicional 500 g", 20.5, 24.0, frete=0)])]}


class Compare(Scenario):
    def setUp(self):
        super().setUp()
        self.stores.catalog["giassi"] = [prod("Café Pilão Tradicional 500g", 19.90, COFFEE)]
        self.stores.catalog["angeloni"] = [prod("Café Pilão Tradicional 500g", 23.50, COFFEE, link="/cafe-ang/p")]
        self.offers(OFFERS)

    def compared(self, oid):
        return self.S.comparisons()[oid]

    def test_mais_barato_em_outra_loja_pelos_sites(self):
        S, ha = self.S, self.ha
        self.config(categorias=["mercados"], lista=[{"produto": "Leite"}])
        S.compare_offer("o-cafe")
        self.assertIsNone(S.SEARCH["erro"])
        c = self.compared("o-cafe")
        self.assertEqual((c["produto"], c["preco"]), ("Café Pilão Tradicional 500 g", 21.9))
        self.assertEqual([(p["loja"], p["preco"], p["equivale"]) for p in c["precos"]], [("Giassi", 19.9, 19.9), ("Angeloni", 23.5, 23.5)],
                         "do mais barato para o mais caro")
        self.assertTrue(c["precos"][0]["fonte"].startswith("http"), "com o link do produto")
        self.assertNotIn("quantidade", c["precos"][0], "o mesmo tamanho da oferta: sem o tamanho")
        self.assertEqual(ha.ai_calls, [], "2 preços pelos sites: sem IA")
        self.assertEqual((S.SEARCH["avisos"], S.SEARCH["rodando"], S.SEARCH["chamadas_ia"]),
                         (["Café Pilão Tradicional 500 g: mais barato em Giassi."], False, 0))
        self.assertEqual(S.list_names(S.load_config()), ["Leite"], "a lista não muda")
        self.assertEqual(S.read_json(S.OFFERS), OFFERS, "as ofertas e os preços da lista não mudam")

    def test_a_loja_da_oferta_fica_de_fora(self):
        S = self.S
        self.config(categorias=["mercados"])
        S.compare_offer("o-cafe-giassi")
        c = self.compared("o-cafe-giassi")
        self.assertEqual([p["loja"] for p in c["precos"]], ["Angeloni"], "o Giassi é a loja da oferta")
        self.assertEqual(S.SEARCH["avisos"], ["Café Pilão Tradicional 500 g: a oferta é o menor preço."])

    def test_outro_tamanho_pelo_preco_por_quilo(self):
        S = self.S
        self.config(categorias=["mercados"], usar_ia=False)
        S.compare_offer("o-cafe-1kg")  # 1 kg por R$ 42,00; o Giassi vende 500 g por R$ 19,90 (R$ 39,80 o quilo)
        c = self.compared("o-cafe-1kg")
        self.assertEqual(c["produto"], "Café Pilão Tradicional", "procura sem o tamanho depois do ·")
        g = c["precos"][0]
        self.assertEqual((g["loja"], g["preco"], g["equivale"], g["quantidade"], g["unidade"]), ("Giassi", 19.9, 39.8, 0.5, "kg"))
        self.assertEqual(S.SEARCH["avisos"], ["Café Pilão Tradicional: mais barato em Giassi."])

    def test_tamanho_da_oferta(self):
        S = self.S
        self.assertEqual(S.offer_size({"produto": "Enxaguante bucal Menta · 200 ml"}), (0.2, "L"), "pelo nome")
        self.assertEqual(S.offer_size({"produto": "X", "tamanho": {"quantidade": 2, "unidade": "kg"}}), (2.0, "kg"))
        self.assertEqual(S.offer_size({"produto": "Picanha", "unidade": "kg"}), (1.0, "kg"), "preço por quilo")
        self.assertIsNone(S.offer_size({"produto": "Peitoral Tech Blue para Cães"}))
        self.assertEqual(S.offer_term("Enxaguante bucal  Menta · 200 ml"), "Enxaguante bucal Menta")

    def test_medidas_diferentes_e_loja_repetida(self):
        S = self.S
        o = {"rede": "merc-mercado-mar", "produto": "Café 500 g", "preco_oferta": 20}
        ent = {"base": {"quantidade": 1, "unidade": "L"}, "precos": {"merc-giassi": 10.0}, "tamanhos": []}
        self.assertEqual(S.compare_prices(ent, {"merc-giassi": "Giassi"}, o, "Mercado Mar"), [], "litro com quilo não dá para comparar")
        ent = {"base": {"quantidade": 0.5, "unidade": "kg"}, "links": {"merc-giassi": "giassi.com.br/x"},
               "precos": {"merc-giassi": 21.0, "onli-giassi": {"preco": 18.0, "frete": None, "carrinho": True, "obs": "Pilão 500 g"},
                          "onli-mercado-mar": 15.0, "merc-angeloni": None},
               "tamanhos": [{"rede": "merc-giassi", "quantidade": 1, "preco": 30.0}, {"quantidade": 1, "preco": 1.0}]}
        r = S.compare_prices(ent, {"merc-giassi": "Giassi", "onli-giassi": "Giassi", "merc-angeloni": "Angeloni"}, o, "Mercado Mar")
        self.assertEqual(r, [{"loja": "Giassi", "preco": 30.0, "equivale": 15.0, "quantidade": 1, "unidade": "kg"}],
                         "um por loja, o mais em conta; o Mercado Mar em outra categoria também é a loja da oferta; sem preço fica de fora")
        r = S.compare_prices(dict(ent, tamanhos=[]), {"onli-giassi": "Giassi", "merc-giassi": "Giassi"}, o, "Mercado Mar")
        self.assertEqual(r, [{"loja": "Giassi", "preco": 18.0, "equivale": 18.0, "carrinho": True, "obs": "Pilão 500 g", "online": True}],
                         "frete no carrinho, o que é cada preço e a loja da internet (1.153.0, para o Reclame Aqui)")

    def test_outro_produto_fica_de_fora(self):
        """O Comparar só junta o mesmo produto. O "Creme Nivea Men 4 em 1" não é o "Creme de Barbear Nivea Men Sensitive" (que custava menos e
        aparecia como mais barato)."""
        S = self.S
        o = {"rede": "farm-farmacias-serra", "produto": "Creme Nivea Men 4 em 1, 30g", "preco_oferta": 19.99}
        ent = {"base": {"quantidade": 0.03, "unidade": "kg"}, "precos": {
            "farm-paguemenos": {"preco": 13.49, "obs": "Creme de Barbear Nivea Men Sensitive 65g"},
            "farm-drogaria-flor": {"preco": 17.5, "obs": "Nivea Men Creme 4 em 1 Rosto Barba Mãos e Corpo 30g"},
            "farm-farmacia-verde": {"preco": 15.3, "obs": "Creme Nivea Men 2 em 1 30g"}}, "tamanhos": []}
        r = S.compare_prices(ent, {"farm-paguemenos": "Pague Menos", "farm-drogaria-flor": "Drogaria Flor", "farm-farmacia-verde": "Farmácia Verde"}, o, "Drogaria Serra")
        self.assertEqual([p["loja"] for p in r], ["Drogaria Flor"], "o creme de barbear e o 2 em 1 são outros produtos")

    def test_regra_do_outro_produto(self):
        S = self.S
        same = [("Creme Nivea Men 4 em 1, 30g", "Creme Nivea Men 4 em 1 30g"), ("Azeite Gallo Extra Virgem 500ml", "Azeite de Oliva Extra Virgem Gallo 500ml"),
                 ("Sabonete Dove Original 90g", "Sabonete em Barra Dove Cremoso Original 90g"), ("Shampoo Seda 325ml", "Shampoo Seda 2 em 1 325ml"),
                 ("Café 500 g", "Pilão 500 g"), ("Desodorante Rexona Men Active Dry Aerosol 150ml", "Desodorante Aerossol Rexona Men Active 150ml"), ("", "Qualquer")]
        for a, b in same:
            self.assertFalse(S.other_product(a, b), f"{a} × {b}: o mesmo (ou não dá para dizer)")
        other_items = [("Creme Nivea Men 4 em 1, 30g", "Creme de Barbear Nivea Men Sensitive 65g"), ("Creme Nivea Men 4 em 1", "Creme Nivea Men 2in1"),
                  ("Shampoo Seda Ceramidas 325ml", "Shampoo Seda Cachos Definidos 325ml"), ("Creme Nivea Men 4 em 1", "Nivea 30 g")]
        for a, b in other_items:
            self.assertTrue(S.other_product(a, b), f"{a} × {b}: outro produto")
        self.assertEqual(S.product_words("Creme Nivea Men 4 em 1, 30g"), ["creme", "nivea", "men", "4em1"])

    def test_a_ia_so_quando_faltam_precos(self):
        S, ha = self.S, self.ha
        self.config(categorias=["mercados", "online"])
        ha.ai_answers("os itens sem preço", {"lista": [{"item": 1, "produto": "Geleia de jabuticaba artesanal 300 g", "precos": [
            {"rede": "Empório Bom", "categoria": "mercados", "preco": 19.0, "fonte": "https://emporio.com.br/geleia"},
            {"rede": "Amazon", "preco": 22.0, "frete": 5, "fonte": "https://amazon.com.br/geleia"}]}]})
        S.compare_offer("o-raro")
        self.assertEqual(len(ha.ai_calls), 1)
        self.assertIn("1) Geleia de jabuticaba artesanal 300 g", ha.ai_calls[0]["instructions"])
        self.assertIn('"categoria" é "mercados", "online"', ha.ai_calls[0]["instructions"], "a loja do bairro: o mesmo tipo e o online")
        c = self.compared("o-raro")
        self.assertEqual([(p["loja"], p["equivale"]) for p in c["precos"]], [("Empório Bom", 19.0), ("Amazon", 27.0)], "online com o frete")
        self.assertEqual(S.SEARCH["chamadas_ia"], 1)

    def test_oferta_online_compara_com_todas(self):
        S = self.S
        self.config(categorias=["mercados", "farmacias", "online"])
        search, requested = S.search_scripts, []
        S.search_scripts = lambda cfg, cats, items, **k: requested.append((cats, items, cfg["lista"])) or search(cfg, cats, items, **k)
        S.compare_offer("o-cafe-on")
        S.compare_offer("o-protetor")
        self.assertEqual(requested, [(["mercados", "farmacias", "online"], ["Café Pilão Tradicional 500 g"], [{"produto": "Café Pilão Tradicional 500 g"}]),
                                   (["farmacias", "online"], ["Enxaguante bucal Menta"], [{"produto": "Enxaguante bucal Menta"}])],
                         "a oferta online: todas as lojas; a da farmácia: farmácias e online")
        c = self.compared("o-cafe-on")
        self.assertEqual(c["preco"], 20.5, "frete grátis")
        self.assertEqual([p["loja"] for p in c["precos"]], ["Giassi", "Angeloni"])

    def test_nada_achado_ia_desligada_ou_falhando(self):
        S, ha = self.S, self.ha
        self.config(categorias=["mercados"], usar_ia=False)
        S.compare_offer("o-raro")
        self.assertEqual((ha.ai_calls, self.compared("o-raro")["precos"]), ([], []), "IA desligada: só os sites")
        # Sem preço em outras lojas, nenhum aviso
        self.assertEqual(S.SEARCH["avisos"], [])
        self.config(categorias=["mercados"])
        ha.ai_answers("os itens sem preço", Err(500, "boom"))
        S.compare_offer("o-raro")
        self.assertIsNone(S.SEARCH["erro"], "a comparação fica com o que os sites acharam")
        self.assertEqual(S.SEARCH["avisos"], ["Geleia de jabuticaba artesanal 300 g: a IA recusou o pedido. Resposta dela: «boom»."], "a falha da IA é um erro: fica")

    def test_erros(self):
        S = self.S
        self.config(categorias=["mercados"])
        S.compare_offer("o-nao-existe")
        self.assertEqual(S.SEARCH["erro"], S.OFFER_GONE)
        self.assertFalse(S.SEARCH["rodando"])
        self.config(cep="")
        S.compare_offer("o-cafe")
        self.assertEqual(S.SEARCH["erro"], "Salve o CEP em Configurações › Casa antes de buscar.")
        self.config(categorias=["mercados"])
        S.search_scripts = lambda *a, **k: 1 / 0
        S.compare_offer("o-cafe")
        self.assertEqual(S.SEARCH["erro"], "A busca falhou. Tente de novo.")
        self.offers(dict(OFFERS, categorias=["lixo"] + OFFERS["categorias"]))
        self.assertEqual(S.find_offer("o-protetor")[0::2], ("farmacias", "Farmácia Azul"))

    def test_what_is_kept(self):
        """Cada uma gastou a IA: fica um mês, com a oferta ainda nas ofertas; a da que saiu, um dia."""
        S, ago = self.S, lambda days: (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        self.offers({"categorias": [category("mercados", [("merc-a", "A", 1.0)], offers=[offer(f"o-{i}", "merc-a", "Café", 5, 6) for i in range(3)])]})
        S.write_json(S.COMPARISONS, {"o-0": {"em": ago(29)}, "o-1": {"em": ago(31)}, "o-2": {"em": ago(2)}, "saiu": {"em": ago(2)}, "saiu-hoje": {"em": ago(0.5)}, "sem-dia": {}, "torta": 3})
        S.store_comparison("o-2", {"em": ago(0), "precos": []})
        self.assertEqual(list(S.comparisons()), ["o-0", "saiu-hoje", "o-2"])
        S.write_json(S.COMPARISONS, {})
        self.assertEqual(S.comparisons(), {})

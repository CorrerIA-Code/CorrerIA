"""O que a simulação da busca de itens (tests/simulation) achou: a seção «Higiene e Beleza» que tirava o item de higiene, o pet shop e a farmácia nos
itens de mercado, o tipo do item em segundo («Pão Bisnaguinha»), o «<item> de <x>» que ainda é o item, o «Sem Açúcar», o tamanho dos pacotes (Leve
e Pague, Fardo, Pack), o vocabulário que quebrava o associadas, a economia com o preço à parte, o qualificador do tipo («Extrato de tomate») e a
outra medida. Produtos e marcas inventados."""
from support import Scenario, prod
from test_tastes import category

BRANDS = ["Doce Lar", "Flor", "Serra Azul", "Campo Verde", "Sol Nascente", "Brilhex", "Vaca Feliz"]
WAYS = ["tradicional", "especial", "premium", "classico", "suave", "intenso", "natural", "caseiro", "pratico", "economico"]


def seed(S):
    """Um vocabulário de lojas (mais de 200 nomes): os tipos que abrem os nomes e as variedades conhecidas."""
    names = []
    for kind in ("Pão", "Lenço", "Desinfetante", "Limpador", "Arroz", "Ração", "Leite", "Extrato", "Própolis", "Açúcar",
                 "Biscoito", "Sabonete", "Café", "Feijão", "Óleo", "Detergente", "Esponja", "Vinagre", "Molho", "Queijo"):
        names += [f"{kind} {j} {BRANDS[i % len(BRANDS)]}" for i, j in enumerate(WAYS)]
    for variety in ("Macarrão Instantâneo", "Macarrão Espaguete", "Pão Bisnaguinha", "Extrato de Tomate"):
        names += [f"{variety} {j} {BRANDS[i % len(BRANDS)]}" for i, j in enumerate(WAYS[:6])]
    S.learn_names(names, BRANDS)
    S.write_vocab()


class Size(Scenario):
    def test_leve_e_pague(self):
        t = self.S.name_size
        self.assertEqual(t("Abacate Doce Lar 1kg Leve 3 Pague 2"), (3.0, "kg"), "vêm 3 de 1 kg")
        self.assertEqual(t("Sabonete Flor Envoltório 510g Leve 6 Pague 5 Unidades"), (0.51, "kg"), "510 g já são os 6")
        self.assertEqual(t("Creme Dental Flor Caixa 70g Cada Leve 6 Pague 5 Unidades"), (0.42, "kg"), "com cada: 6 de 70 g")
        self.assertEqual(t("Escova Dental Flor Leve 3 Pague 2 Unidades"), (3.0, "un"))
        self.assertEqual(t("Cabide Doce Lar Leve 6 Pague 5 Conjunto 6 Unidades"), (6.0, "un"), "as unidades já são o total")
        self.assertEqual(t("Cereal Sol Nascente Caixa Leve 770g Pague 620g"), (0.77, "kg"))
        self.assertEqual(t("Papel Higiênico Flor com 24 Rolos 30 Metros Leve 24 Pague 21"), (720.0, "m"), "não conta duas vezes")

    def test_fardo_e_pack(self):
        t = self.S.name_size
        self.assertEqual(t("Achocolatado Líquido Vaca Feliz Fardo 27 Unidades 200ml"), (5.4, "L"))
        self.assertEqual(t("Água Serra Azul Pack 6 Unidades 1,5L"), (9.0, "L"))
        self.assertEqual(t("Macarrão Instantâneo Sol Nascente Pacote 510g 6 Unidades"), (0.51, "kg"), "o peso do pacote é o total")
        self.assertEqual(t("Papel Higiênico Flor 30m Pack 12 Unidades"), (360.0, "m"))
        self.assertEqual(t("Papel Higiênico Flor 12x30m"), (360.0, "m"))
        self.assertEqual(t("Lenço Umedecido Flor 50 Unidades c/ 3"), (150.0, "un"))
        self.assertEqual(t("Lenço Umedecido Flor 3x50 Unidades"), (150.0, "un"))
        self.assertEqual(t("Lenço Umedecido Flor 50 Unidades Pack 3 Unidades"), (150.0, "un"))
        self.assertEqual(t("Lenço Umedecido Flor Fardo 3 Unidades 50 Unidades"), (150.0, "un"))

    def test_os_rolos_de_papel(self):
        t = self.S.name_size
        for name, meters in (("30m 4 Rolos", 120), ("30m 12 Rolos", 360), ("4 Rolos 30m", 120), ("12 rolos de 30 metros", 360), ("com 12 rolos 30m", 360),
                             ("30m c/ 12", 360), ("30m x 10cm 12 Rolos", 360), ("30m 1 Rolo", 30), ("Rolo 30m", 30), ("30m 12 Rolos Leve 12 Pague 11", 360),
                             ("Leve 12 Pague 11 Rolos 30m", 360), ("Pague 11 Rolos Leve 12 Rolos 30m", 360), ("12x30m 12 Rolos", 360)):
            self.assertEqual(t(f"Papel Higiênico Flor {name}"), (meters, "m"), name)
        self.assertEqual(t("Barbante Flor 2 Rolos 600g"), (0.6, "kg"), "só o metro é de cada rolo")
        self.assertIsNone(t("Saco de Lixo Flor 2 Rolos 50 L"), "os 50 litros são o que cabe, e quantos vêm o nome não diz")

    def test_o_kit_de_um_tamanho_pequeno(self):
        S = self.S
        self.assertEqual(S.qty_ok(0.0035), 0.0035, "3,5 g não vira zero")
        self.assertIsNone(S.qty_ok("x"))
        ent = {"base": {"quantidade": 0.0035, "unidade": "kg"}, "precos": {"merc-a": 14.84, "merc-b": 15.58, "merc-c": 178.08},
               "tamanhos": [{"rede": "merc-a", "quantidade": 0.007, "preco": 28.0}]}
        self.assertEqual(S.unusual(ent), {"merc-c": "kit"})


class Matching(Scenario):
    def test_o_cosmetico_pelo_nome_e_nao_pela_secao(self):
        S = self.S
        name = "Enxaguante Bucal Flor Menta 500ml"
        text = name + " Flor /Higiene e Beleza/Higiene Bucal/ /Higiene e Beleza/"
        self.assertEqual(S.home_list("Enxaguante bucal", [text], names=[name]), [True], "«beleza» é da seção, não do produto")
        self.assertEqual(S.home_list("Leite", ["Leite Hidratante Corporal Flor 200 ml Flor"], names=["Leite Hidratante Corporal Flor 200 ml"]), [False])
        self.assertEqual(S.home_list("Batom", ["Batom Flor Hidratante Rosa 3,6g"]), [True], "o batom é de beleza")

    def test_sem_e_zero(self):
        S = self.S
        self.assertEqual(S.home_list("Açúcar", ["Açúcar Refinado Doce Lar 1 kg", "Maracujá Flor Sem Açúcar 100 ml"]), [True, False])
        self.assertEqual(S.home_list("Leite sem lactose", ["Leite Zero Lactose Vaca Feliz 1 L"]), [True], "o item também nega")
        self.assertEqual(S.home_list("Chocolate", ["Chocolate Zero Açúcar Doce Lar 80 g"]), [True])

    def test_item_de_x_ainda_e_o_item(self):
        S = self.S
        ts = ["Macarrão de Sêmola Espaguete Sol Nascente 500g", "Macarrão de Sêmola com Ovos Espaguete Doce Lar 500g",
              "Macarrão Espaguete Campo Verde 500g", "Macarrão Espaguete Serra Azul 500g"]
        self.assertEqual(S.home_list("Macarrão espaguete", ts), [True] * 4)
        vs = ["Vinagre de Álcool Flor 750ml", "Vinagre Branco Doce Lar 750ml", "Vinagre Tinto Serra Azul 750ml", "Vinagre de Álcool Flor 2l"]
        self.assertEqual(S.home_list("Vinagre", vs), [True] * 4)
        self.assertEqual(S.home_list("Arroz", ["Arroz Branco Doce Lar 1 kg", "Arroz Parboilizado Flor 1 kg", "Sabonete de Arroz Flor 90 g"]),
                         [True, True, False], "«<x> de <item>» é outro produto")

    def test_o_tipo_em_segundo(self):
        S = self.S
        seed(S)
        self.assertTrue(S._family("pao", "bisnaguinha", ()), "os nomes vistos dizem «Pão Bisnaguinha»")
        self.assertFalse(S._family("lenco", "desinfetante", ()), "e não «Lenço desinfetante»")
        self.assertTrue(S._family("limpador", "desengordurante", ["limpeza", "desengordurantes"]), "pela seção da loja")
        self.assertEqual(S.home_list("Bisnaguinha", ["Pão Bisnaguinha Doce Lar 300 g"]), [True])
        self.assertEqual(S.home_list("Desinfetante", ["Lenço Desinfetante Flor 20 un"]), [False])
        self.assertEqual(S.home_list("Desinfetante", ["Lenço Desinfetante Flor 20 un"], monday=True), [True], "a busca direta confere")
        self.assertFalse(S.kind_in_front("Desinfetante", {"nome": "Lenço Desinfetante Flor 20 un"}))
        self.assertTrue(S.kind_in_front("Desinfetante", {"nome": "Desinfetante Pinho Brilhex 1 L"}))

    def test_o_vocabulario_novo_nao_quebra_o_associadas(self):
        S = self.S
        seed(S)
        S.stats_vocab()
        S.linked("leite")
        S.learn_names([f"Quelbina Zorvex {j} Flor" for j in WAYS[:3]])
        self.assertIsInstance(S.linked("quelbina"), set, "as contas são refeitas com os nomes novos")
        self.assertEqual(S.vocab()["assoc"].keys() - {"quelbina"}, set(), "as associações de antes saíram")


class LooseSearch(Scenario):
    def test_o_qualificador_do_tipo(self):
        S = self.S
        seed(S)
        self.assertEqual(S.core_kind("Extrato de tomate"), "Extrato de tomate")
        self.assertEqual(S.qualifier("Extrato de tomate Doce Lar"), ("extrato", "tomate"))
        self.assertIsNone(S.qualifier("Macarrão espaguete"))
        self.assertEqual(S.relaxed_terms("Extrato de tomate"), [("Extrato", [])], "a primeira palavra, conferida pelo casa_solto")
        ok = S.home_loose("Extrato", ["Extrato de Própolis Verde Flor 30ml", "Extrato de Tomate Doce Lar 300g", "Extrato Flor 300 g"],
                          item="Extrato de tomate")
        self.assertEqual(ok, [False, True, True], "«Extrato de Própolis» é outro produto")

    def test_outra_variedade_conhecida(self):
        S = self.S
        seed(S)
        ok = S.home_loose("Macarrão", ["Macarrão Instantâneo Flor 85g", "Macarrão Doce Lar 500g"], item="Macarrão espaguete")
        self.assertEqual(ok, [False, True])
        self.assertEqual(S.home_loose("Leite", ["Leite UHT Integral Flor 1L"], item="Leite LV"), [True], "a variedade escrita de outro jeito")


class Sections(Scenario):
    def test_a_categoria_do_item(self):
        S = self.S
        self.assertEqual(S.item_category("Arroz", {"arroz": "farmacias"}, {"mercados": {"a"}}), "farmacias", "o setor escolhido")
        self.assertEqual(S.item_category("Arroz", {}, {"mercados": {"a", "b"}, "petshops": {"c"}}), "mercados")
        self.assertEqual(S.item_category("Arroz", {}, {"mercados": {"a"}, "farmacias": {"c"}}), "mercados", "no empate, mercados")
        self.assertEqual(S.item_category("Ração", {}, {"mercados": {"a"}}, ["pet/caes/racao", "pet/gatos", "mercearia"]), "petshops")
        self.assertEqual(S.item_category("Própolis", {}, {"mercados": {"a"}}, ["saude/propolis"]), "farmacias")
        self.assertIsNone(S.item_category("Arroz", {}, {}))

    def test_secao_de_bicho_e_de_saude(self):
        S = self.S
        self.assertTrue(S.outside_section("gatos/alimentacao/racao umida", "mercados", "petshops"))
        self.assertFalse(S.outside_section("gatos/alimentacao/racao umida", "petshops", "petshops"))
        self.assertTrue(S.outside_section("saudaveis/ghee", "mercados", "farmacias"))
        self.assertFalse(S.outside_section("saudaveis/granola", "mercados", "mercados"), "a seção de saúde do próprio mercado fica")
        self.assertFalse(S.outside_section("mercearia/arroz", None, "mercados"), "sem a categoria do item, nada sai")
        cand = [{"nome": "Ração Gatos Flor", "secao": "pet/gatos", "ean": "1"}, {"nome": "Arroz Doce Lar", "secao": "mercearia/arroz"}]
        self.assertEqual([c["nome"] for c in S.without_outside_section("Arroz", cand, set(), "mercados", "mercados")], ["Arroz Doce Lar"])
        self.assertEqual(len(S.without_outside_section("Arroz", cand, {"1"}, "mercados", "mercados")), 2, "o do código de barras fica")

    def test_na_busca_direta(self):
        S = self.S
        seed(S)
        self.stores.catalog["giassi"] = [prod("Arroz Integral Doce Lar 1 kg", 6.9, "Mercearia/Arroz"),
                                         prod("Desinfetante Pinho Brilhex 1 L", 8.9, "Limpeza/Desinfetantes"),
                                         prod("Pão Bisnaguinha Doce Lar 300 g", 9.9, "Padaria/Pães")]
        self.stores.catalog["angeloni"] = [prod("Ração Gatos Flor Atum e Arroz Integral 1 kg", 19.9, "Pet/Gatos/Ração"),
                                           prod("Lenço Desinfetante Flor 20 un", 12.9, "Limpeza/Lenços"),
                                           prod("Pão Bisnaguinha Serra Azul 300 g", 10.5, "Padaria/Pães")]
        items = ["Arroz integral", "Desinfetante", "Bisnaguinha"]
        cfg = self.config(lista=[{"produto": i} for i in items])
        did_find = {}
        for _, partial in S.direct_search(cfg, items, relax=True):
            for name, ent in partial.items():
                did_find[name] = sorted(ent["precos"])
        self.assertEqual(did_find["Arroz integral"], ["merc-giassi"], "a ração do corredor de pet não é o arroz")
        self.assertEqual(did_find["Desinfetante"], ["merc-giassi"], "o lenço não é o desinfetante: outra loja tem o tipo na frente")
        self.assertEqual(did_find["Bisnaguinha"], ["merc-angeloni", "merc-giassi"], "as duas lojas escrevem «Pão Bisnaguinha»")


class Economia(Scenario):
    def test_o_preco_a_parte_fica_fora(self):
        S = self.S
        of = {"categorias": [category("mercados", [("merc-a", "Mercado A", 1.0), ("merc-b", "Mercado B", 1.5), ("merc-c", "Mercado C", 2.0)])],
              "lista": [{"produto": "Café", "precos": {"merc-a": 18.0, "merc-b": 19.5, "merc-c": 220.0}, "a_parte": {"merc-c": "kit"}}]}
        items, _ = S.list_data({"lista": [{"produto": "Café"}]}, of)
        self.assertEqual(items[0]["economia"], 1.5, "a caixa de Mercado C não conta")
        self.assertEqual(items[0]["mais_barato"]["loja"], "Mercado A")
        self.assertEqual([p.get("a_parte") for p in items[0]["precos"]], [None, None, "kit"])

    def test_outra_medida_e_outro_produto(self):
        S = self.S
        liter = {"Leite sem lactose": {"precos": {"merc-a": 5.38}, "base": {"quantidade": 1.0, "unidade": "L"}, "tamanhos": []}}
        po = {"Leite sem lactose": {"precos": {"farm-b": 29.49}, "base": {"quantidade": 0.26, "unidade": "kg"}, "tamanhos": []}}
        ent = S.merge_categories([liter, po])["Leite sem lactose"]
        self.assertEqual(sorted(ent["precos"]), ["merc-a"], "o leite em pó, em quilo, não entra no item de litro")


def seed_shapes(S):
    """O vocabulário com as formas de vender cada tipo: o tipo sozinho, "para <uso>" e "de|em <x>"."""
    seed(S)
    names = []
    for sentence, times in (("Shampoo", 10), ("Shampoo para Cães", 4), ("Coleira", 3), ("Coleira para Cães", 10), ("Sal", 10),
                         ("Sal de Banho", 4), ("Farinha", 3), ("Farinha de Trigo", 10), ("Abacaxi Pérola", 6), ("Abacaxi em Rodelas", 6),
                         ("Escova de Cabelo", 4), ("Escova Dental", 4), ("Caldo de Galinha", 4), ("Caldo de Carne", 4), ("Tábua de Corte", 4),
                         ("Leite UHT Integral", 6), ("Leite Integral", 6)):
        names += [f"{sentence} {WAYS[i % len(WAYS)]} {BRANDS[i % len(BRANDS)]}" for i in range(times)]
    S.learn_names(names, BRANDS)
    S.write_vocab()


class Traps(Scenario):
    """As armadilhas que a simulação ainda achava."""

    def test_o_item_depois_de_outra_palavra(self):
        S = self.S
        seed_shapes(S)
        self.assertEqual(S.home_list("Cenoura", ["Bolo de Cenoura Flor 300 g"]), [False], "sozinho na loja: ainda é outro produto")
        self.assertEqual(S.home_list("Chocolate ao leite", ["Leite com Chocolate Vaca Feliz 1 L"]), [False])
        self.assertEqual(S.home_list("Álcool", ["Cerveja sem Álcool Serra Azul 350 ml"]), [False])
        self.assertEqual(S.home_list("Bolo", ["Forma para Bolo Brilhex", "Bolo Doce Lar 300 g"]), [False, True])
        self.assertEqual(S.home_list("Frango", ["Filé de Peito de Frango Campo Verde 1 kg"]), [True], "o corte ainda é o frango")
        self.assertEqual(S.home_list("Atum", ["Lata de Atum Sol Nascente 170 g"]), [True], "a embalagem também")
        pp = S.norm("Detergente em Pó para Lava-Louças Brilhex 1 kg").split()
        self.assertEqual(S._compound(" lava loucas em po ", "lava", pp), ("", ""), "«em pó para lava-louças»: a forma antes do item")
        self.assertEqual(S._compound(" bolo ", "bolo", S.norm("Forma para Bolo Brilhex").split()), ("", "forma de bolo"))

    def test_a_palavra_derivada_e_o_hifen(self):
        S = self.S
        seed_shapes(S)
        self.assertEqual(S.home_list("Café", ["Cafeteira Elétrica Brilhex", "Café Tradicional Flor 500 g"]), [False, True])
        self.assertEqual(S.home_list("Iogurte", ["Iogurteira Brilhex"]), [False])
        self.assertEqual(S.home_list("Pimentão", ["Pimenta Calabresa Flor 50 g"]), [False])
        self.assertEqual(S.home_list("Biscoito", ["Biscoitos Sortidos Doce Lar 400 g"]), [True], "o plural é o item")
        self.assertEqual(S.home_list("Alho", ["Alho-Poró Doce Lar 200 g", "Alho Roxo Flor 200 g"]), [False, True])
        self.assertEqual(S.home_list("Guardanapo", ["Porta-Guardanapo Brilhex"]), [False])
        self.assertEqual(S.home_list("Lava louças", ["Lava-Louças Brilhex 500 ml"]), [True], "o hífen que o item também tem")
        self.assertEqual(S.home_loose("Pó lava louças", ["Detergente em Pó Lava-Louças Brilhex 1 kg"]), [True], "o tipo é a forma: o resto vem depois")
        self.assertEqual(S.home_list("Gel", ["Álcool em Gel Brilhex 500 g"]), [False], "a forma sozinha no item")
        S.learn_names([f"Refrigerante {j} Flor 2 L" for j in WAYS], BRANDS + ["Sol-Lua"])
        self.assertEqual(S.home_list("Sol", ["Sol-Lua Refrigerante 2 L"]), [True], "a marca com hífen")

    def test_para_outro_uso(self):
        S = self.S
        seed_shapes(S)
        self.assertEqual(S.home_list("Shampoo", ["Shampoo para Cães Flor 500 ml"]), [False])
        self.assertEqual(S.home_list("Coleira", ["Coleira para Cães Brilhex"]), [True], "o jeito comum de vender a coleira")
        self.assertEqual(S.home_list("Shampoo para cães", ["Shampoo para Cães Flor 500 ml"]), [True], "o item diz o uso")
        self.assertEqual(S.home_list("Sabão em pó", ["Sabão em Pó para Roupas Brilhex 1 kg"]), [True], "roupas não é outro uso")

    def test_de_x_no_item_de_uma_palavra(self):
        S = self.S
        seed_shapes(S)
        self.assertEqual(S.home_list("Sal", ["Sal de Banho Flor 500 g"]), [False], "a forma que os nomes vistos conhecem, em minoria")
        self.assertEqual(S.home_list("Farinha", ["Farinha de Trigo Doce Lar 1 kg"]), [True], "o jeito comum de vender a farinha")
        self.assertEqual(S.home_list("Vinagre", ["Vinagre de Maçã Flor 500 ml"]), [True], "a forma que os nomes vistos não conhecem")
        self.assertEqual(S.home_list("Café", ["Café em Pó Flor 500 g"]), [True], "a forma do produto")
        self.assertEqual(S.home_list("Abacaxi", ["Abacaxi em Rodelas Flor 400 g"]), [True], "o empate: só a busca direta decide")
        self.assertTrue(S.over_qualified("Abacaxi", {"nome": "Abacaxi em Rodelas Flor 400 g"}))
        self.assertFalse(S.over_qualified("Abacaxi", {"nome": "Abacaxi Pérola Doce Lar 1 un"}))

    def test_o_empate_sai_quando_outra_loja_tem_o_tipo_sozinho(self):
        S = self.S
        seed_shapes(S)
        self.stores.catalog["giassi"] = [prod("Abacaxi Pérola Doce Lar 1 un", 7.9, "Hortifruti/Frutas")]
        self.stores.catalog["angeloni"] = [prod("Abacaxi em Rodelas Flor 400 g", 6.5, "Mercearia/Conservas")]
        cfg = self.config(lista=[{"produto": "Abacaxi"}])
        did_find = {name: sorted(ent["precos"]) for _, partial in S.direct_search(cfg, ["Abacaxi"]) for name, ent in partial.items()}
        self.assertEqual(did_find["Abacaxi"], ["merc-giassi"])
        self.assertEqual(S.SIMPLE_FOUND.get("abacaxi"), True, "a Shopee, logo depois, sabe")
        S.write_secrets({"shopee": {"app_id": "1", "secret": "s"}})
        self.stores.route_list["/shopee"] = lambda p: {"data": {"productOfferV2": {"nodes": [
            {"productName": "Abacaxi em Rodelas Flor 400 g", "priceMin": "6.10", "ratingStar": "4.9", "productLink": "https://shopee.com.br/calda"}]}}}
        cfg = self.config(categorias=["online"], lista=[{"produto": "Abacaxi"}], online={"marketplaces": ["shopee"]})
        self.assertEqual(S.search_shopee(cfg, ["Abacaxi"]), [], "a Shopee não põe a calda no lugar do abacaxi")
        S.SIMPLE_FOUND.clear()
        ((_, partial),) = S.search_shopee(cfg, ["Abacaxi"])
        self.assertIn("Abacaxi", partial, "sem a busca direta, fica")

    def test_outro_especifico_na_busca_solta(self):
        S = self.S
        seed_shapes(S)
        self.assertEqual(S.home_loose("Escova", ["Escova Dental Flor"], item="Escova de cabelo"), [False])
        self.assertEqual(S.home_loose("Escova", ["Escova Dental Flor"], item="Escova de dentes"), [True], "a mesma raiz")
        self.assertEqual(S.home_loose("Caldo", ["Caldo de Carne Doce Lar 57 g"], item="Caldo de galinha"), [False])
        self.assertEqual(S.home_loose("Tábua", ["Tábua de Corte Brilhex"], item="Tábua de carne"), [True],
                         "a forma do item que os nomes vistos não conhecem: a loja escreve de outro jeito")

    def test_outra_variedade_mesmo_com_a_do_item(self):
        S = self.S
        seed_shapes(S)
        ts = ["Macarrão Instantâneo Espaguete Flor 500 g", "Macarrão de Sêmola Espaguete Doce Lar 500 g"]
        self.assertEqual(S.home_list("Macarrão espaguete", ts), [False, True], "o instantâneo é outro produto")
        self.assertEqual(S.home_list("Leite integral", ["Leite UHT Integral Vaca Feliz 1 L"]), [True], "o UHT anda com o integral")

"""Busca direta nas lojas VTEX (Giassi, Angeloni…) contra lojas falsas: preço por peso, seção da loja, similares,
"ou", código de barras, nome corrigido e o produto pelo código."""
import unittest

from support import CEP, VOCAB_NAMES, FakeStores, ean13, clean, prod, server

POULTRY, BOV = "Açougue/Aves", "Açougue/Bovinos"
EAN_DRUMSTICK = ean13("789000000001")


def giassi_catalog():
    return [
        prod("Coxinha da Asa de Frango Resfriada Kg", 21.90, POULTRY, "kg", 1, EAN_DRUMSTICK),
        prod("Coxinha da Asa Congelada Sadia 1kg", 24.90, POULTRY),
        prod("Asa de Frango Congelada Kg", 15.90, POULTRY, "kg", 1),
        prod("Asinha de Frango Temperada Kg", 18.50, POULTRY, "kg", 1),
        prod("Sobrecoxa de Frango Resfriada Kg", 12.48, POULTRY, "kg", 1),
        prod("Filé de Peito de Frango Kg", 26.90, POULTRY, "kg", 1),
        prod("Frango Inteiro Congelado Kg", 10.99, POULTRY, "kg", 1),
        prod("Linguiça Toscana Kg", 9.90, "Açougue", "kg", 1),
        prod("Carne Moída Bovina de Primeira Kg", 39.90, BOV, "kg", 1),
        prod("Acém Moído Bovino Kg", 32.90, BOV, "kg", 1),
        prod("Almôndega de Carne Moída Bovina Congelada 500g", 15.90, "Congelados/Pratos Prontos"),
        prod("Hambúrguer Texas Burger Carne Bovina 672g", 19.90, "Congelados/Hambúrguer"),
        prod("Sobrecoxa de Frango Member's Mark Congelada 2,3kg", 14.98, POULTRY, "kg", 2.3),
        prod("Kit Churrasco Picanha + Linguiça", 89.90, BOV),
        prod("Leite Integral Tirol 1L", 4.89, "Laticínios/Leites", src=5.49),
        prod("Leite Integral Itambé 1L", 4.59, "Laticínios/Leites", stock=0),
    ]


class Base(unittest.TestCase):
    def setUp(self):
        self.stores = FakeStores().__enter__()
        self.stores.catalog["giassi"] = giassi_catalog()
        self.stores.catalog["angeloni"] = [dict(p, categories=[], link=p["link"].replace("/p", "-ang/p"))
                                           for p in giassi_catalog() if "Moíd" in p["productName"]]
        self.S, self.folder, self.log = server(self.stores.env())

    def tearDown(self):
        self.stores.__exit__()
        clean(self.folder)

    def search(self, *items, cfg=None):
        cfg = cfg or {"cep": CEP, "categorias": ["mercados"], "lista": [i if isinstance(i, dict) else {"produto": i} for i in items]}
        out = {}
        for cat, partial in self.S.direct_search(cfg):
            for prod_name, ent in partial.items():
                out[prod_name] = ent
        return out


class VtexSearch(Base):
    def test_produto_por_peso_e_bandeja(self):
        res = {c["nome"]: c for c in self.S.search_vtex("giassi", "sobrecoxa", "v2.giassi")}
        mm = res["Sobrecoxa de Frango Member's Mark Congelada 2,3kg"]
        self.assertEqual(mm["preco"], 34.45, "preço do kg × peso da bandeja")
        self.assertEqual(mm["tam"], (2.3, "kg"))
        self.assertEqual(res["Sobrecoxa de Frango Resfriada Kg"]["tam"], (1, "kg"), "vendido por kg: 1 kg")

    def test_a_embalagem_de_peso_quebrado(self):
        # 125 g a R$ 80,00/kg custam R$ 10,00: o 0,125 arredondado para 0,12 dava R$ 9,60 e 120 g
        self.stores.catalog["giassi"] = [prod("Queijo Brie Vale Verde 125g", 80.0, "Frios/Queijos", "kg", 0.125, src=88.0)]
        c = self.S.search_vtex("giassi", "queijo brie", None)[0]
        self.assertEqual((c["preco"], c["de"], c["tam"]), (10.0, 11.0, (0.125, "kg")))

    def test_kit_sem_estoque_e_promocao(self):
        res = {c["nome"]: c for c in self.S.search_vtex("giassi", "leite", "v2.giassi")}
        self.assertNotIn("Leite Integral Itambé 1L", res, "sem estoque fica de fora")
        self.assertEqual(res["Leite Integral Tirol 1L"]["de"], 5.49)
        kit = self.S.search_vtex("giassi", "picanha", "v2.giassi")
        self.assertEqual(kit, [], "kit com + não é o produto")

    def test_secao_ean_e_link(self):
        c = self.S.search_vtex("giassi", "coxinha", "v2.giassi")[0]
        self.assertEqual(c["secao"], "acougue/aves")
        self.assertEqual(c["secao_nome"], "Aves")
        self.assertEqual(c["ean"], EAN_DRUMSTICK)
        self.assertTrue(c["link"].startswith("https://www.giassi.com.br/"))
        self.assertIn("regionId=v2.giassi", self.stores.requests_of("product_search")[-1][1])

    def test_o_preco_e_o_da_propria_loja(self):
        """Na página do mercado que também vende de outras lojas, o arroz de R$ 3,00 do outro vendedor saía como se fosse do Giassi."""
        S = self.S
        of, short = lambda p, n=9: {"Price": p, "ListPrice": p, "AvailableQuantity": n}, []

        def price(*sellers, region="v2.giassi"):
            p = prod("Arroz Branco Serra Azul 5kg", 1.0, "Mercearia/Arroz")
            p["items"][0]["sellers"] = [dict(v, commertialOffer=o) for v, o in sellers]
            self.stores.catalog["giassi"] = [p]
            r = S.search_vtex("giassi", "arroz", region)
            short[:] = [x["curto"] for x in r]
            return r[0]["preco"] if r else None
        outside, home = {"sellerId": "zz", "sellerName": "Loja da Ana"}, {"sellerId": "1", "sellerName": "Principal"}
        self.assertEqual(price((home, of(27.9)), (outside, of(3.0))), 27.9)
        self.assertIsNone(price((home, of(27.9, 0)), (outside, of(3.0))), "sem estoque no mercado: ele não tem")
        S.direct_region("giassi", CEP)  # o vendedor que atende o CEP é dele, com o código que for
        self.stores.regions["giassi"] = "loja77"
        S._regions.clear()
        S.direct_region("giassi", CEP)
        self.assertEqual(price(({"sellerId": "loja77", "sellerName": "Filial 77"}, of(26.5)), (outside, of(3.0))), 26.5)
        self.assertEqual(price((home, of(22.0)), ({"sellerId": "loja77", "sellerName": "Filial 77"}, of(26.5))), 26.5, "o preço da loja do CEP vale mais que o geral")
        S._sellers["v2.giassi"] = ["loja77", "loja78"]
        self.assertEqual(price((home, of(22.0, 0)), ({"sellerId": "loja78", "sellerName": "loja78"}, of(26.9)), (outside, of(3.0))), 26.9, "outra loja que atende o CEP")
        self.assertNotIn("vendido por", short[0], "código não é nome")
        self.assertEqual(price(({"sellerId": "x9", "sellerName": "Giassi Centro"}, of(25.0)), (outside, of(3.0)), region=None), 25.0, "pelo nome")
        # sem saber quem é a loja: o que o site mostra; sem isso, o mais barato
        self.assertEqual(price(({"sellerId": "a1"}, of(20.0)), ({"sellerId": "b2", "sellerDefault": True}, of(22.0)), region=None), 22.0)
        self.assertEqual(price(({"sellerId": "a1"}, of(20.0)), ({"sellerId": "b2"}, of(22.0)), region=None), 20.0)
        self.assertEqual((price((outside, of(23.0)), region=None), short), (23.0, ["Arroz 5 kg, vendido por Loja da Ana"]), "só o outro vende: diz quem é")
        self.assertIsNone(price(), "sem vendedor nenhum")

    def test_o_preco_de_enfeite_nao_e_preco(self):
        """O azeite a R$ 0,05 numa loja virava o mais barato, e o de R$ 39,90 é que ficava à parte, como kit."""
        self.stores.catalog["giassi"] = [prod("Azeite Serra Azul 500ml", 39.9, "Mercearia/Azeites"), prod("Azeite Serra Azul Extra Virgem 500ml", 0.05, "Mercearia/Azeites")]
        self.stores.catalog["angeloni"] = [prod("Azeite Serra Azul 500ml", 0.05, "Mercearia/Azeites")]
        r = self.search("Azeite 500 ml")["Azeite 500 ml"]
        self.assertEqual({k: (v["preco"] if isinstance(v, dict) else v) for k, v in r["precos"].items()}, {"merc-giassi": 39.9})
        S = self.S
        _cat, partial = S.normalize("mercados", {"lojas": [], "ofertas": [], "cupons": [], "lista": [{"produto": "Azeite 500 ml", "base": {"quantidade": 0.5, "unidade": "L"},
            "precos": [{"rede": "Giassi", "preco": 0.01}, {"rede": "Angeloni", "preco": 41.0}]}]}, {"cep": CEP, "lista": [{"produto": "Azeite 500 ml"}]})
        self.assertEqual(list(partial["Azeite 500 ml"]["precos"].values()), [41.0], "o da IA também")

    def test_aprende_os_nomes(self):
        self.S.search_vtex("giassi", "frango", None)
        self.assertIn("frango inteiro congelado kg", self.S.vocab()["set"])

    def test_regiao_da_loja_do_cep(self):
        S = self.S
        self.assertEqual(S.direct_region("giassi", CEP), ("v2.giassi", ""), "código 'giassi01' não é nome de loja")
        self.stores.regions.pop("angeloni")
        self.assertEqual(S.direct_region("angeloni", CEP), (None, ""))
        n = len(self.stores.requests_of("regions"))
        S.direct_region("giassi", CEP)
        self.assertEqual(len(self.stores.requests_of("regions")), n, "guardada por 6 horas")

    def test_secao_vtex_e_mesma_secao(self):
        S = self.S
        self.assertEqual(S.vtex_section({"categories": ["/Açougue/", "/Açougue/Aves/Frango/"]}), ("acougue/aves/frango", "Frango"))
        self.assertEqual(S.vtex_section({"categories": []}), ("", ""))
        self.assertTrue(S.same_section("acougue", "acougue/aves"))
        self.assertTrue(S.same_section("acougue/aves", "acougue/aves"))
        self.assertFalse(S.same_section("acougue/aves", "acougue/bovinos"))
        self.assertFalse(S.same_section("acougue/ave", "acougue/aves"), "prefixo de texto não é seção de dentro")


class Section(Base):
    def test_almondega_de_outra_secao_sai(self):
        r = self.search("Carne moída bovina de primeira")["Carne moída bovina de primeira"]
        price_values = {k: (v["preco"] if isinstance(v, dict) else v) for k, v in r["precos"].items()}
        self.assertEqual(price_values["merc-giassi"], 39.90)
        self.assertTrue(any("outra seção" in m and "Almôndega" in m for m in self.log), self.log)
        self.assertEqual(self.S.matched()["carne moida bovina de primeira"]["secoes"], {"giassi": ["acougue/bovinos"]})

    def test_secao_aprendida_filtra_o_parecido(self):
        S = self.S
        S.store_matched("Coxinha da asa", [], "giassi", ["acougue/aves"])
        cand = [{"nome": "Coxinha da Asa de Frango", "secao": "acougue/aves", "ean": ""},
                {"nome": "Coxinha de Frango Salgadinho", "secao": "congelados/salgados", "ean": ""},
                {"nome": "Coxinha sem seção", "secao": "", "ean": ""}]
        stays, firm = S.filter_section("Coxinha da asa", "giassi", cand, set())
        self.assertEqual([c["nome"] for c in stays], ["Coxinha da Asa de Frango", "Coxinha sem seção"])
        self.assertEqual([c["nome"] for c in firm], ["Coxinha da Asa de Frango"])

    def test_sem_secao_conhecida_nao_filtra(self):
        cand = [{"nome": "Coxinha de Frango", "secao": "x/y", "ean": ""}]
        stays, _ = self.S.filter_section("Coxinha da asa", "giassi", cand, set())
        self.assertEqual(stays, cand)

    def test_secao_afim(self):
        S = self.S
        self.assertTrue(S.related_section("Carne moída bovina", "acougue/bovinos"))
        self.assertTrue(S.related_section("Carne moída", "acougue/carnes"))
        self.assertFalse(S.related_section("Carne moída", "congelados/pratos prontos"))
        self.assertTrue(S.related_section("Arroz ou feijão", "mercearia/feijao"), "vale para qualquer lado do 'ou'")


class Similars(Base):
    def test_os_da_mesma_secao(self):
        r = self.search({"produto": "Coxinha da asa", "similares": True})["Coxinha da asa"]
        names = [s["nome"] for s in r["similares"]]
        # Todos os da seção na mesma medida, do mais barato por kg (a página marca os mais em conta): frango inteiro 10,99, sobrecoxa 12,48, a
        # bandeja de 2,3 kg 14,98 (R$ 34,45), a asa 15,90 e os mais caros, até 6
        self.assertEqual(names, ["Frango Inteiro Congelado Kg", "Sobrecoxa de Frango Resfriada Kg", "Sobrecoxa de Frango Member's Mark Congelada 2,3kg",
                                 "Asa de Frango Congelada Kg", "Asinha de Frango Temperada Kg", "Filé de Peito de Frango Kg"])
        self.assertEqual(r["similares"][2]["preco"], 34.45)
        self.assertTrue(all(s["rede"] == "merc-giassi" and s["unidade"] == "kg" for s in r["similares"]))
        self.assertNotIn("Linguiça Toscana Kg", names, "seção de um nível acima (Açougue) não entra")
        self.assertTrue(self.stores.requests_of("category-1/acougue/category-2/aves"), "busca pela seção (facetas)")

    def test_sem_pedir_nao_busca_similares(self):
        r = self.search("Coxinha da asa")["Coxinha da asa"]
        self.assertNotIn("similares", r)
        self.assertFalse(self.stores.requests_of("category-1/"))

    def test_secao_de_um_nivel_nao_da_similar(self):
        S = self.S
        cand = [{"nome": "Linguiça", "secao": "acougue", "secao_nome": "Açougue", "tam": (1, "kg"), "preco": 9.9, "link": "x"}]
        self.assertEqual(S.vtex_similar("giassi", None, "Linguiça", cand), [])

    def test_sem_facetas_busca_pelo_nome_da_secao(self):
        S = self.S
        # a loja não abre a seção pelo caminho: tenta "Aves" como texto
        cand = [{"nome": "Coxinha", "secao": "acougue/aves", "secao_nome": "Aves", "tam": (1, "kg"), "preco": 30, "link": "c"}]
        self.stores.catalog["giassi"] = [prod("Peito de Aves Kg", 20, POULTRY, "kg", 1)]
        self.stores.pages["/giassi/api/io/_v/api/intelligent-search/product_search/category-1/acougue/category-2/aves/"] = (200, '{"products": []}', "application/json")
        r = S.vtex_similar("giassi", None, "Coxinha", cand)
        self.assertEqual([p["nome"] for p in r], ["Peito de Aves Kg"])


class Alternatives(Base):
    def test_ou_busca_os_dois_lados(self):
        r = self.search("Coxinha da asa ou asinha")["Coxinha da asa ou asinha"]
        price_values = {k: (v["preco"] if isinstance(v, dict) else v) for k, v in r["precos"].items()}
        self.assertEqual(price_values["merc-giassi"], 18.50, "a asinha, mais em conta, ganha")
        term_list = [p[1] for p in self.stores.requests_of("product_search")]
        self.assertTrue(any("query=Coxinha+da+asa&" in t for t in term_list) and any("query=asinha&" in t for t in term_list), term_list)


class Barcode(Base):
    def test_item_achado_so_pelo_codigo(self):
        r = self.search({"produto": "Meu frango favorito", "ean": EAN_DRUMSTICK})
        price_values = {k: (v["preco"] if isinstance(v, dict) else v) for k, v in r["Meu frango favorito"]["precos"].items()}
        self.assertEqual(price_values, {"merc-giassi": 21.90})
        self.assertIn(EAN_DRUMSTICK, self.S.matched()["meu frango favorito"]["eans"])

    def test_produto_pelo_codigo_na_loja(self):
        r = self.S.product_by_ean(EAN_DRUMSTICK, {"cep": CEP, "lista": [{"produto": "Coxinha", "ean": EAN_DRUMSTICK}]})
        self.assertTrue(r["ok"])
        self.assertEqual((r["nome"], r["fonte"], r["preco"]), ("Coxinha da Asa de Frango Resfriada Kg", "Giassi", 21.90))
        self.assertEqual(r["na_lista"], ["Coxinha"])

    def test_produto_pelo_codigo_no_open_food_facts(self):
        self.stores.off["7896004000855"] = {"product_name_pt": "Biscoito Recheado Chocolate", "brands": "Bauducco,Pandurata", "quantity": "140 g"}
        r = self.S.product_by_ean("7896004000855", {"cep": CEP})
        self.assertEqual((r["ok"], r["nome"], r["fonte"]), (True, "Biscoito Recheado Chocolate Bauducco 140 g", "Open Food Facts"))
        ua = self.stores.requests_of("/off/")[-1][2].get("User-Agent", "")
        self.assertIn("EconomIA", ua, "o Open Food Facts pede um User-Agent que identifique o app")
        self.assertNotIn("@", ua, "sem e-mail de ninguém")

    def test_upc_balanca_invalido_e_nao_achado(self):
        S = self.S
        self.assertEqual(S.product_by_ean("036000291452", {})["ean"], "0036000291452", "UPC-A vira EAN-13")
        r = S.product_by_ean(ean13("200012300001"), {})
        self.assertFalse(r["ok"])
        self.assertIn("balança", r["msg"])
        self.assertFalse(S.product_by_ean("7891000100104", {})["ok"])
        r = S.product_by_ean("7891000100103", {"cep": CEP})
        self.assertFalse(r["ok"])
        self.assertEqual(r["ean"], "7891000100103", "código válido não achado: a página guarda o código no item")

    def test_produto_pelo_codigo_no_inventaria_e_open_facts_extras(self):
        S, lj = self.S, self.stores
        # Consulta no InventarIA conectado (aproveita cache local + SI5 Global)
        lj.route_list["/inv/api/integracao/ean/7896004000855"] = lambda p: {
            "ok": True, "ean": "7896004000855", "nome": "Sabonete Liquido Exemplo 250 ml", "fonte": "SI5 Global"
        }
        orig_int = S._integration_of
        try:
            S._integration_of = lambda app: {"url": lj.base + "/inv", "chave": "segredo-inv"} if app == "inventario" else orig_int(app)
            r = S.product_by_ean("7896004000855", {"cep": CEP})
            self.assertTrue(r["ok"])
            self.assertEqual((r["nome"], r["fonte"]), ("Sabonete Liquido Exemplo 250 ml", "SI5 Global (InventarIA)"))
        finally:
            S._integration_of = orig_int

        # Sem InventarIA: um pedido só às bases abertas (a v3); o product_type diz qual delas tem o produto
        S.FACTS = S.open_facts.OpenFacts("EconomIA", S.FACTS.address, lambda: 3000)
        for kind, source in (("beauty", "Open Beauty Facts"), ("product", "Open Products Facts"), ("petfood", "Open Pet Food Facts"),
                            ("food", "Open Food Facts"), ("novo", "Open Food Facts"), (None, "Open Food Facts")):
            lj.off["7891000100103"] = {"product_type": kind, "product_name_pt": "Shampoo Suave", "brands": "Marca Exemplo", "quantity": "400 ml"}
            r2 = S.product_by_ean("7891000100103", {"cep": CEP})
            self.assertTrue(r2["ok"])
            self.assertEqual((r2["nome"], r2["fonte"]), ("Shampoo Suave Marca Exemplo 400 ml", source))
        lj.off["7891000100103"] = {"brands": ""}
        self.assertFalse(S.product_by_ean("7891000100103", {"cep": CEP})["ok"], "sem nome, não serve")
        lj.off["7891000100103"] = "estragado"
        self.assertFalse(S.product_by_ean("7891000100103", {"cep": CEP})["ok"])


class CorrectedName(Base):
    def test_busca_pelo_nome_corrigido(self):
        self.S.learn_names(VOCAB_NAMES + ["Peito de Frango Sadia", "Frango Inteiro Seara", "Asa de Frango Copacol"])
        r = self.search("Sobrecoxa de frago")
        price_values = {k: (v["preco"] if isinstance(v, dict) else v) for k, v in r["Sobrecoxa de frago"]["precos"].items()}
        self.assertEqual(price_values["merc-giassi"], 12.48)


class Category(Base):
    def test_loja_que_nao_atende_o_cep(self):
        self.stores.regions = {"giassi": "giassi01"}
        r = self.search("Carne moída bovina de primeira")
        self.assertEqual(set(r["Carne moída bovina de primeira"]["precos"]), {"merc-giassi"})
        self.assertTrue(any("não atende o CEP" in m for m in self.log))

    def test_sem_cep_nao_busca(self):
        self.assertEqual(self.S.direct_search({"lista": [{"produto": "Leite"}]}), [])


class Edges(Base):
    """A loja do CEP que não responde, o erro num item que não para os outros, o estado das lojas com busca direta,
    a correção que quebra, o Open Food Facts fora do ar e similares sem tamanho para comparar."""

    def test_loja_do_cep_que_nao_responde_e_item_com_erro(self):
        S = self.S
        S.direct_region = (lambda orig: (lambda k, cep: (_ for _ in ()).throw(OSError("tempo esgotado")) if k == "angeloni" else orig(k, cep)))(S.direct_region)
        S.alternatives = (lambda orig: (lambda n: (_ for _ in ()).throw(ValueError("nome estranho")) if n == "Item Quebrado" else orig(n)))(S.alternatives)
        r = self.search("Item Quebrado", "Leite integral")
        self.assertEqual(set(r["Leite integral"]["precos"]), {"merc-giassi"}, "o erro num item não para os outros")
        self.assertIn("busca direta Angeloni: não consegui saber a loja do CEP (tempo esgotado)", self.log)
        self.assertIn("busca direta Giassi 'Item Quebrado': nome estranho", self.log)

    def test_estado_das_lojas_com_busca_direta(self):
        S = self.S
        b = self.stores.base
        S.write_json(S.SITE_STORES, {b + "/farmavida": {"nome": "Farmácia Vida", "paginas": True, "vtex": False, "em": "2099-01-01T00:00:00+00:00"}})
        S.direct_region = (lambda orig: (lambda k, cep: (_ for _ in ()).throw(OSError("x" * 200)) if k == "angeloni" else orig(k, cep)))(S.direct_region)
        st = {x["id"]: x for x in S.direct_stores_status({"cep": CEP})}
        self.assertIs(st["giassi"]["atende"], True)
        self.assertEqual((st["angeloni"]["atende"], len(st["angeloni"]["erro"])), (None, 120), "o erro, curto")
        self.assertEqual(st["farmacia-vida"], {"id": "farmacia-vida", "nome": "Farmácia Vida", "atende": None, "paginas": True},
                         "site comum que deixa ler as páginas")
        S.write_json(S.SITE_STORES, {f"{b}/loja{i}": {"nome": f"Loja {i}", "paginas": True, "vtex": False, "em": "2099-01-01T00:00:00+00:00"} for i in range(12)})
        self.assertEqual(sum(1 for x in S.direct_stores_status({"cep": CEP}) if x.get("paginas")), 12, "as Lojas (N) da tela contam todas")

    def test_correcao_que_quebra(self):
        S = self.S
        S.fix_text = lambda n: (_ for _ in ()).throw(KeyError("vocab")) if n == "Ruim" else ("Leite" if n == "Leiet" else None)
        self.assertEqual(S.suggestions_for(["Ruim", "Leiet", "Café"]), {"Leiet": "Leite"})

    def test_open_food_facts_fora_do_ar(self):
        S = self.S
        S.OFF_API = "http://127.0.0.1:9"
        r = S.product_by_ean("7896004000855", {"cep": CEP})
        self.assertFalse(r["ok"])
        self.assertIn("Não achei esse código nas lojas nem no Open Food Facts", r["msg"])
        S.search_vtex = lambda *a, **k: (_ for _ in ()).throw(OSError("loja fora"))
        self.assertFalse(S.product_by_ean(EAN_DRUMSTICK, {"cep": CEP})["ok"], "a loja que falha é pulada")

    def test_similares_sem_tamanho_ou_unidade_diferente(self):
        S = self.S
        cand = [{"nome": "Coxinha", "secao": "acougue/aves", "secao_nome": "Aves", "tam": None, "preco": 30, "link": "c"}]
        self.assertEqual(S.vtex_similar("giassi", None, "Coxinha", cand), [], "sem tamanho: não dá para comparar o quilo")
        cand = [{"nome": "Coxinha", "secao": "acougue/aves", "secao_nome": "Aves", "tam": (1.0, "kg"), "preco": 30, "link": "c"}]
        self.stores.catalog["giassi"] = [prod("Frango Inteiro Congelado Kg", 10.99, POULTRY, "kg", 1), prod("Caldo de Galinha 1L", 5.0, POULTRY),
                                         prod("Asa sem seção", 9.0, None, "kg", 1)]
        self.assertEqual([p["nome"] for p in S.vtex_similar("giassi", None, "Coxinha", cand)], ["Frango Inteiro Congelado Kg"],
                         "litro não se compara com quilo; sem seção fica de fora")

    def test_loja_achada_fora_do_bairro_so_como_mercado_que_entrega(self):
        S = self.S
        self.stores.regions["super-longe"] = "l1"
        self.stores.catalog["super-longe"] = [prod("Leite Integral Tirol 1L", 3.99, "Laticínios/Leites")]
        S.VTEX_FOUND["super-longe"] = {"nome": "Super Longe", "site": self.stores.base + "/super-longe", "categoria": "mercados"}
        self.search("Leite integral")
        self.assertFalse(self.stores.requests_of("/super-longe/"), "não fica no bairro e Online não está marcado: nem pergunta")
        cfg = {"cep": CEP, "categorias": ["mercados", "online"], "lista": [{"produto": "Leite integral"}]}
        cats = {c["id"]: c for c, _ in S.direct_search(cfg, cats=("mercados",))}
        self.assertIn("onli-super-longe", [r["id"] for r in cats["online"]["redes"]], "com Online marcado: entra como mercado que entrega")


if __name__ == "__main__":
    unittest.main()

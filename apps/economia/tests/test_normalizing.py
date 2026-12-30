"""A resposta da IA (ou dos sites) antes de gravar (normalizar): lojas, cupons, ofertas, preços da lista, tamanhos,
similares, online com frete, clube; e a junção dos itens entre categorias (merge_item, merge_categories, item_offers,
dedupe_sizes) e o item certo da lista (match_item)."""
from support import Scenario


class Base(Scenario):
    def n(self, raw, cat="mercados", item_list=("Leite integral", "Café 500 g")):
        return self.S.normalize(cat, raw, {"lista": [{"produto": x} for x in item_list]})

    def item(self, price_values=None, base=None, sizes=None, links=None, similar=None):
        return {"precos": dict(price_values or {}), "base": base, "tamanhos": list(sizes or []), "links": dict(links or {}), "vistos": {},
                **({"similares": similar} if similar else {})}


class Stores(Base):
    def test_resposta_fora_do_formato(self):
        with self.assertRaisesRegex(self.S.SearchError, "Não deu para ler a resposta da IA"):
            self.n(["lista"])

    def test_sem_busca_na_web(self):
        with self.assertRaisesRegex(self.S.SearchError, "não usou a busca na web"):
            self.n({"erro": "sem_busca"})

    def test_lojas_sem_nome_ficam_de_fora(self):
        cat, _ = self.n({"lojas": ["texto", {"rede": ""}, {"rede": None}, {"rede": "Mercado Mar", "distancia_km": "1,5"}]})
        self.assertEqual([l["rede"] for l in cat["lojas"]], ["merc-mercado-mar"])
        self.assertEqual(cat["lojas"][0]["distancia_km"], 1.5)

    def test_a_mesma_rede_fica_com_a_filial_mais_perto(self):
        cat, _ = self.n({"lojas": [{"rede": "Mercado Mar", "distancia_km": 2.0, "endereco": "Longe"}, {"rede": "Mercado Mar", "distancia_km": 1.0, "endereco": "Perto"},
                                   {"rede": "Mercado Mar", "distancia_km": None}, {"rede": "Mercado Mar", "distancia_km": 3}]})
        self.assertEqual([(l["distancia_km"], l["endereco"]) for l in cat["lojas"]], [(1.0, "Perto")])

    def test_fontes_e_site(self):
        cat, _ = self.n({"lojas": [{"rede": "A", "fontes": ["Site", "Inventada", "Encarte"], "site": "https://a.com.br/ofertas", "distancia_km": 1},
                                   {"rede": "B", "site": "a.com.br", "distancia_km": 1}]})
        a, b = cat["lojas"]
        self.assertEqual((a["fontes"], a["site"]), (["Site", "Encarte"], "https://a.com.br/ofertas"))
        self.assertEqual((b["fontes"], "site" in b), (["Site"], False), "sem fontes: Site; site sem https fica de fora")

    def test_nome_da_loja_com_busca_direta(self):
        cat, _ = self.n({"lojas": [{"rede": "Giassi Supermercados - Exemplópolis"}]})
        self.assertEqual(cat["redes"], [{"id": "merc-giassi", "nome": "Giassi", "curto": "Giassi"}])

    def test_lojas_da_mais_perto_para_a_mais_longe(self):
        cat, _ = self.n({"lojas": [{"rede": "C", "endereco": "Rua das Flores, 10"}, {"rede": "A", "distancia_km": 3}, {"rede": "B", "distancia_km": 1}]})
        self.assertEqual([l["rede"] for l in cat["lojas"]], ["merc-b", "merc-a", "merc-c"])

    def test_clube_nas_fontes_vira_conta(self):
        cat, _ = self.n({"lojas": [{"rede": "Mercado Mar", "fontes": ["Clube"], "distancia_km": 1}, {"rede": "Giassi"}]})
        self.assertEqual(cat["contas"], [{"rede": "merc-mercado-mar", "libera": "Preços e cupons do clube da loja", "status": "pendente"}])

    def test_1_143_o_que_vem_depois_do_nome(self):
        """O vendedor e o «online» não fazem outra loja."""
        cat, _ = self.n({"ofertas": [{"rede": r, "produto": "Arroz", "preco_oferta": 20, "frete": 0} for r in
                                     ("Amazon", "Amazon (outro vendedor)", "Amazon - vendido por Loja Exemplo", "Mercado Exemplo (online)")]}, cat="online")
        self.assertEqual([r["nome"] for r in cat["redes"]], ["Amazon", "Mercado Exemplo"])
        self.assertEqual(self.S.store_name("(online)"), "(online)", "sem nada além disso, fica como veio")
        self.assertEqual(self.S.store_name("Drogaria Exemplo - Centro"), "Drogaria Exemplo - Centro", "o bairro fica")

    def test_1_143_loja_do_bairro_sem_endereco_ou_longe(self):
        """A loja sem endereço nem distância, ou bem mais longe que o raio, sai com as ofertas dela; a do mapa, a mantida e a indicada ficam. O site
        que não é da loja sai."""
        S = self.S
        raw = {"lojas": [{"rede": "Pet Exemplo", "endereco": "não informado", "site": "https://conselho.org.br"},
                           {"rede": "Pet Longe", "distancia_km": 40, "endereco": "Rua Longe, 1"},
                           {"rede": "Pet Perto", "distancia_km": 1.2, "endereco": "Rua Perto, 2", "site": "https://conselho.org.br"},
                           {"rede": "Pet do Mapa", "endereco": "—"},
                           {"rede": "Pet Certo", "distancia_km": 0.8, "site": "https://www.petcerto.com.br/ofertas"}],
                 "ofertas": [{"rede": r, "produto": "Ração", "preco_oferta": 50} for r in ("Pet Exemplo", "Pet Longe", "Pet Perto", "Pet Sem Loja")]}
        cfg = {"lista": [], "raio_km": 3, "_mapa": {"petshops": [{"nome": "Pet do Mapa", "distancia_km": 1}]}, "lojas": {"manter": [], "adicionar": []}}
        cat, _ = S.normalize("petshops", raw, cfg)
        self.assertEqual(sorted(l["rede"] for l in cat["lojas"]), ["pets-pet-certo", "pets-pet-do-mapa", "pets-pet-perto"])
        self.assertEqual(sorted(o["rede"] for o in cat["ofertas"]), ["pets-pet-perto"], "as ofertas das que saíram saem junto")
        stores = {l["rede"]: l for l in cat["lojas"]}
        self.assertNotIn("site", stores["pets-pet-perto"], "o site de outro lugar sai")
        self.assertEqual(stores["pets-pet-certo"]["site"], "https://www.petcerto.com.br/ofertas")
        # sem o mapa, a loja só de oferta continua (não há como conferir); a sem endereço, não
        cat, _ = S.normalize("petshops", raw, dict(cfg, _mapa={}))
        self.assertIn("pets-pet-sem-loja", [l["rede"] for l in cat["lojas"]])
        self.assertNotIn("pets-pet-exemplo", [l["rede"] for l in cat["lojas"]])
        # o que veio do site da loja (via site) vale como veio
        cat, _ = S.normalize("petshops", dict(raw, _via="site"), cfg)
        self.assertIn("pets-pet-exemplo", [l["rede"] for l in cat["lojas"]])
        self.assertTrue(S.store_site("Supermercado Exemplo", "https://www.superexemplo.com.br"))
        self.assertTrue(S.store_site("Mercado", "https://qualquer.com.br"), "só palavras genéricas: não dá para conferir")
        self.assertFalse(S.real_address("Não informado"))
        self.assertTrue(S.real_address("Rua XV de Novembro, 100"))

    def test_rede_so_de_oferta_ganha_uma_loja(self):
        cat, _ = self.n({"ofertas": [{"rede": "Mercado X", "produto": "Arroz", "preco_oferta": 20}]})
        self.assertEqual(cat["lojas"], [{"rede": "merc-mercado-x", "distancia_km": None, "horario": "", "endereco": None, "fontes": ["Site"]}])

    def test_online_regional_e_marketplace(self):
        cat, _ = self.n({"ofertas": [{"rede": "Amazon", "produto": "A", "preco_oferta": 5, "frete": 0}, {"rede": "Mercado Mar", "produto": "B", "preco_oferta": 5, "frete": 0}]},
                        cat="online")
        stores = {l["rede"]: l for l in cat["lojas"]}
        self.assertNotIn("regional", stores["onli-amazon"])
        self.assertTrue(stores["onli-mercado-mar"]["regional"])
        self.assertEqual(stores["onli-amazon"]["horario"], "Entrega no seu CEP")


class Coupons(Base):
    def test_status_validade_e_beneficio(self):
        cat, _ = self.n({"cupons": [{"rede": "A", "codigo": "X1", "fonte": "a.com.br/cupom", "oficial": True, "valido_ate": "2026-12-01", "valor": "R$ 10"},
                                    {"rede": "A", "codigo": "X2", "fonte": "https://a.com.br", "valido_ate": "01/12"}]})
        c1, c2 = cat["cupons"]
        self.assertEqual((c1["status"], c1["valido_ate"], c1["valor"], c1["fonte"], c1["beneficio"]), ("confirmado", "2026-12-01", 10.0, "https://a.com.br/cupom", "Cupom de desconto"))
        self.assertEqual((c2["status"], c2["valido_ate"]), ("testar", None))

    def test_cupom_sem_link_codigo_ou_loja(self):
        cat, _ = self.n({"cupons": [{"rede": "A", "codigo": "X"}, {"rede": "A", "fonte": "https://a.com"}, {"codigo": "X", "fonte": "https://a.com"}, "x"]})
        self.assertEqual(cat["cupons"], [])
        self.assertTrue(any("3 cupom sem link ou sem código" in str(m) for m in self.log), "o sem loja só fica de fora")


class Offers(Base):
    def test_repetida_e_preco_normal_menor(self):
        cat, _ = self.n({"ofertas": [{"rede": "A", "produto": "Arroz 5 kg", "preco_normal": 20, "preco_oferta": 25}, {"rede": "A", "produto": "Arroz 5 kg", "preco_oferta": 1}]})
        self.assertEqual(len(cat["ofertas"]), 1)
        self.assertEqual((cat["ofertas"][0]["preco_normal"], cat["ofertas"][0]["tipo"]), (None, "preco"), "de menor que por: vale só o preço")

    def test_encarte_com_validade_unidade_condicao_e_receita(self):
        cat, _ = self.n({"ofertas": [{"rede": "A", "produto": "Picanha", "preco": "59,90", "encarte": True, "valido_ate": "2026-11-09", "unidade": "kg",
                                      "condicao": "Leve 2", "receita": "tarja", "tipo": "inventado", "tamanho": {"quantidade": 1, "unidade": "kg"}}]})
        o = cat["ofertas"][0]
        self.assertEqual((o["tipo"], o["encarte"], o["valido_ate"], o["unidade"], o["condicao"], o["receita"], o["preco_oferta"]),
                         ("encarte", True, "2026-11-09", "kg", "Leve 2", "tarja", 59.9))
        self.assertNotIn("tamanho", o, "com unidade (preço por quilo), sem tamanho")

    def test_tamanho_e_etiquetas(self):
        cat, _ = self.n({"ofertas": [{"rede": "A", "produto": "Café", "preco_normal": 20, "preco_oferta": 15, "tipo": "clube", "tags": ["cafe", "x"],
                                      "tamanho": {"quantidade": 500, "unidade": "g"}}]})
        o = cat["ofertas"][0]
        self.assertEqual((o["tipo"], o["tags"], o["tamanho"]), ("clube", ["cafe"], {"quantidade": 0.5, "unidade": "kg"}))

    def test_sem_loja_produto_ou_preco(self):
        cat, _ = self.n({"ofertas": [{"produto": "A", "preco_oferta": 1}, {"rede": "A", "preco_oferta": 1}, {"rede": "A", "produto": "B"}, "x"]})
        self.assertEqual(cat["ofertas"], [])
        self.assertTrue(any("3 oferta sem loja, produto ou preço" in str(m) for m in self.log))

    def test_online_frete_prazo_vendedor(self):
        cat, _ = self.n({"ofertas": [
            {"rede": "Amazon", "produto": "Sem frete", "preco_oferta": 5},
            {"rede": "Amazon", "produto": "Remédio", "preco_oferta": 5, "frete": 0, "receita": "tarja"},
            {"rede": "Amazon", "produto": "Carrinho", "preco_oferta": 5, "frete": "no carrinho"},
            {"rede": "Amazon", "produto": "Kit", "preco_oferta": 30, "frete": 9.9, "prazo_dias": "2", "unidades": 3, "vendedor": "Loja X",
             "oficial": True, "importado": True},
            {"rede": "Amazon", "produto": "Um", "preco_oferta": 5, "frete": 0, "unidades": 1}]}, cat="online")
        of = {o["produto"]: o for o in cat["ofertas"]}
        self.assertEqual(sorted(of), ["Carrinho", "Kit", "Um"], "sem frete e remédio de tarja ficam de fora")
        self.assertEqual((of["Carrinho"]["frete"], of["Carrinho"]["frete_carrinho"]), (None, True))
        k = of["Kit"]
        self.assertEqual((k["frete"], k["prazo_dias"], k["unidades"], k["vendedor"], k["oficial"], k["importado"]), (9.9, 2, 3, "Loja X", True, True))
        self.assertNotIn("unidades", of["Um"])
        self.assertFalse(of["Um"]["oficial"])


class ListPrices(Base):
    def test_clube_e_obs(self):
        _, p = self.n({"lista": [{"item": 1, "precos": [{"rede": "A", "preco": 10, "preco_clube": 8}, {"rede": "B", "preco": 10, "preco_clube": 12},
                                                         {"rede": "C", "preco": 9, "obs": "Tirol 1 L"}]}]})
        pr = p["Leite integral"]["precos"]
        self.assertEqual(pr, {"merc-a": {"preco": 10.0, "clube": 8.0}, "merc-b": 10.0, "merc-c": {"preco": 9.0, "obs": "Tirol 1 L"}})

    def test_preco_sem_loja_usa_a_do_item(self):
        _, p = self.n({"lista": [{"item": 1, "rede": "Mercado Mar", "precos": [{"preco": 5}]}]})
        self.assertEqual(p["Leite integral"]["precos"], {"merc-mercado-mar": 5.0})

    def test_preco_sem_valor_ou_loja(self):
        _, p = self.n({"lista": [{"item": 1, "precos": [{"rede": "A"}, {"preco": 2}, "x"]}]})
        self.assertEqual(p, {}, "item sem nenhum preço válido não entra")

    def test_online_precisa_de_frete(self):
        _, p = self.n({"lista": [{"item": 1, "precos": [{"rede": "Amazon", "preco": 5}, {"rede": "Shopee", "preco": 4, "frete": "carrinho", "obs": "x"},
                                                         {"rede": "Magalu", "preco": 6, "frete": 0, "prazo_dias": 3}]}]}, cat="online")
        self.assertEqual(p["Leite integral"]["precos"], {"onli-shopee": {"preco": 4.0, "frete": None, "carrinho": True, "obs": "x"},
                                                         "onli-magalu": {"preco": 6.0, "frete": 0.0, "prazo_dias": 3}})

    def test_item_fora_da_lista_ou_invalido(self):
        _, p = self.n({"lista": ["x", {"item": 9, "produto": "Abacaxi", "precos": [{"rede": "A", "preco": 1}]}]})
        self.assertEqual(p, {})
        self.assertTrue(any("item que não está na lista" in str(m) for m in self.log))

    def test_links_e_vistos(self):
        _, p = self.n({"_via": "encarte", "lista": [{"item": 1, "precos": [{"rede": "A", "preco": 5, "fonte": "a.com.br/leite"}]}]})
        e = p["Leite integral"]
        self.assertEqual(e["links"], {"merc-a": "https://a.com.br/leite"})
        self.assertEqual(e["vistos"]["merc-a"]["via"], "encarte")

    def test_via_site_marca_o_que_foi_procurado(self):
        cat, _ = self.n({"_via": "site", "lojas": [{"rede": "Giassi"}], "lista": []})
        self.assertEqual((cat["_buscados"], cat["_redes_buscadas"]), (["leite integral", "cafe 500 g"], ["merc-giassi"]))


class Sizes(Base):
    def resp(self, sizes, base=None, cat="mercados"):
        _, p = self.n({"lista": [{"item": 1, "base": base or {"quantidade": 1, "unidade": "L"}, "precos": [{"rede": "A", "preco": 5}], "tamanhos": sizes}]}, cat=cat)
        return p["Leite integral"]

    def test_outros_tamanhos(self):
        e = self.resp([{"rede": "B", "embalagem": "Caixa com 12", "quantidade": 12, "unidade": "L", "preco": 55, "fonte": "https://b.com/12"},
                       "x", {"rede": "B", "quantidade": 500, "unidade": "g", "preco": 3}, {"quantidade": 2, "unidade": "L", "preco": 9},
                       {"rede": "B", "quantidade": 12, "unidade": "L", "preco": 50}])
        self.assertEqual(e["tamanhos"], [{"rede": "merc-b", "quantidade": 12.0, "embalagem": "Caixa com 12", "preco": 55.0, "fonte": "https://b.com/12"}],
                         "outra unidade, sem loja e repetido ficam de fora")

    def test_tamanho_da_base_vale_como_preco(self):
        e = self.resp([{"rede": "C", "quantidade": 1000, "unidade": "ml", "preco": 4.5, "fonte": "https://c.com/1l"}])
        self.assertEqual((e["precos"]["merc-c"], e["links"]["merc-c"], e["tamanhos"]), (4.5, "https://c.com/1l", []))

    def test_online_com_frete_e_prazo(self):
        e = self.resp([{"rede": "Amazon", "quantidade": 6, "unidade": "L", "preco": 30, "frete": 0, "prazo_dias": 2}], cat="online")
        self.assertEqual(e["tamanhos"], [{"rede": "onli-amazon", "quantidade": 6.0, "preco": 30.0, "frete": 0.0, "prazo_dias": 2}])

    def test_base_por_unidade_com_rotulo(self):
        e = self.resp([], base={"quantidade": 12, "unidade": "un", "rotulo": "Rolo"})
        self.assertEqual(e["base"], {"quantidade": 12.0, "unidade": "un", "rotulo": "rolo"})

    def test_similares(self):
        _, p = self.n({"lista": [{"item": 1, "precos": [{"rede": "A", "preco": 5}], "similares": [
            {"rede": "A", "nome": "Leite Desnatado 1L", "preco": 4, "quantidade": 1, "unidade": "L", "fonte": "a.com/x"},
            {"rede": "A", "nome": "Sem medida", "preco": 4}, "x"]}]})
        self.assertEqual(p["Leite integral"]["similares"], [{"rede": "merc-a", "nome": "Leite Desnatado 1L", "preco": 4.0, "quantidade": 1.0, "unidade": "L",
                                                             "fonte": "https://a.com/x"}])


class Merge(Base):
    L1 = {"quantidade": 1.0, "unidade": "L"}

    def test_sem_base_herda_a_do_outro(self):
        dest = self.item({"merc-a": 5})
        self.S.merge_item(dest, self.item({"merc-b": 4}, base=self.L1))
        self.assertEqual((dest["base"], dest["precos"]), (self.L1, {"merc-a": 5, "merc-b": 4}))

    def test_unidades_diferentes_nao_se_comparam(self):
        dest = self.item({"merc-a": 5}, base=self.L1)
        self.S.merge_item(dest, self.item({"merc-b": 30}, base={"quantidade": 1.0, "unidade": "kg"}, sizes=[{"rede": "merc-b", "quantidade": 2, "preco": 50}]))
        self.assertEqual((dest["precos"], dest["tamanhos"]), ({"merc-a": 5}, []), "1.110.2: em quilo num item de litro é outro produto")
        self.S.merge_item(dest, self.item({"merc-c": 20}, base={"quantidade": 12, "unidade": "un"}))
        self.assertEqual((dest["precos"], dest["a_parte"]), ({"merc-a": 5, "merc-c": 20}, {"merc-c": "tamanho"}), "em unidades: à parte")

    def test_outra_base_vira_tamanho(self):
        dest = self.item({"merc-a": 5}, base=self.L1)
        ent = self.item({"onli-x": {"preco": 20, "frete": 0, "prazo_dias": 1}, "merc-b": 22}, base={"quantidade": 5.0, "unidade": "L"}, links={"merc-b": "https://b/5l"},
                        sizes=[{"rede": "merc-c", "quantidade": 1.0, "preco": 4.8, "fonte": "https://c/1l"}, {"rede": "merc-c", "quantidade": 2.0, "preco": 9}])
        self.S.merge_item(dest, ent)
        self.assertEqual(dest["precos"], {"merc-a": 5, "merc-c": 4.8}, "o tamanho igual à base vira preço")
        self.assertEqual(dest["links"], {"merc-c": "https://c/1l"})
        self.assertEqual(dest["tamanhos"], [{"rede": "onli-x", "quantidade": 5.0, "preco": 20, "frete": 0, "prazo_dias": 1},
                                            {"rede": "merc-b", "quantidade": 5.0, "preco": 22, "fonte": "https://b/5l"},
                                            {"rede": "merc-c", "quantidade": 2.0, "preco": 9}])

    def test_tamanho_online_da_outra_base_mantem_o_frete(self):
        dest = self.item({}, base=self.L1)
        self.S.merge_item(dest, self.item({}, base={"quantidade": 5.0, "unidade": "L"}, sizes=[{"rede": "onli-x", "quantidade": 1.0, "preco": 4, "frete": 2}]))
        self.assertEqual(dest["precos"], {"onli-x": {"preco": 4, "frete": 2}})

    def test_mesma_base_junta_tamanhos_e_similares(self):
        dest = self.item({"merc-a": 5}, base=self.L1)
        self.S.merge_item(dest, self.item({"merc-b": 4}, base=self.L1, sizes=[{"rede": "merc-b", "quantidade": 6, "preco": 20}], similar=[{"rede": "merc-b"}]))
        self.assertEqual((len(dest["tamanhos"]), dest["similares"]), (1, [{"rede": "merc-b"}]))

    def test_categorias_votam_a_base(self):
        S = self.S
        p1 = {"Leite": self.item({"merc-a": 5, "merc-b": 6}, base=self.L1)}
        p2 = {"Leite": self.item({"onli-x": 25}, base={"quantidade": 6.0, "unidade": "L"}), "Café": self.item({"onli-x": 10})}
        item_list = S.merge_categories([p1, p2])
        self.assertEqual(item_list["Leite"]["base"], self.L1, "a base com mais preços ganha")
        self.assertEqual(item_list["Leite"]["tamanhos"][0]["quantidade"], 6.0)
        self.assertEqual(list(item_list), ["Leite", "Café"])

    def test_item_ofertas(self):
        S = self.S
        size_list = [{"rede": f"merc-{i}", "quantidade": 2.0, "preco": 10.0 + i} for i in range(15)] + [{"rede": "merc-0", "quantidade": 2.0, "preco": 1.0}]
        yeses = [{"rede": "merc-a", "nome": "X", "preco": 9, "quantidade": 1}, {"rede": "merc-a", "nome": "x", "preco": 3, "quantidade": 1}] + \
               [{"rede": "merc-b", "nome": f"S{i}", "preco": 10 + i, "quantidade": 1} for i in range(8)]
        out = S.item_offers("Leite", self.item({"merc-a": 5}, base=self.L1, sizes=size_list, links={"merc-a": "u", "merc-z": "v"}, similar=yeses))
        self.assertEqual(out["links"], {"merc-a": "u"}, "só os links das lojas com preço")
        self.assertEqual(len(out["tamanhos"]), 15, "todos: a tela mostra os primeiros, e o Mostrar mais traz o resto")
        self.assertEqual(out["tamanhos"][0], {"rede": "merc-0", "quantidade": 2.0, "preco": 1.0}, "a mesma loja e tamanho: fica o mais recente")
        self.assertEqual([x["nome"] for x in out["similares"]][:2], ["x", "S0"], "similares: o mais recente de cada nome, do mais barato por unidade")
        self.assertEqual(len(out["similares"]), 9)
        self.assertNotIn("tamanhos", S.item_offers("X", self.item({"merc-a": 1}, sizes=size_list)), "sem base, sem tamanhos")

    def test_sem_repetir_tamanhos(self):
        S = self.S
        t = [{"rede": "a", "quantidade": 2, "preco": 9, "obs": "X"}, {"rede": "a", "quantidade": 2, "preco": 8, "obs": "x"}, {"rede": "a", "quantidade": 2, "preco": 7, "obs": "Y"},
             {"rede": "a", "quantidade": 0, "preco": 1}, "lixo"]
        self.assertEqual(S.dedupe_sizes(t), [{"rede": "a", "quantidade": 2, "preco": 8, "obs": "x"}, {"rede": "a", "quantidade": 2, "preco": 7, "obs": "Y"}])


class MatchItem(Base):
    NAMES = ["Leite integral", "Café Pilão 500 g", "Papel higiênico"]

    def test_pelo_numero_e_pelo_nome(self):
        S = self.S
        self.assertEqual(S.match_item({"item": 2}, self.NAMES), "Café Pilão 500 g")
        self.assertEqual(S.match_item({"item": "1"}, self.NAMES), "Leite integral")
        self.assertEqual(S.match_item({"item": 9, "produto": "café pilão 500 g"}, self.NAMES), "Café Pilão 500 g")
        self.assertEqual(S.match_item({"item": "x", "produto": "Leite integral (base: 1 L)"}, self.NAMES), "Leite integral")

    def test_parecido_e_plural(self):
        S = self.S
        self.assertEqual(S.match_item({"produto": "Papel higiênico Neve"}, self.NAMES), "Papel higiênico")
        self.assertEqual(S.match_item({"produto": "Cafés Pilão 500 g"}, self.NAMES), "Café Pilão 500 g", "o plural com s")
        self.assertIsNone(S.match_item({"produto": "Leite"}, self.NAMES), "menos de 3/4 das palavras: não é o item")
        self.assertIsNone(S.match_item({}, self.NAMES))

"""Preços sem IA nas páginas das lojas, os casos que faltavam: dados embutidos em <script> (nome e preço vizinhos, preço
antes do nome, centavos da VTEX), cartões de texto (nome em duas linhas), página de produto (Product dentro de @graph,
AggregateOffer, lowPrice, sem dados: o título e os dados da página), sitemap (.gz quebrado, índice sem produtos),
preço da página do produto (nome pelo endereço, erro), busca do site (o núcleo do item, o nome corrigido) e as lojas
com página de ofertas na busca."""
import gzip
import json
import sys
import types

from support import APP, CLOSES, VOCAB_NAMES, Scenario, category, clock

if APP not in sys.path:
    sys.path.insert(0, APP)
from shared import robots  # noqa: E402

LD = '<script type="application/ld+json">{}</script>'


class EmbeddedData(Scenario):
    def test_nome_e_preco_depois(self):
        h = ('<script>window.__DADOS__ = {"produtos":[{"name":"Dipirona S\\u00f3dica 500 mg 10 comprimidos","price":7.49},'
             '{"name":"Protetor Solar Nivea FPS 50","preco":"39,90"}]}</script>')
        self.assertEqual(self.S.embedded_offers_json(h), [{"produto": "Dipirona Sódica 500 mg 10 comprimidos", "preco": 7.49},
                                                           {"produto": "Protetor Solar Nivea FPS 50", "preco": 39.9}])

    def test_preco_antes_do_nome(self):
        h = '<script>var x = [{"price": 12.5, "name": "Shampoo Seda Ceramidas 325ml"}, {"price": 9.9, "name": "Condicionador Seda Ceramidas 325ml"}];</script>'
        self.assertEqual(self.S.embedded_offers_json(h), [{"produto": "Shampoo Seda Ceramidas 325ml", "preco": 12.5},
                                                           {"produto": "Condicionador Seda Ceramidas 325ml", "preco": 9.9}])

    def test_centavos_da_vtex_e_preco_fora_do_razoavel(self):
        h = '<script>{"productName":"Leite Integral Tirol 1L","sellingPrice":489,"bestPrice":479} {"productName":"Geladeira Frost Free 400L","price":50000}</script>'
        self.assertEqual(self.S.embedded_offers_json(h), [{"produto": "Leite Integral Tirol 1L", "preco": 4.79}])

    def test_scripts_curtos_e_dados_estruturados_ficam_de_fora(self):
        h = '<script>"a"</script><script type="application/ld+json">{"name":"Produto do schema org","price":5}</script><script>var semAspas = 1;</script>'
        self.assertEqual(self.S.embedded_offers_json(h), [])

    def test_nome_com_escape_quebrado_e_script_sem_nome(self):
        h = ('<script>var a = {"descricao": "x", "codigo": "12345678901234567890", "outro": "texto qualquer aqui"};</script>'
             '<script>{"name":"Sabonete Dove \\q Original 90g","price":4.5}</script>')
        self.assertEqual(self.S.embedded_offers_json(h), [{"produto": "Sabonete Dove \\q Original 90g", "preco": 4.5}],
                         "o escape que o JSON não aceita fica como veio; o script sem nome de produto é pulado")

    def test_vira_oferta_da_pagina_quando_nao_tem_schema_org(self):
        h = '<script>{"name":"Ração Golden Gatos Castrados 10kg","price":159.9}</script><p>R$ 1,00</p>'
        self.assertEqual(self.S.page_offers(h), [{"produto": "Ração Golden Gatos Castrados 10kg", "preco": 159.9, "preco_normal": None}])


class Text(Scenario):
    def test_nome_em_duas_linhas(self):
        h = "<div><h3>Dipirona 500 mg</h3><p>caixa com 10 comprimidos</p><b>R$ 7,49</b></div>"
        self.assertEqual(self.S.offers_text(h), [{"produto": "Dipirona 500 mg caixa com 10 comprimidos", "preco": 7.49, "preco_normal": None}])

    def test_nome_e_preco_no_mesmo_bloco_e_de_por(self):
        h = "<li>Arroz Tio João Tipo 1 5 kg R$ 24,90</li><li>Feijão Carioca Camil 1 kg</li><li>De R$ 9,90</li><li>Por R$ 7,90</li>"
        self.assertEqual(self.S.offers_text(h), [{"produto": "Arroz Tio João Tipo 1 5 kg", "preco": 24.9, "preco_normal": None},
                                                   {"produto": "Feijão Carioca Camil 1 kg", "preco": 7.9, "preco_normal": 9.9}])

    def test_preco_separado_em_partes(self):
        h = "<div><h3>Fralda Pampers Confort Sec G</h3><span>R$</span><span>79</span><span>,90</span></div>"
        self.assertEqual(self.S.offers_text(h)[0]["preco"], 79.9)

    def test_a_parcela_e_o_riscado_nunca_sao_o_preco(self):
        name = "Ração Golden Gatos Castrados 10kg"
        for h in (f"<h3>{name}</h3><del>R$ 199,90</del><b>R$ 159,90</b><p><span>10x</span> <span>de</span> <span>R$ 15,99</span></p>", f"<h3>{name}</h3><b>R$ 159,90</b><p><b>R$ 53,30</b><span>sem juros</span></p>",
                  f"<h3>{name}</h3><b>R$ 159,90</b><p>ou 3x de R$ 53,30</p>", f'<script>{{"name":"{name}","price":159.9,"listPrice":199.9,"installments":[{{"quantity":3,"price":53.3}}]}}</script>',
                  f'<script>{{"name":"{name}","bestInstallment":{{"times":10,"price":15.99}},"price":159.9}}</script>'):
            with self.subTest(h[-60:]):
                self.assertEqual([(o["produto"], o["preco"]) for o in self.S.page_offers(h)], [(name, 159.9)])

    def test_o_que_a_pagina_publica_ganha_do_que_se_adivinha(self):
        S, name = self.S, "Ração Golden Gatos Castrados 10kg"
        ld = LD.format(json.dumps({"@type": "Product", "name": name, "offers": {"price": 159.9}, "isRelatedTo": {"@type": "Product", "name": "Areia Pipicat Floral 4kg", "offers": {"price": 21.5}}}))
        h = ld + f"<h1>{name}</h1><b>R$ 15,99</b><h3>{name} Frango</h3><b>R$ 9,90</b><h3>Areia Pipicat Floral 4kg</h3><b>R$ 21,50</b>"
        self.assertEqual({o["produto"]: o["preco"] for o in S.page_offers(h)}, {name: 159.9, "Areia Pipicat Floral 4kg": 21.5})
        self.assertEqual(S.page_price(h)["preco"], 159.9)
        two = LD.format(json.dumps([{"@type": "Product", "name": "Areia Pipicat Floral 4kg", "offers": {"price": 21.5}}, {"@type": "Product", "name": name, "offers": {"price": 159.9}}]))
        self.assertEqual(S.page_price(f"<h1>{name}</h1>" + two)["preco"], 159.9, "o do título, e não o primeiro")
        self.assertIsNone(S.page_price("<h1>Ofertas da semana</h1>" + two), "sem saber de qual a página fala, nenhum")
        marks = f'<div itemscope itemtype="https://schema.org/Product"><h1 itemprop="name">{name}</h1><s>R$ 199,90</s><div itemprop="offers" itemscope itemtype="https://schema.org/Offer"><span itemprop="price">R$ 159,90</span> 10x R$ 15,99</div></div>'
        self.assertEqual((S.page_price(marks)["preco"], S.page_offers(marks)[0]["preco"]), (159.9, 159.9))

    def test_json_ld_quebrado_nao_derruba(self):
        h = LD.format("{quebrado") + "<div><h3>Café Pilão Tradicional 500g</h3><b>R$ 17,90</b></div>"
        self.assertEqual([o["produto"] for o in self.S.page_offers(h)], ["Café Pilão Tradicional 500g"])

    def test_nome_que_nao_parece_produto(self):
        S = self.S
        self.assertFalse(S.looks_like_name("Frete grátis"))
        self.assertFalse(S.looks_like_name("12345 67890"))
        self.assertFalse(S.looks_like_name("R$ 10,00 Arroz"))
        self.assertTrue(S.looks_like_name("Arroz Tio João 5 kg"))


class ProductPage(Scenario):
    def test_product_no_graph_com_marca(self):
        d = {"@graph": [{"@type": "BreadcrumbList"}, {"@type": "Product", "name": "Leite Tirol 1L", "brand": {"name": "Tirol"},
                                                       "offers": [{"price": "5.29", "availability": "InStock"}, {"price": "4.99"}]}]}
        self.assertEqual(self.S.page_price(LD.format(json.dumps(d))), {"nome": "Leite Tirol 1L", "marca": "Tirol", "preco": 4.99, "disponivel": True})

    def test_aggregate_offer_e_low_price(self):
        S = self.S
        agg = {"@type": "Product", "name": "Ração", "offers": {"@type": "AggregateOffer", "offers": [{"price": 99, "availability": "OutOfStock"}, {"price": 109}]}}
        self.assertEqual(S.page_price(LD.format(json.dumps(agg)))["preco"], 109)
        low = {"@type": "Product", "name": "Ração", "offers": {"@type": "AggregateOffer", "lowPrice": "89,90"}}
        self.assertEqual(S.page_price(LD.format(json.dumps(low)))["preco"], 89.9)
        outside = {"@type": "Product", "name": "Ração", "offers": {"lowPrice": 89.9, "availability": "https://schema.org/OutOfStock", "price": None}}
        self.assertEqual(S.produtos_publicados(LD.format(json.dumps(outside))), [])
        self.assertEqual(S.produtos_publicados(LD.format(json.dumps({"@type": "Offer"}))), [])

    def test_bloco_quebrado_e_lista_de_dados(self):
        h = LD.format("{x") + LD.format(json.dumps([{"@type": "Product", "name": "Café", "offers": {"price": 17}}]))
        self.assertEqual(self.S.page_price(h)["preco"], 17)

    def test_sem_dados_pelo_titulo_e_os_dados_da_pagina(self):
        S = self.S
        h = ('<meta property="og:title" content="Ração Golden Gatos Castrados 10kg"><script>{"name":"Ração Golden Gatos Castrados 10kg","price":159.9}'
             '{"name":"Areia Pipicat Floral 4kg","price":21.5}</script>')
        self.assertEqual(S.page_price(h), {"nome": "Ração Golden Gatos Castrados 10kg", "marca": None, "preco": 159.9, "disponivel": True})
        self.assertIsNone(S.page_price(h + "<p>Produto esgotado</p>"), "esgotado não conta")
        self.assertIsNone(S.page_price("<p>sem título nem preço</p>"))
        self.assertIsNone(S.page_price("<title>Outra coisa completamente diferente</title><script>" + '{"name":"Areia Pipicat Floral 4kg","price":21.5}' * 2 + "</script>"))

    def test_meta_tag_indisponivel(self):
        r = self.S.page_price('<h1>Fralda <b>G</b></h1><meta name="product:price:amount" content="79.9"><meta property="og:availability" content="Esgotado">')
        self.assertEqual((r["nome"], r["disponivel"]), ("Fralda G", False))

    def test_nota_de_pagina_de_produto(self):
        S = self.S
        self.assertGreater(S.looks_like_product("https://x.com/dipirona-500mg-10-comprimidos/p"), S.looks_like_product("https://x.com/categoria/medicamentos"))
        self.assertEqual(S.looks_like_product("https://x.com/institucional/sobre"), -5)
        self.assertEqual(S.url_text("https://x.com/leite-integral_tirol-1l/p"), "leite integral tirol 1l")


class Sitemap(Scenario):
    def setUp(self):
        super().setUp()
        self.S.time = clock(self.S.time, sleep=lambda s: None)
        self.o = self.stores.base + "/mk"

    def test_gz_quebrado_e_sitemap_que_nao_abre(self):
        lj, b = self.stores, self.stores.base
        lj.pages["/mk/a.xml.gz"] = (200, b"\x1f\x8bnao e gzip", "application/gzip")
        lj.pages["/mk/c.xml"] = (200, f"<urlset><url><loc>{b}/mk/cafe-pilao-500g/p</loc></url></urlset>", "application/xml")
        c = self.S.download_catalog(self.o, {"sitemaps": [b + "/mk/a.xml.gz", b + "/mk/nao-existe.xml", b + "/mk/c.xml"]})
        self.assertEqual(c["urls"], [b + "/mk/cafe-pilao-500g/p"])

    def test_a_loja_que_nao_responde_nao_apaga_a_lista(self):
        S, lj, b = self.S, self.stores, self.stores.base
        file = S.catalog_file(self.o)
        urlset = lambda *names: (200, "<urlset>" + "".join(f"<url><loc>{b}/mk/{n}/p</loc></url>" for n in names) + "</urlset>", "application/xml")
        S.write_json(file, {"em": "2020-01-01T00:00:00+00:00", "urls": [b + "/mk/cafe-pilao-500g/p"], "precos": {}})
        lj.pages["/mk/sitemap.xml"] = CLOSES
        self.assertEqual(S.download_catalog(self.o, {})["urls"], [b + "/mk/cafe-pilao-500g/p"], "fica a de antes")
        lj.pages["/mk/sitemap.xml"] = urlset("leite-tirol-1l")
        self.assertEqual(S.download_catalog(self.o, {})["urls"], [b + "/mk/leite-tirol-1l/p"], "com o site de volta, no mesmo dia, a nova")
        # Só um dos sitemaps respondeu: do outro ficam os de antes
        S.write_json(file, dict(S.read_json(file, {}), em="2020-01-01T00:00:00+00:00"))
        lj.pages.update({"/mk/a.xml": urlset("arroz-5kg"), "/mk/b.xml": CLOSES})
        two = {"sitemaps": [b + "/mk/a.xml", b + "/mk/b.xml"]}
        self.assertEqual(S.download_catalog(self.o, two)["urls"], [b + "/mk/arroz-5kg/p", b + "/mk/leite-tirol-1l/p"])
        # A loja respondeu que não tem a lista: vale por um dia, e ela não é incomodada de novo
        S.write_json(file, {})
        self.assertEqual(S.download_catalog(self.o, {"sitemaps": [b + "/mk/nao-existe.xml"]})["urls"], [])
        self.assertIn("em", S.read_json(file, {}))

    def test_gz_que_abre_grande_demais(self):
        """O .gz de uma loja abre até 80 MB; o maior fica de fora, e o cortado no meio também."""
        lj, b = self.stores, self.stores.base
        bom = f"<urlset><url><loc>{b}/mk/leite-tirol/p</loc></url></urlset>".encode()
        lj.pages["/mk/bom.xml.gz"] = (200, gzip.compress(bom), "application/gzip")
        lj.pages["/mk/cortado.xml.gz"] = (200, gzip.compress(bom)[:-12], "application/gzip")
        lj.pages["/mk/bomba.xml.gz"] = (200, gzip.compress(bom + b" " * (81 << 20), 1), "application/gzip")
        c = self.S.download_catalog(self.o, {"sitemaps": [b + f"/mk/{x}.xml.gz" for x in ("bomba", "cortado", "bom")]})
        self.assertEqual(c["urls"], [b + "/mk/leite-tirol/p"])

    def test_indice_sem_sitemap_de_produto(self):
        lj, b = self.stores, self.stores.base
        lj.pages["/mk/sitemap.xml"] = (200, f"<sitemapindex><sitemap><loc>{b}/mk/sitemap-blog.xml</loc></sitemap><sitemap><loc>{b}/mk/sitemap-1.xml</loc></sitemap>"
                                                "</sitemapindex>", "application/xml")
        lj.pages["/mk/sitemap-1.xml"] = (200, f"<urlset><url><loc>{b}/mk/leite-tirol-1l</loc></url></urlset>", "application/xml")
        lj.pages["/mk/sitemap-blog.xml"] = (200, f"<urlset><url><loc>{b}/mk/receita-de-bolo</loc></url></urlset>", "application/xml")
        c = self.S.download_catalog(self.o, {})
        self.assertEqual(c["urls"], [b + "/mk/leite-tirol-1l"], "o blog fica de fora")
        self.assertFalse(lj.requests_of("sitemap-blog"))

    def test_sitemap_de_categoria_so_os_produtos(self):
        lj, b = self.stores, self.stores.base
        lj.pages["/mk/sitemap-categorias.xml"] = (200, f"<urlset><url><loc>{b}/mk/leites</loc></url><url><loc>{b}/mk/leite-tirol/p</loc></url></urlset>", "text/xml")
        c = self.S.download_catalog(self.o, {"sitemaps": [b + "/mk/sitemap-categorias.xml"]})
        self.assertEqual(c["urls"], [b + "/mk/leite-tirol/p"])

    def test_preco_do_produto_sem_nome_e_com_erro(self):
        S, lj, b = self.S, self.stores, self.stores.base
        lj.pages["/mk/leite-integral-tirol-1l/p"] = (200, '<meta property="product:price:amount" content="4.99">', "text/html")
        cat = {}
        r = S.product_price(self.o, cat, b + "/mk/leite-integral-tirol-1l/p")
        self.assertEqual((r["nome"], r["preco"]), ("Leite integral tirol 1l", 4.99), "sem título: o nome sai do endereço")
        self.assertIsNone(S.product_price(self.o, cat, b + "/mk/nao-existe/p"))
        self.assertIsNone(cat["precos"][b + "/mk/nao-existe/p"]["r"], "o erro também fica guardado por um dia")
        self.assertTrue(any("página de produto" in str(m) for m in self.log))

    def test_busca_pelos_catalogos_erros_e_categorias(self):
        S, b = self.S, self.stores.base
        memo = {self.o: {"nome": "Loja Boa", "paginas": True}, b + "/vazia": {"nome": "Loja Vazia", "paginas": True}, b + "/erro": {"nome": "Loja Erro", "paginas": True}}
        S.write_json(S.SITE_STORES, memo)
        cfg = self.config(lista=[{"produto": "Café Pilão 500 g"}])
        orig = S.download_catalog

        def lowers(o, m):
            if o.endswith("/erro"):
                raise RuntimeError("caiu")
            if o.endswith("/vazia"):
                return {"urls": []}
            return {"urls": [b + "/mk/cafe-pilao-tradicional-500g/p"], "precos": {}}
        S.download_catalog = lowers
        self.stores.pages["/mk/cafe-pilao-tradicional-500g/p"] = (200, LD.format(json.dumps({"@type": "Product", "name": "Café Pilão Tradicional 500g",
                                                                                               "brand": "Pilão", "offers": {"price": 17.9}})), "text/html")
        res = S.search_catalogs(cfg)
        self.assertEqual([c["id"] for c, _ in res], ["online"], "loja fora do raio: online")
        self.assertTrue(any("lista de produtos de Loja Erro: caiu" in str(m) for m in self.log))
        self.assertEqual(S.search_catalogs(cfg, cats=["mercados"]), [])
        # a revisão: a página de produto do sitemap também passa pelo robots.txt da loja, e só http ou https
        n = len(self.stores.requests_of("/mk/cafe-pilao"))
        memo[self.o]["regras"] = robots.parse_rules("User-agent: *\nDisallow: /mk/cafe-pilao\n")
        S.write_json(S.SITE_STORES, memo)
        self.assertEqual(S.search_catalogs(cfg), [])
        self.assertEqual(len(self.stores.requests_of("/mk/cafe-pilao")), n, "a página proibida nem é aberta")
        memo[self.o]["regras"] = []
        S.write_json(S.SITE_STORES, memo)
        S.download_catalog = lambda o, m: {"urls": ["file:///mk/cafe-pilao-tradicional-500g/p"], "precos": {}}
        self.assertEqual(S.search_catalogs(cfg), [])
        self.assertFalse(any("file:" in str(m) for m in self.log), "um endereço que não é da internet nem é tentado")
        S.download_catalog = orig


class SiteSearch(Scenario):
    def setUp(self):
        super().setUp()
        self.S.time = clock(self.S.time, sleep=lambda s: None)
        self.o = self.stores.base + "/s"

    def test_tenta_o_nucleo_do_item(self):
        S, lj = self.S, self.stores
        lj.pages["/s/busca?q=%C3%81lcool%20perfumado"] = (200, "<p>Nenhum produto</p>", "text/html")
        lj.pages["/s/busca?q=%C3%81lcool"] = (200, LD.format(json.dumps({"@type": "Product", "name": "Álcool Líquido Lavanda 1L", "offers": {"price": 9.9}})), "text/html")
        ofs = S.site_search(self.o, {"regras": [], "busca": "/busca?q={}"}, "Álcool perfumado")
        self.assertEqual([o["produto"] for o in ofs], ["Álcool Líquido Lavanda 1L"], "a fragrância vale como perfumado")

    def test_nucleo_que_falha(self):
        S = self.S
        S.page_txt = lambda u: "<p>nada</p>" if "perfumado" in u else (_ for _ in ()).throw(OSError("caiu"))
        self.assertEqual(S.site_search(self.o, {"regras": [], "busca": "/busca?q={}"}, "Álcool perfumado"), [])

    def test_nome_corrigido_na_busca_do_site(self):
        S, lj = self.S, self.stores
        S.learn_names(VOCAB_NAMES)
        S.write_vocab()
        lj.pages["/s/busca"] = (200, LD.format(json.dumps({"@type": "Product", "name": "Detergente Líquido Neutro Ypê 500ml", "offers": {"price": 2.39}})), "text/html")
        S.write_json(S.SITE_STORES, {self.o: {"nome": "Mercado S", "regras": [], "busca": "/busca?q={}"}})
        _cat, partial = S.search_sites(self.config(lista=[{"produto": "Detergemte Ypê"}]))[0]
        self.assertEqual(S.total_value(partial["Detergemte Ypê"]["precos"]["onli-mercado-s"]), 2.39)
        self.assertIn("Detergente%20Yp%C3%AA", partial["Detergemte Ypê"]["links"]["onli-mercado-s"], "o link é da busca corrigida")

    def test_erro_na_busca_do_site_para_a_loja(self):
        S = self.S
        S.write_json(S.SITE_STORES, {self.o: {"nome": "Mercado S", "busca": "/busca?q={}"}})
        S.site_search = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("quebrou"))
        self.assertEqual(S.search_sites(self.config(lista=[{"produto": "Leite"}, {"produto": "Café"}])), [])
        self.assertTrue(any("busca do site de Mercado S: quebrou" in str(m) for m in self.log))

    def test_o_site_que_nao_responde_nao_apaga_os_precos(self):
        """A busca que já funcionou e agora não abre é o site fora do ar; o 404 é o item que ele não tem."""
        S, lj = self.S, self.stores
        items = [{"produto": f"Detergente {x}"} for x in ("Ypê", "Limpol", "Minuano", "Assim", "Brilhante")]
        cfg = self.config(usar_ia=False, categorias=["online"], lista=items, lojas={"adicionar": []})
        S.write_json(S.SITE_STORES, {self.o: {"nome": "Mercado S", "regras": [], "busca": "/busca?q={}"}})
        lj.pages["/s/busca"] = (200, LD.format(json.dumps({"@type": "Product", "name": "Detergente Líquido Neutro Ypê 500ml", "offers": {"price": 2.39}})), "text/html")
        S.reset_query()
        S.blend_result(S.search_sites(cfg), cfg)
        price_values = lambda: {i["produto"]: sorted(i["precos"]) for i in S.read_json(S.OFFERS)["lista"]}  # noqa: E731
        self.assertEqual(price_values(), {"Detergente Ypê": ["onli-mercado-s"]})
        lj.pages["/s/busca"] = (503, "fora do ar", "text/html")
        lj.requests.clear()
        S.reset_query()
        res = S.search_sites(cfg)
        self.assertEqual((res, S.SILENT_STORES, len(lj.requests_of("/s/busca"))), ([], ["Mercado S"], 3), "três erros seguidos: fica para a próxima busca")
        self.assertEqual(S._silent_notice(), ["Mercado S não respondeu. Os preços de antes continuam."])
        S.blend_result(res, cfg)
        self.assertEqual(price_values(), {"Detergente Ypê": ["onli-mercado-s"]})
        lj.pages["/s/busca"] = (404, "nenhum produto", "text/html")
        S.reset_query()
        S.search_sites(cfg)
        self.assertEqual((S.SILENT_STORES, set(S.QUERY.values())), ([], {True}))

    def test_a_pagina_de_produto_que_nao_responde(self):
        S, lj, b = self.S, self.stores, self.stores.base
        cfg = self.config(usar_ia=False, categorias=["online"], lista=[{"produto": "Café Pilão 500 g"}])
        S.write_json(S.SITE_STORES, {self.o: {"nome": "Mercado S", "paginas": True, "regras": []}})
        S.download_catalog = lambda o, m: S.read_json(S.catalog_file(o)) or {"urls": [b + "/s/cafe-pilao-tradicional-500g/p"], "precos": {}}
        lj.pages["/s/cafe-pilao-tradicional-500g/p"] = (503, "fora do ar", "text/html")
        S.reset_query()
        self.assertEqual(S.search_catalogs(cfg), [])
        self.assertTrue(S._is_muted("Café Pilão 500 g", "Mercado S"), "o preço de antes fica")
        lj.pages["/s/cafe-pilao-tradicional-500g/p"] = (200, LD.format(json.dumps({"@type": "Product", "name": "Café Pilão Tradicional 500g", "offers": {"price": 17.9}})), "text/html")
        S.reset_query()
        (_, partial), = S.search_catalogs(cfg)
        self.assertEqual(S.total_value(partial["Café Pilão 500 g"]["precos"]["onli-mercado-s"]), 17.9, "a falha não ficou guardada pelo dia todo")
        self.assertFalse(S._is_muted("Café Pilão 500 g", "Mercado S"))


class OfferPages(Scenario):
    def test_limites_erros_e_vazias(self):
        S, b = self.S, self.stores.base
        self.stores.pages["/vazia/"] = (200, "<p>em breve</p>", "text/html")
        sources = {"farmacias": {f"loja {i}": {"como": "ofertas_site", "url": f"{b}/vazia/", "nome": f"Loja {i}"} for i in range(10)}}
        sources["farmacias"]["quebrada"] = {"como": "ofertas_site", "url": "não é url"}
        S.write_json(S.PROBE_FILE, sources)
        cfg = self.config(lista=[{"produto": "Dipirona"}])
        self.assertEqual(S.search_offer_pages(cfg, ["farmacias"], {}), [])
        self.assertEqual(len(self.stores.requests_of("/vazia/")), 1, "a página é lida uma vez e guardada; no máximo 8 lojas")
        S.site_offers = lambda *a: (_ for _ in ()).throw(RuntimeError("caiu"))
        S.search_offer_pages(cfg, ["farmacias"], {})
        self.assertTrue(any("ofertas do site de Loja 0: caiu" in str(m) for m in self.log))
        self.assertEqual(S.search_offer_pages(cfg, ["mercados"], {}), [], "outra categoria")

    def test_validade_na_pagina_e_robots(self):
        S, b = self.S, self.stores.base
        self.stores.pages["/promo/"] = (200, "<p>Ofertas válidas até 30/12/2099</p><div><h3>Arroz Tio João 5 kg</h3><b>R$ 24,90</b></div>", "text/html")
        ofs, _links = S.read_offers_page(b + "/promo/", [])
        self.assertEqual([o["produto"] for o in ofs], ["Arroz Tio João 5 kg"], "ainda vale")
        self.assertIsNone(S.read_offers_page(b + "/promo/?x=1", robots.parse_rules("User-agent: *\nDisallow: /promo/?x\n")))
        self.offers({"categorias": [category("farmacias", [("farm-a", "A", 1.0)])]})


class ProductLink(Scenario):
    """O link de cada produto da página (o Abrir na loja vai direto nele, não na página de ofertas)."""

    def test_json_ld_dados_embutidos_e_vtex(self):
        S = self.S
        base = "https://www.loja.exemplo/ofertas/"
        ld = LD.format(json.dumps({"@type": "Product", "name": "Shampoo Seda Ceramidas 325 ml", "url": "/shampoo-seda-ceramidas-325ml/p",
                                   "offers": {"price": "12.90", "availability": "InStock"}}))
        self.assertEqual(S.page_offers(ld, base)[0]["link"], "https://www.loja.exemplo/shampoo-seda-ceramidas-325ml/p")
        h = ('<script>window.__D__ = {"itens":[{"name":"Dipirona Sódica 500 mg 10 comprimidos","price":7.49,"url":"\\/dipirona-500\\/p"},'
             '{"name":"Protetor Solar Nivea FPS 50","price":39.9,"url":"https:\\/\\/outro.exemplo\\/protetor"},'
             '{"productName":"Leite Integral Tirol 1L","sellingPrice":479,"linkText":"leite-integral-tirol-1l"},'
             '{"name":"Fralda Pampers Confort Sec G","price":79.9,"url":"fralda-pampers"}]}</script>')
        ofs = {o["produto"]: o.get("link") for o in S.page_offers(h, base)}
        self.assertEqual(ofs, {"Dipirona Sódica 500 mg 10 comprimidos": "https://www.loja.exemplo/dipirona-500/p",
                               "Protetor Solar Nivea FPS 50": None,  # de outro site
                               "Leite Integral Tirol 1L": "https://www.loja.exemplo/leite-integral-tirol-1l/p",  # VTEX
                               "Fralda Pampers Confort Sec G": None})  # um nome solto, fora do linkText
        self.assertNotIn("link", S.page_offers(h)[0], "sem o endereço da página, sem link")

    def test_link_do_produto(self):
        S = self.S
        b = "https://loja.exemplo/ofertas"
        self.assertEqual(S.product_link("https://www.loja.exemplo/cafe/p", b), "https://www.loja.exemplo/cafe/p", "com ou sem www")
        for bad in (None, "/", "/ofertas/", "mailto:a@b.c", "https://outra.exemplo/cafe"):
            self.assertIsNone(S.product_link(bad, b), bad)
        self.assertIsNone(S.product_link("/cafe", None))
        self.assertIsNone(S.product_link("http://[::1", b), "endereço quebrado")

    def test_a_oferta_e_o_preco_da_lista_abrem_o_produto(self):
        S, b = self.S, self.stores.base
        self.stores.pages["/promo/"] = (200, '<script>{"name":"Arroz Tio João Tipo 1 5 kg","price":24.9,"url":"/arroz-tio-joao-5kg/p"}'
                                              ' {"name":"Feijão Carioca Camil 1 kg","price":7.9}</script>', "text/html")
        S.write_json(S.PROBE_FILE, {"mercados": {"loja": {"como": "ofertas_site", "url": b + "/promo/", "nome": "Mercado P"}}})
        cfg = self.config(lista=[{"produto": "Arroz 5 kg"}])
        [(cat, partial)] = S.search_offer_pages(cfg, ["mercados"], {})
        sources = {o["produto"]: o.get("fonte") for o in cat["ofertas"]}
        self.assertEqual(sources["Arroz Tio João Tipo 1 5 kg"], b + "/arroz-tio-joao-5kg/p")
        self.assertEqual(sources["Feijão Carioca Camil 1 kg"], b + "/promo/", "sem o link do produto: a página de ofertas")
        self.assertEqual(partial["Arroz 5 kg"]["links"], {"merc-mercado-p": b + "/arroz-tio-joao-5kg/p"}, "o preço do item da lista também")

    def test_buscas_dos_sites(self):
        S = self.S
        S.write_json(S.SITE_STORES, {"https://www.farmaciaazul.exemplo": {"nome": "Azul Farmácias", "busca": "/busca?q={}"},
                                     "https://www.mercadosol.exemplo": {"nome": "Mercado Sol", "vtex": True},
                                     "não é url": {"nome": "X", "busca": "/b?q={}"},
                                     "https://sem.exemplo": {"nome": "Sem", "busca": "/b"}})
        self.assertEqual(S.site_searches(), {S.store_key("Azul Farmácias"): "https://www.farmaciaazul.exemplo/busca?q={}"})

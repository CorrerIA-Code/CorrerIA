"""Preços sem IA nos sites das lojas e o teste de cada loja: o robots.txt (testa_site, com os erros de cada tipo), a busca
direta nas lojas VTEX achadas, a lista de produtos do sitemap e o preço na página do produto, a busca do site, a página
de ofertas, a Shopee pela Open API, o site das lojas pelo Brave e pela IA, o Testar agora (testa_preco_loja,
testa_marketplace, probe_store, probe_stores) e a ordem de search_scripts."""
import gzip
import hashlib
import sys
import types

from support import APP, CLOSES, Scenario, category, clock, prod, read_screen

if APP not in sys.path:
    sys.path.insert(0, APP)
from shared import robots  # noqa: E402

LD = """<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Product","name":"{n}","brand":{{"name":"{m}"}},
"offers":{{"@type":"Offer","price":"{p}","availability":"https://schema.org/{d}"}}}}</script>"""


def urlset(urls):
    return "<urlset>" + "".join(f"<url><loc>{u}</loc></url>" for u in urls) + "</urlset>"


class Base(Scenario):
    def setUp(self):
        super().setUp()
        self.S.time = clock(self.S.time, sleep=lambda s: None)  # sem as pausas educadas entre pedidos
        b, lj = self.stores.base, self.stores
        # Farmácia Vida: robots.txt proíbe /api/, publica o sitemap (índice → produtos em .gz) e as páginas de produto
        lj.pages["/farmavida/robots.txt"] = (200, f"User-agent: *\nDisallow: /api/\nDisallow: /checkout\nSitemap: {b}/farmavida/sitemap.xml\n", "text/plain")
        lj.pages["/farmavida/sitemap.xml"] = (200, f"<sitemapindex><sitemap><loc>{b}/farmavida/sitemap-categorias.xml</loc></sitemap>"
                                                     f"<sitemap><loc>{b}/farmavida/sitemap-produtos.xml.gz</loc></sitemap></sitemapindex>", "application/xml")
        prods = [f"{b}/farmavida/dipirona-monoidratada-500mg-10-comprimidos/p", f"{b}/farmavida/dipirona-gotas-20ml/p", f"{b}/farmavida/shampoo-seda-325ml/p"]
        lj.pages["/farmavida/sitemap-produtos.xml.gz"] = (200, gzip.compress(urlset(prods).encode()), "application/gzip")
        lj.pages["/farmavida/dipirona-monoidratada-500mg-10-comprimidos/p"] = (200, LD.format(n="Dipirona Monoidratada 500mg 10 Comprimidos", m="EMS", p="8.90", d="InStock"), "text/html")
        lj.pages["/farmavida/dipirona-gotas-20ml/p"] = (200, LD.format(n="Dipirona Gotas 20ml", m="EMS", p="6.50", d="OutOfStock"), "text/html")
        lj.pages["/farmavida/shampoo-seda-325ml/p"] = (200, LD.format(n="Shampoo Seda 325ml", m="Seda", p="12.90", d="InStock"), "text/html")
        # Mercado Site: só a busca do próprio site mostra os preços
        lj.pages["/mercadosite/robots.txt"] = (200, "User-agent: *\nDisallow: /api/\nDisallow: /pesquisa\n", "text/plain")
        lj.pages["/mercadosite/busca"] = (200, "<html>" + LD.format(n="Leite Integral Tirol 1L", m="Tirol", p="4.79", d="InStock")
                                            + LD.format(n="Leite Desnatado Tirol 1L", m="Tirol", p="4.99", d="InStock") + "</html>", "text/html")
        # Farmácia do Zé: a página inicial e a de ofertas mostram os produtos no texto
        lj.pages["/farmaze/"] = (200, """<html><body><a href="/farmaze/ofertas-da-semana">Ofertas</a>
            <div><h3>Dipirona 500 mg caixa com 10 comprimidos</h3><s>R$ 9,90</s><b>R$ 7,49</b></div>
            <div><h3>Protetor Solar Nivea FPS 50</h3><b>R$ 39,90</b></div></body></html>""", "text/html")
        lj.pages["/farmaze/ofertas-da-semana"] = (200, "<div><h3>Fralda Pampers Confort Sec G</h3><b>R$ 79,90</b></div>", "text/html")
        # Super Vale: loja VTEX que permite a consulta (nos testes, a pasta da loja é o slug do nome)
        lj.regions["super-vale"] = "vale01"
        lj.catalog["super-vale"] = [prod("Leite Integral Tirol 1L", 4.59, "Laticínios/Leites")]


class TestsSite(Base):
    def test_robots_e_vtex(self):
        S, b = self.S, self.stores.base
        r = S.testa_site(b + "/farmavida", "01001-000")
        self.assertEqual((r["vtex"], r["permite"], r["paginas"]), (False, False, True), "proíbe /api/: só as páginas")
        self.assertEqual(r["sitemaps"], [b + "/farmavida/sitemap.xml"])
        self.assertFalse(self.stores.requests_of("/farmavida/api/"), "o robots.txt proíbe: nem pergunta")
        r = S.testa_site(b + "/super-vale", "01001000")
        self.assertEqual((r["vtex"], r["permite"]), (True, True))
        self.assertTrue(self.stores.requests_of("/super-vale/api/checkout/pub/regions?country=BRA&postalCode=01001000"))

    def test_erros(self):
        S, b, lj = self.S, self.stores.base, self.stores
        lj.pages["/bloqueia/robots.txt"] = (403, "Forbidden", "text/html")
        lj.pages["/fecha/robots.txt"] = CLOSES
        lj.pages["/quebrado/robots.txt"] = (500, "erro", "text/html")
        cases = [(b + "/bloqueia", "recusou o acesso de programas (erro 403)"), (b + "/quebrado", "respondeu com erro 500"),
                 (b + "/fecha", "fechou a conexão sem responder ao EconomIA. No navegador ele abre: é a proteção do site contra acesso de programas"),
                 ("http://127.0.0.1:9", "não respondeu")]
        for origin, msg in cases:
            r = S.testa_site(origin, "1")
            self.assertTrue(r["erro"].startswith(msg), (origin, r))
            self.assertTrue(r["sem_resposta"])
            self.assertLess(r["em"], S.now(), "sem resposta: tenta de novo no dia seguinte, não daqui a uma semana")

    def test_lojas_achadas_e_diretas(self):
        S, b = self.S, self.stores.base
        cfg = self.config(lojas={"adicionar": [{"categoria": "mercados", "nome": "Super Vale, Centro", "site": b + "/super-vale/ofertas"},
                                               {"categoria": "farmacias", "nome": "Farmácia Vida", "site": b + "/farmavida/"},
                                               {"categoria": "online", "nome": "Não é física", "site": b + "/x"}]})
        self.offers({"categorias": [category("mercados", [("merc-giassi", "Giassi", 1.0, {"site": "https://www.giassi.com.br"})])],
                      "lista": [{"produto": "Leite", "links": {"onli-regional": b + "/regional/leite/p"}}]})
        self.offers({"categorias": [category("mercados", [("merc-giassi", "Giassi", 1.0, {"site": "https://www.giassi.com.br"})]),
                                     category("online", [("onli-regional", "Mercado Regional", None, {"regional": True})])],
                      "lista": [{"produto": "Leite", "links": {"onli-regional": b + "/regional/leite/p"}}]})
        self.stores.pages["/regional/robots.txt"] = (200, "User-agent: *\nDisallow: /api/\n", "text/plain")
        cand = S.site_candidates(cfg)
        self.assertEqual(cand, {b + "/super-vale": ("Super Vale", "mercados"), b + "/farmavida": ("Farmácia Vida", "farmacias"),
                                b + "/regional": ("Mercado Regional", "online"), "https://www.giassi.com.br": ("Giassi", "mercados")})
        memo = S.refreshes_direct(cfg)
        self.assertEqual({k: v for k, v in S.VTEX_FOUND.items() if not v.get("da_casa")}, {"super-vale": {"nome": "Super Vale", "site": b + "/super-vale", "categoria": "mercados"}})
        self.assertTrue(memo[b + "/farmavida"]["paginas"])
        n = len(self.stores.requests)
        S.refreshes_direct(cfg)
        self.assertEqual(len(self.stores.requests), n, "cada site é testado uma vez por semana")
        self.assertEqual(S.direct_key(b + "/super-vale"), "super-vale")
        st = {x["id"]: x for x in S.direct_stores_status(cfg)}
        self.assertEqual((st["giassi"]["atende"], st["giassi"]["loja"]), (True, ""), "giassi01 é código, não nome de loja")
        self.assertIs(st["super-vale"]["atende"], True)
        self.assertTrue(st["farmacia-vida"]["paginas"])
        # a loja VTEX achada entra na busca direta
        self.offers({"categorias": [category("mercados", [("merc-super-vale", "Super Vale", 1.0)])]})
        res = S.direct_search(self.config(lista=[{"produto": "Leite integral"}]), cats=("mercados",))
        names = {r["nome"] for c, _ in res for r in c["redes"]}
        self.assertIn("Super Vale", names)

    def test_site_das_redes(self):
        S = self.S
        self.assertEqual(S.network_site("Atacadão Exemplópolis", "Exemplópolis"), "https://www.atacadao.com.br")
        self.assertIsNone(S.network_site("Atacadão Dia a Dia"), "outra rede com o mesmo começo")
        self.assertEqual(S.network_site("FarmaSesi - Centro"), "https://www.farmasesi.com.br")
        self.assertEqual(S.network_site("Drogaria Catarinense Centro"), "https://www.drogariacatarinense.com.br")
        self.assertIsNone(S.network_site("Farmácia do Zé"))
        self.assertEqual(S.source_of("https://www.Loja.com.br/ofertas?x=1"), "https://www.loja.com.br")


class Catalog(Base):
    def test_sitemap_e_pagina_do_produto(self):
        S, b = self.S, self.stores.base
        info = S.testa_site(b + "/farmavida", "1")
        c = S.download_catalog(b + "/farmavida", info)
        self.assertEqual(len(c["urls"]), 3, "do índice, só o sitemap de produtos (o .gz também)")
        self.assertFalse(self.stores.requests_of("sitemap-categorias"))
        self.assertTrue(S.catalog_file(b + "/farmavida").endswith(".json"))
        n = len(self.stores.requests)
        S.download_catalog(b + "/farmavida", info)
        self.assertEqual(len(self.stores.requests), n, "guardado por um dia")
        r = S.product_price(b + "/farmavida", c, b + "/farmavida/dipirona-monoidratada-500mg-10-comprimidos/p")
        self.assertEqual(r, {"nome": "Dipirona Monoidratada 500mg 10 Comprimidos", "marca": "EMS", "preco": 8.9, "disponivel": True})
        self.assertFalse(S.product_price(b + "/farmavida", c, b + "/farmavida/dipirona-gotas-20ml/p")["disponivel"], "fora de estoque: a busca não usa")
        n = len(self.stores.requests)
        S.product_price(b + "/farmavida", c, b + "/farmavida/dipirona-monoidratada-500mg-10-comprimidos/p")
        self.assertEqual(len(self.stores.requests), n, "o preço também fica guardado por um dia")
        forbidden = dict(info, regras=robots.parse_rules("User-agent: *\nDisallow: /farmavida/sitemap\n"))
        S.write_json(S.catalog_file(b + "/farmavida"), {})
        self.assertEqual(S.download_catalog(b + "/farmavida", forbidden)["urls"], [], "o robots.txt proíbe o sitemap")

    def test_busca_pelas_paginas_de_produto(self):
        S, b = self.S, self.stores.base
        memo = {b + "/farmavida": dict(S.testa_site(b + "/farmavida", "1"), nome="Farmácia Vida", categoria="farmacias"),
                "https://www.amazon.com.br": {"nome": "Amazon", "paginas": True}}
        S.write_json(S.SITE_STORES, memo)
        self.offers({"categorias": [category("farmacias", [("farm-farmacia-vida", "Farmácia Vida", 1.0)])]})
        cfg = self.config(categorias=["farmacias"], lista=[{"produto": "Dipirona 500 mg"}, {"produto": "Shampoo Seda"}])
        res = S.search_catalogs(cfg)
        self.assertEqual(len(res), 1, "marketplace fica de fora (o sitemap tem milhões de páginas)")
        cat, partial = res[0]
        self.assertEqual(cat["id"], "farmacias")
        self.assertEqual(S.total_value(partial["Dipirona 500 mg"]["precos"]["farm-farmacia-vida"]), 8.9)
        self.assertEqual(S.total_value(partial["Shampoo Seda"]["precos"]["farm-farmacia-vida"]), 12.9)
        self.assertEqual(partial["Shampoo Seda"]["vistos"]["farm-farmacia-vida"]["via"], "site")
        # fora do raio: vai para Online, com frete no carrinho
        self.offers({"categorias": []})
        cat, partial = S.search_catalogs(cfg, cats=["farmacias", "online"])[0]
        self.assertEqual(cat["id"], "online")
        self.assertEqual(partial["Shampoo Seda"]["precos"]["onli-farmacia-vida"]["carrinho"], True)
        self.assertEqual(S.search_catalogs(cfg, cats=["farmacias"]), [], "online não pedido: nada")


class SiteSearchAndOffers(Base):
    def test_busca_do_site(self):
        S, b = self.S, self.stores.base
        info = dict(S.testa_site(b + "/mercadosite", "1"), nome="Mercado Site", categoria="mercados")
        ofs = S.site_search(b + "/mercadosite", info, "leite integral")
        self.assertEqual([o["produto"] for o in ofs], ["Leite Integral Tirol 1L"])
        self.assertEqual(info["busca"], "/busca?q={}", "/pesquisa é proibido no robots.txt; o modelo que funcionou fica")
        self.assertFalse(self.stores.requests_of("/mercadosite/pesquisa"))
        S.write_json(S.SITE_STORES, {b + "/mercadosite": info})
        cfg = self.config(lista=[{"produto": "Leite integral ou desnatado"}, {"produto": "Leite integral"}])
        res = S.search_sites(cfg, cats=["mercados", "online"])
        cat, partial = res[0]
        self.assertEqual(cat["id"], "online", "fora do raio: loja que entrega")
        self.assertEqual(sorted(p for p in partial), ["Leite integral", "Leite integral ou desnatado"])
        self.assertEqual(partial["Leite integral"]["links"]["onli-mercado-site"], b + "/mercadosite/busca?q=Leite%20integral")
        self.assertEqual(S.search_sites(cfg, cats=["mercados"]), [])

    def test_pagina_de_ofertas(self):
        S, b, lj = self.S, self.stores.base, self.stores
        ofs, read_items = S.site_offers(b + "/farmaze/", {"regras": []})
        self.assertEqual(read_items, [b + "/farmaze/", b + "/farmaze/ofertas-da-semana"], "segue o link de ofertas do mesmo site")
        self.assertEqual([(o["produto"], o["preco"], o["preco_normal"]) for o in ofs],
                         [("Dipirona 500 mg caixa com 10 comprimidos", 7.49, 9.9), ("Protetor Solar Nivea FPS 50", 39.9, None),
                          ("Fralda Pampers Confort Sec G", 79.9, None)])
        n = len(lj.requests)
        S.site_offers(b + "/farmaze/", {"regras": []})
        self.assertEqual(len(lj.requests), n, "guardado por 12 horas")
        S.site_offers(b + "/farmaze/", {"regras": []}, force=True)
        self.assertGreater(len(lj.requests), n)
        self.assertEqual(S.site_offers(b + "/farmaze/", {"regras": robots.parse_rules("User-agent: *\nDisallow: /farmaze/\n")}), (None, []),
                         "o robots.txt não deixa: nem abre")
        lj.pages["/velha/"] = (200, "<p>Ofertas válidas até 10/01/2020</p><div><h3>Arroz Tio João 5 kg</h3><b>R$ 24,90</b></div>", "text/html")
        self.assertEqual(S.read_offers_page(b + "/velha/", []), ([], []), "ofertas vencidas ficam de fora")
        # na busca: lojas que o teste achou com a página de ofertas
        S.write_json(S.PROBE_FILE, {"farmacias": {"farmacia do ze": {"como": "ofertas_site", "url": b + "/farmaze/", "nome": "Farmácia do Zé"},
                                                   "outra": {"como": "site"}}})
        cfg = self.config(lista=[{"produto": "Dipirona 500 mg"}, {"produto": "Protetor solar"}])
        res = S.search_offer_pages(cfg, ["farmacias"], {})
        cat, partial = res[0]
        self.assertEqual(cat["redes"][0]["nome"], "Farmácia do Zé")
        self.assertEqual(len(cat["ofertas"]), 3)
        self.assertEqual(S.total_value(partial["Dipirona 500 mg"]["precos"]["farm-farmacia-do-ze"]), 7.49)
        self.assertEqual(S.search_offer_pages(cfg, ["farmacias"], {"farmacias": ["Farmácia do Zé"]}), [], "loja que já tem preço por outro caminho")


class Shopee(Base):
    def setUp(self):
        super().setUp()
        self.stores.route_list["/shopee"] = self.shopee

    def shopee(self, p):
        self.assertTrue(p.header_map["Authorization"].startswith("SHA256 Credential=18300000001, Timestamp="))
        q = p.json()["query"]
        if "Ração Golden" in q or "café 500 g" in q:
            return {"data": {"productOfferV2": {"nodes": [
                {"productName": "Ração Golden Adulto Frango 10kg", "priceMin": "129.90", "ratingStar": "4.8", "productLink": "https://shopee.com.br/racao-golden-i.1.2",
                 "offerLink": "https://s.shopee.com.br/afiliado"},
                {"productName": "Ração Golden Filhote 10kg", "priceMin": "99.90", "ratingStar": "4.2", "productLink": "https://shopee.com.br/x"},
                {"productName": "Brinquedo para cachorro", "priceMin": "9.90", "ratingStar": "5"}]}}}
        if "Recusado" in q:
            return {"errors": [{"message": "invalid keyword", "extensions": {"code": 11001}}]}
        if "Areia" in q:
            return {"errors": [{"message": "rate limit", "extensions": {"code": 10030}}]}
        return {"data": {"productOfferV2": {"nodes": []}}}

    def test_testar(self):
        S = self.S
        self.assertEqual(S.testar_shopee(), {"ok": False, "msg": "Falta o App ID e a senha da Shopee em Mais › Configurações › Integrações › Mais fontes de preço."})
        S.write_secrets({"shopee": {"app_id": "18300000001", "secret": "segredo"}})
        self.assertEqual(S.testar_shopee(), {"ok": True, "msg": "Pronta. Exemplo: Ração Golden Adulto Frango 10kg por R$ 129,90."})
        self.stores.route_list["/shopee"] = lambda p: {"errors": [{"message": "x", "extensions": {"code": "10020"}}]}
        self.assertEqual(S.testar_shopee()["msg"], S.store_error("shopee", 10020))
        self.stores.route_list["/shopee"] = lambda p: {"data": {"productOfferV2": {"nodes": []}}}
        self.assertEqual(S.testar_shopee()["msg"], "A Shopee aceitou o App ID e a senha, mas não devolveu produtos no teste.")
        self.stores.route_list["/shopee"] = lambda p: (500, "<html>erro</html>", "text/html")
        self.assertEqual(S.testar_shopee()["msg"], "A Shopee não respondeu. Tente de novo.")
        self.assertIn("A Shopee não respondeu. Tente de novo. (erro 500)", self.log, "1.144.0: o código só no Registro")

    def test_busca(self):
        S = self.S
        cfg = self.config(categorias=["online"], lista=[{"produto": "Ração Golden 10 kg"}], online={"marketplaces": ["mercadolivre", "amazon", "shopee"]})
        self.assertEqual(S.search_shopee(cfg), [], "sem a chave: nada")
        S.write_secrets({"shopee": {"app_id": "18300000001", "secret": "segredo"}})
        names = ["Ração Golden 10 kg", "Item Recusado", "Areia Pipicat 4 kg", "Depois do limite"]
        cat, partial = S.search_shopee(cfg, names)[0]
        self.assertEqual(cat["id"], "online")
        self.assertEqual(partial["Ração Golden 10 kg"]["precos"], {"onli-shopee": {"preco": 129.9, "frete": None, "carrinho": True,
                                                                                   "obs": "Ração Golden Adulto Frango 10kg"}})
        self.assertEqual(partial["Ração Golden 10 kg"]["links"]["onli-shopee"], "https://shopee.com.br/racao-golden-i.1.2", "o link do produto, não o de afiliado")
        self.assertEqual(partial["Ração Golden 10 kg"]["vistos"]["onli-shopee"]["via"], "api")
        queries = [p[3] for p in self.stores.requests_of("/shopee")]
        self.assertTrue(any("Areia" in c for c in queries))
        self.assertFalse(any("Depois do limite" in c for c in queries), "limite (10030): para as consultas seguintes")
        # Os que não foram perguntados também ficam sem resposta: o preço de antes deles continua
        self.assertEqual([S._is_muted(n, "Shopee") for n in names], [False, True, True, True])

    def test_a_chave_recusada_na_busca(self):
        S = self.S
        S.write_secrets({"shopee": {"app_id": "18300000001", "secret": "segredo"}})
        cfg = self.config(categorias=["online"], lista=[{"produto": "Ração Golden 10 kg"}], online={"marketplaces": ["mercadolivre", "amazon", "shopee"]})
        self.stores.route_list["/shopee"] = lambda p: {"errors": [{"message": "x", "extensions": {"code": "10020"}}]}
        self.assertEqual(S.search_shopee(cfg), [])
        self.assertEqual(S.key_refusal("shopee"), {"recusada": S.store_error("shopee", 10020)})
        self.stores.route_list["/shopee"] = self.shopee
        self.assertEqual(len(S.search_shopee(cfg)), 1)
        self.assertEqual(S.key_refusal("shopee"), {}, "trouxe preço: a chave vale")

    def test_erros_de_conexao_e_codigo_desconhecido(self):
        S = self.S
        S.write_secrets({"shopee": {"app_id": "18300000001", "secret": "segredo"}})
        S.SHOPEE_API = "http://127.0.0.1:9/graphql"
        with self.assertRaisesRegex(S.ShopeeError, "^A Shopee não respondeu. Tente de novo.$"):
            S.shopee_query("{x}")
        S.SHOPEE_API = self.stores.base + "/shopee"
        self.stores.route_list["/shopee"] = lambda p: (400, {"errors": [{"message": "Campo desconhecido", "extensions": {"code": "abc"}}]})
        with self.assertRaisesRegex(S.ShopeeError, "^A Shopee recusou a consulta. Veja o motivo no Registro do EconomIA.$"):
            S.shopee_query("{x}")
        self.assertTrue(any("(Campo desconhecido)" in str(m) for m in self.log), self.log)
        self.stores.route_list["/shopee"] = lambda p: {"errors": ["texto solto"]}
        with self.assertRaisesRegex(S.ShopeeError, "^A Shopee recusou a consulta. Veja o motivo no Registro do EconomIA.$"):
            S.shopee_query("{x}")
        self.stores.route_list["/shopee"] = lambda p: {"data": None}
        self.assertEqual(S.shopee_query("{x}"), {})

    def test_nada_achado_e_chaves_incompletas(self):
        S = self.S
        S.write_secrets({"shopee": {"app_id": " 1 ", "secret": "  "}})
        self.assertFalse(S.shopee_ready(), "senha em branco")
        S.write_secrets({"shopee": {"app_id": "18300000001", "secret": "segredo"}})
        cfg = self.config(categorias=["online"], lista=[{"produto": "Vela aromática"}], online={"marketplaces": ["mercadolivre", "amazon", "shopee"]})
        self.assertEqual(S.search_shopee(cfg), [])
        self.assertTrue(any("shopee: 0 de 1 item(ns) com preço" in str(m) for m in self.log))


def ali_product(title, price, note="96.5%", currency="BRL", link="https://pt.aliexpress.com/item/1005001234567.html"):
    return {"product_title": title, "target_sale_price": price, "target_sale_price_currency": currency, "evaluate_rate": note,
            "product_detail_url": link, "promotion_link": "https://s.click.aliexpress.com/e/afiliado"}


def ali_response(products, code=200, msg="Call succeeds"):
    return {"aliexpress_affiliate_product_query_response": {"resp_result": {"resp_code": code, "resp_msg": msg,
            "result": {"current_record_count": len(products), "products": {"product": products}}}}}


class AliExpress(Base):
    """A API de afiliados do AliExpress (a assinatura do SDK oficial: MD5 de secret + nome e valor em ordem + secret)."""

    def setUp(self):
        super().setUp()
        self.stores.route_list["/aliexpress"] = self.there

    def there(self, p):
        sys_value = {k: v[0] for k, v in p.query.items()}
        everything = dict(sys_value, **p.form())
        signs = everything.pop("sign")
        base = "segredo-ali" + "".join(k + everything[k] for k in sorted(everything)) + "segredo-ali"
        if signs != hashlib.md5(base.encode()).hexdigest().upper():
            return {"error_response": {"type": "ISV", "code": "IncompleteSignature", "msg": "The request signature does not conform to platform standards"}}
        self.assertEqual((sys_value["app_key"], sys_value["method"], sys_value["sign_method"], sys_value["v"], sys_value["format"]), ("512345", "aliexpress.affiliate.product.query", "md5", "2.0", "json"))
        self.assertTrue(sys_value["timestamp"].isdigit() and len(sys_value["timestamp"]) == 13, "o horário em milissegundos")
        f = p.form()
        self.assertEqual((f["target_currency"], f["target_language"], f["ship_to_country"]), ("BRL", "PT", "BR"))
        q = f["keywords"]
        if "Garrafa" in q or "garrafa" in q:
            return ali_response([ali_product("Garrafa Térmica Inox 1 L", "39.90", link="https://pt.aliexpress.com/item/1005009876543.html"),
                                 ali_product("Garrafa Térmica Inox 1 L Barata", "19.90", note="81.0%"),
                                 ali_product("Garrafa Térmica Inox 1 L Dólar", "7.50", currency="USD"),
                                 ali_product("Tampa de garrafa", "3.90")])
        if "Recusado" in q:
            return ali_response([], 402, "Invalid input parameters")
        if "Fone" in q:
            return {"error_response": {"type": "ISV", "code": "ApiCallLimit", "msg": "This ban will last for 1 more seconds"}}
        return ali_response([], 405, "The result is empty")

    def keys(self):
        self.S.write_secrets({"aliexpress": {"app_key": "512345", "secret": "segredo-ali"}})

    def test_testar(self):
        S = self.S
        self.assertEqual(S.testar_aliexpress(), {"ok": False, "msg": "Falta o App Key e o App Secret do AliExpress em Mais › Configurações › Integrações › Mais fontes de preço."})
        self.keys()
        self.assertEqual(S.testar_aliexpress(), {"ok": True, "msg": "Pronto. Exemplo: Garrafa Térmica Inox 1 L por R$ 39,90."})
        S.write_secrets({"aliexpress": {"app_key": "512345", "secret": "outro"}})
        self.assertEqual(S.testar_aliexpress(), {"ok": False, "msg": S.store_error("aliexpress", "IncompleteSignature")})
        self.keys()
        self.stores.route_list["/aliexpress"] = lambda p: ali_response([], 405, "The result is empty")
        self.assertEqual(S.testar_aliexpress()["msg"], "O AliExpress aceitou o App Key e o App Secret, mas não devolveu produtos no teste.")
        self.stores.route_list["/aliexpress"] = lambda p: (500, "<html>erro</html>", "text/html")
        self.assertEqual(S.testar_aliexpress()["msg"], "O AliExpress não respondeu. Tente de novo.")
        self.assertIn("O AliExpress não respondeu. Tente de novo. (erro 500)", self.log, "1.144.0: o código só no Registro")

    def test_busca(self):
        S = self.S
        cfg = self.config(categorias=["online"], lista=[{"produto": "Garrafa térmica 1 L"}], online={"marketplaces": ["mercadolivre", "aliexpress"]})
        self.assertEqual(S.search_aliexpress(cfg), [], "sem a chave: nada")
        self.keys()
        self.assertEqual(S.search_aliexpress(self.config(categorias=["online"], lista=[{"produto": "Garrafa térmica 1 L"}])), [],
                         "com a chave, mas o AliExpress desmarcado em Mais › Lojas › Online")
        self.assertTrue(S.aliexpress_enabled(cfg))
        names = ["Garrafa térmica 1 L", "Item Recusado", "Fone de ouvido", "Depois do limite"]
        cat, partial = S.search_aliexpress(cfg, names)[0]
        self.assertEqual(cat["id"], "online")
        self.assertEqual(partial["Garrafa térmica 1 L"]["precos"], {"onli-aliexpress": {"preco": 39.9, "frete": None, "carrinho": True, "obs": "Garrafa Térmica Inox 1 L"}},
                         "a avaliação abaixo de 90% e o preço em dólar ficam de fora")
        self.assertEqual(partial["Garrafa térmica 1 L"]["links"]["onli-aliexpress"], "https://pt.aliexpress.com/item/1005009876543.html", "o link do produto, não o de afiliado")
        self.assertEqual(partial["Garrafa térmica 1 L"]["vistos"]["onli-aliexpress"]["via"], "api")
        queries = [p[3] for p in self.stores.requests_of("/aliexpress")]
        self.assertTrue(any("Fone" in c for c in queries))
        self.assertFalse(any("Depois+do+limite" in c or "Depois do limite" in c for c in queries), "limite: para as consultas seguintes")
        self.assertEqual([S._is_muted(n, "AliExpress") for n in names], [False, True, True, True], "1.153.0: também os que não foram perguntados")
        self.assertFalse(any("segredo-ali" in str(p) for p in self.stores.requests), "o App Secret não sai, só a assinatura")

    def test_erros_e_respostas_estranhas(self):
        S = self.S
        self.keys()
        S.ALIEXPRESS_API = "http://127.0.0.1:9/sync"
        with self.assertRaisesRegex(S.AliExpressError, "^O AliExpress não respondeu. Tente de novo.$"):
            S.aliexpress_products("x")
        S.ALIEXPRESS_API = self.stores.base + "/aliexpress"
        self.stores.route_list["/aliexpress"] = lambda p: {"error_response": {"code": "Desconhecido", "sub_msg": "Algo deu errado"}}
        with self.assertRaisesRegex(S.AliExpressError, "^O AliExpress recusou a consulta. Veja o motivo no Registro do EconomIA.$"):
            S.aliexpress_products("x")
        self.assertTrue(any("(Algo deu errado)" in str(m) for m in self.log), self.log)
        self.stores.route_list["/aliexpress"] = lambda p: ["solto"]
        self.assertEqual(S.aliexpress_products("x"), [])
        self.stores.route_list["/aliexpress"] = lambda p: {"aliexpress_affiliate_product_query_response": {"resp_result": {"resp_code": 200, "result": None}}}
        self.assertEqual(S.aliexpress_products("x"), [])
        self.stores.route_list["/aliexpress"] = lambda p: {"aliexpress_affiliate_product_query_response": {"resp_result": {"resp_code": 200,
                                                     "result": {"products": [ali_product("Lista solta", "5.00"), "x"]}}}}
        self.assertEqual([x["product_title"] for x in S.aliexpress_products("x")], ["Lista solta"], "products como lista também vale")
        self.assertEqual(S.aliexpress_price({"sale_price": "12,90", "sale_price_currency": "BRL"}), 12.9, "sem o target, o preço em reais")
        self.assertIsNone(S.aliexpress_grade({"evaluate_rate": ""}))

    def test_nada_achado_e_chaves_incompletas(self):
        S = self.S
        S.write_secrets({"aliexpress": {"app_key": " 1 ", "secret": "  "}})
        self.assertFalse(S.aliexpress_ready(), "segredo em branco")
        self.keys()
        cfg = self.config(categorias=["online"], lista=[{"produto": "Vela aromática"}], online={"marketplaces": ["aliexpress"]})
        self.assertEqual(S.search_aliexpress(cfg), [])
        self.assertTrue(any("aliexpress: 0 de 1 item(ns) com preço" in str(m) for m in self.log))
        self.assertEqual(S.online_mkts(cfg), [], "pela API, a IA não procura no AliExpress")


class StoreSites(Base):
    def setUp(self):
        super().setUp()
        self.stores.route_list["/brave"] = self.brave

    def brave(self, p):
        if p.header_map.get("X-Subscription-Token") != "chave-brave":
            return (401, {"error": "unauthorized"})
        self.assertEqual((p.query["country"], p.query["search_lang"]), (["BR"], ["pt-br"]))
        q = p.query["q"][0]
        if q.startswith("Mercado Solaris"):
            return {"web": {"results": [{"url": "https://www.facebook.com/solaris", "title": "Solaris"}, {"url": "https://www.guiamais.com.br/solaris", "title": "Solaris"},
                                        {"url": "https://www.outrosite.com.br/", "title": "Outra coisa"},
                                        {"url": "https://www.solaris.com.br/", "title": "Solaris Supermercados"}]}}
        if q.startswith("Drogaria Lumax"):
            return {"web": {"results": [{"url": "https://x.com/lumax", "title": "Lumax"}, {"url": "https://loja.linktr.ee/lumax", "title": "Lumax"},
                                        {"url": "https://www.saude.exemplo.gov.br/lumax", "title": "Lumax"}, {"url": "https://www.lumax.com.br/", "title": "Lumax"}]}}
        if q.startswith(("Giassi", "supermercado site oficial")):
            return {"web": {"results": [{"url": "https://www.giassi.com.br", "title": "Giassi"}]}}
        return {"web": {"results": []}}

    def test_brave(self):
        S = self.S
        self.assertEqual(S.testar_brave(), {"ok": False, "msg": "Falta a chave do Brave."})
        S.write_secrets({"brave": {"key": "chave-brave"}})
        r = S.testar_brave()
        self.assertEqual((r["ok"], r["msg"]), (True, "Pronta: o EconomIA procura o site das lojas que o mapa não traz."))
        self.assertGreaterEqual(r["cota"]["usadas"], 1)
        self.assertEqual(S.site_via_brave("Mercado Solaris", "Exemplópolis", "chave-brave"), "https://www.solaris.com.br/",
                         "pula rede social, guia e site sem o nome da loja")
        self.assertEqual(S.site_via_brave("Drogaria Lumax", "Exemplópolis", "chave-brave"), "https://www.lumax.com.br/", "um site que termina em x.com.br não é o X")
        n = len(self.stores.requests)
        self.assertIsNone(S.site_via_brave("Supermercado Exemplópolis", "Exemplópolis", "chave-brave"))
        self.assertEqual(len(self.stores.requests), n, "nome só com palavras genéricas: nem busca")
        S.write_secrets({"brave": {"key": "errada"}})
        self.assertEqual(S.testar_brave(), {"ok": False, "msg": "O Brave recusou a chave. Confira em Mais › Configurações › Integrações › Mais fontes de preço."})
        self.stores.route_list["/brave"] = lambda p: (429, {})
        self.assertEqual(S.testar_brave()["msg"], "O Brave pediu para esperar: acabou o limite de buscas do plano. Tente de novo mais tarde.")

    def test_brave_primeiro_depois_a_ia(self):
        S, ha = self.S, self.ha
        S.write_secrets({"brave": {"key": "chave-brave"}})
        cfg = self.config()
        stores = [{"nome": "Mercado Solaris"}, {"nome": "Açougue Boi Dourado", "endereco": "Rua A, 1"}, {"nome": "Mercearia Dona Maria"}]
        ha.ai_answers("site de cada loja", {"lojas": [{"n": 1, "site": "https://www.instagram.com/boidourado"}, {"n": 2, "site": "https://donamaria.com.br"}]})
        r = S.sites_by_ai(cfg, stores)
        self.assertEqual(r, {"mercado solaris": "https://www.solaris.com.br/", "mercearia dona maria": "https://donamaria.com.br"},
                         "Instagram não é site")
        request = ha.ai_calls[0]["instructions"]
        self.assertIn("lojas de Exemplópolis (ES)", request)
        self.assertIn("1) Açougue Boi Dourado (Rua A, 1); 2) Mercearia Dona Maria", request, "a IA só para as que o Brave não achou")
        cache = S.read_json(S.AI_SITES)
        self.assertEqual((cache["mercado solaris"]["via"], cache["acougue boi dourado"]["via"], cache["acougue boi dourado"]["site"]), ("brave", "ia", None))
        n = len(ha.ai_calls), len(self.stores.requests_of("/brave"))
        S.sites_by_ai(cfg, stores)
        self.assertEqual((len(ha.ai_calls), len(self.stores.requests_of("/brave"))), n, "guardado 30 dias, também o \"não tem\"")
        S.sites_by_ai(cfg, stores, force=True)
        self.assertGreater(len(ha.ai_calls), n[0])
        self.assertIn("Use a busca na web agora e ache o site oficial", S.site_instructions([{"nome": "X"}], "", ""))
        self.assertTrue(S.without_site({}, "Mercearia Dona Maria", "", cfg))
        self.assertFalse(S.without_site({"site": "https://x.com.br"}, "Mercearia Dona Maria", "", cfg))
        self.assertFalse(S.without_site({"site": "https://www.instagram.com/x"}, "Atacadão", "", cfg), "rede conhecida")


class PriceTest(Base):
    def proof(self, cat, name, l, cfg=None, force=False):
        S = self.S
        cfg = cfg or self.config()
        memo, cache_f = S.read_json(S.SITE_STORES, {}) or {}, S.read_json(S.FLYERS, {}) or {}
        st = S.testa_preco_loja(cat, name, l, memo, "Exemplópolis", cache_f, cfg, [0], force)
        return st

    def test_cada_caminho(self):
        b = self.stores.base
        st = self.proof("mercados", "Super Vale", {"site": b + "/super-vale/"})
        self.assertEqual((st["como"], st["exemplo"], st["site"]), ("site", "Leite Integral Tirol 1L por R$ 4,59", "127.0.0.1:" + str(self.stores.port) + "/super-vale"))
        self.assertEqual(st["passos"][0], "✓ Site com busca direta, loja do seu CEP.")
        st = self.proof("farmacias", "Farmácia Vida", {"site": b + "/farmavida/"})
        self.assertEqual((st["como"], st["exemplo"]), ("paginas", "Dipirona Monoidratada 500mg 10 Comprimid por R$ 8,90"), "o nome cortado em 40 letras")
        self.assertIn("✓ Lista de produtos do site: 3 páginas.", st["passos"])
        st = self.proof("mercados", "Mercado Site", {"site": b + "/mercadosite/"})
        self.assertEqual((st["como"], st["exemplo"]), ("busca_site", "Leite Integral Tirol 1L por R$ 4,79"))
        st = self.proof("farmacias", "Farmácia do Zé", {"site": b + "/farmaze/"})
        self.assertEqual((st["como"], st["url"]), ("ofertas_site", b + "/farmaze/"))
        self.assertIn("✓ Achei \"dipirona\": Dipirona 500 mg caixa com 10 comprimidos por R$ 7,49.", st["passos"])
        self.stores.pages["/fechado/robots.txt"] = (200, "User-agent: *\nDisallow: /\n", "text/plain")
        st = self.proof("farmacias", "Farmácia Fechada", {"site": b + "/fechado/"}, self.config(usar_ia=False))
        self.assertEqual(st["como"], "nenhum")
        self.assertIn("pede para programas não consultarem os preços", st["passos"][0])
        self.assertEqual(st["passos"][-1], "✗ Não há de onde tirar o preço desta loja.")

    def test_sem_site_rede_social_e_folheto(self):
        S = self.S
        st = self.proof("mercados", "Açougue Boi", {"social": "https://www.facebook.com/boi"})
        self.assertIn("✗ O site desta loja no mapa é o Facebook (www.facebook.com/boi), sem preços para ler.", st["passos"])
        self.assertEqual(st["como"], "ia")
        st = self.proof("mercados", "Mercadinho", {}, self.config(usar_ia=False))
        self.assertEqual(st["passos"][0], "✗ O mapa não traz o site desta loja. Com a chave do Brave em Mais fontes de preço, ou com a IA ligada, o EconomIA procura o site.")
        st = self.proof("mercados", "Boi Dourado", {"social": "https://www.instagram.com/boidourado/"})
        self.assertEqual(st["instagram"], "boidourado")
        self.assertIn("Tem Instagram (@boidourado): ligue o Instagram em Mais › Configurações › Integrações › Mais fontes de preço para ler os encartes.", st["passos"])
        # folheto achado nos sites de encartes; depois, já lido e guardado
        self.stores.pages["/kimbino/mercadinho/"] = (200, '<a href="/kimbino/mercadinho/ofertas-1234567/">x</a>', "text/html")
        st = self.proof("mercados", "Mercadinho", {})
        self.assertEqual(st["como"], "folheto_novo")
        self.assertEqual(st["passos"][-1], "✓ Tem folheto da semana no Kimbino; a IA lê na próxima busca.")
        S.write_json(S.FLYERS, {"itens": {"k:1": {"loja": "Mercadinho", "r": {"ofertas": []}, "ate": "2099-01-01"}}})
        self.assertEqual(self.proof("mercados", "Mercadinho", {})["como"], "folheto")
        st = self.proof("mercados", "Sem Nada", {})
        self.assertTrue(st["passos"][1].startswith("✗ Sem folheto no Kimbino, Seus Folhetos, Portafolhetos e Catálogos Ofertas"), st["passos"])

    def test_marketplace(self):
        S, b = self.S, self.stores.base
        cfg = self.config()
        st = S.testa_marketplace(cfg, "shopee", "Shopee", {})
        self.assertIn("A Shopee tem API de afiliados, que dá preço sem IA: ligue em Mais › Configurações › Integrações › Mais fontes de preço.", st["passos"])
        S.write_secrets({"shopee": {"app_id": "1", "secret": "s"}})
        self.stores.route_list["/shopee"] = lambda p: {"data": {"productOfferV2": {"nodes": [{"productName": "Café Pilão 500g", "priceMin": "19.9"}]}}}
        st = S.testa_marketplace(cfg, "shopee", "Shopee", {})
        self.assertEqual((st["como"], st["exemplo"]), ("api", "Café Pilão 500g por R$ 19,90"))
        S.MKT_SITES["mercadolivre"] = b + "/meli"
        self.stores.pages["/meli/robots.txt"] = (200, "User-agent: *\nDisallow: /api/\n", "text/plain")
        self.stores.pages["/meli/busca"] = (200, LD.format(n="Café Pilão Tradicional 500g", m="Pilão", p="17.90", d="InStock"), "text/html")
        memo = {}
        st = S.testa_marketplace(cfg, "mercadolivre", "Mercado Livre", memo)
        self.assertEqual(st["como"], "busca_site")
        self.assertTrue(memo[b + "/meli"]["marketplace"], "a busca do site entra nas próximas buscas")
        S.MKT_SITES["amazon"] = b + "/amazonfalsa"
        self.stores.pages["/amazonfalsa/robots.txt"] = (200, "User-agent: *\nDisallow: /\n", "text/plain")
        st = S.testa_marketplace(self.config(usar_ia=False), "amazon", "Amazon", {})
        self.assertEqual(st["como"], "nenhum")
        self.assertEqual(st["passos"][0], "O SerpApi traz os preços da Amazon sem IA: ligue em Mais › Configurações › Integrações › Mais fontes de preço.")
        self.assertIn("pede para programas não consultarem os preços", st["passos"][1])

    def test_testar_agora_uma_loja(self):
        S, b = self.S, self.stores.base
        self.config(usar_ia=False)
        self.offers({"categorias": [category("mercados", [("merc-super-vale", "Super Vale", 1.0, {"site": b + "/super-vale/"})]),
                                     category("online", [("onli-amazon", "Amazon", None)])]})
        S.probe_store(S.load_config(), "mercados", "merc-nao-existe")
        self.assertEqual(S.PROBE["resumo"], "Não achei essa loja.")
        S.probe_store(S.load_config(), "mercados", "merc-super-vale")
        self.assertEqual(S.PROBE["resumo"], "Super Vale: achei Leite Integral Tirol 1L por R$ 4,59.")
        self.assertFalse(S.PROBE["rodando"])
        store = S.read_json(S.OFFERS)["categorias"][0]["lojas"][0]
        self.assertEqual(store["preco_fonte"]["como"], "site", "o resultado vai para a loja")
        S.probe_store(S.load_config(), "online", "mkt:shopee")
        sources = S.read_json(S.PROBE_FILE)
        self.assertEqual(sources["online"]["mkt:shopee"]["como"], "nenhum")
        of = S.read_json(S.OFFERS)
        self.assertIn("shopee", next(c for c in of["categorias"] if c["id"] == "online")["fontes_mkt"])

    def test_teste_de_todas_as_lojas(self):
        S, b = self.S, self.stores.base
        cfg = self.config(usar_ia=False, raio_km=2, categorias=["mercados", "farmacias"], lojas={"ignorar": ["farm-ignorada"]})
        self.offers({"categorias": [category("mercados", [("merc-super-vale", "Super Vale", 1.0, {"site": b + "/super-vale/"}),
                                                            ("merc-longe", "Longe", 9.0)]),
                                     category("farmacias", [("farm-farmacia-vida", "Farmácia Vida", 1.0, {"site": b + "/farmavida/"}),
                                                             ("farm-ignorada", "Ignorada", 1.0), ("farm-sem", "Farmácia Sem Site", 1.5)])]})
        self.assertEqual([x[2] for x in S.tracked_stores(cfg, S.read_json(S.OFFERS)["categorias"])], ["Super Vale", "Farmácia Vida", "Farmácia Sem Site"])
        S.probe_stores(cfg)
        self.assertEqual(S.PROBE["resumo"], "Testei 3 lojas: 2 com preço direto do site, 1 sem fonte de preço sem IA.")
        self.assertEqual((S.PROBE["atual"], S.PROBE["total"], S.PROBE["rodando"]), (3, 3, False))


class ScriptsOrder(Base):
    def test_primeiro_o_que_nao_gasta_ia(self):
        S, b = self.S, self.stores.base
        self.stores.catalog["giassi"] = [prod("Leite Integral Tirol 1L", 4.89, "Laticínios/Leites")]
        self.stores.route_list["/shopee"] = lambda p: {"data": {"productOfferV2": {"nodes": [{"productName": "Leite Integral Tirol 1L Caixa com 12", "priceMin": "59.9",
                                                                                         "ratingStar": "4.9", "productLink": "https://shopee.com.br/leite"}]}}}
        S.write_secrets({"shopee": {"app_id": "1", "secret": "s"}})
        S.write_json(S.SITE_STORES, {b + "/farmavida": dict(S.testa_site(b + "/farmavida", "1"), nome="Farmácia Vida", categoria="farmacias", em="2099-01-01T00:00:00+00:00")})
        self.offers({"categorias": [category("farmacias", [("farm-farmacia-vida", "Farmácia Vida", 1.0)])]})
        cfg = self.config(categorias=["mercados", "farmacias", "online"], lista=[{"produto": "Leite integral"}, {"produto": "Dipirona 500 mg"}], online={"marketplaces": ["mercadolivre", "amazon", "shopee"]})
        res, rel, already = S.search_scripts(cfg, cfg["categorias"])
        self.assertEqual(rel["diretas"], ["Angeloni", "Farmácia Vida", "Giassi"])
        self.assertEqual(rel["shopee"], 1)
        self.assertEqual(already, {"mercados": ["Angeloni", "Giassi"], "farmacias": ["Farmácia Vida"], "online": ["Shopee"]})
        self.assertEqual(self.ha.ai_calls, [], "nenhuma chamada de IA")
        self.config(categorias=["mercados"], lista=cfg["lista"], opcoes={"lojas_diretas": False})
        _res, rel, already = S.search_scripts(S.load_config(), ["mercados"])
        self.assertEqual(rel["diretas"], ["Angeloni", "Giassi"], "a chave saiu: o desligado de antes não deixa a casa sem preço")

    def test_uma_fonte_que_quebra_nao_para_as_outras(self):
        S = self.S
        cfg = self.config(categorias=["mercados", "online"], lista=[{"produto": "Leite integral"}], online={"marketplaces": ["mercadolivre", "amazon", "shopee"]})
        S.write_secrets({"shopee": {"app_id": "1", "secret": "s"}})
        line_break = lambda name: (lambda *a, **k: (_ for _ in ()).throw(RuntimeError(name)))  # noqa: E731
        for f in ("direct_search", "search_catalogs", "search_sites", "search_offer_pages", "search_shopee", "search_flyers", "search_instagram"):
            setattr(S, f, line_break(f))
        res, rel, already = S.search_scripts(cfg, cfg["categorias"])
        self.assertEqual((res, rel, already), ([], {}, {}))
        for msg in ("busca direta: direct_search", "páginas de produto: search_catalogs", "busca do site: search_sites",
                    "ofertas do site: search_offer_pages", "shopee: search_shopee", "folhetos: search_flyers", "Instagram: search_instagram"):
            self.assertTrue(any(msg == str(m) for m in self.log), msg)

    def test_o_que_cada_fonte_achou_vai_no_relatorio(self):
        S = self.S
        cfg = self.config(categorias=["mercados", "farmacias"], lista=[{"produto": "Leite integral"}])
        S.direct_search = lambda *a, **k: []
        pair = lambda cid, name: (category(cid, [(cid[:4] + "-" + S.slug(name, 30), name, 1.0)]), {})  # noqa: E731
        S.search_catalogs = lambda *a, **k: [pair("mercados", "Catálogo")]
        S.search_sites = lambda *a, **k: [pair("mercados", "Busca")]
        S.search_offer_pages = lambda cfg, cats, already, items: [pair("farmacias", "Página")] if already == {"mercados": ["Busca", "Catálogo"]} else []
        S.search_instagram = lambda *a, **k: [pair("mercados", "Boi")]
        res, rel, already = S.search_scripts(cfg, cfg["categorias"])
        self.assertEqual(len(res), 4)
        self.assertEqual(rel["diretas"], ["Busca", "Catálogo", "Página"])
        self.assertEqual(rel["instagram"], ["Boi"])
        self.assertEqual(already, {"mercados": ["Busca", "Catálogo"], "farmacias": ["Página"]}, "a página de ofertas sabe quem já tem preço")


class CandidateEdges(Base):
    """Os sites candidatos à busca direta: a cidade do CEP que não vem, lojas com folheto ou sem nome, o link de uma oferta
    online regional e o limite de sites testados por vez."""

    def test_cidade_que_nao_vem_e_lojas_que_nao_contam(self):
        S, b = self.S, self.stores.base
        S.cep_city = lambda cep, cache: (_ for _ in ()).throw(OSError("viacep fora"))
        cfg = self.config()
        market = category("mercados", [("merc-com-folheto", "Com Folheto", 1.0, {"site": b + "/folheto/", "folheto": "u"}),
                                      ("merc-sem-nome", "", 1.0, {"site": b + "/semnome/"}), ("merc-ok", "Loja Ok", 1.0, {"site": b + "/ok/"})])
        market["lojas"].append("lixo")
        online = category("online", [("onli-reg", "Regional", None, {"regional": True}), ("onli-sem", "Sem Link", None, {"regional": True})],
                           offers=[{"rede": "onli-reg", "produto": "Arroz", "fonte": b + "/regional/arroz/p"}, "x"])
        self.offers({"categorias": ["x", market, online]})
        self.assertEqual(S.site_candidates(cfg), {b + "/ok": ("Loja Ok", "mercados"), b + "/regional": ("Regional", "online")},
                         "o folheto já é lido por outro caminho; sem nome não dá para testar; o link da oferta serve de site")

    def test_ate_tantos_sites_novos_por_vez(self):
        S, b = self.S, self.stores.base
        cfg = self.config(lojas={"adicionar": [{"categoria": "mercados", "nome": f"Loja {i}", "site": f"{b}/loja{i}/"} for i in range(4)]})
        tested = lambda: sorted(o for o in S.refreshes_direct(cfg, max_novas=2) if o.startswith(b))  # noqa: E731
        self.assertEqual(tested(), [b + "/loja0", b + "/loja1"], "os outros ficam para a próxima")
        self.assertEqual(len(tested()), 4)


class NoneMarked(Base):
    """Com todas as lojas de Mais › Lojas › Online desmarcadas, o app não procura em nenhuma, nem na tela, nem na fila, nem pelo CorrerIA. Até aqui,
    a lista vazia valia o Mercado Livre e a Amazon, como em quem não escolheu."""
    ITEM = "Café Pilão 500 g"

    def setUp(self):
        super().setUp()
        self.S.write_secrets({"serpapi": {"key": "chave-inventada", "amazon": True, "shopping": True, "ml": True}, "shopee": {"app_id": "1", "secret": "s"},
                               "aliexpress": {"app_key": "1", "secret": "s"}})
        self.stores.route_list["/serpapi"] = lambda p: {}
        self.ha.ai_answers("Pesquisar preços da lista", {"lojas": [], "ofertas": [], "lista": []})
        self.ha.ai_answers("os itens sem preço", {"lista": []})

    def cfg(self, cats=("online",), mkts=(), delivery=False, **kw):
        return self.config(**dict({"categorias": list(cats), "lista": [{"produto": self.ITEM}], "online": {"marketplaces": list(mkts), "mercados_entrega": delivery}}, **kw))

    def outside(self):
        """As consultas às APIs das lojas online, sem a conta do SerpApi, que não gasta busca."""
        return [p[1] for f in ("/serpapi", "/shopee", "/aliexpress") for p in self.stores.requests_of(f)]

    def test_a_lista_vazia_nao_e_quem_nao_escolheu(self):
        S = self.S
        for cfg in (None, {}, {"online": None}, {"online": {"marketplaces": None}}, {"online": {"assinaturas": ["prime"]}}):
            self.assertEqual(S.marked_mkts(cfg), ["mercadolivre", "amazon"], cfg)
        self.assertEqual(S.marked_mkts({"online": {"marketplaces": ["ifood"]}}), ["ifood"])
        cfg = self.cfg()
        self.assertEqual((S.marked_mkts(cfg), S.online_mkts(cfg)), ([], []))
        self.assertEqual([f(cfg) for f in (S.serpapi_amazon_enabled, S.serpapi_ml_enabled, S.shopee_enabled, S.aliexpress_enabled)], [False] * 4, "com as chaves, e nenhuma API")
        self.assertEqual([f(self.cfg(mkts=S.MARKETPLACES)) for f in (S.serpapi_amazon_enabled, S.serpapi_ml_enabled, S.shopee_enabled, S.aliexpress_enabled)], [True] * 4)
        of = {"categorias": [category("online", [("onli-amazon", "Amazon", None), ("onli-mercado-livre", "Mercado Livre", None)])]}
        is_tracking = S.followed_networks(cfg, of)[1]
        self.assertEqual([is_tracking(r) for r in ("onli-amazon", "onli-mercado-livre")], [False, False], "os preços de antes saem")

    def test_a_busca_de_tudo_so_nas_lojas_do_bairro(self):
        S = self.S
        self.cfg(["mercados", "online"])
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"])
        self.assertEqual(self.outside(), [])
        self.assertEqual([c["task_name"] for c in self.ha.ai_calls], [S.task_ai("busca"), S.task_ai("itens")], "os mercados e o item sem preço; o Online, não")
        for c in self.ha.ai_calls:
            self.assertNotRegex(c["instructions"].replace(S.NO_MARKETPLACE, ""), "Amazon|Mercado Livre|\"online\"")

    def test_so_o_online_ligado_a_busca_diz_o_que_falta(self):
        S = self.S
        self.cfg()
        self.assertEqual(S.NO_ONLINE_STORE, "Nenhuma loja online está marcada. Marque as que quiser em Mais › Lojas › Online.")
        self.assertIn(f"var NO_ONLINE = '{S.NO_ONLINE_STORE}';", read_screen(), "a página tira o erro pelo texto quando a pessoa marca uma loja")
        S.request_search("tudo")
        self.waits(lambda: S.SEARCH.get("erro"), 20)
        self.assertEqual(S.SEARCH["erro"], S.NO_ONLINE_STORE)
        S.request_search("itens", [self.ITEM])
        self.waits(lambda: S.SEARCH_ITEMS[S.norm(self.ITEM)]["estado"] == "erro", 20)
        self.assertEqual(S.SEARCH_ITEMS[S.norm(self.ITEM)]["msg"], S.NO_ONLINE_STORE, "no cartão do item")
        for request in ({}, {"itens": [self.ITEM]}):
            with self.assertRaisesRegex(S.ToolError, "^" + S.NO_ONLINE_STORE.replace(".", "[.]") + "$"):
                S.fetch_correria_now(request)
        self.assertEqual((self.outside(), self.ha.ai_calls), ([], []), "nada saiu")
        for has in (dict(mkts=["ifood"]), dict(delivery=True), dict(cats=["mercados", "online"]), dict(lojas={"adicionar": [{"categoria": "online", "nome": "Loja Exemplo"}]})):
            self.assertFalse(S.no_place_to_fetch(self.cfg(**has)), has)

    def test_so_os_mercados_que_entregam(self):
        S = self.S
        cfg = self.cfg(delivery=True)
        requests = {"tudo": S.online_instructions(cfg), "itens": S.focused_instructions(cfg, [self.ITEM], ["online"])}
        for name, txt in requests.items():
            with self.subTest(name):
                self.assertIn(S.NO_MARKETPLACE, txt)
                self.assertEqual((txt.count("Amazon"), txt.count("Mercado Livre")), (1, 1), "só no «não procure»: nem de exemplo")
        self.assertIn(" em mercados da cidade e da região com loja online própria, para entrega no CEP ", requests["tudo"])
        self.assertIn("Mercados que entregam: ", requests["tudo"])
        S.search_items([self.ITEM])
        self.assertEqual((len(self.ha.ai_calls), self.outside()), (1, []))
        marked_list = self.cfg(mkts=["magalu", "americanas"], delivery=True)
        for txt in (S.online_instructions(marked_list), S.focused_instructions(marked_list, [self.ITEM], ["online"])):
            self.assertIn("em Magalu, Americanas", txt)
            self.assertNotIn(S.NO_MARKETPLACE, txt)

    def test_a_pergunta_dos_itens_sem_loja_online(self):
        S = self.S
        cfg = self.cfg(["mercados", "online"])
        self.assertEqual(S.focused_search(cfg, [self.ITEM], ["online"]), [])
        self.assertEqual(self.ha.ai_calls, [], "sem ter onde procurar, não gasta um pedido à IA")
        S.focused_search(cfg, [self.ITEM], ["mercados", "online"])
        self.assertIn('"categoria" é "mercados".', self.ha.ai_calls[0]["instructions"])

    def test_o_procurado_diz_o_porque(self):
        S = self.S
        for mkts, state in (((), "nenhuma"), (("shopee", "amazon"), "pela_api")):
            with self.subTest(state):
                self.cfg(["mercados", "online"], mkts)
                S.search_items([self.ITEM])
                self.assertEqual(S.read_json(S.SEARCHED_ONES)[S.norm(self.ITEM)]["ia"], {"mkts": [], "estado": state})

    def test_o_site_da_loja_online_so_com_ela_marcada(self):
        S, b = self.S, self.stores.base
        self.stores.pages["/meli/robots.txt"] = (200, "User-agent: *\nDisallow: /api/\n", "text/plain")
        self.stores.pages["/meli/busca"] = (200, LD.format(n="Café Pilão Tradicional 500g", m="Pilão", p="17.90", d="InStock"), "text/html")
        S.MKT_SITES["mercadolivre"] = b + "/meli"
        memo = {}
        S.testa_marketplace(self.cfg(mkts=["ifood"]), "mercadolivre", "Mercado Livre", memo)  # o Testar agora guarda a busca do site
        S.write_json(S.SITE_STORES, memo)
        self.stores.requests.clear()
        self.assertEqual((S.search_sites(self.cfg()), self.stores.requests_of("/meli")), ([], []))
        [(cat, partial)] = S.search_sites(self.cfg(mkts=["mercadolivre"]))
        self.assertEqual((cat["id"], list(partial[self.ITEM]["precos"])), ("online", ["onli-mercado-livre"]))
        # a que tem busca direta (VTEX), igual
        S.write_json(S.SITE_STORES, {b + "/solaris-online": {"nome": "Sam's Club", "categoria": "online", "marketplace": True, "vtex": True, "permite": True, "em": "2099-01-01"}})
        S.refreshes_direct(self.cfg())
        found = lambda: [v["nome"] for v in S.VTEX_FOUND.values() if not v.get("da_casa")]  # noqa: E731
        self.assertEqual(found(), [])
        S.refreshes_direct(self.cfg(mkts=["samsclub"]))
        self.assertEqual(found(), ["Sam's Club"])

    def test_o_google_shopping_so_com_loja_para_aproveitar(self):
        S = self.S
        self.assertEqual((S.search_serpapi_shopping(self.cfg(), ["online"]), self.outside()), ([], []), "cada item gasta uma busca do plano")
        S.search_serpapi_shopping(self.cfg(mkts=["magalu"]), ["online"])
        self.assertEqual(len(self.outside()), 1)
        S.serpapi.forget_answers()
        self.offers({"categorias": [category("mercados", [("merc-mercado-solaris", "Mercado Solaris", 0.5)])]})
        S.search_serpapi_shopping(self.cfg(["mercados", "online"]), ["mercados", "online"])
        self.assertEqual(len(self.outside()), 2, "a loja do bairro")

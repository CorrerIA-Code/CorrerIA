"""O teste de preço de cada loja, no limite: o site que já se conhece, a loja na distância exata, o Instagram e os folhetos guardados, o marketplace e o
que fica de um teste para o outro. Casa inventada (Loja Sol, Mercado Lua, Exemplópolis)."""
import unittest

from support import CEP, OneServer

SITE = "https://sol.exemplo.com"
OPEN = {"paginas": True, "vtex": False, "permite": False}


class Base(OneServer):
    def setUp(self):
        S = self.S
        self.P, self.city, self.again = S.price_test, [], []
        self.swap(S.stores_direct, test_again=self.visit, network_site=lambda n, c: self.city.append(c))
        self.swap(S.offers_page, site_search=lambda *a: [], site_offers=lambda *a: ([], []))
        self.swap(S.price_test.catalog, download_catalog=lambda o, m: {"urls": []})
        self.swap(S.weekly, find_flyers=lambda t, c: (None, None, []))

    def visit(self, memo, o, cep, name, cat):
        self.again.append(o)
        return dict(OPEN)

    def probe(self, l, memo=None, cfg=None, flyers=(0,), cache=None, force=False):
        return self.P.testa_preco_loja("mercados", "Loja Sol", l, {SITE: memo} if memo else {}, "Exemplópolis", cache or {}, {"cep": CEP, "usar_ia": False, **(cfg or {})}, list(flyers), force)

    def said(self, st, words):
        return [p for p in st["passos"] if words in p]


class TheStore(Base):
    def test_who_is_followed(self):
        """A loja na distância exata entra, e a distância é a da casa (2 km, se ela não disse)."""
        cat = {"id": "mercados", "redes": [{"id": "sol", "nome": "Loja Sol"}, {"id": "lua", "nome": "Mercado Lua"}],
               "lojas": [{"rede": "sol", "distancia_km": 2}, {"rede": "lua", "distancia_km": 3}]}
        of = ["torta", {"id": "online", "lojas": [{"rede": "x"}]}, cat]
        for km, want in ((None, ["sol"]), (2, ["sol"]), (3, ["sol", "lua"]), (1, [])):
            self.assertEqual([r for _, r, _, _ in self.P.tracked_stores({"raio_km": km}, of)], want, km)

    def test_the_site_the_person_wrote(self):
        """O site da loja cadastrada é o testado; a loja cadastrada sem site, a de outro nome e uma linha torta não atrapalham."""
        mine = {"lojas": {"adicionar": ["torta", {"nome": "Loja Sol"}, {"nome": "Mercado Lua", "site": "https://lua.exemplo.com"}, {"nome": "Loja Sol, Centro", "site": SITE}]}}
        self.assertEqual(self.probe({}, OPEN, mine)["site"], "sol.exemplo.com")
        self.assertEqual(self.again, [])
        self.assertIsNone(self.probe({}, OPEN, {"lojas": {"adicionar": [{"nome": "Loja Sol"}]}})["site"])

    def test_what_is_known_is_not_asked_again(self):
        """O site já conhecido não é visitado de novo; o que não respondeu e o Testar agora, sim."""
        for memo, force, want in ((OPEN, False, []), ({"sem_resposta": True}, False, [SITE]), (OPEN, True, [SITE]), (None, False, [SITE])):
            self.again.clear()
            self.probe({"site": SITE}, memo, force=force)
            self.assertEqual(self.again, want, (memo, force))

    def test_closed_to_programs(self):
        """O site de busca direta que não deixa programas entrarem: diz isso, e a IA é quem pesquisa. O que deixa não é «barrado»."""
        st = self.probe({"site": SITE}, {"vtex": True, "permite": False, "paginas": False}, {"usar_ia": True})
        self.assertEqual(st["passos"][0], "✗ O site sol.exemplo.com pede para programas não consultarem os preços.")
        self.assertEqual((st["como"], st["passos"][-1]), ("ia", "✓ O preço desta loja vem da busca na web da IA, que pesquisa em seu nome."))
        st = self.probe({"site": SITE}, OPEN, {"usar_ia": True})
        self.assertEqual(st["passos"][-1], "Preço só pela busca na web com IA.")

    def test_the_site_that_did_not_say(self):
        """Não disse qual loja atende: não é o mesmo que não entregar no CEP."""
        known, refused = {"vtex": True, "permite": True, "paginas": False}, "não entrega no seu CEP"
        def fell(k, cep):
            raise OSError("caiu")
        self.swap(self.S.stores_direct, direct_region=fell)
        st = self.probe({"site": SITE}, known)
        self.assertEqual((len(self.said(st, "não disse qual loja")), len(self.said(st, refused))), (1, 0))
        self.swap(self.S.stores_direct, direct_region=lambda k, cep: (None, None))
        self.assertEqual(len(self.said(self.probe({"site": SITE}, known), refused)), 1)

    def test_the_price_found_ends_it(self):
        """Achou o preço na busca do site: a lista de produtos dele nem é baixada."""
        down = []
        self.swap(self.P.catalog, download_catalog=lambda o, m: down.append(o) or {"urls": []})
        self.swap(self.S.offers_page, site_search=lambda *a: [{"produto": "Leite Sol 1 L", "preco": 5.5}, {"produto": "Leite Lua 1 L", "preco": 4.25}])
        st = self.probe({"site": SITE}, OPEN)
        self.assertEqual((st["como"], st["exemplo"], down), ("busca_site", "Leite Lua 1 L por R$ 4,25", []))

    def test_another_product_with_a_price(self):
        """Sem leite no site, testa outro produto: o que não abre e o que está sem preço são pulados."""
        pages = {"/a": None, "/b": {"nome": "Areia", "preco": 0, "disponivel": True}, "/c": {"nome": "Cama", "preco": 90.0, "disponivel": False}, "/d": {"nome": "Osso", "preco": 7.9, "disponivel": True}}
        self.swap(self.P.catalog, download_catalog=lambda o, m: {"urls": list(pages)}, search_catalog=lambda *a: [], product_price=lambda o, cat, u: pages[u], looks_like_product=lambda u: 0)
        st = self.probe({"site": SITE}, OPEN)
        self.assertEqual((st["como"], st["exemplo"]), ("paginas", "Osso por R$ 7,90"))

    def test_how_many_pages(self):
        for pages, want in ((["u"], "sem IA."), (["u", "v"], "sem IA (2 páginas).")):
            self.swap(self.S.offers_page, site_offers=lambda *a, pages=pages: ([{"produto": "Leite Sol", "preco": 5}], pages))
            self.assertEqual(self.probe({"site": SITE}, OPEN)["passos"][-2], "✓ A página do site mostra 1 produto(s) com preço, lidos " + want)

    def test_no_site_no_one_to_look(self):
        """A dica da chave do Brave só aparece para quem não tem nem ela nem a IA."""
        for ai, brave, want in ((False, "", 1), (False, "k", 0), (True, "", 0)):
            self.swap(self.S.sites, brave_key=lambda brave=brave: brave)
            self.assertEqual(len(self.said(self.probe({}, cfg={"usar_ia": ai}), "chave do Brave")), want, (ai, brave))

    def test_flyers_kept_from_instagram(self):
        """Vale o encarte desta loja que ainda não venceu; o de outra, o vencido e o que a IA não leu, não."""
        S = self.S
        good = {"handle": "lojasol", "r": [1], "ate": "2099-12-31"}
        self.swap(S.instagram, insta_ready=lambda: True, insta_posts=lambda *a: ([], None), flyer_posts=lambda p: [])
        for kept, want in ((good, "instagram"), ({**good, "handle": "outra"}, "nenhum"), ({**good, "ate": "2020-01-01"}, "nenhum"), ({**good, "r": None}, "nenhum")):
            S.write_json(S.instagram.INSTAGRAM, {"lidos": {"1": kept}})
            self.assertEqual(self.probe({"social": "https://www.instagram.com/lojasol"})["como"], want, kept)

    def test_where_there_is_no_flyer(self):
        """A frase dos sites de folheto sem esta loja, com um, dois e três; e, depois de oito procuras, para de procurar."""
        S = self.S
        for names, said, want in ((("Um",), {}, "✗ Sem folheto no Um."), (("Um", "Dois"), {}, "✗ Sem folheto no Um e Dois."), (("Um", "Dois", "Três"), {}, "✗ Sem folheto no Um, Dois e Três."),
                            (("Um", "Dois"), {"Dois": "fora do ar"}, "✗ Sem folheto no Um; Dois: fora do ar.")):
            self.swap(S.flyer_sites, AGGREGATORS=[{"nome": n} for n in names])
            self.swap(S.weekly, find_flyers=lambda t, c, said=said: (t.update(_diag=said), None, []))
            self.assertIn(want, self.probe({})["passos"])
        self.assertEqual([len(self.said(self.probe({}, flyers=(n,)), "Sem folheto")) for n in (7, 8)], [1, 0])


class AllStores(Base):
    def setUp(self):
        super().setUp()
        S = self.S
        self.passed = []
        self.swap(S.stores_direct, refreshes_direct=lambda *a, **k: None)
        self.swap(S.postal_code, cep_city=lambda cep, cache: ("Exemplópolis", "SP"))
        self.swap(S.sites, sites_by_ai=lambda cfg, missing, **k: {"loja sol": SITE}, left_to_ask=lambda *a: self.left, without_site=self.without_site)
        self.swap(S.price_test, store_clubs=lambda *a: self.clubs, testa_preco_loja=self.one)
        self.left, self.clubs, self.cities = 0, 0, []
        S.write_json(S.OFFERS, {"categorias": [{"id": "farmacias", "redes": [{"id": "luz", "nome": "Farmácia Luz"}], "lojas": []},
            {"id": "mercados", "redes": [{"id": "lua", "nome": "Mercado Lua"}, {"id": "sol", "nome": "Loja Sol"}, {"id": "so-nome", "nome": "Empório"}],
             "lojas": [{"rede": "lua", "site": "https://lua.exemplo.com"}, {"rede": "sol"}]},
            {"id": "online", "redes": [{"id": "x1", "nome": "Shopee"}], "lojas": []}]})
        S.write_json(S.PROBE_FILE, {"mercados": {"loja antiga": {"como": "site"}}})
        S.write_json(S.SITE_STORES, {SITE: {"vtex": True}})
        S.write_json(S.FLYERS, {"itens": {"f": {"loja": "Loja Sol"}}})

    def without_site(self, l, name, city, cfg):
        self.cities.append(city)
        return name == "Loja Sol"

    def one(self, cat, name, l, memo, city, cache, cfg, searches, force=False):
        self.passed.append((name, l.get("_site_ia"), city, sorted(memo), sorted(cache.get("itens") or {})))
        return {"como": "ia", "passos": [], "exemplo": None}

    def whole(self):
        self.P.probe_stores({"cep": CEP})
        return self.P.PROBE["resumo"]

    def test_all_of_them(self):
        """O site que a IA achou, a cidade, os sites e os folhetos já conhecidos chegam ao teste; o resultado das outras lojas continua."""
        self.assertEqual(self.whole(), "Testei 2 lojas: 2 só pela busca com IA.")
        self.assertEqual(self.passed, [("Mercado Lua", None, "Exemplópolis", [SITE], ["f"]), ("Loja Sol", SITE, "Exemplópolis", [SITE], ["f"])])
        self.assertEqual(set(self.cities), {"Exemplópolis"})
        self.assertEqual(sorted(self.S.read_json(self.S.PROBE_FILE)["mercados"]), ["loja antiga", "loja sol", "mercado lua"])

    def test_the_summary_in_one_and_in_many(self):
        for clubs, left, want in ((1, 1, " Benefícios do clube de 1 rede. Falta procurar o site de 1 loja: toque de novo em Encontrar lojas."),
                                  (2, 2, " Benefícios do clube de 2 redes. Falta procurar o site de 2 lojas: toque de novo em Encontrar lojas.")):
            self.clubs, self.left = clubs, left
            self.assertEqual(self.whole().split("IA.", 1)[1], want)

    def test_only_one(self):
        """O Testar agora de uma loja: a da categoria e da rede certas, com o que já se sabe dela."""
        self.P.probe_store({"cep": CEP}, "mercados", "sol")
        self.assertEqual(self.passed, [("Loja Sol", SITE, "Exemplópolis", [SITE], ["f"])])
        self.assertEqual(set(self.cities), {"Exemplópolis"})
        self.assertEqual(sorted(self.S.read_json(self.S.PROBE_FILE)["mercados"]), ["loja antiga", "loja sol"])
        self.P.probe_store({"cep": CEP}, "mercados", "so-nome")
        self.assertEqual(self.P.PROBE["resumo"], "Não achei essa loja.")

    def test_the_marketplace_by_its_name(self):
        """A loja da internet que é um marketplace é testada como ele; um mercado do bairro com o mesmo nome, não."""
        asked = []
        self.swap(self.P, testa_marketplace=lambda cfg, mid, name, memo: asked.append((mid, name)) or {"como": "api", "passos": [], "exemplo": "Café por R$ 10"})
        self.P.probe_store({"cep": CEP}, "online", "x1")
        self.assertEqual((asked, self.P.PROBE["resumo"]), ([("shopee", "Shopee")], "Shopee: achei Café por R$ 10."))
        self.P.probe_store({"cep": CEP}, "mercados", "lua")
        self.assertEqual((len(asked), self.passed[-1][0]), (1, "Mercado Lua"))

    def test_the_marketplace_that_does_not_answer(self):
        """Fora do ar não é «barrado»: a frase da IA muda, e o motivo é o do site."""
        S = self.S
        self.swap(S.price_test.store_list, MKT_SITES={"magalu": "https://www.magalu.exemplo.com"})
        for got, first, last in (({"sem_resposta": True, "erro": "demorou demais"}, "✗ O site magalu.exemplo.com demorou demais.", "Preço só pela busca na web com IA."),
                                 ({"sem_resposta": True}, "✗ O site magalu.exemplo.com não respondeu.", "Preço só pela busca na web com IA."),
                                 ({"paginas": True}, "✗ O site magalu.exemplo.com não deixa o EconomIA ler os preços.", "Preço só pela busca na web com IA."),
                                 ({"paginas": False}, "✗ O site magalu.exemplo.com pede para programas não consultarem os preços.", "✓ O preço deste marketplace vem da busca na web da IA, que pesquisa em seu nome.")):
            self.swap(S.stores_direct, testa_site=lambda o, cep, got=got: got)
            self.assertEqual(self.P.testa_marketplace({"cep": CEP}, "magalu", "Magalu", {})["passos"][-2:], [first, last])


if __name__ == "__main__":
    unittest.main()

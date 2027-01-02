"""A página de ofertas e a busca do site, no limite: o que é nome de produto, o que é parcela, o preço riscado, o que já venceu, a página guardada, e a loja
que para de responder no meio. Casa inventada (Loja Sol, Mercado Lua)."""
import unittest
from datetime import datetime, timedelta, timezone

from support import CEP, OneServer

SITE = "https://sol.exemplo.com"


def ago(**kw):
    return (datetime.now(timezone.utc) - timedelta(**kw)).isoformat(timespec="seconds")


class Reading(OneServer):
    def setUp(self):
        self.P = self.S.offers_page

    def test_what_looks_like_a_name(self):
        """De 6 a 140 letras, com duas palavras e no máximo um terço de números."""
        for name, want in (("sal eu", True), ("sal e", False), ("sal u", False), (("leite sol " * 14), True), ("leite sol " * 14 + "x", False), ("leit sol1234", True), ("leit sol12345", False),
                           ("cod ab 1234567890", False), ("Promocional", False), ("Arroz Sol 5 kg", True), ("ab cd", False)):
            self.assertEqual(self.P.looks_like_name(name), want, (len(name), name))

    def test_the_installments_go_out(self):
        """Só o quadro das parcelas sai; o resto dos dados fica inteiro, também quando há dois."""
        self.assertEqual(self.P.sem_parcelas('{"a":1,"installments":[{"preco":2},{"preco":3}],"b":4,"parcelas":{"valor":5},"c":6}'), '{"a":1,,"b":4,,"c":6}')
        self.assertEqual(self.P.sem_parcelas('{"installments":[],"preco":9}'), '{,"preco":9}')

    def json(self, *rows):
        return "<script>window.dados = [" + ",".join(rows) + "]; var enfeite = 'para passar de cinquenta letras';</script>"

    def test_the_data_in_the_page(self):
        """O que custa menos de R$ 1 é produto; um recado com preço do lado, não."""
        ofs = self.P.embedded_offers_json(self.json('{"name":"Bala Sol 10 g","price":0.99}', '{"name":"Frete grátis para todos","price":150.0}', '{"name":"Arroz Sol 5 kg","price":20.5}'))
        self.assertEqual([(o["produto"], o["preco"]) for o in ofs], [("Bala Sol 10 g", 0.99), ("Arroz Sol 5 kg", 20.5)])
        self.assertEqual([o["preco"] for o in self.P.page_offers("<p>Bala Sol 10 g</p><p>R$ 0,99</p>")], [0.99])

    def test_the_same_product(self):
        """Uma palavra só não basta; com duas, o nome menor tem de caber no maior."""
        for a, b, want in (("Café", "Café Sol 500 g", False), ("Café Sol", "Café Sol 500 g", True), ("Café Sol", "Café Lua 500 g", False), ("Café", "café", True)):
            self.assertEqual(self.P.mesmo_produto(a, b), want, (a, b))

    def test_the_struck_price(self):
        """O riscado é o de antes, só se for maior; quando é o único da página, é o preço."""
        for html, want in (("<p>Arroz Sol</p><del>R$ 30,00</del><p>R$ 20,00</p>", (20.0, 30.0)), ("<p>Arroz Sol</p><del>R$ 20,00</del><p>R$ 20,00</p>", (20.0, None)),
                           ("<p>Arroz Sol</p><del>R$ 30,00</del>", (30.0, None))):
            self.assertEqual([(o["preco"], o["preco_normal"]) for o in self.P.offers_text(html)], [want], html)

    def test_the_rest_of_the_name(self):
        """O pedaço que continua o nome entra nele, com maiúscula ou não; o outro produto e o que passaria de 140 letras, não."""
        for second, want in (("Caixa com 30 comprimidos", "Remédio Sol Caixa com 30 comprimidos"), ("sabor morango", "Remédio Sol sabor morango"), ("Vitamina Lua", "Vitamina Lua")):
            self.assertEqual(self.P.offers_text(f"<p>Remédio Sol</p><p>{second}</p><p>R$ 9,00</p>")[0]["produto"], want)
        long = "caixa com " + "muitos " * 18
        self.assertEqual(self.P.offers_text(f"<p>Remédio Sol da Ana</p><p>{long}</p><p>R$ 9,00</p>")[0]["produto"], long.strip())

    def test_guess_only_when_little_is_published(self):
        """Com três produtos publicados, o texto solto da página não entra; com dois, entra. O repetido conta uma vez."""
        known = lambda n: [{"nome": f"Arroz Sol {i} kg", "preco": 10.0 + i} for i in range(1, n + 1)]
        text = "<p>Feijão Lua 1 kg</p><p>R$ 8,00</p>"
        for n in (2, 1):  # mais o primeiro, repetido
            self.swap(self.P.catalog, produtos_publicados=lambda html, n=n: known(n) + known(1))
            names = [o["produto"] for o in self.P.page_offers(text)]
            self.assertEqual((len(names), "Feijão Lua 1 kg" in names), ((2, False), (2, True))[n == 1])


class Kept(OneServer):
    PAGE = SITE + "/ofertas"

    def setUp(self):
        self.P, self.opened = self.S.offers_page, []
        self.html = "<p>Arroz Sol 5 kg</p><p>R$ 20,00</p>"
        self.swap(self.P.web, page_txt=lambda url: self.opened.append(url) or self.html)
        self.swap(self.P.page_browser, read=lambda url, html: (None, {}), is_stale=lambda g: False)
        self.S.write_json(self.P.OFFER_PAGES, {})

    def test_valid_until_today(self):
        """A oferta que vale até hoje ainda vale; a de ontem, não."""
        self.swap(self.P.dates, today_br=lambda: "2026-06-20")
        for day, n in (("20/06/2026", 1), ("19/06/2026", 0), ("01/07/2026", 1)):
            self.html = f"<p>Arroz Sol 5 kg</p><p>R$ 20,00</p><p>Ofertas válidas até {day}</p>"
            self.assertEqual(len(self.P.read_offers_page(self.PAGE, [], True)[0]), n, day)

    def test_links_to_other_offers(self):
        """Segue só as páginas de ofertas do mesmo site."""
        self.html += '<a href="/promocoes">a</a><a href="/contato">b</a><a href="https://outro.exemplo.com/ofertas">c</a><a href="/ofertas/">d</a>'
        self.assertEqual(self.P.read_offers_page(self.PAGE, [], True)[1], [SITE + "/promocoes"])

    def test_the_old_page_goes_out(self):
        """O que foi lido há mais de três dias sai do guardado; o de ontem fica."""
        S = self.S
        S.write_json(self.P.OFFER_PAGES, {"velha": {"em": ago(days=4), "ofertas": []}, "ontem": {"em": ago(days=1), "ofertas": []}})
        self.P.read_offers_page(self.PAGE, [], True)
        self.assertEqual(sorted(S.read_json(self.P.OFFER_PAGES)), sorted([self.PAGE, "ontem"]))

    def test_the_search_that_found_stops(self):
        """Achou: não procura de novo com menos palavras. Não achou: procura, uma vez."""
        self.swap(self.P.match, core_term=lambda t: "álcool", home_list=lambda t, names: ["Perfumado" in n for n in names])
        self.html = "<p>Álcool Perfumado Sol 1 L</p><p>R$ 9,00</p>"
        info = {"busca": "/busca?q={}"}
        self.assertEqual(len(self.P.site_search(SITE, info, "álcool perfumado")), 1)
        self.assertEqual(len(self.opened), 1)
        self.html = "<p>Álcool Comum Lua 1 L</p><p>R$ 9,00</p>"
        self.opened.clear()
        self.assertEqual(self.P.site_search(SITE, info, "álcool perfumado"), [])
        self.assertEqual(self.opened, [SITE + "/busca?q=%C3%A1lcool%20perfumado", SITE + "/busca?q=%C3%A1lcool"])


class Searching(OneServer):
    def setUp(self):
        S = self.S
        self.P, self.sent = S.offers_page, []
        self.swap(S.offers_page.time, sleep=lambda s: None)
        self.swap(S.offers_page.results, normalize=lambda cat, raw, cfg: self.sent.append((cat, raw)) or raw)
        self.cfg = {"cep": CEP, "lista": [{"produto": p} for p in ("Arroz", "Feijão", "Sal", "Óleo", "Café")]}

    def test_it_stops_in_the_middle(self):
        """Respondeu um item e falhou nos três seguintes: a loja não respondeu, e os preços de antes dela ficam."""
        S, asked = self.S, []
        S.write_json(S.SITE_STORES, {SITE: {"nome": "Loja Sol", "busca": "/b?q={}"}})
        def search(origin, info, term, force=False):
            asked.append(term)
            if len(asked) > 1:
                raise OSError("caiu")
            return [{"produto": "Arroz Sol 5 kg", "preco": 20.0}]
        mute = []
        self.swap(S.offers_page, site_search=search)
        self.swap(S.silent_stores, _went_mute=lambda name, whole=False: mute.append(name))
        self.swap(S.offers_page.search_prompts, store_category=lambda name, near: "mercados")
        self.P.search_sites(self.cfg)
        self.assertEqual((asked, mute), (["Arroz", "Feijão", "Sal", "Óleo"], ["Loja Sol"]))
        self.assertEqual([(c, r["lojas"]) for c, r in self.sent], [("mercados", [{"rede": "Loja Sol", "site": SITE, "fontes": ["Site"]}])])

    def test_the_online_store_is_not_in_the_neighborhood(self):
        """O marketplace achado pela busca do site dá preço, mas não vira loja do bairro."""
        S = self.S
        S.write_json(S.SITE_STORES, {SITE: {"nome": "Magalu", "busca": "/b?q={}", "marketplace": True}})
        self.swap(S.offers_page, site_search=lambda *a: [{"produto": "Arroz Sol 5 kg", "preco": 20.0}])
        self.swap(S.offers_page.search_prompts, marked_mkts=lambda cfg: ["magalu"])
        self.P.search_sites(self.cfg)
        self.assertEqual([(c, r["lojas"]) for c, r in self.sent], [("online", [])])

    def test_the_pages_of_each_kind(self):
        """Só as categorias pedidas, com o que já se sabe do site; e a vez de cada página fica guardada."""
        S, read = self.S, []
        page = lambda s: {"como": "ofertas_site", "url": f"https://{s}.exemplo.com/ofertas", "nome": s}
        S.write_json(S.PROBE_FILE, {"mercados": {"sol": page("sol")}, "farmacias": {"lua": page("lua")}, "petshops": None})
        S.write_json(S.SITE_STORES, {"https://sol.exemplo.com": {"regras": ["r"]}})
        S.write_json(S.turns.TURNS, {"paginas": {"https://lua.exemplo.com/ofertas": {"": "2026-06-01"}, "https://saiu.exemplo.com": {"": "2026-06-01"}}})
        self.swap(S.offers_page, site_offers=lambda url, info: read.append((url, info)) or ([], [url]))
        self.P.search_offer_pages(self.cfg, ["mercados"], {})
        self.assertEqual(read, [("https://sol.exemplo.com/ofertas", {"regras": ["r"]})])
        self.assertEqual(sorted(S.read_json(S.turns.TURNS)["paginas"]), ["https://lua.exemplo.com/ofertas", "https://sol.exemplo.com/ofertas"])
        read.clear()
        self.P.search_offer_pages(self.cfg, None, {})
        self.assertEqual(len(read), 2)


if __name__ == "__main__":
    unittest.main()

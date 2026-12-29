"""O preço que só aparece num navegador, pelo Leitor de página do CorrerIA: a página do produto e a de ofertas, só depois da leitura simples, com o limite por hora
e o que fica guardado. A loja é a de mentira do support.py, e o que o CorrerIA devolve também."""
import sys
import unittest.mock as mock

from support import APP, Cenario

if APP not in sys.path:
    sys.path.insert(0, APP)
from shared import robots  # noqa: E402

SHELL = '<html><body><div id="root"></div><script src="/app.js"></script></body></html>'
PRODUCT = '<h1>Leite Integral Tirol 1L</h1><script type="application/ld+json">{"@type":"Product","name":"Leite Integral Tirol 1L","offers":{"price":4.99}}</script>'
OFFERS = "<p>Ofertas válidas até 30/12/2099</p><div><h3>Arroz Tio João 5 kg</h3><b>R$ 24,90</b></div><a href='/ofertas-da-semana'>Ofertas</a>"


class PageBrowser(Cenario):
    def setUp(self):
        super().setUp()
        import integrations.page_browser as page_browser  # só existe depois que o servidor carrega
        from flyers import store_site
        page_browser.PACE.recent.clear()
        self.F = store_site
        self.B, self.asked, self.on, self.answer = page_browser, [], True, PRODUCT
        self.url = self.lojas.base + "/mk/leite/p"
        self.lojas.paginas["/mk/leite/p"] = (200, SHELL, "text/html")

        def read(arq, key, app, url, log=None):
            self.asked.append((app, url))
            if isinstance(self.answer, Exception):
                raise self.answer
            return {"html": self.answer}
        for name, value in (("is_on", lambda arq: self.on), ("read", read)):
            p = mock.patch.object(self.B.rendered_page, name, value)
            p.start()
            self.addCleanup(p.stop)

    def price(self, cat):
        r = self.S.preco_produto(self.lojas.base + "/mk", cat, self.url)
        return r and r["preco"]

    def test_the_price_of_a_product(self):
        cat = {}
        self.assertEqual(self.price(cat), 4.99)
        self.assertEqual(self.price(cat), 4.99)
        self.assertEqual(self.asked, [("economia", self.url)], "guardado por um dia, como sempre")

    def test_only_when_the_simple_page_has_no_price(self):
        for page in (PRODUCT, "<h1>Leite</h1><p>Produto esgotado</p><script>1</script>", "<p>De R$ 9,90</p><script>1</script>"):
            self.lojas.paginas["/mk/leite/p"] = (200, page, "text/html")
            self.price({})
        self.lojas.paginas["/mk/leite/p"] = (403, "não", "text/html")
        self.assertIsNone(self.price({}))
        self.assertEqual(self.asked, [], "a loja que recusou não se pede no navegador")

    def test_off_it_stays_as_today_until_it_is_turned_on(self):
        cat, self.on = {}, False
        self.assertIsNone(self.price(cat))
        self.assertIsNone(self.price(cat))
        self.assertEqual(len(self.lojas.pedidos_de("/mk/leite/p")), 1, "a resposta vazia fica guardada, como sempre")
        self.on = True
        self.assertEqual(self.price(cat), 4.99, "ligado, a vazia de antes não vale mais")

    def test_what_the_reader_does_not_read(self):
        cat, unread = {}, self.B.Unread
        self.answer = unread("O limite acabou.", "limit")
        self.assertIsNone(self.price(cat))
        self.assertEqual(cat, {}, "amanhã tenta de novo")
        self.answer = unread("O site não deixa.", "robots")
        self.assertIsNone(self.price(cat))
        self.assertIsNone(self.price(cat))
        self.assertEqual(len(self.asked), 2, "o que o site não deixa fica guardado")

    def test_the_limit_of_the_hour(self):
        with mock.patch.object(self.B.PACE, "per_hour", 2):
            self.assertEqual([self.price({}) for _ in range(4)], [4.99, 4.99, None, None])
        self.assertEqual(len(self.asked), 2)

    def test_the_offers_page(self):
        self.answer = OFFERS
        read = lambda **k: self.S.le_pagina_ofertas(self.url, [], **k)
        offers, links = read()
        self.assertEqual([(o["produto"], o["preco"]) for o in offers], [("Arroz Tio João 5 kg", 24.9)])
        self.assertEqual(links, [self.lojas.base + "/ofertas-da-semana"])
        self.answer = OFFERS.replace("2099", "2020")
        self.assertEqual(read(forcar=True)[0], [], "a vencida também fica de fora")
        self.assertIsNone(self.S.le_pagina_ofertas(self.url, robots.parse_rules("User-agent: *\nDisallow: /")))
        self.assertEqual(len(self.asked), 2)
        self.answer = self.B.Unread("O limite acabou.", "limit")
        self.assertEqual(read(forcar=True)[0], [])
        self.answer = OFFERS
        self.on = False
        self.assertEqual(read(forcar=True), ([], []))
        self.on = True
        self.assertEqual(len(read()[0]), 1)

    def test_the_flyer_of_a_store(self):
        store = {"nome": "Mercado Exemplo", "site": self.url, "categoria": "mercados"}
        self.answer = "<p>Ofertas da semana. " + "Arroz Tio João 5 kg. " * 20 + "</p>"
        sent = []
        with mock.patch.object(self.F.requests, "chamar_ai_task", side_effect=lambda task, text, **k: sent.append(text) or {}):
            self.F.ler_encarte(store, self.config())
        self.assertIn("Arroz Tio João", sent[0], "a IA recebe o texto da página pronta")
        self.on = False
        with self.assertRaisesRegex(self.S.ErroBusca, r"não achei encarte nem ofertas no site \(ele só abre num navegador\)\. No CorrerIA, ligue Mais"):
            self.F.ler_encarte(store, self.config())

    def test_where_to_turn_it_on(self):
        self.assertEqual(self.B.advice(), "")
        self.on = False
        self.assertEqual(self.B.advice(), " No CorrerIA, ligue Mais › Configurações › Integrações › Leitor de página.")
        self.assertIsNone(self.B._file(), "com a opção CorrerIA desligada aqui, nada é pedido")

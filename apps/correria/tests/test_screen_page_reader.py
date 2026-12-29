"""Na tela: o cartão Leitor de página em Configurações › Integrações. O servidor é o de verdade; o navegador, o Crawl4AI e os sites são de mentira;
CORRERIA_PRINTS=<pasta> guarda as fotos."""
from integrations import crawl4ai
from integrations.page_reader import NOT_OPEN, Refused
from tests.fake_sites import SHOP_IP, Site, internet_of
from tests.test_page_reading import HTML, KEY, TOKEN, FakeBrowser, FakeCrawl4AI
from tests.test_screen_last_backup import TELAS
from tests.test_screen_services import Services
from tests.test_screen_states import S

CARD = "#page-reader"


class PageReader(Services):
    def setUp(self):
        super().setUp()
        self.browser, self.crawl, site = FakeBrowser(), FakeCrawl4AI(), Site({"/": HTML})
        self.addCleanup(self.crawl.fechar)
        self.addCleanup(site.close)
        for target, name, value in ((S.CENTRAL.pages, "chrome", self.browser), (S.CENTRAL.pages, "sites", {}), (S.CENTRAL.pages, "credits_left", None), (crawl4ai, "CLOUD", self.crawl.url)):
            self.put(target, name, value)
        sites = internet_of({SHOP_IP: site})
        sites.__enter__()
        self.addCleanup(sites.__exit__, None, None, None)
        self.addCleanup(self.clean)

    def clean(self):
        S.salvar_config({"reader_on": False, "crawl4ai_key": "", "crawl4ai_url": "", "crawl4ai_place": "cloud", "reader_engine": "chrome", "central_limites": {"pagina": 30}})

    def shown(self, name, width):
        self.cabe()
        self.pg.locator(CARD).scroll_into_view_if_needed()
        self.foto(f"page-reader-{name}-{width}")

    def test_with_the_chrome_of_the_image(self):
        for width, height, theme in TELAS:
            with self.subTest(width=width):
                self.clean()
                self.integrations(width, height, theme)
                self.pg.wait_for_selector(f'{CARD} [data-a="reader-toggle"][aria-checked="false"]')
                self.assertEqual(self.pg.locator(f"{CARD} .campo").count(), 0, "desligado, só a chave")
                self.pg.click(f'{CARD} [data-a="reader-toggle"]')
                self.aviso("Leitor de página ligado")
                self.assertIn("quem lê é o Chrome do CorrerIA", self.texto(f"{CARD} .status"))
                self.assertEqual(self.pg.get_attribute(f'{CARD} [data-a="reader-engine"][data-v="chrome"]', "aria-checked"), "true")
                self.assertEqual(self.pg.locator("#f-key-crawl4ai").count(), 0)
                self.pg.click(f'{CARD} [data-a="reader-try"]')
                self.aviso("Cole um link para testar.")
                self.pg.fill("#f-reader-link", "http://192.168.0.1/")
                self.pg.click(f'{CARD} [data-a="reader-try"]')
                self.pg.wait_for_selector(f"{CARD} .status.erro")
                self.assertEqual(self.texto(f"{CARD} .status.erro"), "Não achei essa página. Confira o link.")
                self.pg.fill("#f-reader-link", "http://loja.exemplo.com/")
                self.pg.click(f'{CARD} [data-a="reader-try"]')
                self.pg.wait_for_function("document.querySelector('#page-reader').textContent.includes('Cafeteira & cia')")
                self.assertIn("19 letras", self.texto(CARD))
                self.assertIn("Cafeteira R$ 199,90…", self.texto(CARD))
                self.assertIn("Quem usou hoje (1)", self.texto(CARD))
                self.pg.click(f"{CARD} .reader-used summary")
                self.assertRegex(self.texto(f"{CARD} .reader-used li"), r"^CorrerIA\s*\d+ páginas?$")
                self.shown("chrome", width)
                self.pg.select_option("#f-lim-pagina", "60")
                self.aviso("Limite salvo")
                self.assertEqual(S.ler_config()["central_limites"]["pagina"], 60)
                self.pg.click(f'{CARD} [data-a="reader-engine"][data-v="crawl4ai"]')
                self.pg.wait_for_selector("#f-key-crawl4ai")
                self.assertIn("Falta ligar o Crawl4AI.", self.texto(CARD))
                self.pg.click(f'{CARD} [data-a="reader-toggle"]')
                self.aviso("Leitor de página desligado")

    def test_with_the_crawl4ai(self):
        self.browser.here = False
        for width, height, theme in TELAS:
            with self.subTest(width=width):
                self.clean()
                S.salvar_config({"reader_on": True, "reader_engine": "crawl4ai"})
                self.integrations(width, height, theme)
                self.pg.wait_for_selector(f"{CARD} .status.manual")
                self.assertIn("O Chrome só vem no CorrerIA dos computadores Intel/AMD.", self.texto(CARD))
                self.assertEqual(self.pg.locator(f'{CARD} [data-a="reader-engine"]').count(), 0, "sem o Chrome, não há o que escolher")
                self.shown("cloud", width)
                self.pg.click(f'{CARD} [data-a="crawl-save"]')
                self.aviso("Cole a chave do Crawl4AI.")
                self.pg.fill("#f-key-crawl4ai", "sk_live_outraChaveInventada")
                self.pg.click(f'{CARD} [data-a="crawl-save"]')
                self.aviso(crawl4ai.BAD_KEY)
                self.pg.fill("#f-key-crawl4ai", KEY)
                self.pg.click(f'{CARD} [data-a="crawl-save"]')
                self.aviso("Chave do Crawl4AI funcionando")
                self.assertEqual(self.pg.input_value("#f-key-crawl4ai"), "")
                self.assertIn("quem lê é o Crawl4AI", self.texto(f"{CARD} .status"))
                self.pg.click(f'{CARD} [data-a="crawl-place"][data-v="home"]')
                self.pg.wait_for_selector("#f-crawl-address")
                self.pg.click(f'{CARD} [data-a="crawl-save"]')
                self.aviso("Escreva o endereço do Crawl4AI.")
                self.pg.fill("#f-crawl-address", self.crawl.url)
                self.pg.fill("#f-crawl-password", TOKEN)
                self.pg.click(f'{CARD} [data-a="crawl-save"]')
                self.aviso("Crawl4AI funcionando")
                self.assertEqual(S.ler_config()["crawl4ai_url"], self.crawl.url)
                self.assertNotIn(TOKEN, self.pg.content())
                self.shown("home", width)
                gap = self.pg.evaluate("""() => { const r = s => document.querySelector('#page-reader ' + s).getBoundingClientRect();
                  return Math.round(r('[data-a="crawl-place"]').top - r('#f-lim-pagina').bottom); }""")
                self.assertGreater(gap, 30, "o título do campo não encosta no de cima")
                self.pg.click(f'{CARD} [data-a="crawl-delete"]')
                self.aviso("Endereço do Crawl4AI apagado")
                self.pg.click(f'{CARD} [data-a="crawl-place"][data-v="cloud"]')
                self.pg.wait_for_selector("#f-key-crawl4ai")
                S.CENTRAL.pages.credits_left = 912.4
                self.pg.click(f'{CARD} [data-a="crawl-delete"]')
                self.aviso("Chave do Crawl4AI apagada")
                self.assertIn("Restam 912 créditos neste mês", self.texto(CARD))

    def test_a_page_that_does_not_open(self):
        S.salvar_config({"reader_on": True, "reader_engine": "chrome"})
        self.browser.page = Refused("O site não deixa programas lerem essa página.", "robots")
        self.integrations()
        for link, text in (("http://loja.exemplo.com/", "O site não deixa programas lerem essa página."), ("loja.exemplo.com", NOT_OPEN)):  # sem o https, ele entra
            self.pg.fill("#f-reader-link", link)
            self.pg.click(f'{CARD} [data-a="reader-try"]')
            self.pg.wait_for_function("t => (document.querySelector('#page-reader .status.erro') || {}).textContent?.trim() === t", arg=text)


for _n in [n for n in dir(Services) if n.startswith("test_")]:  # só o preparo dela; os testes rodam lá
    setattr(PageReader, _n, None)
del Services

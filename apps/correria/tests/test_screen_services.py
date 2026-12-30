"""Na tela: os serviços grátis de fora em Configurações › Integrações. O servidor é o de verdade e os serviços são de mentira; CORRERIA_PRINTS=<pasta>
guarda as fotos."""
import unittest.mock as mock

from integrations import air_quality, safe_browsing, tavily
from tests.test_safe_browsing import KEY as GOOGLE_KEY, FakeGoogle
from tests.test_tavily import KEY as TAVILY_KEY, FakeTavily
from tests.test_screen_read_only_connections import Screen166
from tests.test_screen_last_backup import SCREEN_LIST, HomeUpToDate
from tests.test_screen_states import S

HOME = {"attributes": {"latitude": -23.55, "longitude": -46.63}}


class Services(Screen166):
    photo, fits = HomeUpToDate.photo, HomeUpToDate.fits

    def put(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)

    def integrations(self, width=390, height=844, theme="dark"):
        self.open_(width=width, height=height)
        self.pg.emulate_media(color_scheme=theme)
        self.go_to("opcoes", "apps")

    def test_air_quality(self):
        self.put(air_quality, "EXAMPLE", 180)
        self.put(S, "AIR", air_quality.AirQuality(lambda p: HOME, lambda: S.load_config()["air_on"], lambda *a: None, simulated=True))
        for width, height, theme in SCREEN_LIST:
            with self.subTest(width=width):
                S.save_config({"air_on": False, "quadros_on": True, "quadro": {"ligado": True, "listas": [{"id": "tempo", "nome": "Tempo", "pronta": "tempo", "bloco": "esq_baixo", "ligada": True}]}})
                self.integrations(width, height, theme)
                self.pg.wait_for_selector('#air [data-a="service-toggle"][aria-checked="false"]')
                self.assertEqual(self.pg.locator("#air .status").count(), 0, "desligada, sem nada")
                self.pg.click('#air [data-a="service-toggle"]')
                self.notice("Qualidade do ar ligada")
                self.pg.wait_for_selector("#air .status.error")
                self.assertEqual(self.text("#air .status"), "Ruim · 180 · Evite exercício ao ar livre e deixe as janelas fechadas.")
                self.assertEqual(self.pg.eval_on_selector_all("#air .tip-text a", "l => l.map(a => a.textContent)"), ["Open-Meteo", "CAMS"], "o crédito que eles pedem")
                self.fits()
                self.pg.locator("#air").scroll_into_view_if_needed()
                self.photo(f"services-air-{width}")
                S._now_cache.update(t=0.0, v=None)
                self.reload()
                self.pg.wait_for_selector("#ch-txt")
                self.go_to("agora")
                self.pg.wait_for_selector("#ag-tempo .weather-air.bad")
                self.assertIn("Ruim · 180", self.text("#ag-tempo .weather-air"))
                self.fits()
                self.pg.locator("#ag-tempo").scroll_into_view_if_needed()
                self.photo(f"services-air-now-{width}")

    def test_safe_browsing_key(self):
        google = FakeGoogle("entrega-lojaazul.com.br/")
        self.addCleanup(google.close)
        self.put(safe_browsing, "API", google.url)
        for width, height, theme in SCREEN_LIST:
            with self.subTest(width=width):
                S.save_config({"safe_browsing_key": ""})
                self.integrations(width, height, theme)
                card = "#service-safe_browsing"
                self.pg.wait_for_selector(f"{card} .yt-learn-more li")
                self.assertEqual(self.pg.eval_on_selector_all(f"{card} .yt-learn-more a", "l => l.map(a => [a.textContent, a.target])"),
                                 [["Google Cloud", "_blank"], ["Safe Browsing API", "_blank"], ["Credenciais", "_blank"]])
                self.assertIn("A lista não é perfeita", self.text(f"{card} .lead"), "o aviso que os termos pedem antes de ligar")
                self.pg.click(f'{card} [data-a="service-key-save"]')
                self.notice("Cole a chave do Google Safe Browsing.")
                google.status = 403
                self.pg.fill("#f-key-safe_browsing", GOOGLE_KEY)
                self.pg.click(f'{card} [data-a="service-key-save"]')
                self.notice(safe_browsing.BAD_KEY)
                google.status = 200
                self.pg.click(f'{card} [data-a="service-key-save"]')
                self.notice("Chave do Google Safe Browsing funcionando")
                self.pg.wait_for_selector(f"{card} .status")
                self.assertEqual(self.text(f"{card} .status"), "Chave ••••4567 · funcionando")
                self.assertEqual(self.pg.locator(f"{card} .ch-how-to[open]").count(), 0, "com a chave, os passos fechados")
                self.assertNotIn(GOOGLE_KEY, self.pg.content())
                self.fits()
                self.pg.locator(card).scroll_into_view_if_needed()
                self.photo(f"services-safe-browsing-{width}")
                self.assertEqual(self.pg.evaluate("() => { const { S, render } = window.CORRERIA_TESTE; S.e.services.safe_browsing.stopped = true; render(); return document.querySelector('#stopped-safe_browsing').textContent.trim(); }"), safe_browsing.STOPPED)
                self.fits()
                self.pg.click(f'{card} [data-a="service-key-delete"]')
                self.notice("Chave do Google Safe Browsing apagada")
                self.assertEqual(S.load_config()["safe_browsing_key"], "")

    def test_tavily(self):
        api = FakeTavily()
        self.addCleanup(api.close)
        self.put(tavily, "API", api.url)
        self.addCleanup(S.TAVILY.reset)
        for width, height, theme in SCREEN_LIST:
            with self.subTest(width=width):
                S.save_config({"tavily_key": "", "tavily_on": True})
                api.used = 150
                self.integrations(width, height, theme)
                card = "#service-tavily"
                self.pg.wait_for_selector(f"{card} .yt-learn-more li")
                self.assertEqual(self.pg.locator(f"{card} .sw").count(), 0, "sem a chave, nada para ligar")
                self.pg.fill("#f-key-tavily", TAVILY_KEY)
                self.pg.click(f'{card} [data-a="service-key-save"]')
                self.notice("Chave do Tavily funcionando")
                self.pg.wait_for_selector(f'{card} [data-a="service-toggle"][aria-checked="true"]')
                self.assertIn("150 de 1000 créditos", self.text(f"{card} .yt-quota"))
                self.assertIn("Quando os créditos do mês acabam, a IA de sempre pesquisa.", self.text(card))
                self.fits()
                self.pg.locator(card).scroll_into_view_if_needed()
                self.photo(f"services-tavily-{width}")
                self.pg.click(f'{card} [data-a="service-toggle"]')
                self.notice("Pesquisa pelo Tavily desligada")
                self.assertEqual(self.pg.locator(f"{card} .yt-quota").count(), 0, "desligada, sem a conta")
                self.assertFalse(S.load_config()["tavily_on"])


for _n in [n for n in dir(Screen166) if n.startswith("test_")]:  # só o preparo dela; os testes rodam lá
    setattr(Services, _n, None)
del Screen166

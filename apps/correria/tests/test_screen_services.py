"""Na tela: os serviços grátis de fora em Configurações › Integrações. O servidor é o de verdade e os serviços são de mentira; CORRERIA_PRINTS=<pasta>
guarda as fotos."""
import unittest.mock as mock

from integrations import air_quality, safe_browsing, tavily
from tests.test_safe_browsing import KEY as GOOGLE_KEY, FakeGoogle
from tests.test_tavily import KEY as TAVILY_KEY, FakeTavily
from tests.test_screen_read_only_connections import Tela166
from tests.test_screen_last_backup import TELAS, CasaEmDia
from tests.test_screen_states import S

HOME = {"attributes": {"latitude": -23.55, "longitude": -46.63}}


class Services(Tela166):
    foto, cabe = CasaEmDia.foto, CasaEmDia.cabe

    def put(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)

    def integrations(self, width=390, height=844, theme="dark"):
        self.abrir(largura=width, altura=height)
        self.pg.emulate_media(color_scheme=theme)
        self.ir("opcoes", "apps")

    def test_air_quality(self):
        self.put(air_quality, "EXAMPLE", 180)
        self.put(S, "AIR", air_quality.AirQuality(lambda p: HOME, lambda: S.ler_config()["air_on"], lambda *a: None, simulated=True))
        for width, height, theme in TELAS:
            with self.subTest(width=width):
                S.salvar_config({"air_on": False, "quadros_on": True, "quadro": {"ligado": True, "listas": [{"id": "tempo", "nome": "Tempo", "pronta": "tempo", "bloco": "esq_baixo", "ligada": True}]}})
                self.integrations(width, height, theme)
                self.pg.wait_for_selector('#air [data-a="service-toggle"][aria-checked="false"]')
                self.assertEqual(self.pg.locator("#air .status").count(), 0, "desligada, sem nada")
                self.pg.click('#air [data-a="service-toggle"]')
                self.aviso("Qualidade do ar ligada")
                self.pg.wait_for_selector("#air .status.erro")
                self.assertEqual(self.texto("#air .status"), "Ruim · 180 · Evite exercício ao ar livre e deixe as janelas fechadas.")
                self.assertEqual(self.pg.eval_on_selector_all("#air .dica a", "l => l.map(a => a.textContent)"), ["Open-Meteo", "CAMS"], "o crédito que eles pedem")
                self.cabe()
                self.pg.locator("#air").scroll_into_view_if_needed()
                self.foto(f"services-air-{width}")
                S._agora_cache.update(t=0.0, v=None)
                self.recarregar()
                self.pg.wait_for_selector("#ch-txt")
                self.ir("agora")
                self.pg.wait_for_selector("#ag-tempo .tp-air.bad")
                self.assertIn("Ruim · 180", self.texto("#ag-tempo .tp-air"))
                self.cabe()
                self.pg.locator("#ag-tempo").scroll_into_view_if_needed()
                self.foto(f"services-air-now-{width}")

    def test_safe_browsing_key(self):
        google = FakeGoogle("entrega-lojaazul.com.br/")
        self.addCleanup(google.fechar)
        self.put(safe_browsing, "API", google.url)
        for width, height, theme in TELAS:
            with self.subTest(width=width):
                S.salvar_config({"safe_browsing_key": ""})
                self.integrations(width, height, theme)
                card = "#service-safe_browsing"
                self.pg.wait_for_selector(f"{card} .yt-saiba li")
                self.assertEqual(self.pg.eval_on_selector_all(f"{card} .yt-saiba a", "l => l.map(a => [a.textContent, a.target])"),
                                 [["Google Cloud", "_blank"], ["Safe Browsing API", "_blank"], ["Credenciais", "_blank"]])
                self.assertIn("A lista não é perfeita", self.texto(f"{card} .lead"), "o aviso que os termos pedem antes de ligar")
                self.pg.click(f'{card} [data-a="service-key-save"]')
                self.aviso("Cole a chave do Google Safe Browsing.")
                google.status = 403
                self.pg.fill("#f-key-safe_browsing", GOOGLE_KEY)
                self.pg.click(f'{card} [data-a="service-key-save"]')
                self.aviso(safe_browsing.BAD_KEY)
                google.status = 200
                self.pg.click(f'{card} [data-a="service-key-save"]')
                self.aviso("Chave do Google Safe Browsing funcionando")
                self.pg.wait_for_selector(f"{card} .status")
                self.assertEqual(self.texto(f"{card} .status"), "Chave ••••4567 · funcionando")
                self.assertEqual(self.pg.locator(f"{card} .ch-como[open]").count(), 0, "com a chave, os passos fechados")
                self.assertNotIn(GOOGLE_KEY, self.pg.content())
                self.cabe()
                self.pg.locator(card).scroll_into_view_if_needed()
                self.foto(f"services-safe-browsing-{width}")
                self.assertEqual(self.pg.evaluate("() => { const { S, render } = window.CORRERIA_TESTE; S.e.services.safe_browsing.stopped = true; render(); return document.querySelector('#stopped-safe_browsing').textContent.trim(); }"), safe_browsing.STOPPED)
                self.cabe()
                self.pg.click(f'{card} [data-a="service-key-delete"]')
                self.aviso("Chave do Google Safe Browsing apagada")
                self.assertEqual(S.ler_config()["safe_browsing_key"], "")

    def test_tavily(self):
        api = FakeTavily()
        self.addCleanup(api.fechar)
        self.put(tavily, "API", api.url)
        self.addCleanup(S.TAVILY.reset)
        for width, height, theme in TELAS:
            with self.subTest(width=width):
                S.salvar_config({"tavily_key": "", "tavily_on": True})
                api.used = 150
                self.integrations(width, height, theme)
                card = "#service-tavily"
                self.pg.wait_for_selector(f"{card} .yt-saiba li")
                self.assertEqual(self.pg.locator(f"{card} .sw").count(), 0, "sem a chave, nada para ligar")
                self.pg.fill("#f-key-tavily", TAVILY_KEY)
                self.pg.click(f'{card} [data-a="service-key-save"]')
                self.aviso("Chave do Tavily funcionando")
                self.pg.wait_for_selector(f'{card} [data-a="service-toggle"][aria-checked="true"]')
                self.assertIn("150 de 1000 créditos", self.texto(f"{card} .yt-cota"))
                self.assertIn("Quando os créditos do mês acabam, a IA de sempre pesquisa.", self.texto(card))
                self.cabe()
                self.pg.locator(card).scroll_into_view_if_needed()
                self.foto(f"services-tavily-{width}")
                self.pg.click(f'{card} [data-a="service-toggle"]')
                self.aviso("Pesquisa pelo Tavily desligada")
                self.assertEqual(self.pg.locator(f"{card} .yt-cota").count(), 0, "desligada, sem a conta")
                self.assertFalse(S.ler_config()["tavily_on"])


for _n in [n for n in dir(Tela166) if n.startswith("test_")]:  # só o preparo dela; os testes rodam lá
    setattr(Services, _n, None)
del Tela166

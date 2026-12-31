"""Na tela: Caixas de som, em Configurações › Integrações: onde falar, como a Alexa avisa, o que falar, o horário de silêncio (com o Outro) e o
Testar. Casa inventada; CORRERIA_PRINTS=<pasta> guarda as fotos."""
import unittest
import unittest.mock as mock

from tests.test_screen_last_backup import SCREEN_LIST, HomeUpToDate, S


class Speakers(HomeUpToDate):
    CARD = "#caixas"
    HOME = {"caixas": [{"id": "notify.echo_da_cozinha_speak", "nome": "Echo da cozinha", "tipo": "alexa", "sino": True, "fora": False},
                       {"id": "notify.echo_do_quarto_das_criancas_speak", "nome": "Echo do quarto das crianças", "tipo": "alexa", "sino": False, "fora": True},
                       {"id": "media_player.caixa_da_sala", "nome": "Caixa da sala", "tipo": "voz", "sino": False, "fora": False}], "voz": True, "pode": ["remedio", "ronda", "ronda_atrasada"]}

    def setUp(self):
        super().setUp()
        self.home, self.failure = self.HOME, None
        for where, name, v in ((S, "TOKEN", ""), (S, "speakers_screen", self._screen), (S, "_speaker_names", lambda ids: [x["nome"] for x in self.home["caixas"] if x["id"] in ids])):
            p = mock.patch.object(where, name, v)
            p.start()
            self.addCleanup(p.stop)

    def _screen(self):
        if self.failure:
            raise ValueError(self.failure)
        return self.home

    def integrations(self):
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'integracoes'; C.S.caixasPedidas = false; C.render(); }")

    def chips(self, which, brand="aria-pressed"):
        return self.pg.locator(f'{self.CARD} [data-a="{which}"]').evaluate_all("(b, m) => b.map(x => [x.innerText.trim(), x.getAttribute(m)])", brand)

    def wait_config(self, **wants):
        for _ in range(200):
            c = S.load_config()
            if all(c[k] == v for k, v in wants.items()):
                return
            self.pg.wait_for_timeout(20)
        self.assertEqual({k: S.load_config()[k] for k in wants}, wants)

    def test_duas_caixas_seguidas(self):
        """Marcadas uma logo depois da outra, a primeira voltava desmarcada: a segunda gravava a lista de antes."""
        S.save_config({"falar_on": True, "falar_onde": [], "falar_que": []})
        self.open_()
        self.integrations()
        self.pg.wait_for_selector(f'{self.CARD} [data-a="caixa-onde"]')
        self.pg.evaluate("""() => ['caixa-onde', 'caixa-que'].forEach(a => [...document.querySelectorAll(`#caixas [data-a="${a}"]`)].slice(0, 2).forEach(b => b.click()))""")
        self.wait_config(falar_onde=["notify.echo_da_cozinha_speak", "notify.echo_do_quarto_das_criancas_speak"], falar_que=["remedio", "ronda"])

    def test_as_escolhas(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                S.save_config({"falar_on": False, "falar_onde": [], "falar_que": ["remedio", "ronda"], "falar_sino": False, "falar_de": "22:00", "falar_ate": "07:00"})
                self.open_(width=wid, height=alt)
                self.pg.emulate_media(color_scheme=theme_name)
                self.integrations()
                sw = f'{self.CARD} [data-a="caixas-ligar"]'
                self.assertEqual(self.pg.get_attribute(sw, "aria-checked"), "false", "de início, desligada")
                self.assertEqual(self.pg.locator(f"{self.CARD} .sub-box").count(), 0)
                ids = self.pg.evaluate("() => [...document.querySelectorAll('.cfg-grid .card')].map(x => x.id)")
                self.assertEqual(ids[ids.index("casa"):][:2], ["casa", "caixas"], "nas integrações do app, depois da Casa")
                self.pg.click(sw)
                self.pg.wait_for_selector(f'{self.CARD} [data-a="caixa-onde"]')
                self.assertEqual(self.chips("caixa-onde"), [["Echo da cozinha", "false"], ["Echo do quarto das crianças", "false"], ["Caixa da sala", "false"]])
                self.assertEqual(self.chips("caixa-que"), [["Remédio atrasado", "true"], ["Ronda concluída", "true"], ["Ronda atrasada", "false"]])
                self.assertEqual(self.chips("caixa-silencio", "aria-checked"), [["22:00 às 07:00", "true"], ["23:00 às 08:00", "false"], ["Nenhum", "false"], ["Outro", "false"]])
                self.assertTrue(self.pg.is_disabled(f'{self.CARD} [data-a="caixas-testar"]'))
                self.sees(self.CARD, "Escolha onde falar.")
                self.assertEqual(self.pg.locator("#speakers-how-to").count(), 0, "sem um Echo escolhido, nada da Alexa")
                self.pg.click(f'{self.CARD} [data-a="caixa-onde"] >> text=Echo da cozinha')
                self.wait_config(falar_onde=["notify.echo_da_cozinha_speak"])
                self.pg.wait_for_selector("#speakers-how-to")
                self.pg.click(f'{self.CARD} [data-a="caixa-como"] >> text=Sininho antes')
                self.wait_config(falar_sino=True)
                self.pg.click(f'{self.CARD} [data-a="caixa-onde"] >> text=Caixa da sala')
                self.pg.click(f'{self.CARD} [data-a="caixa-que"] >> text=Ronda atrasada')
                self.wait_config(falar_onde=["notify.echo_da_cozinha_speak", "media_player.caixa_da_sala"], falar_que=["remedio", "ronda", "ronda_atrasada"])
                self.sees(self.CARD, "O nome do remédio nunca é dito.")
                self.sees(self.CARD, "A ronda atrasada sai às 09:00, o horário do aviso das Rondas.")
                for b in ('[data-a="caixa-onde"]', '[data-a="caixa-como"]', '[data-a="caixa-que"]', '[data-a="caixa-silencio"]', '[data-a="caixas-testar"]'):
                    self.assertGreaterEqual(self.height(f"{self.CARD} {b}"), 50)
                self.pg.click(f'{self.CARD} [data-a="caixa-silencio"] >> text=Outro')
                self.pg.wait_for_selector("#speakers-from")
                self.assertEqual(S.load_config()["falar_de"], "22:00", "nada muda até o Salvar")
                self.pg.fill("#speakers-from", "")
                self.pg.type("#speakers-from", "2130")
                self.assertEqual(self.pg.input_value("#speakers-from"), "21:30")
                self.pg.evaluate("() => CORRERIA_TESTE.render()")
                self.assertEqual(self.pg.input_value("#speakers-from"), "21:30", "o que se escreveu fica quando a tela se refaz")
                self.pg.click("#speakers-time-ok")
                self.saw("Escreva duas horas, como 22:00 e 07:00.")
                self.pg.type("#speakers-until", "6")
                self.pg.wait_for_timeout(300)
                self.fits()
                self.pg.locator("#speakers-quiet").scroll_into_view_if_needed()
                self.photo(f"175-silencio-{wid}")
                self.pg.click("#speakers-time-ok")
                self.wait_config(falar_de="21:30", falar_ate="06:00")
                self.saw("Em silêncio das 21:30 às 06:00")
                self.assertEqual(self.pg.input_value("#speakers-until"), "06:00", "o guardado que não é um dos prontos fica no Outro")
                self.pg.locator(self.CARD).scroll_into_view_if_needed()
                self.photo(f"175-caixas-{wid}")
                self.pg.click(f'{self.CARD} [data-a="caixa-silencio"] >> text=Nenhum')
                self.wait_config(falar_de="", falar_ate="")
                self.pg.wait_for_function("() => !document.querySelector('#speakers-from')")
        self.contrast(f"{self.CARD} .chip.on", f"{self.CARD} span.tip-text")
        self.pg.click(f'{self.CARD} [data-a="caixas-testar"]')
        self.saw("Falando em: Echo da cozinha e Caixa da sala.")
        self.pg.click(sw)
        self.saw("Falar nas caixas da casa desligado")
        self.assertEqual(self.pg.locator(f"{self.CARD} .sub-box").count(), 0)

    def test_as_outras_que_tocam_som(self):
        S.save_config({"falar_on": True, "falar_onde": [], "falar_que": ["remedio"]})
        other = {"id": "media_player.som_do_quintal", "nome": "Som do quintal", "tipo": "voz", "sino": False, "fora": False, "outra": True}
        self.home = {**self.HOME, "caixas": [other]}
        self.open_(width=360, height=780)
        self.integrations()
        self.pg.wait_for_selector("#speakers-others")
        self.assertEqual(self.pg.locator("#speakers-where").count(), 0, "sem uma caixa certa, sem o título vazio")
        self.sees("#speakers-others", "Nem todas falam um recado. Escolha uma e toque em Testar.")
        self.home = self.HOME | {"caixas": [*self.HOME["caixas"], other]}
        self.integrations()
        self.pg.wait_for_selector("#speakers-where")
        self.assertEqual(self.pg.locator("#speakers-where .chip").count(), 3)
        self.pg.click("#speakers-others .chip")
        self.wait_config(falar_onde=["media_player.som_do_quintal"])
        self.pg.wait_for_selector("#speakers-others", state="detached")
        self.assertEqual(self.pg.locator("#speakers-where .chip").count(), 4, "a escolhida passa para cima")
        self.assertFalse(self.pg.is_disabled(f'{self.CARD} [data-a="caixas-testar"]'))

    def test_o_que_falta(self):
        S.save_config({"falar_on": True, "falar_onde": ["notify.que_saiu"], "falar_que": ["remedio"]})
        self.home = {"caixas": [], "voz": False, "pode": []}
        self.open_(width=320, height=700)
        self.integrations()
        self.pg.wait_for_selector(f"{self.CARD} .round-no-notice")
        self.assertEqual(self.pg.inner_text(f"{self.CARD} .round-no-notice").strip(),
                         "Nenhuma caixa no Home Assistant. Para um Echo, ligue a integração Alexa Devices. Para outra caixa de som, ligue também a voz que fala.")
        self.assertEqual(self.pg.locator(f"{self.CARD} .chip").count(), 0)
        self.pg.wait_for_timeout(300)
        self.fits()
        self.pg.locator(self.CARD).scroll_into_view_if_needed()
        self.photo("175-sem-caixa-320")
        self.failure = "O Home Assistant não respondeu. Espere um pouco e tente de novo."
        self.integrations()
        self.pg.wait_for_selector(f'{self.CARD} [data-a="de-novo"], {self.CARD} .sub-box button')
        self.sees(self.CARD, "O Home Assistant não respondeu.")
        self.failure, self.home = None, {**self.HOME, "pode": []}
        self.pg.click(f"{self.CARD} .sub-box button")
        self.pg.wait_for_selector(f'{self.CARD} [data-a="caixa-onde"]')
        self.sees(self.CARD, "Uma caixa escolhida saiu do Home Assistant.")
        self.sees(self.CARD, "Falta o que falar: ligue as Rondas ou o CronologIA.")
        self.pg.click(f'{self.CARD} [data-a="caixa-onde"] >> text=Echo do quarto')
        self.wait_config(falar_onde=["notify.echo_do_quarto_das_criancas_speak"])
        self.sees(self.CARD, "Sem resposta agora: Echo do quarto das crianças.")


del HomeUpToDate

if __name__ == "__main__":
    unittest.main()

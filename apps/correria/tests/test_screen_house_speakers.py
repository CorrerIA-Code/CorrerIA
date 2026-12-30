"""Na tela: Caixas de som, em Configurações › Integrações: onde falar, como a Alexa avisa, o que falar, o horário de silêncio (com o Outro) e o
Testar. Casa inventada; CORRERIA_PRINTS=<pasta> guarda as fotos."""
import unittest
import unittest.mock as mock

from tests.test_screen_last_backup import TELAS, CasaEmDia, S


class Caixas(CasaEmDia):
    CARD = "#caixas"
    CASA = {"caixas": [{"id": "notify.echo_da_cozinha_speak", "nome": "Echo da cozinha", "tipo": "alexa", "sino": True, "fora": False},
                       {"id": "notify.echo_do_quarto_das_criancas_speak", "nome": "Echo do quarto das crianças", "tipo": "alexa", "sino": False, "fora": True},
                       {"id": "media_player.caixa_da_sala", "nome": "Caixa da sala", "tipo": "voz", "sino": False, "fora": False}], "voz": True, "pode": ["remedio", "ronda", "ronda_atrasada"]}

    def setUp(self):
        super().setUp()
        self.casa, self.falha = self.CASA, None
        for onde, nome, v in ((S, "TOKEN", ""), (S, "caixas_tela", self._tela), (S, "_nomes_das_caixas", lambda ids: [x["nome"] for x in self.casa["caixas"] if x["id"] in ids])):
            p = mock.patch.object(onde, nome, v)
            p.start()
            self.addCleanup(p.stop)

    def _tela(self):
        if self.falha:
            raise ValueError(self.falha)
        return self.casa

    def integracoes(self):
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'integracoes'; C.S.caixasPedidas = false; C.render(); }")

    def chips(self, qual, marca="aria-pressed"):
        return self.pg.locator(f'{self.CARD} [data-a="{qual}"]').evaluate_all("(b, m) => b.map(x => [x.innerText.trim(), x.getAttribute(m)])", marca)

    def espera_config(self, **quer):
        for _ in range(200):
            c = S.ler_config()
            if all(c[k] == v for k, v in quer.items()):
                return
            self.pg.wait_for_timeout(20)
        self.assertEqual({k: S.ler_config()[k] for k in quer}, quer)

    def test_as_escolhas(self):
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                S.salvar_config({"falar_on": False, "falar_onde": [], "falar_que": ["remedio", "ronda"], "falar_sino": False, "falar_de": "22:00", "falar_ate": "07:00"})
                self.abrir(largura=larg, altura=alt)
                self.pg.emulate_media(color_scheme=tema)
                self.integracoes()
                sw = f'{self.CARD} [data-a="caixas-ligar"]'
                self.assertEqual(self.pg.get_attribute(sw, "aria-checked"), "false", "de início, desligada")
                self.assertEqual(self.pg.locator(f"{self.CARD} .sub-box").count(), 0)
                ids = self.pg.evaluate("() => [...document.querySelectorAll('.cfg-grade .card')].map(x => x.id)")
                self.assertEqual(ids[ids.index("casa"):][:2], ["casa", "caixas"], "nas integrações do app, depois da Casa")
                self.pg.click(sw)
                self.pg.wait_for_selector(f'{self.CARD} [data-a="caixa-onde"]')
                self.assertEqual(self.chips("caixa-onde"), [["Echo da cozinha", "false"], ["Echo do quarto das crianças", "false"], ["Caixa da sala", "false"]])
                self.assertEqual(self.chips("caixa-que"), [["Remédio atrasado", "true"], ["Ronda concluída", "true"], ["Ronda atrasada", "false"]])
                self.assertEqual(self.chips("caixa-silencio", "aria-checked"), [["22:00 às 07:00", "true"], ["23:00 às 08:00", "false"], ["Nenhum", "false"], ["Outro", "false"]])
                self.assertTrue(self.pg.is_disabled(f'{self.CARD} [data-a="caixas-testar"]'))
                self.ve(self.CARD, "Escolha onde falar.")
                self.assertEqual(self.pg.locator("#caixas-como").count(), 0, "sem um Echo escolhido, nada da Alexa")
                self.pg.click(f'{self.CARD} [data-a="caixa-onde"] >> text=Echo da cozinha')
                self.espera_config(falar_onde=["notify.echo_da_cozinha_speak"])
                self.pg.wait_for_selector("#caixas-como")
                self.pg.click(f'{self.CARD} [data-a="caixa-como"] >> text=Sininho antes')
                self.espera_config(falar_sino=True)
                self.pg.click(f'{self.CARD} [data-a="caixa-onde"] >> text=Caixa da sala')
                self.pg.click(f'{self.CARD} [data-a="caixa-que"] >> text=Ronda atrasada')
                self.espera_config(falar_onde=["notify.echo_da_cozinha_speak", "media_player.caixa_da_sala"], falar_que=["remedio", "ronda", "ronda_atrasada"])
                self.ve(self.CARD, "O nome do remédio nunca é dito.")
                self.ve(self.CARD, "A ronda atrasada sai às 09:00, o horário do aviso das Rondas.")
                for b in ('[data-a="caixa-onde"]', '[data-a="caixa-como"]', '[data-a="caixa-que"]', '[data-a="caixa-silencio"]', '[data-a="caixas-testar"]'):
                    self.assertGreaterEqual(self.altura(f"{self.CARD} {b}"), 50)
                self.pg.click(f'{self.CARD} [data-a="caixa-silencio"] >> text=Outro')
                self.pg.wait_for_selector("#caixas-de")
                self.assertEqual(S.ler_config()["falar_de"], "22:00", "nada muda até o Salvar")
                self.pg.fill("#caixas-de", "")
                self.pg.type("#caixas-de", "2130")
                self.assertEqual(self.pg.input_value("#caixas-de"), "21:30")
                self.pg.evaluate("() => CORRERIA_TESTE.render()")
                self.assertEqual(self.pg.input_value("#caixas-de"), "21:30", "o que se escreveu fica quando a tela se refaz")
                self.pg.click("#caixas-hora-ok")
                self.viu("Escreva duas horas, como 22:00 e 07:00.")
                self.pg.type("#caixas-ate", "6")
                self.pg.wait_for_timeout(300)
                self.cabe()
                self.pg.locator("#caixas-silencio").scroll_into_view_if_needed()
                self.foto(f"175-silencio-{larg}")
                self.pg.click("#caixas-hora-ok")
                self.espera_config(falar_de="21:30", falar_ate="06:00")
                self.viu("Em silêncio das 21:30 às 06:00")
                self.assertEqual(self.pg.input_value("#caixas-ate"), "06:00", "o guardado que não é um dos prontos fica no Outro")
                self.pg.locator(self.CARD).scroll_into_view_if_needed()
                self.foto(f"175-caixas-{larg}")
                self.pg.click(f'{self.CARD} [data-a="caixa-silencio"] >> text=Nenhum')
                self.espera_config(falar_de="", falar_ate="")
                self.pg.wait_for_function("() => !document.querySelector('#caixas-de')")
        self.contraste(f"{self.CARD} .chip.on", f"{self.CARD} span.dica")
        self.pg.click(f'{self.CARD} [data-a="caixas-testar"]')
        self.viu("Falando em: Echo da cozinha e Caixa da sala.")
        self.pg.click(sw)
        self.viu("Falar nas caixas da casa desligado")
        self.assertEqual(self.pg.locator(f"{self.CARD} .sub-box").count(), 0)

    def test_as_outras_que_tocam_som(self):
        S.salvar_config({"falar_on": True, "falar_onde": [], "falar_que": ["remedio"]})
        other = {"id": "media_player.som_do_quintal", "nome": "Som do quintal", "tipo": "voz", "sino": False, "fora": False, "outra": True}
        self.casa = {**self.CASA, "caixas": [other]}
        self.abrir(largura=360, altura=780)
        self.integracoes()
        self.pg.wait_for_selector("#caixas-outras")
        self.assertEqual(self.pg.locator("#caixas-onde").count(), 0, "sem uma caixa certa, sem o título vazio")
        self.ve("#caixas-outras", "Nem todas falam um recado. Escolha uma e toque em Testar.")
        self.casa = self.CASA | {"caixas": [*self.CASA["caixas"], other]}
        self.integracoes()
        self.pg.wait_for_selector("#caixas-onde")
        self.assertEqual(self.pg.locator("#caixas-onde .chip").count(), 3)
        self.pg.click("#caixas-outras .chip")
        self.espera_config(falar_onde=["media_player.som_do_quintal"])
        self.pg.wait_for_selector("#caixas-outras", state="detached")
        self.assertEqual(self.pg.locator("#caixas-onde .chip").count(), 4, "a escolhida passa para cima")
        self.assertFalse(self.pg.is_disabled(f'{self.CARD} [data-a="caixas-testar"]'))

    def test_o_que_falta(self):
        S.salvar_config({"falar_on": True, "falar_onde": ["notify.que_saiu"], "falar_que": ["remedio"]})
        self.casa = {"caixas": [], "voz": False, "pode": []}
        self.abrir(largura=320, altura=700)
        self.integracoes()
        self.pg.wait_for_selector(f"{self.CARD} .ronda-sem-aviso")
        self.assertEqual(self.pg.inner_text(f"{self.CARD} .ronda-sem-aviso").strip(),
                         "Nenhuma caixa no Home Assistant. Para um Echo, ligue a integração Alexa Devices. Para outra caixa de som, ligue também uma de texto para fala.")
        self.assertEqual(self.pg.locator(f"{self.CARD} .chip").count(), 0)
        self.pg.wait_for_timeout(300)
        self.cabe()
        self.pg.locator(self.CARD).scroll_into_view_if_needed()
        self.foto("175-sem-caixa-320")
        self.falha = "O Home Assistant não respondeu. Espere um pouco e tente de novo."
        self.integracoes()
        self.pg.wait_for_selector(f'{self.CARD} [data-a="de-novo"], {self.CARD} .sub-box button')
        self.ve(self.CARD, "O Home Assistant não respondeu.")
        self.falha, self.casa = None, {**self.CASA, "pode": []}
        self.pg.click(f"{self.CARD} .sub-box button")
        self.pg.wait_for_selector(f'{self.CARD} [data-a="caixa-onde"]')
        self.ve(self.CARD, "Uma caixa escolhida saiu do Home Assistant.")
        self.ve(self.CARD, "Falta o que falar: ligue as Rondas ou o CronologIA.")
        self.pg.click(f'{self.CARD} [data-a="caixa-onde"] >> text=Echo do quarto')
        self.espera_config(falar_onde=["notify.echo_do_quarto_das_criancas_speak"])
        self.ve(self.CARD, "Sem resposta agora: Echo do quarto das crianças.")


del CasaEmDia

if __name__ == "__main__":
    unittest.main()

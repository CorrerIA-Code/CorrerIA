"""Na tela: Saiu e esqueceu ligado, em Configurações › Opções › Avisos: o que conta, o que pode ficar ligado, quem recebe e quem está sem
localização. Casa inventada (Ana, Beto, Davi); CORRERIA_PRINTS=<pasta> guarda as fotos."""
import unittest
import unittest.mock as mock

from tests.base import no_site
from tests.test_last_one_out import HOME
from tests.test_screen_last_backup import SCREEN_LIST, HomeUpToDate, S


class HasLeft(HomeUpToDate):
    FOLKS = {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True, "cor": "azul"}, {"id": "person.beto", "nome": "Beto", "celular": True, "eu": False}]}
    CASH = "#saiu-aviso"

    def setUp(self):
        super().setUp()
        self.who = {"em": ["Ana"], "fora": ["Beto"], "mudas": [], "sem": []}
        self.testes = []
        for where, name, v in ((S, "people_of_notice", lambda u: self.FOLKS), (S, "board_states", lambda: (self.states, {})), (S, "TOKEN", ""), (S.EXIT, "back", lambda *a: None),
                              (S, "testar_saiu", lambda u: self.testes.append(u) or {"ok": True, "celulares": 1})):
            p = mock.patch.object(where, name, v)
            p.start()
            self.addCleanup(p.stop)
        self.states = HOME
        # a tela pergunta quem está em casa só com o Home Assistant; aqui, o dele é o self.quem
        src = S.screen_left
        p = mock.patch.object(S, "screen_left", lambda: {**src(), "sem": self.who["sem"], "mudas": self.who["mudas"], "ninguem": not any(self.who[k] for k in ("em", "fora", "mudas"))})
        p.start()
        self.addCleanup(p.stop)

    def options(self):
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.S.saiuPedido = false; C.render(); }")

    def chips(self, which):
        return self.pg.locator(f'{self.CASH} [data-a="{which}"]').evaluate_all("b => b.map(x => [x.innerText.trim(), x.getAttribute('aria-pressed')])")

    def wait_config(self, key, v):
        for _ in range(200):
            if S.load_config()[key] == v:
                return
            self.pg.wait_for_timeout(20)
        self.assertEqual(S.load_config()[key], v)

    def test_as_escolhas(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                S.save_config({"saiu_aviso": False, "saiu_conta": list(S.last_one_out.KINDS), "saiu_para": [], "saiu_fora": []})
                self.open_(width=wid, height=alt)
                self.pg.emulate_media(color_scheme=theme_name)
                self.options()
                sw = '#avisos [data-a="aviso-saiu"]'
                self.assertEqual(self.pg.get_attribute(sw, "aria-checked"), "false", "de início, desligada")
                self.assertEqual(self.pg.locator(self.CASH).count(), 0)
                self.pg.click(sw)
                self.pg.wait_for_selector(f'{self.CASH} [data-a="saiu-fora"]')
                self.assertEqual((S.load_config()["saiu_aviso"], S.load_config()["saiu_para"]), (True, ["person.ana"]), "começa com quem está na tela")
                self.assertEqual(self.chips("saiu-conta"), [["Luzes", "true"], ["Ar e ventilador", "true"], ["Portas e janelas", "true"], ["TV e som", "true"], ["Chuva com janela aberta", "true"]])
                self.assertEqual(self.chips("saiu-fora"), [["Luz da sala", "true"], ["Ar do quarto", "true"], ["Janela da sala", "true"]])
                self.assertEqual(self.pg.locator(f"{self.CASH} .ronda-sem-aviso").count(), 0, "todos com localização: nada a dizer")
                for b in (f'{self.CASH} [data-a="saiu-conta"]', f'{self.CASH} [data-a="saiu-fora"]', f'{self.CASH} [data-a="saiu-testar"]'):
                    self.assertGreaterEqual(self.height(b), 50)
                self.fits()
                self.pg.wait_for_timeout(2600)  # o aviso de «ligado» sai de cima
                self.pg.locator(self.CASH).scroll_into_view_if_needed()
                self.photo(f"174-opcoes-{wid}")
                self.pg.click(f'{self.CASH} [data-a="saiu-fora"] >> text=Luz da sala')
                self.wait_config("saiu_fora", ["light.sala"])
                self.pg.click(f'{self.CASH} [data-a="saiu-conta"] >> text=Ar e ventilador')
                self.wait_config("saiu_conta", ["luzes", "aberturas", "tv", "chuva"])
                self.pg.wait_for_function(f"() => document.querySelectorAll('{self.CASH} [data-a=\"saiu-fora\"]').length === 2")
                self.assertEqual(self.chips("saiu-fora"), [["Luz da sala", "false"], ["Janela da sala", "true"]])
                self.pg.click(f'{self.CASH} [data-a="saiu-fora"] >> text=Luz da sala')
                self.wait_config("saiu_fora", [])
        self.contrast(f"{self.CASH} .chip.on", f"{self.CASH} .dica")
        self.pg.click(f'{self.CASH} [data-a="saiu-pessoa"] >> text=Ana')
        self.wait_config("saiu_para", [])
        self.sees(self.CASH, "Escolha quem recebe.")
        self.pg.click(f'{self.CASH} [data-a="saiu-testar"]')
        self.saw("Aviso enviado para o seu celular.")
        self.assertEqual(len(self.testes), 1)
        self.pg.click(sw)
        self.saw("Aviso ao sair de casa desligado")
        self.assertEqual(self.pg.locator(self.CASH).count(), 0)

    def test_quem_esta_sem_localizacao(self):
        S.save_config({"saiu_aviso": True, "saiu_para": ["person.ana"]})
        self.open_(width=320, height=700)
        for change, sentence in (({"sem": ["Davi"]}, "Davi não tem localização: sem mais ninguém em casa, o CorrerIA acha que ela está vazia."),
                            ({"sem": ["Carla", "Davi"]}, "Carla e Davi não têm localização: sem mais ninguém em casa, o CorrerIA acha que ela está vazia."),
                            ({"mudas": ["Beto"], "sem": ["Davi"]}, "Sem notícia de Beto agora. Enquanto isso, o aviso não sai."),
                            ({"em": [], "fora": [], "mudas": [], "sem": ["Ana"]}, "Falta a localização: ligue no app do Home Assistant de cada celular.")):
            self.who = {"em": ["Ana"], "fora": [], "mudas": [], "sem": [], **change}
            self.options()
            self.pg.wait_for_function("t => (document.querySelector('#saiu-aviso .ronda-sem-aviso') || {}).textContent === t", arg=sentence)
            self.pg.wait_for_timeout(300)  # a tela acabou de entrar
            self.fits()
        no_site(self.pg, devices=True)  # Sem o Home Assistant, a localização vem do aplicativo do site
        self.assertEqual(self.pg.inner_text("#saiu-aviso .ronda-sem-aviso").strip(), "Falta a localização. No celular Android, no aplicativo CorrerIA, abra A sua conta › Este celular › Escolher o que os módulos usam e ligue Localização.")
        self.fits()
        self.pg.locator(self.CASH).scroll_into_view_if_needed()
        self.photo("174-sem-320")

    def test_nada_ligado_e_sem_resposta(self):
        S.save_config({"saiu_aviso": True, "saiu_para": ["person.ana"]})
        self.states = [x for x in HOME if x["state"] == "off"]
        self.open_()
        self.options()
        self.pg.wait_for_function("() => /Nada\\./.test(document.querySelector('#saiu-agora').textContent)")
        self.states = []
        self.options()
        self.pg.wait_for_selector('#saiu-agora [data-a="tentar"], #saiu-agora .dados-acoes button')
        self.sees("#saiu-agora", "O Home Assistant não respondeu.")
        self.states = HOME
        self.pg.click("#saiu-agora .dados-acoes button")
        self.pg.wait_for_selector('#saiu-agora [data-a="saiu-fora"]')
        S.save_config({"saiu_conta": []})
        self.reload()
        self.options()
        self.pg.wait_for_selector(f'{self.CASH} [data-a="saiu-conta"]')
        self.assertEqual(self.pg.locator("#saiu-agora").count(), 0, "sem nada que conte, não há o que olhar")


del HomeUpToDate

if __name__ == "__main__":
    unittest.main()

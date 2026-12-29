"""Na tela: Saiu e esqueceu ligado, em Configurações › Opções › Avisos: o que conta, o que pode ficar ligado, quem recebe e quem está sem
localização. Casa inventada (Ana, Beto, Davi); CORRERIA_PRINTS=<pasta> guarda as fotos."""
import unittest
import unittest.mock as mock

from tests.base import no_site
from tests.test_last_one_out import CASA
from tests.test_screen_last_backup import TELAS, CasaEmDia, S


class Saiu(CasaEmDia):
    GENTE = {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True, "cor": "azul"}, {"id": "person.beto", "nome": "Beto", "celular": True, "eu": False}]}
    CAIXA = "#saiu-aviso"

    def setUp(self):
        super().setUp()
        self.quem = {"em": ["Ana"], "fora": ["Beto"], "mudas": [], "sem": []}
        self.testes = []
        for onde, nome, v in ((S, "pessoas_do_aviso", lambda u: self.GENTE), (S, "quadro_estados", lambda: (self.estados, {})), (S, "TOKEN", ""), (S.SAIDA, "volta", lambda *a: None),
                              (S, "testar_saiu", lambda u: self.testes.append(u) or {"ok": True, "celulares": 1})):
            p = mock.patch.object(onde, nome, v)
            p.start()
            self.addCleanup(p.stop)
        self.estados = CASA
        # a tela pergunta quem está em casa só com o Home Assistant; aqui, o dele é o self.quem
        de = S.saiu_tela
        p = mock.patch.object(S, "saiu_tela", lambda: {**de(), "sem": self.quem["sem"], "mudas": self.quem["mudas"], "ninguem": not any(self.quem[k] for k in ("em", "fora", "mudas"))})
        p.start()
        self.addCleanup(p.stop)

    def opcoes(self):
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.S.saiuPedido = false; C.render(); }")

    def chips(self, qual):
        return self.pg.locator(f'{self.CAIXA} [data-a="{qual}"]').evaluate_all("b => b.map(x => [x.innerText.trim(), x.getAttribute('aria-pressed')])")

    def espera_config(self, chave, v):
        for _ in range(200):
            if S.ler_config()[chave] == v:
                return
            self.pg.wait_for_timeout(20)
        self.assertEqual(S.ler_config()[chave], v)

    def test_as_escolhas(self):
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                S.salvar_config({"saiu_aviso": False, "saiu_conta": list(S.last_one_out.TIPOS), "saiu_para": [], "saiu_fora": []})
                self.abrir(largura=larg, altura=alt)
                self.pg.emulate_media(color_scheme=tema)
                self.opcoes()
                sw = '#avisos [data-a="aviso-saiu"]'
                self.assertEqual(self.pg.get_attribute(sw, "aria-checked"), "false", "de início, desligada")
                self.assertEqual(self.pg.locator(self.CAIXA).count(), 0)
                self.pg.click(sw)
                self.pg.wait_for_selector(f'{self.CAIXA} [data-a="saiu-fora"]')
                self.assertEqual((S.ler_config()["saiu_aviso"], S.ler_config()["saiu_para"]), (True, ["person.ana"]), "começa com quem está na tela")
                self.assertEqual(self.chips("saiu-conta"), [["Luzes", "true"], ["Ar e ventilador", "true"], ["Portas e janelas", "true"], ["TV e som", "true"], ["Chuva com janela aberta", "true"]])
                self.assertEqual(self.chips("saiu-fora"), [["Luz da sala", "true"], ["Ar do quarto", "true"], ["Janela da sala", "true"]])
                self.assertEqual(self.pg.locator(f"{self.CAIXA} .ronda-sem-aviso").count(), 0, "todos com localização: nada a dizer")
                for b in (f'{self.CAIXA} [data-a="saiu-conta"]', f'{self.CAIXA} [data-a="saiu-fora"]', f'{self.CAIXA} [data-a="saiu-testar"]'):
                    self.assertGreaterEqual(self.altura(b), 50)
                self.cabe()
                self.pg.wait_for_timeout(2600)  # o aviso de «ligado» sai de cima
                self.pg.locator(self.CAIXA).scroll_into_view_if_needed()
                self.foto(f"174-opcoes-{larg}")
                self.pg.click(f'{self.CAIXA} [data-a="saiu-fora"] >> text=Luz da sala')
                self.espera_config("saiu_fora", ["light.sala"])
                self.pg.click(f'{self.CAIXA} [data-a="saiu-conta"] >> text=Ar e ventilador')
                self.espera_config("saiu_conta", ["luzes", "aberturas", "tv", "chuva"])
                self.pg.wait_for_function(f"() => document.querySelectorAll('{self.CAIXA} [data-a=\"saiu-fora\"]').length === 2")
                self.assertEqual(self.chips("saiu-fora"), [["Luz da sala", "false"], ["Janela da sala", "true"]])
                self.pg.click(f'{self.CAIXA} [data-a="saiu-fora"] >> text=Luz da sala')
                self.espera_config("saiu_fora", [])
        self.contraste(f"{self.CAIXA} .chip.on", f"{self.CAIXA} .dica")
        self.pg.click(f'{self.CAIXA} [data-a="saiu-pessoa"] >> text=Ana')
        self.espera_config("saiu_para", [])
        self.ve(self.CAIXA, "Escolha quem recebe.")
        self.pg.click(f'{self.CAIXA} [data-a="saiu-testar"]')
        self.viu("Aviso enviado para o seu celular.")
        self.assertEqual(len(self.testes), 1)
        self.pg.click(sw)
        self.viu("Aviso ao sair de casa desligado")
        self.assertEqual(self.pg.locator(self.CAIXA).count(), 0)

    def test_quem_esta_sem_localizacao(self):
        S.salvar_config({"saiu_aviso": True, "saiu_para": ["person.ana"]})
        self.abrir(largura=320, altura=700)
        for muda, frase in (({"sem": ["Davi"]}, "Davi não tem localização: sem mais ninguém em casa, o CorrerIA acha que ela está vazia."),
                            ({"sem": ["Carla", "Davi"]}, "Carla e Davi não têm localização: sem mais ninguém em casa, o CorrerIA acha que ela está vazia."),
                            ({"mudas": ["Beto"], "sem": ["Davi"]}, "Sem notícia de Beto agora. Enquanto isso, o aviso não sai."),
                            ({"em": [], "fora": [], "mudas": [], "sem": ["Ana"]}, "Falta a localização: ligue no app do Home Assistant de cada celular.")):
            self.quem = {"em": ["Ana"], "fora": [], "mudas": [], "sem": [], **muda}
            self.opcoes()
            self.pg.wait_for_function("t => (document.querySelector('#saiu-aviso .ronda-sem-aviso') || {}).textContent === t", arg=frase)
            self.pg.wait_for_timeout(300)  # a tela acabou de entrar
            self.cabe()
        no_site(self.pg, aparelhos=True)  # Sem o Home Assistant, a localização vem do aplicativo do site
        self.assertEqual(self.pg.inner_text("#saiu-aviso .ronda-sem-aviso").strip(), "Falta a localização. No celular Android, no aplicativo CorrerIA, abra A sua conta › Este celular › Escolher o que os módulos usam e ligue Localização.")
        self.cabe()
        self.pg.locator(self.CAIXA).scroll_into_view_if_needed()
        self.foto("174-sem-320")

    def test_nada_ligado_e_sem_resposta(self):
        S.salvar_config({"saiu_aviso": True, "saiu_para": ["person.ana"]})
        self.estados = [x for x in CASA if x["state"] == "off"]
        self.abrir()
        self.opcoes()
        self.pg.wait_for_function("() => /Nada\\./.test(document.querySelector('#saiu-agora').textContent)")
        self.estados = []
        self.opcoes()
        self.pg.wait_for_selector('#saiu-agora [data-a="tentar"], #saiu-agora .dados-acoes button')
        self.ve("#saiu-agora", "O Home Assistant não respondeu.")
        self.estados = CASA
        self.pg.click("#saiu-agora .dados-acoes button")
        self.pg.wait_for_selector('#saiu-agora [data-a="saiu-fora"]')
        S.salvar_config({"saiu_conta": []})
        self.recarregar()
        self.opcoes()
        self.pg.wait_for_selector(f'{self.CAIXA} [data-a="saiu-conta"]')
        self.assertEqual(self.pg.locator("#saiu-agora").count(), 0, "sem nada que conte, não há o que olhar")


del CasaEmDia

if __name__ == "__main__":
    unittest.main()

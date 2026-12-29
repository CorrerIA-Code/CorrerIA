"""Na tela: Despertador de amanhã, em Configurações › Opções › Avisos: o horário, quanto antes do compromisso (com o Outro), quem recebe e o celular
que não conta o despertador. Casa inventada (Ana, Beto); CORRERIA_PRINTS=<pasta> guarda as fotos."""
import unittest
import unittest.mock as mock

from tests.base import AppFalso, no_site
from tests.test_screen_last_backup import TELAS, CasaEmDia, S


class Despertador(CasaEmDia):
    GENTE = {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True, "cor": "azul"}, {"id": "person.beto", "nome": "Beto", "celular": True, "eu": False}]}
    CAIXA, CHAVE = "#desp-aviso", '#avisos [data-a="aviso-desp"]'

    def setUp(self):
        super().setUp()
        self.testes, self.sem = [], ["person.beto"]
        for nome, v in (("pessoas_do_aviso", lambda u: self.GENTE), ("TOKEN", ""), ("despertador_tela", self.tela), ("testar_despertador", lambda u: self.testes.append(u) or {"ok": True, "celulares": 1})):
            p = mock.patch.object(S, nome, v)
            p.start()
            self.addCleanup(p.stop)

    def tela(self):
        if self.sem is None:
            raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.")
        return {"sem": self.sem}

    def cronologia(self):
        a = AppFalso("CronologIA", [{"nome": "agenda", "titulo": "Agenda", "descricao": "A agenda", "entrada": {"type": "object"}, "grava": False, "apaga": False}])
        self.addCleanup(a.fechar)
        a.publicar(S.SHARE_DIR, "cronologia")

    def opcoes(self):
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.S.despPedido = false; C.render(); }")

    def rola(self, sel):
        self.pg.wait_for_function("s => { const e = document.querySelector(s); if (e) e.scrollIntoView({ block: 'center' }); return !!e; }", arg=sel)
        self.pg.wait_for_timeout(350)

    def espera_config(self, chave, v):
        for _ in range(200):
            if S.ler_config()[chave] == v:
                return
            self.pg.wait_for_timeout(20)
        self.assertEqual(S.ler_config()[chave], v)

    def test_no_site_quem_conta_e_o_aplicativo(self):
        self.cronologia()
        S.salvar_config({"desp_on": True, "desp_para": ["person.ana", "person.beto"]})
        self.abrir(largura=320, altura=700)
        self.opcoes()
        self.ve(self.CAIXA, "Beto: o CorrerIA não vê o despertador. No Android, ligue o sensor do próximo alarme no app do Home Assistant. No iPhone, o aviso é só da bateria fraca.")
        no_site(self.pg)
        self.ve(self.CAIXA, "Beto: o CorrerIA não vê o despertador. No celular Android, no aplicativo CorrerIA, abra A sua conta › Este celular › Escolher o que os módulos usam e ligue Despertador.")
        self.assertNotIn("Home Assistant", self.pg.inner_text(self.CAIXA))
        self.cabe()

    def test_as_escolhas(self):
        self.cronologia()
        antes = lambda: self.pg.locator(f'{self.CAIXA} [data-a="desp-antes"]').evaluate_all("b => b.map(x => [x.innerText.trim(), x.getAttribute('aria-checked')])")  # noqa: E731
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                S.salvar_config({"desp_on": False, "desp_para": [], "desp_hora": "21:00", "desp_folga": 30})
                self.abrir(largura=larg, altura=alt)
                self.pg.emulate_media(color_scheme=tema)
                self.opcoes()
                self.assertEqual(self.pg.get_attribute(self.CHAVE, "aria-checked"), "false", "de início, desligada")
                self.assertEqual(self.pg.locator(self.CAIXA).count(), 0)
                self.pg.click(self.CHAVE)
                self.pg.wait_for_selector(f'{self.CAIXA} [data-a="desp-pessoa"]')
                self.assertEqual((S.ler_config()["desp_on"], S.ler_config()["desp_para"]), (True, ["person.ana"]), "começa com quem está na tela")
                self.assertEqual(antes(), [["30 minutos", "true"], ["1 hora", "false"], ["1 hora e meia", "false"], ["Outro", "false"]])
                for b in (f'{self.CAIXA} [data-a="desp-antes"]', f'{self.CAIXA} [data-a="desp-testar"]', "#desp-hora"):
                    self.assertGreaterEqual(self.altura(b), 50)
                self.assertNotIn("não vê o despertador", self.pg.inner_text(self.CAIXA), "o celular da Ana conta")
                self.pg.click(f'{self.CAIXA} [data-a="desp-pessoa"] >> text=Beto')
                self.espera_config("desp_para", ["person.ana", "person.beto"])
                self.ve(self.CAIXA, "Beto: o CorrerIA não vê o despertador.")
                self.pg.select_option("#desp-hora", "20:30")
                self.espera_config("desp_hora", "20:30")
                self.pg.click(f'{self.CAIXA} [data-a="desp-antes"] >> text=Outro')
                self.pg.wait_for_selector("#desp-outro")
                self.cabe()
                self.pg.wait_for_timeout(2600)  # o aviso de «ligado» sai de cima
                self.rola("#desp-outro")
                self.foto(f"184-despertador-{larg}")
                self.pg.click(f'{self.CAIXA} [data-a="desp-outro"]')
                self.viu("Escreva os minutos, de 0 a 240.")
                self.pg.fill("#desp-outro", "45")
                self.pg.click(f'{self.CAIXA} [data-a="desp-outro"]')
                self.espera_config("desp_folga", 45)
                self.recarregar()
                self.opcoes()
                self.pg.wait_for_selector("#desp-outro")
                self.assertEqual((self.pg.input_value("#desp-outro"), antes()[3]), ("45", ["Outro", "true"]), "o valor do Outro continua à vista")
                self.pg.click(f'{self.CAIXA} [data-a="desp-antes"] >> text="1 hora"')
                self.espera_config("desp_folga", 60)
                self.pg.wait_for_selector("#desp-outro", state="detached")
        self.contraste(f"{self.CAIXA} .chip.on", f"{self.CAIXA} .dica")
        self.pg.click(f'{self.CAIXA} [data-a="desp-testar"]')
        self.viu("Aviso enviado para o seu celular.")
        self.assertEqual(len(self.testes), 1)
        for p in ("Ana", "Beto"):
            self.pg.click(f'{self.CAIXA} [data-a="desp-pessoa"] >> text={p}')
        self.espera_config("desp_para", [])
        self.ve(self.CAIXA, "Escolha quem recebe.")
        self.pg.click(self.CHAVE)
        self.viu("Despertador de amanhã desligado")
        self.assertEqual(self.pg.locator(self.CAIXA).count(), 0)

    def test_sem_o_cronologia_e_sem_resposta(self):
        self.abrir()
        self.opcoes()
        self.pg.wait_for_selector('#avisos [data-a="aviso-saiu"]')
        self.assertEqual(self.pg.locator(self.CHAVE).count(), 0, "sem a agenda, não há com o que comparar")
        self.cronologia()
        S.salvar_config({"desp_on": True, "desp_para": ["person.beto"]})
        self.sem = None
        self.recarregar()
        self.opcoes()
        self.ve(self.CAIXA, "O Home Assistant não respondeu.")
        self.sem = ["person.beto"]
        self.pg.click(f"{self.CAIXA} .dados-acoes button")
        self.ve(self.CAIXA, "Beto: o CorrerIA não vê o despertador.")


del CasaEmDia

if __name__ == "__main__":
    unittest.main()

"""Na tela: Despertador de amanhã, em Configurações › Opções › Avisos: o horário, quanto antes do compromisso (com o Outro), quem recebe e o celular
que não conta o despertador. Casa inventada (Ana, Beto); CORRERIA_PRINTS=<pasta> guarda as fotos."""
import unittest
import unittest.mock as mock

from tests.base import FakeApp, no_site
from tests.test_screen_last_backup import SCREEN_LIST, HomeUpToDate, S


class WakeAlarm(HomeUpToDate):
    FOLKS = {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True, "cor": "azul"}, {"id": "person.beto", "nome": "Beto", "celular": True, "eu": False}]}
    CASH, KEY = "#expense-notice", '#avisos [data-a="aviso-desp"]'

    def setUp(self):
        super().setUp()
        self.testes, self.without = [], ["person.beto"]
        for name, v in (("people_of_notice", lambda u: self.FOLKS), ("TOKEN", ""), ("wake_alarm_screen", self.screen), ("testar_despertador", lambda u: self.testes.append(u) or {"ok": True, "celulares": 1})):
            p = mock.patch.object(S, name, v)
            p.start()
            self.addCleanup(p.stop)

    def screen(self):
        if self.without is None:
            raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.")
        return {"sem": self.without}

    def cronologia(self):
        a = FakeApp("CronologIA", [{"nome": "agenda", "titulo": "Agenda", "descricao": "A agenda", "entrada": {"type": "object"}, "grava": False, "apaga": False}])
        self.addCleanup(a.close)
        a.publish(S.SHARE_DIR, "cronologia")

    def options(self):
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.S.despPedido = false; C.render(); }")

    def scrolls(self, sel):
        self.pg.wait_for_function("s => { const e = document.querySelector(s); if (e) e.scrollIntoView({ block: 'center' }); return !!e; }", arg=sel)
        self.pg.wait_for_timeout(350)

    def wait_config(self, key, v):
        for _ in range(200):
            if S.load_config()[key] == v:
                return
            self.pg.wait_for_timeout(20)
        self.assertEqual(S.load_config()[key], v)

    def test_no_site_quem_conta_e_o_aplicativo(self):
        self.cronologia()
        S.save_config({"desp_on": True, "desp_para": ["person.ana", "person.beto"]})
        self.open_(width=320, height=700)
        self.options()
        self.sees(self.CASH, "Beto: o CorrerIA não vê o despertador. No Android, ligue o sensor do próximo alarme no app do Home Assistant. No iPhone, o aviso é só da bateria fraca.")
        no_site(self.pg)
        self.sees(self.CASH, "Beto: o CorrerIA não vê o despertador. No celular Android, no aplicativo CorrerIA, abra A sua conta › Este celular › Escolher o que os módulos usam e ligue Despertador.")
        self.assertNotIn("Home Assistant", self.pg.inner_text(self.CASH))
        self.fits()

    def test_as_escolhas(self):
        self.cronologia()
        before = lambda: self.pg.locator(f'{self.CASH} [data-a="desp-antes"]').evaluate_all("b => b.map(x => [x.innerText.trim(), x.getAttribute('aria-checked')])")  # noqa: E731
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                S.save_config({"desp_on": False, "desp_para": [], "desp_hora": "21:00", "desp_folga": 30})
                self.open_(width=wid, height=alt)
                self.pg.emulate_media(color_scheme=theme_name)
                self.options()
                self.assertEqual(self.pg.get_attribute(self.KEY, "aria-checked"), "false", "de início, desligada")
                self.assertEqual(self.pg.locator(self.CASH).count(), 0)
                self.pg.click(self.KEY)
                self.pg.wait_for_selector(f'{self.CASH} [data-a="desp-pessoa"]')
                self.assertEqual((S.load_config()["desp_on"], S.load_config()["desp_para"]), (True, ["person.ana"]), "começa com quem está na tela")
                self.assertEqual(before(), [["30 minutos", "true"], ["1 hora", "false"], ["1 hora e meia", "false"], ["Outro", "false"]])
                for b in (f'{self.CASH} [data-a="desp-antes"]', f'{self.CASH} [data-a="desp-testar"]', "#expense-time"):
                    self.assertGreaterEqual(self.height(b), 50)
                self.assertNotIn("não vê o despertador", self.pg.inner_text(self.CASH), "o celular da Ana conta")
                self.pg.click(f'{self.CASH} [data-a="desp-pessoa"] >> text=Beto')
                self.wait_config("desp_para", ["person.ana", "person.beto"])
                self.sees(self.CASH, "Beto: o CorrerIA não vê o despertador.")
                self.pg.select_option("#expense-time", "20:30")
                self.wait_config("desp_hora", "20:30")
                self.pg.click(f'{self.CASH} [data-a="desp-antes"] >> text=Outro')
                self.pg.wait_for_selector("#expense-other")
                self.fits()
                self.pg.wait_for_timeout(2600)  # o aviso de «ligado» sai de cima
                self.scrolls("#expense-other")
                self.photo(f"184-despertador-{wid}")
                self.pg.click(f'{self.CASH} [data-a="desp-outro"]')
                self.saw("Escreva os minutos, de 0 a 240.")
                self.pg.fill("#expense-other", "45")
                self.pg.click(f'{self.CASH} [data-a="desp-outro"]')
                self.wait_config("desp_folga", 45)
                self.reload()
                self.options()
                self.pg.wait_for_selector("#expense-other")
                self.assertEqual((self.pg.input_value("#expense-other"), before()[3]), ("45", ["Outro", "true"]), "o valor do Outro continua à vista")
                self.pg.click(f'{self.CASH} [data-a="desp-antes"] >> text="1 hora"')
                self.wait_config("desp_folga", 60)
                self.pg.wait_for_selector("#expense-other", state="detached")
        self.contrast(f"{self.CASH} .chip.on", f"{self.CASH} .tip-text")
        self.pg.click(f'{self.CASH} [data-a="desp-testar"]')
        self.saw("Aviso enviado para o seu celular.")
        self.assertEqual(len(self.testes), 1)
        for p in ("Ana", "Beto"):
            self.pg.click(f'{self.CASH} [data-a="desp-pessoa"] >> text={p}')
        self.wait_config("desp_para", [])
        self.sees(self.CASH, "Escolha quem recebe.")
        self.pg.click(self.KEY)
        self.saw("Despertador de amanhã desligado")
        self.assertEqual(self.pg.locator(self.CASH).count(), 0)

    def test_sem_o_cronologia_e_sem_resposta(self):
        self.open_()
        self.options()
        self.pg.wait_for_selector('#avisos [data-a="aviso-saiu"]')
        self.assertEqual(self.pg.locator(self.KEY).count(), 0, "sem a agenda, não há com o que comparar")
        self.cronologia()
        S.save_config({"desp_on": True, "desp_para": ["person.beto"]})
        self.without = None
        self.reload()
        self.options()
        self.sees(self.CASH, "O Home Assistant não respondeu.")
        self.without = ["person.beto"]
        self.pg.click(f"{self.CASH} .data-actions button")
        self.sees(self.CASH, "Beto: o CorrerIA não vê o despertador.")


del HomeUpToDate

if __name__ == "__main__":
    unittest.main()

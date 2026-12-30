"""Configurações › Opções › IAs conectadas: a chave Aprovar no celular, Quem aprova e o Testar no meu celular, com o servidor de verdade. As pessoas
da casa são inventadas."""
import unittest
from http.server import ThreadingHTTPServer
import unittest.mock as mock

from tests.screen_ruler import Ruler
from tests.test_screen_states import Base, S

ANA = {"id": "person.ana", "nome": "Ana", "celular": True, "eu": True, "cor": "azul"}
BETO = {"id": "person.beto", "nome": "Beto", "celular": False, "eu": False}
DAVI = {"id": "person.davi", "nome": "Davi", "celular": True, "eu": False, "sem_login": True}


class Approve(Base):
    @classmethod
    def setUpClass(cls):
        # com a fila do servidor do app: a régua abre três larguras juntas, e a de 5 do Python recusa conexão no Windows
        with mock.patch.object(ThreadingHTTPServer, "request_queue_size", S.Server.request_queue_size):
            super().setUpClass()

    def setUp(self):
        super().setUp()
        self.home({"pessoas": [ANA, BETO, DAVI]})

    def home(self, folks):
        p = mock.patch.object(S, "people_of_notice", lambda user_id: folks)
        p.start()
        self.addCleanup(p.stop)

    def enable(self, **more):
        S.save_config({"mcp": True, "aprovar": True, **more})

    def in_tab(self, **k):
        """Configurações › Opções, pelo Mais do alto (no celular) ou pelo da barra do lado (no computador)."""
        self.open_(**k)
        self.pg.locator('#sidebar [data-a="lado-ir"][data-v="mais"], .header-bts [data-a="mais"]').locator("visible=true").first.click()
        self.pg.click('.more-list [data-a="opcoes"]')
        self.pg.click('.tab-row [data-v="opcoes"]')

    def marked_items(self):
        return self.pg.locator('#aprovar .who-p[aria-pressed="true"] b').all_inner_texts()

    def test_so_com_o_conector_e_a_casa(self):
        """Sem IA de fora ou sem a Casa, não há o que aprovar, e o cartão não aparece."""
        for mcp, home, wants in ((False, True, 0), (True, False, 0), (True, True, 1)):
            S.save_config({"mcp": mcp, "casa": home})
            self.in_tab()
            self.assertEqual(self.pg.locator("#aprovar").count(), wants, (mcp, home))
        self.assertEqual(self.sees("#aprovar", "IAs conectadas", "Aprovar no celular").split("\n")[-1], "Quando uma IA conectada pede para abrir uma porta ou mexer no alarme, o celular pergunta: Sim ou Não.")
        self.assertEqual((self.pg.get_attribute("#aprovar .sw", "aria-checked"), self.pg.locator("#approve-who").count()), ("false", 0), "desligado de início, e só a chave")

    def test_ligar_e_escolher_quem_aprova(self):
        S.save_config({"mcp": True})
        self.in_tab()
        self.pg.click('#aprovar [data-a="aprovar-ligar"]')
        self.saw("Aprovar no celular ligado")
        self.pg.wait_for_selector("#approve-who .who-p")
        self.assertEqual((S.load_config()["aprovar"], S.load_config()["aprovar_para"]), (True, []))
        self.assertEqual([t.replace("\n", " · ") for t in self.pg.locator("#aprovar .who-p").all_inner_texts()], ["Quem conectou a IA", "Ana", "Beto · sem celular", "Davi · sem login"])
        self.assertEqual(self.marked_items(), ["Quem conectou a IA"], "sem escolha, quem conectou a IA que pede")
        for tap, marked_items, kept in (("Beto", ["Beto"], ["person.beto"]), ("Davi", ["Beto", "Davi"], ["person.beto", "person.davi"]), ("Beto", ["Davi"], ["person.davi"]),
                                          ("Davi", ["Quem conectou a IA"], []), ("Ana", ["Ana"], ["person.ana"]), ("Quem conectou a IA", ["Quem conectou a IA"], [])):
            self.pg.click(f'#aprovar .who-p:has-text("{tap}")')
            self.pg.wait_for_function("q => [...document.querySelectorAll('#aprovar .who-p[aria-pressed=true] b')].map(b => b.textContent).join() === q", arg=",".join(marked_items))
            self.assertEqual(S.load_config()["aprovar_para"], kept, tap)
        self.pg.click('#aprovar [data-a="aprovar-ligar"]')
        self.saw("Aprovar no celular desligado")
        self.pg.wait_for_selector("#approve-who", state="detached")
        self.assertFalse(S.load_config()["aprovar"])

    def test_o_que_falta_para_quem_aprova(self):
        """A dica só fala de quem vai receber: as pessoas marcadas ou, sem nenhuma, quem conectou uma IA que muda os apps."""
        self.enable(aprovar_para=["person.beto", "person.davi", "person.ana"])
        self.in_tab()
        tips = lambda: self.pg.locator("#aprovar .form-field .tip-text").all_inner_texts()
        self.pg.wait_for_selector("#aprovar .who-p")
        self.assertEqual(tips(), ["Sem login para Davi: ligue um usuário à pessoa no Home Assistant, em Configurações › Pessoas.", "Sem celular para Beto: ligue o celular à pessoa no Home Assistant."])
        S.save_config({"aprovar_para": []})
        con = {"id": "x1", "nome": "Claude", "criado": "", "usado": "", "pessoa": "Beto"}
        for more, wants in (({}, 1), ({"so_ver": True}, 0), ({"saiu": True}, 0), ({"pessoa": "Ana"}, 0)):
            self.with_state(lambda j, more=more: j["mcp"].update(conexoes=[dict(con, **more)]))
            self.options("opcoes")
            self.pg.wait_for_selector("#aprovar .who-p")
            self.assertEqual(len(tips()), wants, more)

    def test_quem_aprovava_saiu_da_casa(self):
        """A pessoa escolhida saiu do Home Assistant: ninguém fica no lugar dela sem você escolher, e a dica diz o que fazer."""
        self.enable(aprovar_para=["person.zeca"])
        self.in_tab()
        self.sees("#approve-who", "Quem aprovava saiu do Home Assistant. Escolha outra pessoa.")
        self.assertEqual(self.marked_items(), [])
        self.pg.click('#aprovar .who-p:has-text("Ana")')
        self.pg.wait_for_selector('#aprovar .who-p.on:has-text("Ana")')
        self.assertEqual(S.load_config()["aprovar_para"], ["person.ana"])
        self.assertNotIn("saiu", self.pg.inner_text("#approve-who"))

    def test_testar_no_meu_celular(self):
        self.enable()
        sent_posts = []
        with mock.patch.object(S, "testar_aprovar", lambda u: sent_posts.append(u) or {"ok": True, "celulares": 1}):
            self.in_tab()
            self.pg.wait_for_selector("#aprovar .who-p")
            self.pg.click('#aprovar [data-a="aprovar-testar"]')
            self.saw("Aviso enviado para o seu celular.")
        self.assertEqual(len(sent_posts), 1)
        self.pg.click('#aprovar [data-a="aprovar-testar"]')  # o servidor de verdade: aqui não há Home Assistant
        self.saw("Você não é uma pessoa da casa no Home Assistant.")
        self.pg.wait_for_selector('#aprovar [data-a="aprovar-testar"]:not([disabled])')

    def test_quando_nao_da_para_testar(self):
        self.enable()
        for folks, why in (([dict(ANA, eu=False)], "Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas)."), ([dict(ANA, celular=False)], "Nenhum celular ligado a você no Home Assistant.")):
            self.home({"pessoas": folks})
            self.in_tab()
            self.pg.wait_for_selector("#aprovar .who-p")
            self.assertEqual((self.pg.is_disabled('#aprovar [data-a="aprovar-testar"]'), self.pg.inner_text("#aprovar .op-why")), (True, why))
        self.home({"erro": "Não consegui ver as pessoas da casa."})
        self.in_tab()
        self.sees("#approve-who", "Não consegui ver as pessoas da casa.")
        self.assertEqual((self.pg.locator("#aprovar .who").count(), self.pg.is_disabled('#aprovar [data-a="aprovar-testar"]')), (0, True))

    def test_com_a_ia_do_app_desligada(self):
        """O conector é das IAs de fora: vale também sem a IA do CorrerIA, e as pessoas da casa aparecem."""
        self.enable(ia_on=False)
        self.open_(waits=".header-bts, #sidebar")
        self.options("opcoes")
        self.pg.wait_for_selector("#aprovar .who-p")
        self.assertEqual(self.pg.locator("#rondas").count(), 0)

    def test_na_busca_e_no_abrir_tudo(self):
        self.enable()
        self.in_tab()
        self.pg.click('[data-todas]')  # o Fechar tudo de Configurações
        self.pg.wait_for_function("() => !document.querySelector('#aprovar .sw') || !document.querySelector('#aprovar .sw').getClientRects().length")
        self.pg.click('[data-todas]')
        self.pg.wait_for_function("() => document.querySelector('#aprovar .sw').getClientRects().length > 0")
        self.pg.fill("#search-config", "aprovar no celular")
        self.pg.wait_for_function("() => [...document.querySelectorAll('.cfg-grid > .card')].filter(c => c.getClientRects().length).map(c => c.id).join() === 'aprovar'")

    def test_as_medidas(self):
        """390, 320 e 1280 px: os botões com o tamanho dos outros, nada passa da tela, e a letra com contraste nos dois temas."""
        self.enable(aprovar_para=["person.ana", "person.beto"])
        for wid in (390, 320, 1280):
            self.in_tab(width=wid)
            # o no-clipping.js: no celular, a terceira pessoa fica sozinha na linha dela; no computador, as três cabem numa linha só
            self.pg.wait_for_selector("#aprovar .who.choice-line" if wid == 1280 else "#aprovar .who-p.choice-only")
            m = self.pg.evaluate("""() => { const r = s => [...document.querySelectorAll('#aprovar ' + s)].map(e => e.getBoundingClientRect()), q = r('.who-p'), box = r('.sub-box')[0], t = r('.op-test')[0], g = r('.who')[0];
                return { menor: Math.min(...q.map(x => x.height)), maior: Math.max(...q.map(x => x.height)), larguras: q.map(x => Math.round(x.width / g.width * 6)), testar: Math.round(t.width - g.width), vao: Math.round(t.top - Math.max(...r('.form-field').map(x => x.bottom))),
                    dentro: q.every(x => x.left >= box.left && x.right <= box.right), passa: document.documentElement.scrollWidth > innerWidth }; }""")
            self.assertGreaterEqual(m["menor"], 50, wid)
            self.assertLess(m["maior"], 60, "nenhum nome quebra")
            self.assertGreaterEqual(m["vao"], 12, wid)
            self.assertEqual((m["larguras"], m["testar"], m["dentro"], m["passa"]), ([6, 2, 2, 2] if wid == 1280 else [6, 3, 3, 6], 0, True, False), (wid, "Quem conectou a IA na largura toda, em cima das pessoas"))
        self.contrast("#aprovar .who-p b", "#aprovar .who-p span", "#aprovar .tip-text", "#aprovar .line-sw span", "#aprovar .op-test")

    def test_a_regua(self):
        """A régua da família com a chave ligada e nomes compridos."""
        self.home({"pessoas": [ANA, BETO, dict(DAVI, nome="Maria Aparecida")]})
        self.enable(aprovar_para=["person.ana", "person.beto", "person.davi"])

        def screen(pg):
            pg.evaluate("() => { const C = window.CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.render(); scrollTo(0, 0); }")
            pg.wait_for_selector("#aprovar .who-p")
        errors = Ruler(self.url, [("Opções com o Aprovar no celular", screen)], is_ready="#app .header-bts, #sidebar", outside=["Ana", "Beto", "Maria Aparecida"], error=False).measure()
        self.assertEqual(errors, [], "\n" + "\n".join(errors))


if __name__ == "__main__":
    unittest.main()

"""A Conversa comprida e a lista com muitas conversas, no Chromium: abrem com o fim e as mais recentes, e o resto vem quando a pessoa chega lá."""
import unittest
from datetime import datetime, timedelta

from tests.base import clear_conversations, put_screen_chats
from tests.test_screen_states import S, Base

PHONE, DESK = {"width": 390, "height": 844}, {"width": 1280, "height": 900}


class LongChats(Base):
    def setUp(self):
        super().setUp()
        clear_conversations(S)
        self.addCleanup(clear_conversations, S)
        self.publish_app()

    def many(self, conversations, messages=2):
        """A primeira, com messages mensagens, é a aberta; as outras são mais velhas."""
        now = datetime.now()

        def at(minutes):
            return (now - timedelta(minutes=minutes)).isoformat(timespec="seconds")
        put_screen_chats("_", [{"id": f"c{n}", "titulo": f"Conversa {n}", "criada": at(n), "atualizada": at(n),
                                "mensagens": [{"papel": "ia" if i % 2 else "eu", "texto": f"mensagem {i} da {n}", "em": at(n)} for i in range(messages if n == 0 else 2)]}
                               for n in range(conversations)], "c0")

    def count(self, sel, n):
        self.pg.wait_for_function("([s, n]) => document.querySelectorAll(s).length === n", arg=[sel, n])

    def to_the_end(self, sel, n):
        """Rola até o fim da lista, sem tocar em nada, e as que faltam vão chegando."""
        self.pg.wait_for_function("""([s, n]) => { const more = document.querySelector('[data-aos-poucos]'); if (more) more.scrollIntoView({ block: 'end' });
            return !more && document.querySelectorAll(s).length === n; }""", arg=[sel, n], polling=80)

    def test_a_conversa_comprida_abre_no_fim_e_traz_as_anteriores(self):
        self.many(1, messages=130)
        self.open_(**PHONE)
        self.count(".ch-msg", 40)
        self.assertEqual((self.pg.inner_text('[data-a="ch-antes"]'), self.pg.locator(".ch-msg").last.locator(".ch-bubble").inner_text()), ("Ver as anteriores (90)", "mensagem 129 da 0"))
        self.pg.locator('[data-a="ch-antes"]').scroll_into_view_if_needed()
        top = "() => [...document.querySelectorAll('.ch-msg')].find(m => m.innerText.includes('mensagem 90 da 0')).getBoundingClientRect().top"
        before = self.pg.evaluate(top)
        self.pg.evaluate("document.querySelector('[data-a=\"ch-antes\"]').click()")
        self.count(".ch-msg", 80)
        self.assertAlmostEqual(self.pg.evaluate(top), before, delta=3, msg="a mensagem que a pessoa lia fica no lugar")
        for left in (80 + 40, 130):
            self.pg.evaluate("document.querySelector('[data-a=\"ch-antes\"]').click()")
            self.count(".ch-msg", left)
        self.assertEqual((self.pg.locator('[data-a="ch-antes"]').count(), self.pg.locator(".ch-msg").first.inner_text()), (0, "mensagem 0 da 0"), "até a primeira de todas")
        # a tela que relê a conversa sozinha não encolhe o que a pessoa abriu
        S._append_screen("_", "c0", [{"papel": "ia", "texto": "a luz venceu", "em": S.now_iso(), "app": "CorrerIA", "app_id": "_ia"}])
        self.pg.evaluate("CORRERIA_TESTE.carregar()")
        self.count(".ch-msg", 131)

    def test_a_lista_no_celular_traz_todas_ao_rolar(self):
        self.many(150)
        self.open_(**PHONE)
        self.pg.locator("[data-a='conversas']").first.click()
        self.pg.wait_for_selector(".conv-list .conv")
        self.assertLess(self.pg.locator(".conv-list .conv").count(), 150, "abre com as mais recentes")
        self.to_the_end(".conv-list .conv", 150)
        self.pg.click('.conv-page [data-v="conv-todas"]')
        self.saw_text("Apagar as 150 conversas?")
        # abrir uma lá do fim e voltar à lista
        self.pg.locator('[data-a="conv-abrir"]').last.click()
        self.sees_message("mensagem 1 da 149")

    def test_sem_conexao_a_lista_pede_uma_vez_e_continua_quando_ela_volta(self):
        self.many(150)
        self.open_(**PHONE)
        self.pg.locator("[data-a='conversas']").first.click()
        self.pg.wait_for_selector(".conv-list .conv")
        n, asked = self.pg.locator(".conv-list .conv").count(), []
        self.pg.route("**/api/**", lambda r: (asked.append(r.request.url), r.abort("internetdisconnected"))[1])
        self.pg.evaluate("document.querySelector('[data-aos-poucos]').scrollIntoView({ block: 'end' })")
        self.pg.wait_for_timeout(1500)
        self.assertEqual((len([u for u in asked if "/api/conversas" in u]), self.pg.locator(".conv-list .conv").count()), (1, n), "um pedido, e não um atrás do outro")
        # o toque no Ver mais tenta de novo; a conexão que volta também, sem toque
        self.pg.click("[data-aos-poucos]")
        self.pg.wait_for_timeout(500)
        self.assertEqual(len([u for u in asked if "/api/conversas" in u]), 2)
        self.pg.unroute("**/api/**")
        self.pg.evaluate("dispatchEvent(new Event('online'))")
        self.pg.wait_for_function("n => document.querySelectorAll('.conv-list .conv').length > n", arg=n)
        self.to_the_end(".conv-list .conv", 150)

    def saw_text(self, text):
        self.pg.wait_for_function("t => document.body.innerText.includes(t)", arg=text)

    sees_message = saw_text

    def test_a_barra_do_lado_a_busca_e_o_apagar(self):
        self.many(130)
        self.open_(**DESK)
        self.pg.wait_for_selector(".side-conv")
        self.assertLess(self.pg.locator(".side-conv").count(), 130)
        self.to_the_end(".side-conv", 130)
        # apagar uma não encolhe a lista que a pessoa abriu
        self.pg.evaluate("document.querySelector('.side-conv [data-a=\"conv-apagar\"][data-v=\"c129\"]').click()")
        self.count(".side-conv", 129)
        # a busca acha a mais velha de todas
        self.pg.fill("#search-conv", "mensagem 1 da 128")
        self.pg.wait_for_function("(document.querySelector('.side-conv') || { innerText: '' }).innerText.includes('Conversa 128')")
        self.pg.fill("#search-conv", "mensagem")
        self.pg.wait_for_function("document.querySelectorAll('.side-conv').length >= 60")
        self.to_the_end(".side-conv", 129)

    def test_no_tablet_o_apagar_de_cada_conversa_aparece(self):
        """Com o mouse, a lixeira vem ao passar por cima; no tablet, ficava invisível, e o toque no fim da linha apagava a conversa."""
        self.many(3)
        for touch, seen in (({}, "0"), ({"has_touch": True, "is_mobile": True}, "1")):
            with self.subTest(touch):
                self.open_(waits="#sidebar .side-conv:not(.on) .side-x", **DESK, **touch)
                self.assertEqual(self.pg.locator("#sidebar .side-conv:not(.on) .side-x").first.evaluate("e => getComputedStyle(e).opacity"), seen)

    def test_as_ultimas_mensagens_com_o_ver_mais(self):
        for n in range(70):
            S.record("recebida", "Ana", f"recado {n}")
        S.save_config({"numero_id": "123456", "token": "token-inventado-1234", "segredo": "segredo-inventado", "whatsapp": True})
        self.open_(**PHONE)
        self.pg.evaluate("CORRERIA_TESTE.S.aba = 'whatsapp'; CORRERIA_TESTE.S.tela = 'opcoes'; CORRERIA_TESTE.render()")
        self.count("#mensagens .msg", 30)
        self.assertEqual(self.pg.inner_text('#mensagens [data-a="log-mais"]'), "Ver mais (40)")
        self.pg.click('#mensagens [data-a="log-mais"]')
        self.count("#mensagens .msg", 70)
        self.assertEqual(self.pg.locator('#mensagens [data-a="log-mais"]').count(), 0)


if __name__ == "__main__":
    unittest.main()

"""O Claude e o Gemini pelo CorrerIA na tela (Mais › Configurações › Integrações › IA), com o servidor de verdade e o CorrerIA de mentira do
tests/test_central_ai.py: ligar «Usar com o CorrerIA» põe os dois nas caixas Para conversar e Para ler fotos (na de pesquisar, 0.64.0, só com o
CorrerIA que pesquisa); a escolhida que saiu fica na caixa só com o nome, que cabe fechada no celular de 390 px, e o porquê vai no alto do cartão;
o Uso da IA mostra os tokens de verdade, o custo e onde ficam o consumo e o limite."""
import os
import unittest

from tests import test_screen as T
from tests.support import S

from shared import speech_privacy  # noqa: E402
from tests.test_central_ai import LEFT, USAGE, FakeCorreria, central, with_speech, with_speeches

# o texto da opção escolhida cabe na caixa fechada (sem a seta): a largura do texto na fonte da caixa
FITS = """(sel) => { const s = document.querySelector(sel), c = getComputedStyle(s), o = s.options[s.selectedIndex];
  const g = document.createElement('canvas').getContext('2d'); g.font = `${c.fontWeight} ${c.fontSize} ${c.fontFamily}`;
  const livre = s.clientWidth - parseFloat(c.paddingLeft) - parseFloat(c.paddingRight);
  return { texto: o.textContent, largura: Math.ceil(g.measureText(o.textContent).width), livre: Math.floor(livre) }; }"""
OPTIONS = "os => os.map(o => o.textContent)"
CENTRAL_INVOICE = "Claude, Gemini e ChatGPT pelo CorrerIA: o consumo e o custo ficam no Uso da IA do CorrerIA; o limite de cada módulo, em Chaves para os módulos."
GEMINI = "Gemini: veja o consumo e o limite no Google AI Studio, em Dashboard › Usage. O saldo fica em Billing."


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class CentralScreen(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    default_value = T.TestScreen.default_value

    def setUp(self):
        T.TestScreen.setUp(self)
        self.cr = FakeCorreria()
        self.addCleanup(self.cr.close)
        central(S.HUB_FILE, self.cr.url)

    def open_(self, width=390, theme_name="dark"):
        pg = T.TestScreen.open_(self, width, theme_name)
        self.addCleanup(lambda: self.assertEqual(self.errors, [], "nenhum erro na página"))
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=integracoes]")
        pg.wait_for_selector("#ia .status:not(.manual)")
        return pg

    def options(self, pg, sel):
        return pg.eval_on_selector_all(f"{sel} option", OPTIONS)

    def status(self, pg, text):
        pg.wait_for_function("t => [...document.querySelectorAll('#ia .status')].some(p => p.textContent === t)", arg=text)

    def test_as_caixas_a_escolhida_e_a_que_saiu(self):
        pg = self.open_()
        self.assertEqual(self.options(pg, "#ai-conversation"), ["Padrão do Home Assistant", "IA simulada (teste)"], "sem o CorrerIA ligado: só as do Home Assistant")
        pg.click("#correria [data-a=aj][data-k=correria]")
        pg.wait_for_function("() => document.querySelectorAll('#ai-conversation option').length === 4")
        # O texto de cima e, ligado e sem pedido, o que fazer
        self.assertIn("Veja e mude a lista da casa pela Conversa do CorrerIA, pelo WhatsApp ou por outra IA.", pg.inner_text("#correria"))
        self.assertEqual(pg.inner_text("#correria .correria-usage"), "Nenhum pedido. Faça um pedido na Conversa do CorrerIA.")
        self.assertEqual(self.options(pg, "#ai-conversation"), ["Padrão do Home Assistant", "IA simulada (teste)", "Claude pelo CorrerIA", "Gemini pelo CorrerIA"])
        self.assertEqual(self.options(pg, "#ai-photos"), ["Igual à de conversar", "IA simulada (teste)", "Claude pelo CorrerIA", "Gemini pelo CorrerIA"])
        self.assertEqual(self.options(pg, "#ai-research"), ["Igual à de conversar", "IA simulada (teste)"], "pelo CorrerIA, a IA não busca na web")
        pg.select_option("#ai-conversation", "correria.claude")
        self.status(pg, "Pronta. Usando Claude pelo CorrerIA.")
        self.assertEqual(S.read()["ajustes"]["ia_conversa"], "correria.claude")
        self.assertIn("O Claude pelo CorrerIA não pesquisa na internet: escolha aqui uma do Home Assistant com a busca na web.", pg.inner_text("#ia"))
        os.remove(S.HUB_FILE)  # a chave saiu do CorrerIA
        pg.click("#ia [data-a=ia-verificar]")
        self.status(pg, LEFT)
        self.assertEqual(pg.eval_on_selector("#ia .status", "p => p.className"), "status error", "o porquê no alto do cartão")
        self.assertEqual((self.options(pg, "#ai-conversation")[-1], pg.input_value("#ai-conversation")), ("Claude pelo CorrerIA", "correria.claude"),
                         "fica escolhida, só com o nome: nunca outra no lugar")
        fits = pg.evaluate(FITS, "#ai-conversation")
        self.assertEqual(fits["texto"], "Claude pelo CorrerIA")
        self.assertLessEqual(fits["largura"], fits["livre"], f"390 px: o nome cabe na caixa fechada ({fits})")
        self.default_value(pg, "a IA com o CorrerIA")
        # desligar o CorrerIA: as dois saem das caixas, a escolhida fica
        central(S.HUB_FILE, self.cr.url)
        pg.click("#correria [data-a=aj][data-k=correria]")
        pg.wait_for_function("() => document.querySelectorAll('#ai-photos option').length === 2")
        self.status(pg, LEFT)
        self.assertEqual(self.options(pg, "#ai-conversation"), ["Padrão do Home Assistant", "IA simulada (teste)", "Claude pelo CorrerIA"])

    def test_pesquisar_pelo_correria_que_pesquisa(self):
        """Com o CorrerIA que pesquisa, o Claude e o Gemini de lá também na caixa Para pesquisar na internet, e a nota fala só das do Home Assistant."""
        central(S.HUB_FILE, self.cr.url, do_research=True)
        pg = self.open_()
        pg.click("#correria [data-a=aj][data-k=correria]")
        pg.wait_for_function("() => document.querySelectorAll('#ai-research option').length === 4")
        self.assertEqual(self.options(pg, "#ai-research"), ["Igual à de conversar", "IA simulada (teste)", "Claude pelo CorrerIA", "Gemini pelo CorrerIA"])
        pg.select_option("#ai-conversation", "correria.claude")
        self.status(pg, "Pronta. Usando Claude pelo CorrerIA.")
        self.assertEqual(pg.inner_text("#ia .note-text"), "Para pesquisar, as IAs do Home Assistant precisam da busca na web ligada lá.",
                         "a de conversar pelo CorrerIA pesquisa: sem o aviso de antes")
        pg.select_option("#ai-research", "correria.gemini")
        pg.wait_for_function("() => document.querySelector('#ai-research').value === 'correria.gemini'")
        for _ in range(50):
            if S.read()["ajustes"]["ia_pesquisa"] == "correria.gemini":
                break
            pg.wait_for_timeout(100)
        self.assertEqual(S.read()["ajustes"]["ia_pesquisa"], "correria.gemini", "a de pesquisar pelo CorrerIA, guardada")
        self.default_value(pg, "pesquisar pelo CorrerIA")

    def test_falar_pelo_gemini(self):
        """O Gemini do CorrerIA na fala para texto; escolhido, a tela diz para onde o áudio vai."""
        with_speech(S.HUB_FILE)
        pg = self.open_(320, "light")
        self.assertNotIn("Gemini pelo CorrerIA", self.options(pg, "#talk-engine"), "sem o Usar com o CorrerIA")
        pg.click("#correria [data-a=aj][data-k=correria]")
        pg.wait_for_selector("#talk-engine option[value='correria.gemini']", state="attached")
        self.assertEqual(self.options(pg, "#talk-engine")[-1], "Gemini pelo CorrerIA")
        self.assertEqual(pg.locator("#falar .form-field .help-text").count(), 0)
        pg.select_option("#talk-engine", "correria.gemini")
        pg.wait_for_selector("#falar .form-field .help-text")
        self.assertEqual(pg.inner_text("#falar .form-field .help-text"), speech_privacy.notice("correria.gemini"))
        pg.wait_for_function("() => document.querySelector('#falar .status')?.textContent === 'Pronto para ouvir · Transcreve com Gemini pelo CorrerIA.'")
        self.assertEqual(S.read()["ajustes"]["fala"], "correria.gemini")
        self.default_value(pg, "Falar pelo Gemini, 320 px")

    def test_0_104_0_o_chatgpt(self):
        """O ChatGPT nas caixas das IAs e na fala para texto; escolhido para ouvir, a tela diz que o áudio vai para a OpenAI."""
        central(S.HUB_FILE, self.cr.url, ia=("correria.claude", "correria.gemini", "correria.chatgpt"), do_research=True)
        with_speeches(S.HUB_FILE, "correria.gemini", "correria.chatgpt")
        S.change_settings({"correria": True})
        pg = self.open_(320, "dark")
        self.assertIn("Usa a IA do Home Assistant ou o Claude, o Gemini e o ChatGPT pelo CorrerIA.", pg.inner_text("#ia"))
        for sel in ("#ai-conversation", "#ai-photos", "#ai-research"):
            self.assertEqual(self.options(pg, sel)[-3:], ["Claude pelo CorrerIA", "Gemini pelo CorrerIA", "ChatGPT pelo CorrerIA"], sel)
        pg.select_option("#ai-conversation", "correria.chatgpt")
        self.status(pg, "Pronta. Usando ChatGPT pelo CorrerIA.")
        pg.select_option("#talk-engine", "correria.chatgpt")
        pg.wait_for_function("() => document.querySelector('#falar .form-field .help-text')?.textContent === 'O áudio vai para a OpenAI.'")
        pg.wait_for_function("() => document.querySelector('#falar .status')?.textContent === 'Pronto para ouvir · Transcreve com ChatGPT pelo CorrerIA.'")
        self.assertEqual((S.read()["ajustes"]["ia_conversa"], S.read()["ajustes"]["fala"]), ("correria.chatgpt", "correria.chatgpt"))
        self.default_value(pg, "o ChatGPT, 320 px")

    def test_a_de_fotos_que_saiu_e_o_uso_da_ia(self):
        central(S.HUB_FILE, self.cr.url, ia=("correria.claude",))
        S.change_settings({"correria": True, "ia_fotos": "correria.gemini"})
        S.USAGE.record("conversa", 4000, 400, 2.0, None, ia="correria.claude", usage=USAGE)
        S.USAGE.record("conversa", 4000, 400, 1.0, None, ia="ai_task.simulada")
        pg = self.open_(320, "light")
        self.status(pg, LEFT.replace("Claude", "Gemini"))
        self.assertEqual(pg.eval_on_selector_all("#ia .status", "ps => ps.map(p => p.textContent)"),
                         ["Pronta. Usando a padrão do Home Assistant.", LEFT.replace("Claude", "Gemini")], "a IA segue pronta; o cartão diz qual saiu")
        self.assertEqual((self.options(pg, "#ai-photos")[-1], pg.input_value("#ai-photos")), ("Gemini pelo CorrerIA", "correria.gemini"))
        fits = pg.evaluate(FITS, "#ai-photos")
        self.assertLessEqual(fits["largura"], fits["livre"], f"320 px: o nome cabe ({fits})")
        pg.wait_for_selector("#uso-ia .usage-tiles")
        pg.click("#uso-ia details.usage-last:not(.usage-where) summary")  # A dobra Onde ver o consumo e o saldo vem antes
        last = pg.eval_on_selector_all("#uso-ia details.usage-last:not(.usage-where) li", "ls => ls.map(l => l.innerText.replace(/\\s+/g, ' '))")
        self.assertIn("Claude pelo CorrerIA", last[1])
        self.assertIn("2 s · 1,5 mil tokens · US$ 0,0042 ·", last[1], "os tokens de verdade (sem o ≈) e o custo")
        self.assertIn("≈ 1,1 mil tokens ·", last[0], "pelo Home Assistant, os tokens estimados e sem custo")
        self.assertNotIn("US$", last[0])
        notes_list = pg.text_content("#uso-ia")  # As notas ficam na dobra fechada
        self.assertIn("Quantas vezes o OdisseIA usou a IA, dia a dia.", notes_list)
        self.assertIn(CENTRAL_INVOICE, notes_list)
        self.assertNotIn("Claude Console", notes_list, "o Claude pelo CorrerIA não é o do Claude Console")
        self.default_value(pg, "o Uso da IA com o CorrerIA, 320 px")

    def test_o_uso_da_ia_so_pelo_correria(self):
        """A de conversar pelo CorrerIA (a de ler fotos e a de pesquisar, vazias, são a de conversar, e a de pesquisar pelo CorrerIA não pesquisa):
        só a nota do CorrerIA, mesmo com pedidos de antes ao Gemini do Home Assistant. Com a de pesquisar no Home Assistant, a nota do Gemini
        volta. Os Últimos pedidos sempre por último, depois das notas."""
        S.change_settings({"correria": True, "ia_conversa": "correria.claude"})
        S.USAGE.record("conversa", 4000, 400, 2.0, None, ia="correria.claude", usage=USAGE)
        S.USAGE.record("pesquisa", 4000, 400, 1.0, None, ia="ai_task.google_gemini")
        pg = self.open_()
        pg.wait_for_selector("#uso-ia .usage-tiles")
        # Sem a nota embaixo do custo: todas as notas do cartão
        NOTES = "() => [...document.querySelectorAll('#uso-ia .note-text')].map(p => p.textContent)"
        # As notas na dobra Onde ver o consumo e o saldo
        self.assertEqual(pg.eval_on_selector("#uso-ia details.usage-where", "d => [d.open, d.querySelector('summary').textContent.trim()]"), [False, "Onde ver o consumo e o saldo"])
        self.assertEqual(pg.evaluate(NOTES), [CENTRAL_INVOICE], "só a nota do CorrerIA")
        self.assertEqual(pg.eval_on_selector_all("#uso-ia .usage-cost li b", "bs => bs.map(b => b.textContent)"), ["OdisseIA: Conversa por chat"],
                         "0.68.1: o custo com o nome do app")
        self.assertEqual(pg.locator("#uso-ia .usage-kinds").count(), 0, "0.68.1: sem o Em 7 dias")
        self.assertIn("Conversa por chat e pesquisa na internet", pg.text_content("#uso-ia details.usage-last:not(.usage-where)"), "0.68.1: o nome do tipo")
        self.assertEqual(pg.eval_on_selector("#uso-ia details.usage-last:not(.usage-where)", "d => d.nextElementSibling"), None, "os Últimos pedidos no fim")
        pg.select_option("#ai-research", "ai_task.simulada")
        pg.wait_for_function("n => document.querySelectorAll('#uso-ia .note-text').length === n", arg=2)
        self.assertEqual(pg.evaluate(NOTES), [CENTRAL_INVOICE, GEMINI], "a de pesquisar pelo Home Assistant: o Gemini de antes conta")
        self.assertEqual(pg.eval_on_selector("#uso-ia details.usage-last:not(.usage-where)", "d => d.nextElementSibling"), None)
        self.default_value(pg, "o Uso da IA só pelo CorrerIA")


if __name__ == "__main__":
    unittest.main()

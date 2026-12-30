"""O ChatGPT na tela, com o servidor de verdade e uma OpenAI de mentira: o cartão da chave, quem responde, a fala em texto, o Uso da IA e o Custo por
IA. Dados inventados."""
import os
import unittest

from tests import test_central as TC
from tests.test_chatgpt import CHATGPT, WithOpenAI, message, response
from tests import test_screen_states as TE
from tests.test_screen_report_filters_and_order import Base
from tests.test_screen_states import S

PHOTOS = os.environ.get("CORRERIA_FOTOS")


class TestScreen(WithOpenAI, Base):
    charts = TE.Charts.charts

    def photo(self, where, name):
        if PHOTOS:
            self.pg.locator(where).screenshot(path=os.path.join(PHOTOS, name + ".png"))

    def test_o_cartao_da_chave(self):
        self.openai(response(message('{"ok": true}'), model="gpt-6.1-terra"))
        self.publish_app()
        self.open_()
        self.go_to("opcoes", "apps")
        self.pg.wait_for_selector("#ch-chatgpt #f-ch-chatgpt")
        order = self.pg.eval_on_selector_all("section.card", "els => els.map(e => e.id).filter(Boolean)")
        self.assertEqual(order[order.index("ch-claude") + 1], "ch-chatgpt", "logo depois do Claude")
        links = self.pg.eval_on_selector_all("#ch-chatgpt .yt-learn-more a", "els => els.map(a => [a.textContent, a.href, a.target])")
        self.assertEqual(links, [["OpenAI Platform", "https://platform.openai.com/", "_blank"], ["Billing", "https://platform.openai.com/settings/organization/billing", "_blank"],
                                 ["API keys", "https://platform.openai.com/settings/organization/api-keys", "_blank"]])
        self.photo("#ch-chatgpt", "chatgpt-sem-chave")
        self.pg.fill("#f-ch-chatgpt", "sk-proj-errada-" + "e" * 30)
        self.pg.click('[data-a="ch-salvar"][data-v="chatgpt"]')
        self.pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('recusou a chave do ChatGPT')")
        self.pg.fill("#f-ch-chatgpt", CHATGPT)
        self.pg.click('[data-a="ch-salvar"][data-v="chatgpt"]')
        self.notice("Chave do ChatGPT funcionando")
        self.pg.wait_for_selector("#f-ch-chatgpt-model")
        self.assertEqual(self.pg.locator("#f-ch-chatgpt-model option").all_text_contents(),
                         ["O mais novo", "GPT-6.3 Astra · o mais capaz", "GPT-6.2 Sol", "GPT-6.1 Terra", "GPT-6 Luna · o mais barato"])
        self.assertNotIn(CHATGPT, self.pg.content())
        self.pg.select_option("#f-ch-chatgpt-model", "gpt-6.1-terra")
        self.notice("Modelo: GPT-6.1 Terra")
        self.photo("#ch-chatgpt", "chatgpt-com-chave")
        # quem responde, quem lê as fotos e a fala: aparece nas três listas
        for field in ("#f-ia", "#f-ia-fotos", "#f-ia-pesquisa", "#f-talk"):
            self.assertIn("ChatGPT API", self.pg.locator(field + " option").all_text_contents(), field)
        self.pg.select_option("#f-ia", "chatgpt")
        self.notice("IA para conversar: ChatGPT API")
        self.sees("#ia", "Pronta para conversar", "ChatGPT API, com o GPT-6.1 Terra")
        self.pg.select_option("#f-talk", "correria.chatgpt")
        self.pg.wait_for_function("() => document.querySelector('#falar .tip-text')?.textContent === 'O áudio vai para a OpenAI.'")
        self.assertEqual((S.load_config()["conversa_ia"], S.load_config()["fala"]), ("chatgpt", "correria.chatgpt"))
        self.sees("#central", "Eles usam o Claude, o Gemini, o ChatGPT e o OpenRouter daqui")
        self.assertIn("Custo do mês do ChatGPT API", self.pg.inner_text("#uso"))
        self.assertIn("CorrerIA: Testar o modelo escolhido (ChatGPT API)", self.pg.inner_text("#uso"))
        self.pg.click('#uso .usage-by button[data-v="ia"]')
        self.assertEqual(self.pg.locator("#uso .usage-cost li b").all_inner_texts(), ["ChatGPT API"])
        self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"))
        self.photo("#uso", "chatgpt-uso")
        self.pg.click('[data-a="ch-apagar"][data-v="chatgpt"]')
        self.notice("Chave do ChatGPT apagada")
        self.pg.wait_for_selector("#ch-chatgpt .status", state="detached")

    def test_as_tres_na_frase_do_aviso_e_no_grafico(self):
        """A frase do aviso de modelo novo diz só as que têm chave; no gráfico, cada IA com a cor dela."""
        S.write_config(dict(S.load_config(), claude_chave=TC.CLAUDE, gemini_chave=TC.GEMINI, chatgpt_chave=CHATGPT))
        self.publish_app()
        for kind, model in (("conversa:claude", "claude-opus-5-6"), ("conversa:gemini", "gemini-helium"), ("conversa:chatgpt", "gpt-6.2-sol"), ("fala:economia:chatgpt", "gpt-6.2-sol")):
            S.record_direct(kind, model, {"entrada": 200000, "saida": 20000}, 1.0, None)
        self.open_()
        self.options("opcoes")
        self.sees("#avisos", "Quando sai um modelo do Claude, do Gemini ou do ChatGPT, ou 30 dias antes de o escolhido sair do ar, avisa no celular quem você escolher.")
        self.pg.goto(self.pg.url.split("#")[0])
        self.charts()
        self.pg.set_viewport_size({"width": 1280, "height": 900})
        self.pg.wait_for_selector("#cg-uso-ia .ai-leg li")
        self.assertEqual(sorted(x.split(" · ")[0] for x in self.pg.locator("#cg-uso-ia .ai-leg li").all_inner_texts()), ["ChatGPT API", "Claude API", "Gemini API"])
        colors = self.pg.eval_on_selector_all("#cg-uso-ia .ai-leg i", "els => els.map(i => getComputedStyle(i).backgroundColor)")
        self.assertEqual(len(set(colors)), 3)
        self.photo("#cg-uso-ia", "chatgpt-grafico")


if __name__ == "__main__":
    unittest.main()

"""O ChatGPT na tela, com o servidor de verdade e uma OpenAI de mentira: o cartão da chave, quem responde, a fala em texto, o Uso da IA e o Custo por
IA. Dados inventados."""
import os
import unittest

from tests import test_central as TC
from tests.test_chatgpt import CHATGPT, ComOpenAI, mensagem, resposta
from tests import test_screen_states as TE
from tests.test_screen_report_filters_and_order import Base
from tests.test_screen_states import S

FOTOS = os.environ.get("CORRERIA_FOTOS")


class TestTela(ComOpenAI, Base):
    graficos = TE.Graficos.graficos

    def foto(self, onde, nome):
        if FOTOS:
            self.pg.locator(onde).screenshot(path=os.path.join(FOTOS, nome + ".png"))

    def test_o_cartao_da_chave(self):
        self.openai(resposta(mensagem('{"ok": true}'), model="gpt-6.1-terra"))
        self.publicar_app()
        self.abrir()
        self.ir("opcoes", "apps")
        self.pg.wait_for_selector("#ch-chatgpt #f-ch-chatgpt")
        ordem = self.pg.eval_on_selector_all("section.card", "els => els.map(e => e.id).filter(Boolean)")
        self.assertEqual(ordem[ordem.index("ch-claude") + 1], "ch-chatgpt", "logo depois do Claude")
        links = self.pg.eval_on_selector_all("#ch-chatgpt .yt-saiba a", "els => els.map(a => [a.textContent, a.href, a.target])")
        self.assertEqual(links, [["OpenAI Platform", "https://platform.openai.com/", "_blank"], ["Billing", "https://platform.openai.com/settings/organization/billing", "_blank"],
                                 ["API keys", "https://platform.openai.com/settings/organization/api-keys", "_blank"]])
        self.foto("#ch-chatgpt", "chatgpt-sem-chave")
        self.pg.fill("#f-ch-chatgpt", "sk-proj-errada-" + "e" * 30)
        self.pg.click('[data-a="ch-salvar"][data-v="chatgpt"]')
        self.pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('recusou a chave do ChatGPT')")
        self.pg.fill("#f-ch-chatgpt", CHATGPT)
        self.pg.click('[data-a="ch-salvar"][data-v="chatgpt"]')
        self.aviso("Chave do ChatGPT funcionando")
        self.pg.wait_for_selector("#f-ch-chatgpt-modelo")
        self.assertEqual(self.pg.locator("#f-ch-chatgpt-modelo option").all_text_contents(),
                         ["O mais novo", "GPT-6.3 Astra · o mais capaz", "GPT-6.2 Sol", "GPT-6.1 Terra", "GPT-6 Luna · o mais barato"])
        self.assertNotIn(CHATGPT, self.pg.content())
        self.pg.select_option("#f-ch-chatgpt-modelo", "gpt-6.1-terra")
        self.aviso("Modelo: GPT-6.1 Terra")
        self.foto("#ch-chatgpt", "chatgpt-com-chave")
        # quem responde, quem lê as fotos e a fala: aparece nas três listas
        for campo in ("#f-ia", "#f-ia-fotos", "#f-ia-pesquisa", "#f-fala"):
            self.assertIn("ChatGPT API", self.pg.locator(campo + " option").all_text_contents(), campo)
        self.pg.select_option("#f-ia", "chatgpt")
        self.aviso("IA para conversar: ChatGPT API")
        self.ve("#ia", "Pronta para conversar", "ChatGPT API, com o GPT-6.1 Terra")
        self.pg.select_option("#f-fala", "correria.chatgpt")
        self.pg.wait_for_function("() => document.querySelector('#falar .dica')?.textContent === 'O áudio vai para a OpenAI.'")
        self.assertEqual((S.ler_config()["conversa_ia"], S.ler_config()["fala"]), ("chatgpt", "correria.chatgpt"))
        self.ve("#central", "Eles usam o Claude, o Gemini, o ChatGPT e o OpenRouter daqui")
        self.assertIn("Custo do mês do ChatGPT API", self.pg.inner_text("#uso"))
        self.assertIn("CorrerIA: Testar o modelo escolhido (ChatGPT API)", self.pg.inner_text("#uso"))
        self.pg.click('#uso .uso-por button[data-v="ia"]')
        self.assertEqual(self.pg.locator("#uso .uso-custo li b").all_inner_texts(), ["ChatGPT API"])
        self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"))
        self.foto("#uso", "chatgpt-uso")
        self.pg.click('[data-a="ch-apagar"][data-v="chatgpt"]')
        self.aviso("Chave do ChatGPT apagada")
        self.pg.wait_for_selector("#ch-chatgpt .status", state="detached")

    def test_as_tres_na_frase_do_aviso_e_no_grafico(self):
        """A frase do aviso de modelo novo diz só as que têm chave; no gráfico, cada IA com a cor dela."""
        S.gravar_config(dict(S.ler_config(), claude_chave=TC.CLAUDE, gemini_chave=TC.GEMINI, chatgpt_chave=CHATGPT))
        self.publicar_app()
        for tipo, modelo in (("conversa:claude", "claude-opus-5-6"), ("conversa:gemini", "gemini-helium"), ("conversa:chatgpt", "gpt-6.2-sol"), ("fala:economia:chatgpt", "gpt-6.2-sol")):
            S.registrar_direta(tipo, modelo, {"entrada": 200000, "saida": 20000}, 1.0, None)
        self.abrir()
        self.opcoes("opcoes")
        self.ve("#avisos", "Quando sai um modelo do Claude, do Gemini ou do ChatGPT, ou 30 dias antes de o escolhido sair do ar, avisa no celular quem você escolher.")
        self.pg.goto(self.pg.url.split("#")[0])
        self.graficos()
        self.pg.set_viewport_size({"width": 1280, "height": 900})
        self.pg.wait_for_selector("#cg-uso-ia .ia-leg li")
        self.assertEqual(sorted(x.split(" · ")[0] for x in self.pg.locator("#cg-uso-ia .ia-leg li").all_inner_texts()), ["ChatGPT API", "Claude API", "Gemini API"])
        cores = self.pg.eval_on_selector_all("#cg-uso-ia .ia-leg i", "els => els.map(i => getComputedStyle(i).backgroundColor)")
        self.assertEqual(len(set(cores)), 3)
        self.foto("#cg-uso-ia", "chatgpt-grafico")


if __name__ == "__main__":
    unittest.main()

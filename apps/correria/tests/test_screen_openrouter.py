"""O OpenRouter na tela, com o servidor de verdade e um OpenRouter de mentira: o cartão da chave, os pedidos de hoje, os modelos grátis e os pagos, a
outra IA do limite do dia, o que ele não faz e o Uso da IA. Dados inventados."""
import os
import unittest
import unittest.mock as mock
from datetime import date

from tests import test_central as TC
from tests.fakes import porta_fechada
from tests.test_openrouter import GLM, KEY, NEMOTRON, WithOpenRouter, answer, error
from tests.test_screen_report_filters_and_order import Base
from tests.test_screen_states import S
from ai import provider_apis
from integrations import tavily

PHOTOS = os.environ.get("CORRERIA_FOTOS")
CARD = "#ch-openrouter"


class TestScreen(WithOpenRouter, Base):
    def photo(self, where, name):
        if PHOTOS:
            self.pg.locator(where).screenshot(path=os.path.join(PHOTOS, name + ".png"))

    def fits(self):
        self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"))

    def save_key(self, key):
        self.pg.fill("#f-ch-openrouter", key)
        self.pg.click('[data-a="ch-salvar"][data-v="openrouter"]')

    def options(self, field):
        return self.pg.locator(field + " option").all_text_contents()

    def test_the_card(self):
        self.openrouter(answer('{"ok": true}'), error(404, "No endpoints found matching your data policy"))
        S.gravar_config(dict(S.ler_config(), claude_chave=TC.CLAUDE))
        self.publicar_app()
        self.abrir()
        self.ir("opcoes", "apps")
        self.pg.wait_for_selector(CARD + " #f-ch-openrouter")
        order = self.pg.eval_on_selector_all("section.card", "els => els.map(e => e.id).filter(Boolean)")
        self.assertEqual(order[order.index("ch-chatgpt") + 1], "ch-openrouter")
        self.assertEqual(self.pg.eval_on_selector_all(CARD + " .yt-saiba a", "els => els.map(a => [a.textContent, a.href, a.target])"),
                         [["OpenRouter", "https://openrouter.ai/", "_blank"], ["API Keys", "https://openrouter.ai/keys", "_blank"]])
        self.ve(CARD, "É grátis, com limite de pedidos por dia", "pode ser pior que a do Claude e a do Gemini", "passa pelo OpenRouter e pela empresa do modelo", "Para saúde, documentos e senhas, use outra IA",
                "Grátis, por dia: 50 pedidos, até 20 por minuto. Quem já comprou 10 créditos na vida tem 1.000 por dia.")
        self.assertEqual(self.pg.locator(CARD + " .sw, " + CARD + " select").count(), 0, "sem a chave, só os passos")
        self.fits()
        self.photo(CARD, "openrouter-sem-chave")
        self.save_key("sk-or-v1-" + "e" * 64)
        self.pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('recusou a chave')")
        self.save_key(KEY)
        self.aviso("Chave do OpenRouter funcionando")
        self.pg.wait_for_selector("#f-ch-openrouter-modelo")
        self.assertNotIn(KEY, self.pg.content())
        self.ve(CARD, "Pedidos grátis hoje", "12 de 50 pedidos", "Restam 38", "Recomeça às ", "Até 20 por minuto", "2 pedidos ou mais")
        self.assertEqual(self.pg.locator("#or-limites").count(), 0, "com a chave, os números da conta")
        self.assertEqual(self.options("#f-ch-openrouter-modelo"), ["Grátis automático · lê fotos", "Google: Gemma 4 26B A4B · lê fotos", "NVIDIA: Nemotron 3.5 Super VL · lê fotos", "Z.ai: GLM 5.3"],
                         "só os grátis, e sem O mais novo")
        self.fits()
        self.photo(CARD, "openrouter-com-chave")
        self.pg.select_option("#f-ch-openrouter-modelo", GLM)
        self.aviso("Modelo: Z.ai: GLM 5.3")
        self.pg.select_option("#f-ch-openrouter-modelo", NEMOTRON)
        self.aviso("Nenhuma empresa oferece esse modelo agora sem guardar ou treinar com o que você escreve. Continua o Z.ai: GLM 5.3.")
        self.assertEqual(self.pg.input_value("#f-ch-openrouter-modelo"), GLM)
        self.pg.click('[data-a="or-pagos"]')
        self.aviso("Modelos pagos na lista")
        self.assertIn("OpenAI: GPT-6.2 Sol · pago · lê fotos", self.options("#f-ch-openrouter-modelo"))
        field = self.pg.locator("#f-ch-openrouter-modelo")
        field.evaluate("s => s.scrollIntoView({ block: 'center' })")
        box = field.bounding_box()
        self.pg.mouse.click(box["x"] + 60, box["y"] + box["height"] / 2)  # a folha de opções recebe o toque por cima do campo
        self.pg.wait_for_selector('.ss-wrap.in .ss-sheet[aria-label="Modelo do OpenRouter"]')
        self.assertEqual(self.pg.locator(".ss-opt .ss-frase").all_text_contents(), ["Entrada US$\u00a02,00 e saída US$\u00a010,00, por milhão de tokens."], "o preço, só no pago")
        self.photo(".ss-sheet", "openrouter-lista")
        self.pg.keyboard.press("Escape")
        self.pg.wait_for_selector(".ss-wrap", state="detached")
        self.pg.click('[data-a="or-pagos"]')
        self.aviso("Modelos pagos fora da lista")
        self.assertEqual(self.options("#f-or-reserva")[0:1] + [o for o in self.options("#f-or-reserva") if "Claude" in o], ["Avisar e parar", "Usar o Claude API"])
        self.pg.select_option("#f-or-reserva", "claude")
        self.aviso("Se o limite do dia acabar: Usar o Claude API")
        self.ve(CARD, "A resposta começa dizendo qual IA respondeu")
        self.assertEqual(S.ler_config()["openrouter_reserva"], "claude")
        self.pg.click('[data-a="ch-apagar"][data-v="openrouter"]')
        self.aviso("Chave do OpenRouter apagada")
        self.pg.wait_for_selector(CARD + " .status", state="detached")

    def test_who_answers_and_what_it_does_not_do(self):
        self.openrouter(answer('{"ok": true}', who="google/gemma-4-26b-a4b-it:free"))
        self.publicar_app()
        self.abrir()
        self.ir("opcoes", "apps")
        self.save_key(KEY)
        self.aviso("Chave do OpenRouter funcionando")
        self.pg.select_option("#f-ia", "openrouter")
        self.aviso("IA para conversar: OpenRouter API")
        self.ve("#ia", "OpenRouter API, com o Grátis automático", "O OpenRouter lê fotos, mas não lê PDF", "O OpenRouter não pesquisa na internet. Escolha outra IA.")
        self.assertIn("OpenRouter API", self.options("#f-ia-fotos"))
        self.assertNotIn("OpenRouter API", self.options("#f-ia-pesquisa"))
        self.fits()
        self.photo("#ia", "openrouter-ia")
        p = mock.patch.object(tavily, "API", f"http://127.0.0.1:{porta_fechada()}")  # salvar a chave pede a conta do mês
        p.start()
        self.addCleanup(p.stop)
        S.salvar_config({"tavily_key": "tvly-chaveInventadaDoTavily1234"})  # com o Tavily, há quem pesquise
        self.pg.evaluate("CORRERIA_TESTE.carregar()")
        self.ve("#ia", "O Tavily pesquisa. Quando os créditos dele acabam, falta quem pesquise")
        self.assertNotIn("esta IA só pesquisa quando", self.pg.inner_text("#ia"))
        S.salvar_config({"tavily_key": ""})
        self.pg.evaluate("CORRERIA_TESTE.carregar()")
        self.pg.select_option("#f-ch-openrouter-modelo", GLM)
        self.aviso("Modelo: Z.ai: GLM 5.3")
        self.ve("#ia", "O modelo escolhido no OpenRouter só lê texto. Escolha outra IA para as fotos.")
        self.assertIn("OpenRouter API (só texto)", self.options("#f-ia-fotos"))
        self.ve("#uso", "Custo do mês do OpenRouter API", "CorrerIA: Testar o modelo escolhido (OpenRouter API)", "US$\u00a00,00")
        notes = self.pg.locator("#uso .uso-onde .uso-nota").all_text_contents()
        self.assertEqual(notes, ["OpenRouter: veja o consumo em openrouter.ai/activity e o crédito em openrouter.ai/credits."], "o modelo do Google, pelo OpenRouter, não é conta do Google")
        self.pg.click('#uso .uso-por button[data-v="ia"]')
        self.assertEqual(self.pg.locator("#uso .uso-custo li b").all_inner_texts(), ["OpenRouter API"])
        self.photo("#uso", "openrouter-uso")
        self.assertEqual(self.pg.inner_text("#uso-precos"), f"Preços lidos em {date.fromisoformat(provider_apis.prices_day()):%d/%m/%Y}.")


if __name__ == "__main__":
    unittest.main()

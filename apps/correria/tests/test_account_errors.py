"""O crédito e o limite de gasto da conta na Anthropic e na OpenAI, e a recusa que vai com a frase da empresa."""
import importlib
import unittest

importlib.import_module("tests.test_server")  # abre o servidor de teste, com o app no caminho

from ai import account_errors as E
from ai import provider_apis as P


class TestAccount(unittest.TestCase):
    def test_where_to_go(self):
        low = "Your credit balance is too low to access the Anthropic API."
        self.assertEqual(E.account("claude", 400, low, "invalid_request_error"), "Acabou o crédito da chave do Claude: ponha mais em platform.claude.com, em Billing.")
        self.assertEqual(E.account("chatgpt", 429, "x", "insufficient_quota", "insufficient_quota"), "Acabou o crédito da chave do ChatGPT: ponha mais em platform.openai.com, em Billing.")
        self.assertEqual(E.account("chatgpt", 429, "x", "organization_spend_limit"), "O limite de gasto da chave do ChatGPT acabou: mude em platform.openai.com, em Limits.")
        for status, message, code in ((429, "Rate limit reached", "rate_limit_exceeded"), (400, "messages: required", "invalid_request_error"), (500, low, ""), (401, "x", "")):
            self.assertEqual(E.account("claude", status, message, code), "", message)

    def test_the_refusal_with_the_words_of_the_company(self):
        self.assertEqual((E.refused("A OpenAI", "Unknown parameter: x."), E.refused("A OpenAI", "")), ("A OpenAI não aceitou o pedido. Resposta dela: «Unknown parameter: x.»", "A OpenAI não aceitou o pedido."))
        e = P.openai_error(429, b'{"error": {"code": "insufficient_quota", "message": "You exceeded your current quota"}}', 1, "/v1/responses")
        self.assertEqual((e.status, str(e)[:16]), (503, "Acabou o crédito"), "não espera nem tenta de novo")
        self.assertEqual(P.openai_error(429, b'{"error": {"code": "rate_limit_exceeded", "message": "Rate limit"}}', 7, "/v1/responses").status, 429)
        self.assertIn("Unsupported file", str(P.google_error(400, b'{"error": {"status": "INVALID_ARGUMENT", "message": "Unsupported file"}}')))


if __name__ == "__main__":
    unittest.main()

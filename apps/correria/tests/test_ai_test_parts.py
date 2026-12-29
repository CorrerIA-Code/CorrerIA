"""As partes de teste da Anthropic e da OpenAI: quando a empresa tira uma do ar (400), o pedido vai de novo sem ela, e a Conversa não para."""
import unittest

from tests.base import importar_servidor

importar_servidor()
from ai import provider_apis as P  # noqa: E402

MODEL = "claude-exemplo-9"
HOUSE = {"name": "lista_ver", "description": "Vê a lista", "input_schema": {"type": "object"}}
TOOLS = [{"type": "tool_search_tool_bm25_20251119", "name": "tool_search_tool_bm25"}, dict(P.BUSCA_WEB), {**HOUSE, "defer_loading": True}]


class TestTestParts(unittest.TestCase):
    def setUp(self):
        self.addCleanup(P.SO_O_BASICO.clear)
        P.SO_O_BASICO.clear()
        self.sent = []

    def send(self, refuses, code=400):
        """A empresa que recusa o pedido quando refuses(corpo, beta)."""
        def answer(body, beta):
            self.sent.append((body, beta))
            if refuses(body, beta):
                raise P.ErroProvedor(502, "Não aceitou.", codigo=code)
            return {"ok": len(self.sent)}
        return answer

    def claude(self, refuses, **kw):
        body, beta = P.claude_corpo(MODEL, [{"role": "user", "content": "Oi"}], tools=[dict(t) for t in TOOLS])
        return P.without_test_parts("claude", body, self.send(refuses, **kw), beta)

    def test_nothing_refused_goes_whole(self):
        self.assertEqual(self.claude(lambda body, beta: False), {"ok": 1})
        body, beta = self.sent[0]
        self.assertEqual((body["fallbacks"], body["output_config"], beta, len(body["tools"])), ("default", {"effort": P.ESFORCO}, P.FALLBACK_BETA, 3))
        self.assertEqual(P.SO_O_BASICO, set())

    def test_the_beta_that_ended(self):
        for _ in range(2):
            self.claude(lambda body, beta: bool(beta))
        self.assertEqual([bool(beta) for _, beta in self.sent], [True, False, False], "da segunda vez, já sem ela")
        self.assertNotIn("fallbacks", self.sent[1][0])
        self.assertNotIn("output_config", self.sent[1][0])
        self.assertEqual(len(self.sent[1][0]["tools"]), 3, "as buscas continuam")

    def test_the_format_of_the_answer_stays(self):
        body, beta = P.claude_corpo(MODEL, [], formato={"type": "json_schema"})
        P.without_test_parts("claude", body, self.send(lambda body, beta: bool(beta)), beta)
        self.assertEqual(self.sent[1][0]["output_config"], {"format": {"type": "json_schema"}})

    def test_the_server_tool_that_ended(self):
        self.claude(lambda body, beta: any(t.get("type") for t in body["tools"]))
        self.assertEqual(self.sent[-1][0]["tools"], [HOUSE], "só as da casa, todas à vista")
        self.claude(lambda body, beta: any(t.get("type") for t in body["tools"]))
        self.assertEqual(len(self.sent), 4)

    def test_chatgpt_groups_open(self):
        tool = {"type": "function", "name": "lista_ver", "parameters": {}, "strict": False}
        body = {"model": "gpt-exemplo", "reasoning": {"effort": "medium"}, "input": [], "tools": [{"type": "tool_search"}, tool, {"type": "namespace", "name": "resolvia", "description": "ResolvIA", "tools": [{**tool, "name": "b", "defer_loading": True}]}]}
        P.without_test_parts("chatgpt", body, self.send(lambda body, beta: any(t["type"] == "tool_search" for t in body["tools"])))
        self.assertEqual(self.sent[-1][0], {"model": "gpt-exemplo", "input": [], "tools": [tool, {**tool, "name": "b"}]})

    def test_another_error_is_not_retried(self):
        for code, sent in ((401, 1), (429, 1), (400, 3)):
            with self.subTest(code), self.assertRaises(P.ErroProvedor):
                self.sent.clear()
                self.claude(lambda body, beta: True, code=code)
            self.assertEqual(len(self.sent), sent)
        self.assertEqual(P.SO_O_BASICO, set(), "o que não deu certo de jeito nenhum não muda nada")


if __name__ == "__main__":
    unittest.main()

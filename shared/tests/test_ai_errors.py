"""Por que uma IA recusou: o código antes da frase, a tabela que precisa acertar os exemplos dela, e o que ninguém reconhece, que aparece com a frase da IA. E o módulo em Node,
que diz o mesmo."""
import json
import os
import subprocess
import unittest

from shared import ai_errors as A

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with open(os.path.join(ROOT, "shared", "tables", "ai-errors.json"), encoding="utf-8") as f:
    TABLE = json.load(f)["data"]
CASES = [x["erro"] for x in TABLE["exemplos"]] + [
    "500 reais é o total", "503 Service Unavailable", "UNAVAILABLE", "HTTP 503", "<html>502 Bad Gateway</html>", "", "Invalid API key sk-ant-abc123456789 given", "Bearer abcdef123 recusado",
    "{'error': {'message': 'It\\'s broken: https://x.exemplo/?key=AIzaSyA1234567890abc', 'type': 'weird'}}", "HTTP Error 500: Internal Server Error", "400: Bad Request", "400: Bad Request for this model", "Erro. " + "palavra " * 60,
    '{"error": {"code": "slow_down", "message": "Slow down"}}', '{"error": {"type": "billing_error", "message": "x"}}', '{"error": {"code": "project_spend_limit", "message": "quota"}}',
    '{"error": {"code": "credit_balance_exhausted", "message": "x"}}', "Error 529 overloaded_error", "resource exhausted", "Request failed", "O Home Assistant não respondeu. Espere um pouco e tente de novo."]


class ReadTest(unittest.TestCase):
    def tearDown(self):
        A.use_table(TABLE)

    def test_the_code_comes_before_the_words(self):
        for text, codes, kind in (("You exceeded your current quota, check your billing", ("RESOURCE_EXHAUSTED",), A.LIMIT), ("quota", ("insufficient_quota", 429), A.CREDIT), ("quota", ("organization_spend_limit", 429), A.SPEND),
                                  ("x", (529,), A.DOWN), ("Error 529 x", (), A.DOWN), ("quota", ("credit_balance_exhausted", 429), A.CREDIT), ("x", ("billing_not_active",), A.CREDIT), ("x", (413,), A.SIZE), ("x", (402,), A.CREDIT), ("x", (400, None, ""), ""), (None, (), ""), (ValueError("rate limit"), (), A.LIMIT)):
            self.assertEqual(A.kind(text, *codes), kind, (text, codes))
        self.assertEqual([A.is_quota(x) for x in ("credit balance", "spend limit", "429", "overloaded", "cotação")], [True, True, True, False, False])

    def test_an_answer_is_not_an_error(self):
        for text in ("500 reais é o total", "O status: 500 itens", "Você gastou R$ 503,00.", "429 na farmácia"):
            self.assertFalse(A.has_code(text), text)
        for text in ('{"error": {"code": 503, "status": "UNAVAILABLE"}}', "429 RESOURCE_EXHAUSTED. {'error': {}}", "UNAVAILABLE"):
            self.assertTrue(A.has_code(text), text)

    def test_what_nobody_knows_is_said_by_the_ai(self):
        self.assertEqual(A.phrase('O Home Assistant respondeu 500: {"message": "Unsupported file type."}'), "A IA recusou o pedido. Resposta dela: «Unsupported file type.»")
        self.assertEqual((A.phrase("Pane geral"), A.reply("Invalid query", "dele", 400), A.reply("(#5) Bad.", "dele", 5), A.reply("")), ("A IA recusou o pedido. Resposta dela: «Pane geral».", " Resposta dele: «Invalid query» (erro 400).", " Resposta dele: «(#5) Bad.»", ""))
        for technical in ("", None, "HTTP Error 500: Internal Server Error", "<urlopen error timed out>", "500 Internal Server Error\n\nServer got itself in trouble", "400: Bad Request", "401: Unauthorized", '{"a": 1}', "O Home Assistant respondeu 500: ", "O Home Assistant não respondeu em 180 s.", "Request failed"):
            self.assertEqual(A.phrase(technical), A.NO_ANSWER, technical)
        for secret in ("sk-ant-abc123456789", "AIzaSyA1234567890abc", "Bearer abcdef123"):
            self.assertNotIn(secret, A.phrase(f"A chave {secret} não vale"))
        self.assertLessEqual(len(A.said("palavra " * 90)), A.MAX_SAID + 1)

    def test_the_table_is_used_at_once(self):
        self.assertEqual(A.kind("plano gratuito esgotado"), "")
        A.use_table({**TABLE, "palavras": {**TABLE["palavras"], "limite": [*TABLE["palavras"]["limite"], "gratuito esgotado"]}})
        self.assertEqual(A.kind("plano gratuito esgotado"), A.LIMIT)

    def test_a_table_that_misses_its_examples_does_not_enter(self):
        words, examples = TABLE["palavras"], TABLE["exemplos"]
        A.check_table(TABLE)
        for bad in ([], {}, {**TABLE, "exemplos": examples[:3]}, {**TABLE, "exemplos": [x for x in examples if x["tipo"]]}, {**TABLE, "palavras": {**words, "limite": ["zzz"]}}, {**TABLE, "palavras": {**words, "fora": ["model", "message"]}},
                    {**TABLE, "palavras": {**words, "credito": []}}, {**TABLE, "palavras": {**words, "credito": ["Maiúscula"]}}, {**TABLE, "palavras": {**words, "credito": ["a"]}}, {"palavras": words}):
            with self.assertRaises(ValueError):
                A.check_table(bad)

    def test_node_says_the_same(self):
        code = ("const A = await import(process.argv[1]); let s=''; for await (const c of process.stdin) s+=c;"
                "console.log(JSON.stringify(JSON.parse(s).map((t) => [A.kind(t), A.phrase(t)])))")
        module = "file:///" + os.path.join(ROOT, "shared", "node", "ai-errors.js").replace(os.sep, "/").lstrip("/")
        r = subprocess.run(["node", "--input-type=module", "-e", code, module], input=json.dumps(CASES), capture_output=True, text=True, encoding="utf-8", check=True, timeout=60)
        self.assertEqual(json.loads(r.stdout), [[A.kind(t), A.phrase(t)] for t in CASES])


if __name__ == "__main__":
    unittest.main()

"""Os motores diretos (ai/direct.py) sem rede: quanto cada pedido demorou, o nome de cada ferramenta, o que vai da conversa de antes, as ferramentas pelo sentido e o formato do Gemini."""
import json
import os
import unittest
import unittest.mock as mock

from ai import direct as D
from tests.base import temp_folder

P = D.P


def tool(i="gerencia_resumo", app="gerencia", name="GerencIA", **k):
    return {"id": i, "nome": i.partition("_")[2], "app": {"app": app, "nome": name}, "grava": False, **k}


class Clock:
    """O relógio que anda 3 segundos a cada pergunta à IA."""
    now = 1000.0

    def time(self):
        return Clock.now


def answers(says=None, error=None):
    def ask(*a, **k):
        Clock.now += 3
        if error:
            raise error
        return says
    return ask


class TheUse(unittest.TestCase):
    def setUp(self):
        self.records, self.logs = [], []
        p = mock.patch.object(D, "time", Clock())
        p.start()
        self.addCleanup(p.stop)

    def record(self, kind, model, usage, seconds, error):
        self.records.append((model, seconds, error))

    def engine(self, kind, model="modelo-pedido"):
        return kind("chave", model, record=self.record, log=lambda *a: self.logs.append(" ".join(map(str, a))))

    def test_how_long_each_answer_took(self):
        """No Uso da IA, o modelo que respondeu de verdade e os segundos do pedido, também no que deu errado."""
        error = P.ProviderError(500, "fora do ar")
        for kind, function, says in ((D.Claude, "claude_message", {"content": []}), (D.Gemini, "gemini_generate", {}), (D.ChatGPT, "openai_answer", {"output": []})):
            for answer in (says, {**says, "model": "modelo-que-respondeu"}):
                self.records.clear()
                with mock.patch.object(P, function, answers(answer)):
                    self.engine(kind)._ask_for()
                model = answer.get("model", "modelo-pedido") if kind is not D.Gemini else "modelo-pedido"
                self.assertEqual(self.records, [(model, 3, None)], function)
            self.records.clear()
            with mock.patch.object(P, function, answers(error=error)):
                self.assertRaises(P.ProviderError, self.engine(kind)._ask_for)
            self.assertEqual(self.records, [("modelo-pedido", 3, error.technical)], function)

    def test_the_search_of_gemini(self):
        says = {"uso": {}, "fontes": [{"url": "https://a.exemplo"}, {"url": "https://a.exemplo"}], "texto": "oi"}
        g = self.engine(D.Gemini)
        with mock.patch.object(P, "fetch", answers(says)):
            self.assertEqual((g.do_research("dólar"), len(g.sources)), ("oi", 1))
        error = P.ProviderError(500, "fora do ar")
        error.usage = {}
        with mock.patch.object(P, "fetch", answers(error=error)):
            self.assertRaises(D.ia.AiError, g.do_research, "dólar")
        self.assertEqual([x[1] for x in self.records], [3, 3])

    def test_the_vectors(self):
        """Quatro letras por token, e a duração do pedido."""
        seen = []
        s = D.SemanticSearch("chave", "x", lambda *a: None, record=lambda *a: seen.append(a[2:4]))
        with mock.patch.object(P, "vectors", answers([[1.0]])):
            s._vectors(["a" * 30, "b" * 10], "RETRIEVAL_QUERY")
        with mock.patch.object(P, "vectors", answers(error=P.ProviderError(500, "x"))):
            self.assertRaises(P.ProviderError, s._vectors, ["a"], "RETRIEVAL_QUERY")
        self.assertEqual(seen, [({"entrada": 10}, 3), ({}, 3)])

    def test_why_chatgpt_did_not_answer(self):
        c = self.engine(D.ChatGPT)
        for parts, stop, says in ((("", [], True), None, "recusou (recusa)"), (("", [], False), "content_filter", "recusou (content_filter)")):
            with mock.patch.object(P, "chatgpt_parts", lambda r, p=parts: p), mock.patch.object(P, "chatgpt_stop", lambda r, s=stop: s):
                self.assertEqual(c._read_chatgpt({}, []), {"chamar": [], "resposta": D.CHATGPT_REFUSAL})
            self.assertIn(says, self.logs[-1])
        self.logs.clear()
        items = [{"type": "web_search_call", "status": "completed"}, {"type": "message", "status": "failed"}]
        with mock.patch.object(P, "chatgpt_parts", lambda r: ("oi", [], False)), mock.patch.object(P, "chatgpt_stop", lambda r: None):
            c._read_chatgpt({}, items)
            self.assertEqual(self.logs, [])
            c._read_chatgpt({}, [{"type": "web_search_call", "status": "failed"}])
        self.assertEqual(self.logs, ["ChatGPT direto: a busca na web não deu certo."])

    def test_a_tool_nobody_knows(self):
        """A ferramenta inventada volta com o nome que a IA disse, para a resposta dizer qual é."""
        c = self.engine(D.Claude)
        c.of_name = {"gerencia__resumo": "gerencia_resumo"}
        blocks = [{"type": "tool_use", "id": "t1", "name": n, "input": {"a": 1}} for n in ("gerencia__resumo", "inventada", None)]
        got = c._read({"stop_reason": "tool_use", "content": blocks}, blocks)
        self.assertEqual([x["ferramenta"] for x in got["chamar"]], ["gerencia_resumo", "inventada", ""])


class TheTools(unittest.TestCase):
    def test_what_each_one_says(self):
        """A descrição; sem ela, o título; sem os dois, só o nome do módulo."""
        self.assertEqual([D.description(tool(**k)) for k in ({"descricao": "O mês", "titulo": "Resumo"}, {"titulo": "Resumo"}, {})], ["[lê] GerencIA: O mês", "[lê] GerencIA: Resumo", "[lê] GerencIA: "])
        self.assertEqual([D.tool_text(tool(**k)) for k in ({"descricao": "O mês", "titulo": "Resumo"}, {"titulo": "Resumo"}, {})], ["GerencIA: Resumo. O mês", "GerencIA: Resumo.", "GerencIA: resumo."])

    def test_the_messages_of_before(self):
        """O nome das ferramentas só é trocado no que a pessoa escreveu e na nota; a resposta da IA vai como foi."""
        history = [{"papel": "ia", "texto": "antes de tudo"}, {"papel": "eu", "texto": "usa o x"}, {"papel": "ia", "texto": "usei o x"}, {"papel": "eu", "texto": "x de novo"}]
        got = [(m["role"], [b["text"] for b in m["content"]]) for m in D.messages(history, "nota x", lambda t: t.replace("x", "Y"))]
        self.assertEqual(got, [("user", ["usa o Y"]), ("assistant", ["usei o x"]), ("user", ["nota Y", "Y de novo"])])

    def test_the_question_of_now(self):
        """Só o que a pessoa escreveu depois da última resposta: nem a resposta, nem a pergunta de antes."""
        history = [{"papel": "eu", "texto": "quanto gastei?"}, {"papel": "ia", "texto": "R$ 10"}, {"papel": "eu", "texto": "e ontem?"}, {"papel": "eu"}, 5]
        self.assertEqual([D.question_from(h) for h in (history, history[:1], history[:2], None)], ["e ontem?", "quanto gastei?", "", ""])

    def test_the_format_of_gemini(self):
        text = {"type": "string"}
        for s, got in (({}, {"type": "STRING"}), (5, {"type": "STRING"}), ({"anyOf": [{"type": "null"}, {"type": "integer"}]}, {"type": "INTEGER", "nullable": True}), ({"type": "string", "anyOf": [{"type": "integer"}]}, {"type": "STRING"}),
                       ({"type": ["null", "number"]}, {"type": "NUMBER", "nullable": True}), ({"type": "string", "properties": {"a": text}}, {"type": "STRING"}), ({"type": "object"}, {"type": "OBJECT"}),
                       ({"type": "object", "properties": {"a": text}, "required": ["a", "b"]}, {"type": "OBJECT", "properties": {"a": {"type": "STRING"}}, "required": ["a"]}), ({"type": "string", "enum": [1, "b"]}, {"type": "STRING", "enum": ["1", "b"]})):
            self.assertEqual(D.gemini_schema(s), got, s)

    def test_as_many_as_gemini_takes(self):
        """Cabendo, vão todas e na ordem delas; passando por uma, saem as mais longe da pergunta."""
        g = D.Gemini("chave", "modelo", log=lambda *a: logs.append(a))
        g.near = {"gerencia_c"}
        logs, items = [], [tool(f"gerencia_{n}") for n in "abc"]
        for most, kept, said in ((3, ["gerencia_a", "gerencia_b", "gerencia_c"], 0), (2, ["gerencia_a", "gerencia_c"], 1)):
            with mock.patch.object(D.tables, "service_limit", lambda *a, m=most: m):
                g.refresh(items)
            self.assertEqual((sorted(g.to_name), len(logs)), (kept, said))


class TheMeaning(unittest.TestCase):
    def setUp(self):
        self.file = os.path.join(temp_folder(self), "vetores.json")
        self.s = D.SemanticSearch("chave", self.file, lambda *a: None)
        self.s._vectors = lambda texts, kind: [[1.0]] * len(texts)

    def test_the_old_vectors_leave(self):
        """Com mais do dobro das ferramentas de agora, e mais cem, saem os que não são de nenhuma; antes disso ficam."""
        items = [tool(f"gerencia_{n}", titulo=n) for n in "abc"]
        for old, left in ((103, 106), (104, 3)):
            with open(self.file, "w", encoding="utf-8") as f:
                json.dump({f"velho{n}": [0.0] for n in range(old)}, f)
            self.assertEqual(len(self.s.documents(items)), 3)
            with open(self.file, encoding="utf-8") as f:
                self.assertEqual(len(json.load(f)), left, old)

    def choose(self, *items):
        base = {"ids": {"gerencia_a"}, "apps": {"gerencia"}, "motivo": "palavras", "filtrou": True}
        with mock.patch.object(D.E, "choose", lambda *a, **k: dict(base)), mock.patch.object(self.s, "best", lambda *a: ["resolvia_x"]):
            r = self.s.choose(list(items), [{"papel": "eu", "texto": "oi"}])
        return r["filtrou"], r["motivo"]

    def test_when_some_stay_out(self):
        """Só diz que ficou alguma de fora quando ficou: as do módulo escolhido vão todas."""
        a, b, x, y = tool("gerencia_a"), tool("gerencia_b"), tool("resolvia_x", "resolvia"), tool("resolvia_y", "resolvia")
        self.assertEqual(self.choose(a, b, x), (False, "palavras; sentido: +1"))
        self.assertEqual(self.choose(a, b, x, y), (True, "palavras; sentido: +1"))


if __name__ == "__main__":
    unittest.main()

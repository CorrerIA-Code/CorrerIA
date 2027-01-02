"""Quais ferramentas vão para a IA (ai/tool_scope.py) e a central que atende os outros módulos (ai/central.py): a pergunta curta que continua a de antes, o tamanho de cada pedido e o que fica no Uso da IA. Sem rede."""
import json
import os
import unittest
import unittest.mock as mock

from ai import central as C
from ai import tool_scope as E
from tests.base import temp_folder

NAMES = {"jardim": "Jardim", "gerencia": "GerencIA", "garagem": "Garagem"}
LONG = " ".join(["palavra"] * 8)


def tool(app, name, **k):
    return {"id": f"{app}_{name}", "nome": name, "app": {"app": app, "nome": NAMES[app]}, "descricao": "x" * 3000, "entrada": {"properties": {}}, **k}


TOOLS = [tool(a, n) for a in NAMES for n in ("ver", "mudar")]


class TheScope(unittest.TestCase):
    def apps(self, *history):
        """Os módulos que vão inteiros: cada palavra do nome do módulo na frase vale um ponto."""
        return sorted(E.choose(TOOLS, list(history), point_list=lambda app, text: text.lower().count(app["app"]))["apps"])

    def test_the_short_question_goes_on(self):
        """«e no mês passado?» segue com o módulo da resposta anterior, mesmo sendo a primeira da conversa; a pergunta comprida sobre outro, não."""
        before = {"papel": "ia", "texto": "ok", "usou": [5, {"ferramenta": "gerencia_ver"}, {}]}
        me = lambda text: {"papel": "eu", "texto": text}  # noqa: E731
        for history, apps in (((before, me("no mês passado?")), ["gerencia"]), ((me("oi"), before, me("no mês passado?")), ["gerencia"]), ((before, me("o jardim?")), ["gerencia", "jardim"]), ((before, me(f"e {LONG} jardim")), ["gerencia", "jardim"]),
                              ((before, me(f"{LONG} jardim")), ["jardim"]), ((before, me(LONG)), ["gerencia"]), (({"papel": "ia", "texto": "ok", "app": "GerencIA, Garagem"}, me("e hoje?")), ["garagem", "gerencia"]), ((me("no mês passado?"),), [])):
            self.assertEqual(self.apps(*history), apps, history[-1]["texto"])

    def test_what_was_said_before(self):
        """Sem pista nenhuma agora, valem as palavras da pessoa nas mensagens de antes, e nunca as da IA."""
        me = lambda text: {"papel": "eu", "texto": text}  # noqa: E731
        ia = {"papel": "ia", "texto": "fale da garagem garagem"}
        self.assertEqual(self.apps(me("o jardim"), ia, me(LONG)), ["jardim"])

    def test_how_much_a_tool_takes(self):
        """A descrição e os campos somam; a ferramenta sem nenhum dos dois também conta."""
        base = E.dimension({})
        self.assertEqual([E.dimension(f) - base for f in ({"descricao": "a" * 10}, {"entrada": {"properties": {"a": 1}}}, {"descricao": "a" * 10, "entrada": {"properties": {"a": 1}}}, {"entrada": {}}, {"entrada": None})], [10, 5, 15, 0, 0])

    def test_when_some_stay_out(self):
        """«filtrou» diz se ficou alguma de fora: com todas dentro, não."""
        for apps, out in ((list(NAMES), False), (["jardim"], True)):
            self.assertIs(E.choose(TOOLS, [{"papel": "eu", "texto": LONG + " " + " ".join(apps)}], point_list=lambda app, text: text.lower().count(app["app"]))["filtrou"], out)

    def test_the_link_the_ai_built(self):
        """A mudança que abre um link só vale com um que está na conversa."""
        history = [{"papel": "eu", "texto": "vigia https://loja.exemplo/a"}]
        for tool_def, link, built in (({"internet": True, "grava": True}, "https://loja.exemplo/a", False), ({"internet": True, "grava": True}, "https://loja.exemplo/b", True), ({"internet": True}, "https://loja.exemplo/b", False), ({"grava": True}, "https://loja.exemplo/b", False)):
            self.assertIs(E.is_built_link(tool_def, {"argumentos": {"link": link}}, history, []), built)


class TheHub(unittest.TestCase):
    def setUp(self):
        self.now, self.used, self.share = 1_800_000_000.0, [], temp_folder(self)
        self.c = C.Central(os.path.join(temp_folder(self), "central.json"), self.share, lambda *a: None, lambda kind, model, usage, seconds, error: self.used.append((kind, model, usage, seconds, error)), now=lambda: self.now)

    def takes(self, answer):
        """Uma resposta do provedor que demora três segundos."""
        def ask(*a, **k):
            self.now += 3
            if isinstance(answer, Exception):
                raise answer
            return answer
        return ask

    def test_what_stays_in_the_use(self):
        """O modelo que respondeu de verdade e os segundos, também no que deu errado."""
        fell = C.P.ProviderError(500, "fora do ar")
        for make, model in ((("ok", {"entrada": 1}), "pedido"), (("ok", {"entrada": 1, "modelo": "outro"}), "outro")):
            self.assertEqual(self.c._call("gerencia", "busca", "pedido", 1, "buscar", {}, self.takes(make)), "ok")
            self.assertEqual((self.used[-1][1], self.used[-1][3]), (model, 3))
        for usage, model in (({}, "pedido"), ({"modelo": "outro"}, "outro")):
            fell.usage = usage
            self.assertRaises(C.Refusal, self.c._call, "gerencia", "busca", "pedido", 1, "buscar", {}, self.takes(fell))
            self.assertEqual((self.used[-1][1], self.used[-1][3]), (model, 3))
        quiet = C.Central(os.path.join(self.share, "c.json"), self.share, lambda *a: None, now=lambda: self.now)
        self.assertEqual(quiet._call("gerencia", "busca", "pedido", 1, "buscar", {}, self.takes(("ok", {}))), "ok")

    def test_the_sense_of_a_text(self):
        """Quatro letras por token, arredondado para cima."""
        with mock.patch.object(C.P, "vectors", self.takes([[1.0]])):
            self.c._embeddings("gerencia", {"textos": ["a" * 9, "b" * 8], "tipo": "SEMANTIC_SIMILARITY"}, {"gemini_chave": "x"})
        self.assertEqual(self.used[-1][2], {"entrada": 5})

    def refused(self, f, data):
        with self.assertRaises(ValueError):
            f(data)

    def test_the_size_of_each_request(self):
        """O texto do tamanho certo passa; com uma letra a mais, ou que não é um texto, não."""
        f = self.c._check_embeddings
        f({"textos": ["a" * C.MAX_LETTERS]})
        for bad in ("a" * (C.MAX_LETTERS + 1), " ", 5, None):
            self.refused(f, {"textos": [bad]})
        f = self.c._check_search
        f({"pergunta": "a" * C.MAX_QUESTION, "instrucoes": "b" * C.INSTRUCTIONS_LIMIT})
        self.refused(f, {"pergunta": "a" * (C.MAX_QUESTION + 1)})
        self.refused(f, {"pergunta": "a", "instrucoes": "b" * (C.INSTRUCTIONS_LIMIT + 1)})

    def test_the_model_that_searches(self):
        """O escolhido; sem nenhum, o de fábrica daquela empresa."""
        seen = []
        with mock.patch.object(C.P, "do_research", lambda prov, key, model, *a: seen.append(model) or {"texto": "oi", "uso": {}}):
            for chosen in ("claude-escolhido", ""):
                self.c._fetch("gerencia", {"ia": "", "pergunta": "a", "instrucoes": "", "formato": "texto"}, {"claude_chave": "x", "claude_modelo": chosen})
        self.assertEqual(seen, ["claude-escolhido", C.starting_models.DEFAULT["claude"]])

    def test_the_use_it_answers(self):
        """O que se leu do cache e o que se gravou nele também é entrada."""
        with mock.patch.object(C.P, "account", lambda model, usage: (0.5, False)):
            self.assertEqual(self.c._usage("x", {"entrada": 10, "cache_lida": 200, "cache_gravada": 3000, "saida": 7})["entrada"], 3210)

    def test_the_key_of_a_module(self):
        """Só a do arquivo do próprio módulo; um arquivo sem o nome vale pela pasta."""
        for name, data, key in (("gerencia", {"app": "GerencIA", "chave": "k"}, "k"), ("memoria", {"chave": "k"}, "k"), ("resolvia", {"app": "gerencia", "chave": "k"}, "")):
            os.makedirs(os.path.join(self.share, name))
            with open(os.path.join(self.share, name, C.A.ARCHIVE_FILE), "w", encoding="utf-8") as f:
                json.dump(data, f)
            self.assertEqual(self.c.app_key(name), key)

    def test_the_sentence_of_a_refusal(self):
        self.assertEqual([str(C.Refusal(503, body)) for body in ({"erro": "Sem a chave."}, {})], ["Sem a chave.", "503"])


if __name__ == "__main__":
    unittest.main()

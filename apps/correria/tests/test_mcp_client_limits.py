"""Os MCPs de fora, no limite: o endereço e o token do tamanho exato, a entrada funda de uma ferramenta, a resposta de 4 MB, e quando a conversa recomeça. MCP de mentira, sem rede."""
import io
import json
import unittest
import unittest.mock as mock
import urllib.error

from integrations import mcp_client as M, mcp_protocol as P

MB4 = 4194304


class Mcp:
    """Responde por método: um dict é o result; um número, o erro HTTP; bytes, o corpo como está."""

    def __init__(self, **answers):
        self.asked, self.answers = [], {"initialize": {"protocolVersion": "2025-06-18"}, "notifications/initialized": {}, "server/discover": 404, "tools/list": {"tools": []}, **{k.replace("_", "/"): v for k, v in answers.items()}}

    def __call__(self, req, timeout):
        msg = json.loads(req.data)
        self.asked.append(msg["method"])
        a = self.answers[msg["method"]]
        a = a(msg) if callable(a) else a
        if isinstance(a, int):
            raise urllib.error.HTTPError(req.full_url, a, "x", {}, io.BytesIO(b""))
        body = a if isinstance(a, bytes) else json.dumps({"jsonrpc": "2.0", "id": msg.get("id"), **(a if "error" in a else {"result": a})}).encode()
        r = mock.MagicMock(headers={"Content-Type": "text/event-stream" if body.startswith(b"data:") or body.startswith(b":") else "application/json"})
        stream = io.BytesIO(body)
        r.read, r.readline = stream.read, stream.readline
        r.__enter__.return_value = r
        return r

    def client(self):
        return M.Client("https://mcp.exemplo.com/x", "", "1", self)


MODERN = {"supportedVersions": [P.MODERN[0]], "capabilities": {}}


class TheSignup(unittest.TestCase):
    def build(self, *others, **body):
        return M.build({"nome": "Agenda", "url": "https://mcp.exemplo.com/x", **body}, list(others))

    def refusal(self, says, **body):
        with self.assertRaisesRegex(ValueError, says):
            self.build(**body)

    def test_the_exact_size(self):
        address = "https://mcp.exemplo.com/" + "x" * (1000 - 24)
        self.assertEqual(self.build(url=address)["url"], address)
        self.refusal("não vale", url=address + "x")
        self.assertEqual(self.build(token="t" * 4000)["token"], "t" * 4000)
        self.refusal("incompleto", token="t" * 4001)
        self.refusal("Tire o usuário", url="https://ana@mcp.exemplo.com/x")
        self.assertEqual(M._names(["a" * 200, "b" * 201, "", 5, "a" * 200]), ["a" * 200])

    def test_each_one_with_its_name(self):
        """Nomes que começam igual ganham um número; o de uma letra só cresce."""
        first = self.build(nome="Calendário do trabalho")
        second = self.build(first, nome="Calendário do trabalho novo")
        third = self.build(first, second, nome="Calendário do trabalho antigo")
        self.assertEqual([second["id"], third["id"]], [first["id"] + "2", first["id"] + "3"])
        self.assertEqual([self.build(nome=n)["id"] for n in ("X", "TV")], ["xmcp", "tv"])

    def test_the_network_of_the_house(self):
        self.assertEqual([M.on_home_network(h) for h in ("servidor", "nas.local", "192.168.1.9", "mcp.exemplo.com", "8.8.8.8")], [True, True, True, False, False])
        self.assertEqual([M.origin(u) for u in ("https://a.com/x", "http://a.com", "https://a.com:8443")], [("https", "a.com", 443), ("http", "a.com", 80), ("https", "a.com", 8443)])


class TheTools(unittest.TestCase):
    def field(self, schema, **defs):
        got = M.clean_input({"type": "object", "properties": {"campo": schema}, "$defs": defs})["properties"]["campo"]
        return {k: v for k, v in got.items() if k != "description"}

    def test_as_deep_as_six(self):
        """O sexto nível ainda diz o tipo; do sétimo em diante, um objeto qualquer."""
        def lists(n, leaf):
            return lists(n - 1, {"type": "array", "items": leaf}) if n else leaf

        def leaf(s, key="items"):
            while key in s:
                s = s[key]
            return s
        self.assertEqual([leaf(self.field(lists(n, {"type": "integer"})))["type"] for n in (5, 6)], ["integer", "object"])
        self.assertEqual(leaf(self.field(lists(5, 7)))["type"], "string", "o que não é um campo vira texto")

        def inside(n):
            return {"type": "object", "properties": {"p": inside(n - 1)}} if n else {"type": "integer"}

        def last(s):
            while "properties" in s:
                s = s["properties"]["p"]
            return s["type"]
        self.assertEqual([last(self.field(inside(n))) for n in (5, 6)], ["integer", "object"])
        options = lambda n: {"anyOf": [{"type": "null"}, options(n - 1)]} if n else {"type": "integer"}  # noqa: E731
        self.assertEqual([self.field(options(n))["type"] for n in (5, 6)], ["integer", "object"])
        links = {f"n{k}": {"$ref": f"#/$defs/n{k + 1}"} for k in range(6)}
        self.assertEqual([self.field({"$ref": "#/$defs/n0"}, **{**links, f"n{n}": {"type": "integer"}})["type"] for n in (5, 6)], ["integer", "object"])
        self.assertEqual(self.field({"$ref": "#/$defs/volta"}, volta={"$ref": "#/$defs/volta"})["type"], "object", "o que aponta para si mesmo acaba")

    def test_what_is_required(self):
        needs = lambda r: M.clean_input({"type": "object", "properties": {"a": {"type": "string"}}, "required": r}).get("required")  # noqa: E731
        inner = lambda r: self.field({"type": "object", "properties": {"a": {"type": "string"}}, "required": r}).get("required")  # noqa: E731
        self.assertEqual([needs(["a"]), inner(["a"]), inner("a"), inner(None), inner(["z", 5])], [["a"], ["a"], None, None, None])

    def test_the_name_and_the_title(self):
        used = set()
        tool = lambda **t: M.tool({"inputSchema": {}, **t}, used)  # noqa: E731
        self.assertEqual([tool(name=n)["nome"] for n in ("ler nota", "ler-nota", "ler.nota")], ["ler_nota", "ler_nota_2", "ler_nota_3"])
        self.assertIsNotNone(tool(name="x" * 200))
        self.assertIsNone(tool(name="x" * 201))
        self.assertEqual([tool(name="a1", annotations={"title": "Ver a nota"})[k] for k in ("titulo", "descricao")], ["Ver a nota"] * 2)
        self.assertEqual([tool(name="a2", title="Ver", description="Lê  a nota")[k] for k in ("titulo", "descricao")], ["Ver", "Lê a nota"])

    def test_what_deletes(self):
        """Apaga: a que diz que muda e que destrói, ou a que tem apagar no nome. Sem dizer se muda, o «destrói» do padrão não conta."""
        deletes = lambda name, **a: M.tool({"name": name, "inputSchema": {}, "annotations": a}, set())["apaga"]  # noqa: E731
        self.assertEqual([deletes("wipe", readOnlyHint=False, destructiveHint=True), deletes("save", readOnlyHint=False, destructiveHint=False), deletes("save", readOnlyHint=False), deletes("save", destructiveHint=True),
                          deletes("delete_note", readOnlyHint=False, destructiveHint=False), deletes("delete_note", readOnlyHint=True)], [True, False, False, False, True, False])

    def test_what_came_back(self):
        self.assertEqual(M.text_of({"content": [{"type": "resource"}, {"type": "resource", "resource": {"text": "nota"}}, {"type": "text", "text": "oi"}, {"type": "link", "resource": {"text": "não"}}]}), "nota\noi")


class TheConversation(unittest.TestCase):
    def error(self, mcp, does=lambda c: c.tools()):
        with self.assertRaises(M.McpError) as e:
            does(mcp.client())
        return str(e.exception)

    def test_the_biggest_answer(self):
        """4 MB cabem, no JSON e no que vem aos poucos; uma letra a mais, não."""
        def sized(size, stream):
            def answer(msg):
                body = json.dumps({"id": msg["id"], "result": {"tools": []}}).encode()
                if not stream:
                    return body + b" " * (size - len(body))
                body = b"data: " + body + b"\n\n"
                return b":" + b"x" * (size - len(body) - 2) + b"\n" + body
            return answer
        for stream in (False, True):
            self.assertEqual(Mcp(tools_list=sized(MB4, stream)).client().tools(), [])
            self.assertEqual(self.error(Mcp(tools_list=sized(MB4 + 1, stream))), M.BIG)
        self.assertEqual(M.MAX_ERROR, 65536)

    def test_when_the_hello_fails(self):
        for status, says in ((400, M.NOT_MCP), (429, M.ERRORED), (430, M.NOT_MCP), (499, M.NOT_MCP), (500, M.ERRORED), (503, M.ERRORED)):
            self.assertEqual(self.error(Mcp(notifications_initialized=status)), says, status)

    def test_when_it_starts_again(self):
        """Na era sem sessão, a recusa de um pedido não muda nada; o que caiu, sim: a próxima vez pergunta de novo que versão ele fala."""
        for answer, again in (({"error": {"code": -32602, "message": "não"}}, 1), (500, 2)):
            mcp = Mcp(server_discover=MODERN, tools_call=answer)
            c = mcp.client()
            for _ in range(2):
                with self.assertRaises(M.McpError):
                    c.use("x", {})
            self.assertEqual(mcp.asked.count("server/discover"), again)

    def test_the_list_by_pages(self):
        """Uma ferramenta torta fica de fora sem levar as outras; cheia a conta, não pede outra página."""
        rows = [{"name": "ler"}, {"name": 5}, {"name": "ver"}]
        good = [{**t, "inputSchema": {"type": "object"}} for t in rows]
        for discover in (MODERN, 404):
            mcp = Mcp(server_discover=discover, tools_list=lambda msg: {"tools": good, "nextCursor": "2"} if not msg["params"].get("cursor") else {"tools": []})
            self.assertEqual([t["original"] for t in mcp.client().tools()], ["ler", "ver"])
            with mock.patch.object(M, "MAX_TOOLS", 2):
                mcp.asked.clear()
                mcp.client().tools()
            self.assertEqual(mcp.asked.count("tools/list"), 1)


class TheHouse(unittest.TestCase):
    def house(self, mcp, **more):
        self.log = []
        self.x = {"id": "nota", "nome": "Notas", "url": "https://mcp.exemplo.com/x", "token": "", "assunto": "", "todos": True, "fora": [], "direto": [], **more}
        return M.Mcps(lambda: [self.x], lambda *a: self.log.append(" ".join(map(str, a))), "1", mcp)

    def test_the_same_error_is_written_once(self):
        mcp = Mcp(tools_list=500)
        h = self.house(mcp)
        with mock.patch.object(M, "AFTER_ERROR", 0):
            h.check()
            h.check()
            self.assertEqual(len(self.log), 1)
            mcp.answers["tools/list"] = 404
            h.check()
        self.assertEqual(len(self.log), 2)

    def test_what_the_screen_shows(self):
        """Só o fim do token, e só de um comprido; «sempre pergunta» é da que muda e é perigosa."""
        tools = [{"name": n, "inputSchema": {"type": "object"}, "annotations": {"readOnlyHint": le}} for n, le in (("delete_note", False), ("save_note", False), ("list_alarm", True))]
        h = self.house(Mcp(tools_list={"tools": tools}))
        h.check()
        self.assertEqual({f["nome"]: f["sempre"] for f in h.screen()[0]["ferramentas"]}, {"delete_note": True, "save_note": False, "list_alarm": False})
        for token, says in (("", ""), ("a" * 7 + "1234", "••••"), ("a" * 8 + "1234", "••••1234"), ("a" * 9 + "1234", "••••1234")):
            self.x["token"] = token
            self.assertEqual(h.screen()[0]["token"], says)

    def test_the_subject(self):
        h = self.house(Mcp())
        self.assertEqual([h.app({**self.x, "assunto": a})["assunto"] for a in ("", "as notas")], ["um MCP de fora", "as notas"])

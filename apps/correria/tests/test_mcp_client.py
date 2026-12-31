"""CorrerIA 1.197.0: os MCPs de fora (mcp_client.py). O servidor é de mentira e roda nesta máquina: ferramentas, tokens e respostas inventados;
CORRERIA_PRINTS=<pasta> guarda as fotos da tela."""
import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest.mock as mock

from tests.test_board import Base, S, request_url
from tests.test_screen_read_only_connections import Screen166
from tests.test_screen_last_backup import HomeUpToDate
from integrations import apps
from ai import tools_correria as FE
from ai import ai_correria as ia
from integrations import mcp_client as M
from integrations import mcp_protocol as P

LIGHT = {"name": "HassTurnOn", "title": "Ligar", "description": "Turns on a device", "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}}
ITEM_LIST = {"name": "list_automations", "title": "Ver automações", "description": "Lists the automations", "inputSchema": {"type": "object", "properties": {"area": {"anyOf": [{"type": "string"}, {"type": "null"}]}}}}
DELETES = {"name": "delete_automation", "title": "Apagar automação", "description": "Deletes", "annotations": {"readOnlyHint": False, "destructiveHint": True},
         "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}}


class Server:
    """Um MCP: modo json ou sse, com token e sessão; pedidos guarda (método, cabeçalhos, params)."""

    def __init__(self, tools=(LIGHT, ITEM_LIST, DELETES), mode="json", token="", page=2):
        self.tool_def, self.mode, self.token, self.page = list(tools), mode, token, page
        self.requests, self.session, self.status, self.slow, self.uncooked, self.response = [], "s1", 0, 0, None, None
        me = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                msg = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                me.requests.append((msg["method"], dict(self.headers), msg.get("params")))
                me.answers(self, msg)
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.http.server_address[1]}/segredo-no-caminho/mcp"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def close(self):
        self.http.shutdown()
        self.http.server_close()

    def answers(self, h, msg):
        time.sleep(self.slow)
        st = self.status or (401 if self.token and h.headers.get("Authorization") != f"Bearer {self.token}" else
                             404 if msg["method"] != "initialize" and h.headers.get("Mcp-Session-Id") != self.session else 202 if "id" not in msg else 200)
        body, kind = b"", "application/json"
        if st == 200 and self.uncooked is not None:
            body, kind = self.uncooked
        elif st == 200:
            m = json.dumps({"jsonrpc": "2.0", "id": msg["id"], **self.result(msg)}, ensure_ascii=False)
            body = m.encode()
            if self.mode == "sse":  # um evento vazio, um aviso no meio e a resposta em duas linhas
                a, b = m[:20], m[20:]
                body, kind = f"id: 1\ndata:\n\n: vivo\n\ndata: {json.dumps({'jsonrpc': '2.0', 'method': 'notifications/progress'})}\n\nevent: message\ndata: {a}{b}\n\n".encode(), "text/event-stream"
        h.send_response(st)
        if st in (301, 302, 307):
            h.send_header("Location", "http://127.0.0.1:1/outro")
        if msg["method"] == "initialize":
            h.send_header("Mcp-Session-Id", self.session)
        h.send_header("Content-Type", kind)
        h.send_header("Content-Length", str(len(body)))
        h.end_headers()
        try:
            h.wfile.write(body)
        except OSError:  # quem perguntou desistiu (o teste da demora)
            pass

    def result(self, msg):
        if msg["method"] == "initialize":
            return {"result": {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "x", "version": "1"}}}
        if msg["method"] == "tools/list":
            i = int(((msg.get("params") or {}).get("cursor") or 0))
            return {"result": {"tools": self.tool_def[i:i + self.page], **({"nextCursor": str(i + self.page)} if i + self.page < len(self.tool_def) else {})}}
        if self.response is not None:
            return self.response
        return {"result": {"content": [{"type": "text", "text": json.dumps({"ok": True, **msg["params"]})}]}}

    def usages(self):
        return [p for m, _, p in self.requests if m == "tools/call"]


class Sessionless(Server):
    """Um MCP da era sem sessão: confere os cabeçalhos de cada pedido e não conhece o initialize. mark: o campo que ele quer também num cabeçalho."""
    speaks, mark = [P.MODERN[0]], None

    def answers(self, h, msg):
        params = msg.get("params") or {}
        meta, name = params.get("_meta") or {}, params.get(P.NAMED_BY.get(msg["method"], ""))
        error = None
        if P.VERSION not in meta or P.CAPABILITIES not in meta:
            error = {"code": -32602, "message": "Missing _meta"}
        elif meta[P.VERSION] not in self.speaks:
            error = {"code": P.UNSUPPORTED_VERSION, "message": "Unsupported protocol version", "data": {"supported": self.speaks, "requested": meta[P.VERSION]}}
        elif (h.headers.get(P.VERSION_HEADER), h.headers.get(P.METHOD_HEADER), P.decode_header(h.headers.get(P.NAME_HEADER))) != (meta[P.VERSION], msg["method"], name):
            error = {"code": P.HEADER_MISMATCH, "message": "Header mismatch"}
        elif self.mark and name and P.decode_header(h.headers.get(f"Mcp-Param-{self.mark}")) != params["arguments"].get("name"):
            error = {"code": P.HEADER_MISMATCH, "message": "Header mismatch"}
        answer = {"error": error} if error else self.result(msg)
        body = json.dumps({"jsonrpc": "2.0", "id": msg["id"], **answer}).encode()
        h.send_response(400 if error else self.status or 200)
        h.send_header("Content-Type", "application/json")
        h.send_header("Content-Length", str(len(body)))
        h.end_headers()
        h.wfile.write(body)

    def result(self, msg):
        if msg["method"] == "server/discover":
            return {"result": {"resultType": "complete", "supportedVersions": self.speaks, "capabilities": {"tools": {}}, "ttlMs": 0, "cacheScope": "private"}}
        r = super().result(msg)
        if "result" in r and "resultType" not in r["result"]:
            r["result"]["resultType"] = "complete"
        return r

    def asked(self):
        return [m for m, _, _ in self.requests]


class WithServer(unittest.TestCase):
    def server(self, **k):
        s = Server(**k)
        self.addCleanup(s.close)
        return s

    def refusal(self, sentence, does, *a):
        with self.assertRaises((ValueError, M.McpError)) as e:
            does(*a)
        self.assertIn(sentence, str(e.exception))


class TheClient(WithServer):
    def test_le_e_usa_em_json_e_em_sse(self):
        for mode in ("json", "sse"):
            s = self.server(mode=mode, token="tok-inventado-1")
            c = M.Client(s.url, "tok-inventado-1", "1.0")
            fs = c.tools()
            self.assertEqual([(f["nome"], f["original"], f["grava"], f["apaga"]) for f in fs],
                             [("hass_turn_on", "HassTurnOn", True, False), ("list_automations", "list_automations", False, False), ("delete_automation", "delete_automation", True, True)], mode)
            self.assertEqual(c.use("HassTurnOn", {"name": "Luz da sala"}), ('{"ok": true, "name": "HassTurnOn", "arguments": {"name": "Luz da sala"}}', False))
            self.assertEqual([m for m, _, _ in s.requests], ["server/discover", "initialize", "notifications/initialized", "tools/list", "tools/list", "tools/call"], "uma sessão só")
            hdr = {k.lower(): v for k, v in s.requests[-1][1].items()}
            self.assertEqual((hdr["mcp-protocol-version"], hdr["mcp-session-id"], hdr["accept"], hdr["authorization"]), ("2025-06-18", "s1", "application/json, text/event-stream", "Bearer tok-inventado-1"))
            s.session = "s2"  # o servidor reiniciou: abre outra sessão e faz
            self.assertFalse(c.use("HassTurnOn", {"name": "Luz"})[1])
            self.assertEqual(len(s.usages()), 3, "o 404 e o de novo")
            self.assertEqual([m for m, _, _ in s.requests].count("server/discover"), 1, "é de antes: não pergunta de novo")

    def test_o_que_da_errado_diz_o_que_fazer(self):
        s = self.server(token="certo-inventado")
        self.refusal(M.MISSING_TOKEN, M.Client(s.url, "", "1").tools)
        self.refusal(M.TOKEN_NO, M.Client(s.url, "errado", "1").tools)
        s = self.server()
        for st, sentence in ((404, M.NOT_MCP), (405, M.NOT_MCP), (302, M.NOT_MCP), (500, M.ERRORED), (429, M.ERRORED)):
            s.status = st
            self.refusal(sentence, M.Client(s.url, "", "1").tools)
        s.status = 0
        for uncooked in ((b"<html>oi</html>", "text/html"), (b"[]", "application/json"), (b"data: {}\n\n", "text/event-stream"), (b"", "text/event-stream")):
            s.uncooked = uncooked
            self.refusal(M.NOT_MCP, M.Client(s.url, "", "1").tools)
        s.uncooked = (b"x" * 50, "application/json")
        with mock.patch.object(M, "MAX_BYTES", 40):
            self.refusal(M.BIG, M.Client(s.url, "", "1").tools)
            s.uncooked = (b"data: 1\n\n" * 9, "text/event-stream")
            self.refusal(M.BIG, M.Client(s.url, "", "1").tools)
        s.uncooked, s.slow = None, 0.6
        with mock.patch.object(M, "LIST_WAIT", 0.2):
            self.refusal(M.TIMED_OUT, M.Client(s.url, "", "1").tools)
        self.refusal(M.NO_ARRIVAL, M.Client("http://127.0.0.1:1/mcp", "", "1").tools)
        s.slow, s.response = 0, {"error": {"code": -32602, "message": "Unknown tool"}}
        self.refusal("O MCP respondeu: Unknown tool", M.Client(s.url, "", "1").use, "x", {})

    def test_o_mcp_que_cai_no_meio_da_resposta(self):
        """Em pedaços, a resposta cortada não é um OSError: o erro passava por tudo, e a pergunta inteira na Conversa falhava."""
        s = self.server()
        c = M.Client(s.url, "", "1")
        c.tools()

        def cut(h, _msg):
            h.wfile.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n40\r\n{\"jsonrpc\"")
        s.answers = cut
        self.refusal(M.ERRORED, c.use, "HassTurnOn", {})
        s.answers = lambda h, _msg: h.wfile.write(b"SSH-2.0-OpenSSH_9.9\r\n")
        self.refusal(M.NOT_MCP, M.Client(s.url, "", "1").tools)

    def sessionless(self, **k):
        s = Sessionless(**k)
        self.addCleanup(s.close)
        return s

    def test_an_mcp_without_a_session(self):
        s = self.sessionless()
        c = M.Client(s.url, "tok-inventado-1", "1.0")
        self.assertEqual([f["original"] for f in c.tools()], ["HassTurnOn", "list_automations", "delete_automation"])
        self.assertFalse(c.use("HassTurnOn", {"name": "Luz da sala"})[1])
        self.assertEqual(s.asked(), ["server/discover", "tools/list", "tools/list", "tools/call"])
        _, headers, params = s.requests[-1]
        headers = {k.lower(): v for k, v in headers.items()}
        self.assertEqual((headers["mcp-protocol-version"], headers["mcp-method"], headers["mcp-name"], "mcp-session-id" in headers), (P.MODERN[0], "tools/call", "HassTurnOn", False))
        self.assertEqual((params["_meta"][P.VERSION], params["_meta"][P.CAPABILITIES], params["_meta"][P.CLIENT]["name"], params["arguments"]), (P.MODERN[0], {}, "correria", {"name": "Luz da sala"}))
        s.response = {"error": {"code": -32602, "message": "Unknown tool"}}
        self.refusal("O MCP respondeu: Unknown tool", c.use, "ligação", {})
        s.response = {"result": {"resultType": "input_required", "inputRequests": {}}}
        self.refusal(M.ASKS_BACK, c.use, "HassTurnOn", {})
        s.response = {"result": {"resultType": "complete", "content": []}}
        self.assertEqual(c.use("HassTurnOn", {}), ("Feito, sem resposta.", False))
        s.status = 404
        self.refusal(M.NOT_MCP, c.tools)
        self.assertEqual(s.asked().count("server/discover"), 2, "depois de uma resposta que ele não devia dar, confere a era de novo; depois de uma recusa, não")

    def test_the_fields_that_also_go_in_a_header(self):
        def tool(name, mark):
            return {**LIGHT, "name": name, "inputSchema": {"type": "object", "properties": {"name": {"type": "string", "x-mcp-header": mark}}}}
        s, said = self.sessionless(tools=(tool("Ligar", "Name"), tool("Quebrada", "com espaço"))), []
        s.mark = "Name"
        x = M.build({"nome": "Casa Nova", "url": s.url}, [])
        m = M.Mcps(lambda: [x], lambda *a: said.append(" ".join(map(str, a))), "1")
        self.assertEqual([f["original"] for f in m.read(x)], ["Ligar"])
        m.read(x)
        self.assertEqual(len(said), 1, "a ferramenta de fora, uma vez no registro")
        self.assertIn("Quebrada", said[0])
        c = m.read_set[x["id"]]["cliente"]
        self.assertFalse(c.use("Ligar", {"name": "Luz do sótão"})[1], "o valor com acento vai em Base64")
        s.tool_def[0], s.mark = tool("Ligar", "Room"), "Room"
        self.assertFalse(c.use("Ligar", {"name": "Luz"})[1], "o MCP trocou o cabeçalho: lê a lista e pede de novo")

    def test_which_era_each_one_speaks(self):
        s = self.sessionless()
        s.speaks = ["2099-01-01"]
        self.refusal(M.TOO_NEW, M.Client(s.url, "", "1").tools)
        self.assertEqual(s.asked(), ["server/discover"])
        s.speaks = ["2099-01-01", P.LEGACY[0]]
        with self.assertRaises(M.McpError):  # fala uma de antes: tenta o initialize (este de mentira não o conhece)
            M.Client(s.url, "", "1").tools()
        self.assertEqual(s.asked()[-1], "initialize")
        old = self.server()
        c, answer = M.Client(old.url, "", "1"), old.answers
        old.answers = lambda h, msg: time.sleep(0.4) if msg["method"] == "server/discover" else answer(h, msg)
        with mock.patch.object(M, "PROBE", 0.1):
            self.assertEqual((len(c.tools()), c.speech, c.old), (3, "2025-06-18", True), "deixou a pergunta nova sem resposta: é de antes")
        self.refusal(M.NO_ARRIVAL, M.Client("http://127.0.0.1:1/mcp", "", "1").tools)

    def test_o_que_volta(self):
        for r, txt in (({"content": [{"type": "text", "text": "a"}, {"type": "image", "data": "x"}, {"type": "resource", "resource": {"text": "b"}}, {"type": "resource_link", "name": "L", "uri": "u"}, 3]},
                        "a\n(Veio uma imagem, que não aparece aqui.)\nb\nL: u"),
                       ({"structuredContent": {"n": 1}, "content": []}, '{"n": 1}'), ({"content": [{"type": "audio"}]}, "(Veio um áudio, que não toca aqui.)"), ({}, "Feito, sem resposta.")):
            self.assertEqual(M.text_of(r), txt)


class TheTools(unittest.TestCase):
    def test_a_entrada(self):
        e = M.clean_input({"$defs": {"Cor": {"type": "string", "enum": ["azul", None]}, "Eu": {"$ref": "#/$defs/Eu"}}, "properties": {
            "cor": {"$ref": "#/$defs/Cor", "description": "a  cor"}, "n": {"type": ["null", "integer"]}, "op": {"oneOf": [{"type": "null"}, {"type": "array", "items": {"$ref": "#/$defs/Cor"}}]},
            "nome ruim!": {"type": "string"}, "eu": {"$ref": "#/$defs/Eu"}, "x": True, "o": {"properties": {"a": {"type": "number"}}, "required": ["a", "z"]}}, "required": ["cor"]})
        self.assertEqual(e, {"type": "object", "required": ["cor"], "properties": {"cor": {"type": "string", "enum": ["azul"], "description": "a cor"}, "n": {"type": "integer"},
                             "op": {"type": "array", "items": {"type": "string", "enum": ["azul"]}}, "eu": {"type": "object"}, "x": {"type": "string"},
                             "o": {"type": "object", "properties": {"a": {"type": "number"}}, "required": ["a"]}}})
        self.assertIsNone(M.clean_input({"properties": {"nome ruim!": {}}, "required": ["nome ruim!"]}), "sem como ser usada")
        self.assertEqual(M.clean_input(None), {"type": "object", "properties": {}})

    def test_o_nome_e_o_que_muda(self):
        us = set()
        one = lambda n, **k: M.tool({"name": n, **k}, us)
        self.assertEqual([one("GetLiveContext")["grava"], one("ha_list_x")["grava"], one("getaway_start")["grava"], one("get_or_not", annotations={"readOnlyHint": False})["grava"], one("run", annotations={"readOnlyHint": True})["grava"]],
                         [False, False, True, True, False])
        a, b = one("y" * 60), one("y" * 60)
        self.assertEqual((len(a["nome"]), b["nome"]), (38, "y" * 35 + "_2"))
        self.assertEqual([one(""), one("!!!"), M.tool(3, us), one("z", inputSchema={"required": ["a b"]})], [None] * 4)
        f = lambda n, **k: dict(one(n), **k)
        for name, args, yes in (("HassTurnOn", {"name": "Luz"}, False), ("HassTurnOn", {"name": "Portão da garagem"}, True), ("call_service", {"domain": "lock", "service": "unlock"}, True), ("call_service", {"domain": "light"}, False),
                                ("ha_restart", {}, True), ("deleteArea", None, True), ("set", {"q": "desliga o alarme"}, True)):
            self.assertEqual(M.dangerous(f(name), args), yes, (name, args))


class TheSignup(WithServer):
    def test_o_endereco_e_o_token(self):
        self.assertEqual([M.clean_url(u) for u in ("192.168.1.10:8123/mcp_server/sse", " https://exemplo.com/a?b=1#c ", "http://[::1]:9/mcp", "casa.local")],
                         ["http://192.168.1.10:8123/api/mcp", "https://exemplo.com/a?b=1", "http://[::1]:9/mcp", "http://casa.local/"])
        for bad in ("", "ftp://x/y", "http://", "http://a b/", "http://x:99999/", "http://" + "a" * 1001):
            self.assertRaises(ValueError, M.clean_url, bad)
        self.refusal("campo Token", M.clean_url, "http://ana:segredo@x/mcp")
        x = M.build({"nome": "Home  Assistant", "url": "http://10.0.0.2/priv-abc/mcp", "token": "Bearer tok-inventado-9", "assunto": "a casa"}, [])
        self.assertEqual((x["id"], x["nome"], x["token"], x["todos"]), ("homeassistant", "Home Assistant", "tok-inventado-9", False))
        y = M.build({"id": x["id"], "nome": "HA", "todos": True, "fora": ["a", 3]}, [x])
        self.assertEqual((y["id"], y["url"], y["token"], y["fora"]), (x["id"], x["url"], x["token"], ["a"]), "vazios, ficam como estavam")
        self.refusal("Cole o token de novo", M.build, {"id": x["id"], "nome": "HA", "url": "http://10.0.0.3/mcp"}, [x])
        self.assertEqual(M.build({"id": x["id"], "nome": "HA", "url": "http://10.0.0.2/outro"}, [x])["token"], x["token"])
        self.refusal("começar com https", M.build, {"nome": "B", "url": "http://exemplo.com/mcp", "token": "abc"}, [])
        self.refusal("Já existe", M.build, {"nome": "home assistant", "url": "http://x/"}, [x])
        self.refusal("não está mais", M.build, {"id": "sumiu", "nome": "a"}, [x])
        self.refusal("Escreva o nome", M.build, {"url": "http://x/"}, [])
        self.refusal("incompleto", M.build, {"nome": "B", "url": "http://x/", "token": "a b"}, [])
        self.assertEqual([M.build({"nome": n, "url": "http://x/"}, [x])["id"] for n in ("Casa", "HomeAssistant!", "é", "!!")], ["casa2", "homeassistant2", "emcp", "mcp"])
        many = [{**x, "id": f"m{n}", "nome": f"MCP {n}"} for n in range(15)]
        self.assertEqual((M.build({"nome": "B", "url": "http://x/"}, many)["nome"], len(M.clean(many))), ("B", 15), "quantos a casa quiser")
        self.assertEqual(M.clean([x, x, 3, {"id": "casa", "nome": "x", "url": "http://x"}, {"id": "bb", "nome": "x", "url": ""}, {"id": "cc", "nome": " ", "url": "http://x"}]), [x])
        self.assertEqual(M.clean("x"), [])

    def test_a_casa(self):
        s, says, cad = self.server(token="tok-inventado-777"), [], []
        m = M.Mcps(lambda: cad, lambda *a: says.append(" ".join(map(str, a))), "1")
        cad.append(M.build({"nome": "Casa Nova", "url": s.url, "token": "tok-inventado-777"}, cad))
        self.assertEqual((m.tools(lambda: True), m.screen()[0]["lendo"]), ([], True), "antes de ler, nada")
        m.check()
        asked_question = []
        self.assertEqual(m.tools(lambda: asked_question.append(1) or False), [], "de início, só quem administra")
        fs = m.tools(lambda: True)
        self.assertEqual(([f["id"] for f in fs], asked_question, all(f["de_fora"] and f["app"]["mcp"] for f in fs)), (["casanova_hass_turn_on", "casanova_list_automations", "casanova_delete_automation"], [1], True))
        cad[0].update(todos=True, fora=["delete_automation"], direto=["HassTurnOn", "list_automations"])
        self.assertEqual([(f["original"], f.get("direto")) for f in m.tools(None)], [("HassTurnOn", True), ("list_automations", None)])
        t = json.dumps(m.screen())
        self.assertNotIn("segredo-no-caminho", t)
        self.assertNotIn("tok-inventado", t)
        self.assertIn("••••-777", m.screen()[0]["token"])
        self.assertEqual(m.use(fs[0], {"name": "Luz", "area": None}), ('{"ok": true, "name": "HassTurnOn", "arguments": {"name": "Luz"}}', False), "o vazio não vai")
        n = len(s.requests)
        m.check()
        self.assertEqual(len(s.requests), n, "lida há pouco, não pergunta de novo")
        s.token = "trocaram"
        with mock.patch.object(M, "AGAIN", 0), mock.patch.object(M, "AFTER_ERROR", 0):
            m.check()
            m.check()
        self.assertEqual((says, m.screen()[0]["erro"], len(m.tools(None)), m.is_muted("casanova_x"), m.is_muted("outro_x")), ([f"MCP Casa Nova: {M.TOKEN_NO}"], M.TOKEN_NO, 2, f"Casa Nova: {M.TOKEN_NO}", ""), "o erro uma vez, e a lista de antes vale")
        self.assertEqual(m.use(fs[0], {}), (M.TOKEN_NO, True))
        cad.clear()
        m.check()
        self.assertEqual((m.read_set, m.use(fs[0], {})), ({}, ("O MCP Casa Nova não está mais ligado.", True)))


class InConversation(WithServer):
    """O ia.Agente com uma IA de mentira: o Sim, o que faz na hora e o que nunca faz."""

    def setUp(self):
        self.s, self.cad = self.server(), []
        self.cad.append(dict(M.build({"nome": "Home Assistant", "url": self.s.url, "assunto": "automações da casa"}, []), todos=True))
        self.m = M.Mcps(lambda: self.cad, lambda *a: None, "1")
        self.m.check()
        self.f = FE.Tools(apps.Apps("/nao-existe", lambda *a: None), lambda *a: None, mcps=self.m)

    def question(self, text, *responses):
        self.requests, queue = [], list(responses)

        def call_fn(p, *a, **k):
            self.requests.append(p)
            return json.dumps(queue.pop(0))
        return ia.Agent(self.f, call_fn, lambda *a: None).answer([{"papel": "eu", "texto": text}], {"nome": "Ana"})

    def calls(self, f, summary="", **args):
        return {"chamar": [{"ferramenta": f"homeassistant_{f}", "argumentos": args, "resumo": summary}], "resposta": ""}

    def test_ler_mudar_e_o_que_quem_administra_liberou(self):
        self.assertTrue(self.f.has())
        r = self.question("quais automações eu tenho no Home Assistant?", self.calls("list_automations"), {"resposta": "Você tem uma."})
        self.assertEqual((r["resposta"], r["apps"], len(self.s.usages())), ("Você tem uma.", ["Home Assistant"], 1))
        self.assertIn("um serviço de fora do CorrerIA", self.requests[0])
        enable = self.calls("hass_turn_on", "Ligar a luz da sala", name="Luz da sala")
        r = self.question("liga a luz da sala", enable)
        self.assertEqual((r["pendente"][0]["resumo"], len(self.s.usages())), ("Ligar a luz da sala", 1), "de início, espera o Sim")
        self.cad[0]["direto"] = ["HassTurnOn", "delete_automation"]
        r = self.question("liga a luz da sala", enable)
        self.assertEqual((r["resposta"], r["pendente"], len(self.s.usages())), ("Feito!\n- Ligar a luz da sala", [], 2))
        self.assertTrue(self.question("abre o portão", self.calls("hass_turn_on", "Abrir o portão", name="Portão"))["pendente"], "abrir a casa espera")
        self.assertTrue(self.question("apaga a automação 7", self.calls("delete_automation", "Apagar a automação 7", id="7"))["pendente"], "apagar espera")
        r = self.question("vê as automações e liga a luz", self.calls("list_automations"), enable)
        self.assertEqual((bool(r["pendente"]), len(self.s.usages())), (True, 3), "depois de ler algo de fora, tudo espera o Sim")

    def test_criar_nunca_vai_na_hora_e_as_ias_de_fora_nao_veem(self):
        self.s.tool_def = [{"name": "criar_nota", "inputSchema": {"type": "object", "properties": {"texto": {"type": "string"}}}}]
        self.m.read(self.cad[0])
        self.assertTrue(self.question("adiciona a nota comprar pão", self.calls("criar_nota", texto="comprar pão"))["pendente"])
        so = FE.LocalOnly(self.f)
        self.assertEqual((so.every_one(), so.find("homeassistant_criar_nota"), "Home Assistant" in so.instructions(), "Home Assistant" in self.f.instructions()), ([], None, False, True))
        self.assertIs(so.apps, self.f.apps)
        self.assertEqual(apps.Apps.point_list(self.m.app(self.cad[0]), "o que tem no home assistant?"), apps.VALID_NAME)


class InServer(Base):
    def setUp(self):
        super().setUp()
        self.s = Server(token="tok-inventado-321")
        self.addCleanup(self.s.close)
        self.addCleanup(S._admin_of.clear)
        S._admin_of.clear()
        p = mock.patch.object(S.admin_only, "manages", return_value=True)
        p.start()
        self.addCleanup(p.stop)

    def post(self, route, body):
        st, r = request_url(self.url + "/api/mcps/" + route, "POST", body, self.HDR)
        return st, json.loads(r)

    def test_do_cadastro_ao_apagar(self):
        new_item = {"nome": "Home Assistant", "url": self.s.url, "token": "errado-inventado"}
        self.assertEqual(self.post("salvar", new_item), (400, {"erro": M.TOKEN_NO}))
        self.assertEqual(S.load_config()["mcps"], [], "o que não abre não é salvo")
        st, r = self.post("salvar", dict(new_item, token="tok-inventado-321"))
        self.assertEqual((st, len(r["mcps"][0]["ferramentas"]), S.MCPS.wakes.is_set()), (200, 3, True))
        n = len(self.s.requests)
        self.assertEqual(self.post("salvar", {"id": "homeassistant", "nome": "HA", "todos": True})[1]["mcps"][0]["nome"], "HA")
        self.assertEqual(len(self.s.requests), n, "só o nome: não precisa conferir de novo")
        for body in (json.loads(request_url(self.url + "/api/estado", hdr=self.HDR)[1]), json.loads(request_url(self.url + "/api/mcps", hdr=self.HDR)[1])):
            self.assertNotIn("inventado-321", json.dumps(body))
            self.assertNotIn("segredo-no-caminho", json.dumps(body))
        self.assertEqual(self.post("ler", {"id": "homeassistant"})[1]["mcps"][0]["erro"], "")
        f = S.TOOL_DEF.find("homeassistant_hass_turn_on")
        self.assertEqual(S.execute([{"ferramenta": f["id"], "argumentos": {"name": "Luz"}, "resumo": "Ligar a luz"}], {"nome": "Ana"}, "CorrerIA"), ("Feito!\n- Ligar a luz", ["HA"]))
        self.assertIsNone(S.MCP.tool_def.find(f["id"]))
        self.assertNotIn(f["id"], S._readings())
        self.assertEqual(self.post("apagar", {"id": "homeassistant"})[1]["mcps"], [])
        self.assertEqual(self.post("desfazer", {})[1]["mcps"][0]["nome"], "HA")
        self.assertEqual((self.post("desfazer", {})[0], self.post("outra", {})[0]), (400, 404))
        self.s.tool_def = []
        self.assertEqual(self.post("salvar", dict(new_item, nome="Vazio", token="tok-inventado-321"))[1]["erro"], "Esse MCP não tem nenhuma ferramenta.")

    def test_so_quem_administra(self):
        self.post("salvar", {"nome": "Home Assistant", "url": self.s.url, "token": "tok-inventado-321"})
        S._admin_of.clear()
        with mock.patch.object(S.admin_only, "manages", side_effect=lambda ws, u, dev=False: u == "u-ana") as conf:
            for route in ("salvar", "apagar", "desfazer", "ler"):
                self.assertEqual(S.refuse_data("/api/mcps/" + route, "u-davi"), (403, "Só quem administra mexe nos outros MCPs."))
            self.assertIsNone(S.refuse_data("/api/mcps/salvar", "u-ana"))
            conf.reset_mock()
            for login, sees in (("u-ana", 3), ("u-davi", 0), ("", 0), ("u-ana", 3)):
                with S.how_login(login):
                    self.assertEqual(len(S.TOOL_DEF.from_outside()), sees, login)
            self.assertEqual(conf.call_count, 3, "a resposta vale um minuto")
        self.assertEqual(apps.who_asks(), "")


class OnScreen(Screen166):
    photo, fits = HomeUpToDate.photo, HomeUpToDate.fits

    def test_o_cartao_e_a_janela(self):
        s = Server(token="tok-inventado-321")
        self.addCleanup(s.close)
        self.open_(width=1440, height=900)
        self.pg.evaluate("CORRERIA_TESTE.S.aba = 'mcp'")
        self.go_to("opcoes")
        self.pg.wait_for_selector("#mcps .empty-text >> text=Nenhum MCP.")
        self.pg.click('[data-a="mc-novo"]')
        self.pg.click('[data-a="mc-salvar"]')
        self.pg.wait_for_selector('#mcp-nome[aria-invalid="true"]')
        self.pg.fill("#mcp-nome", "Home  Assistant")  # dois espaços: o servidor guarda com um
        self.pg.fill("#mcp-url", s.url)
        self.pg.fill("#mcp-token", "errado-inventado")
        self.pg.click('[data-a="mc-todos"]')
        self.assertEqual((self.pg.input_value("#mcp-url"), self.pg.input_value("#mcp-token")), (s.url, "errado-inventado"), "a tela redesenhada guarda o que se escreveu")
        self.photo("197-novo-1440")
        self.pg.click('[data-a="mc-salvar"]')
        self.pg.wait_for_function("(t) => document.querySelector('#toast').textContent.includes(t)", arg=M.TOKEN_NO)
        self.pg.click('#mcp-c-token .fold-field')
        self.assertNotIn("errado-inventado", self.pg.inner_text("#window"), "o token não aparece no título do campo fechado")
        self.pg.click('#mcp-c-token .fold-field')
        self.pg.fill("#mcp-token", "tok-inventado-321")
        self.pg.click('[data-a="mc-salvar"]')
        self.pg.wait_for_selector("#mcp-nome", state="detached")
        row = '#mcps li[data-mcp="homeassistant"]'
        self.assertIn("3 ferramentas · a casa toda usa", self.pg.inner_text(row))
        self.pg.click(f'{row} [data-a="mc-editar"]')
        self.assertEqual((self.pg.input_value("#mcp-url"), self.pg.input_value("#mcp-token")), ("", ""))
        self.assertIn("••••-321", self.pg.get_attribute("#mcp-token", "placeholder"))
        self.assertEqual(self.pg.locator("#mcp-direto .chip").all_inner_texts(), ["Ligar"], "a que apaga e a que lê não entram")
        self.pg.click('#mcp-direto [data-v="HassTurnOn"]')
        self.pg.click('#mcp-ferr [data-v="delete_automation"]')
        for width, theme_name in ((1440, "dark"), (390, "light"), (320, "dark")):
            self.pg.set_viewport_size({"width": width, "height": 900})
            self.pg.emulate_media(color_scheme=theme_name)
            self.pg.wait_for_timeout(150)
            self.fits()
            self.photo(f"197-editar-{width}")
        self.pg.click('#window [data-a="janela-fechar"]')
        self.pg.click('[data-a="sair-salvar"]')
        self.pg.wait_for_selector("#mcp-nome", state="detached")
        self.assertEqual((S.load_config()["mcps"][0]["direto"], S.load_config()["mcps"][0]["fora"]), (["HassTurnOn"], ["delete_automation"]))
        self.assertIn("2 ferramentas", self.pg.inner_text(row))
        self.assertEqual(self.pg.evaluate("() => Math.round(document.querySelector('#mcps .data-actions').getBoundingClientRect().top - document.querySelector('#mcps .zips').getBoundingClientRect().bottom)"), 18)
        self.photo("197-cartao-320")
        s.token = "trocaram"
        self.pg.evaluate("fetch('api/mcps/ler', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: 'homeassistant' }) }).then(() => 1)")
        self.pg.click('[data-a="aba"][data-v="dados"]')
        self.pg.click('[data-a="aba"][data-v="mcp"]')  # a aba lê de novo
        self.pg.wait_for_function("([l, t]) => document.querySelector(l).innerText.includes(t)", arg=[row, M.TOKEN_NO])
        s.token = "tok-inventado-321"
        self.pg.click(f'{row} [data-a="mc-ler"]')
        self.pg.wait_for_function("(l) => document.querySelector(l).innerText.includes('2 ferramentas')", arg=row)
        self.pg.click(f'{row} [data-a="mc-editar"]')
        self.pg.click('[data-a="mc-apagar"]')
        self.pg.wait_for_selector("#mcps .empty-text >> text=Nenhum MCP.")
        self.pg.click("#toast button")
        self.pg.wait_for_selector(row)


del Base, Screen166, HomeUpToDate

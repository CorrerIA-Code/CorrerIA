"""CorrerIA 1.197.0: os MCPs de fora (mcp_client.py). O servidor é de mentira e roda nesta máquina: ferramentas, tokens e respostas inventados;
CORRERIA_PRINTS=<pasta> guarda as fotos da tela."""
import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest.mock as mock

from tests.test_board import Base, S, pedir_url
from tests.test_screen_read_only_connections import Tela166
from tests.test_screen_last_backup import CasaEmDia
from integrations import apps
from ai import tools_correria as FE
from ai import ai_correria as ia
from integrations import mcp_client as M
from integrations import mcp_protocol as P

LUZ = {"name": "HassTurnOn", "title": "Ligar", "description": "Turns on a device", "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}}
LISTA = {"name": "list_automations", "title": "Ver automações", "description": "Lists the automations", "inputSchema": {"type": "object", "properties": {"area": {"anyOf": [{"type": "string"}, {"type": "null"}]}}}}
APAGA = {"name": "delete_automation", "title": "Apagar automação", "description": "Deletes", "annotations": {"readOnlyHint": False, "destructiveHint": True},
         "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}}


class Servidor:
    """Um MCP: modo json ou sse, com token e sessão; pedidos guarda (método, cabeçalhos, params)."""

    def __init__(self, ferramentas=(LUZ, LISTA, APAGA), modo="json", token="", pagina=2):
        self.ferr, self.modo, self.token, self.pagina = list(ferramentas), modo, token, pagina
        self.pedidos, self.sessao, self.status, self.lento, self.cru, self.resposta = [], "s1", 0, 0, None, None
        eu = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                msg = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                eu.pedidos.append((msg["method"], dict(self.headers), msg.get("params")))
                eu.responde(self, msg)
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.http.server_address[1]}/segredo-no-caminho/mcp"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def fechar(self):
        self.http.shutdown()
        self.http.server_close()

    def responde(self, h, msg):
        time.sleep(self.lento)
        st = self.status or (401 if self.token and h.headers.get("Authorization") != f"Bearer {self.token}" else
                             404 if msg["method"] != "initialize" and h.headers.get("Mcp-Session-Id") != self.sessao else 202 if "id" not in msg else 200)
        corpo, tipo = b"", "application/json"
        if st == 200 and self.cru is not None:
            corpo, tipo = self.cru
        elif st == 200:
            m = json.dumps({"jsonrpc": "2.0", "id": msg["id"], **self.resultado(msg)}, ensure_ascii=False)
            corpo = m.encode()
            if self.modo == "sse":  # um evento vazio, um aviso no meio e a resposta em duas linhas
                a, b = m[:20], m[20:]
                corpo, tipo = f"id: 1\ndata:\n\n: vivo\n\ndata: {json.dumps({'jsonrpc': '2.0', 'method': 'notifications/progress'})}\n\nevent: message\ndata: {a}{b}\n\n".encode(), "text/event-stream"
        h.send_response(st)
        if st in (301, 302, 307):
            h.send_header("Location", "http://127.0.0.1:1/outro")
        if msg["method"] == "initialize":
            h.send_header("Mcp-Session-Id", self.sessao)
        h.send_header("Content-Type", tipo)
        h.send_header("Content-Length", str(len(corpo)))
        h.end_headers()
        try:
            h.wfile.write(corpo)
        except OSError:  # quem perguntou desistiu (o teste da demora)
            pass

    def resultado(self, msg):
        if msg["method"] == "initialize":
            return {"result": {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "x", "version": "1"}}}
        if msg["method"] == "tools/list":
            i = int(((msg.get("params") or {}).get("cursor") or 0))
            return {"result": {"tools": self.ferr[i:i + self.pagina], **({"nextCursor": str(i + self.pagina)} if i + self.pagina < len(self.ferr) else {})}}
        if self.resposta is not None:
            return self.resposta
        return {"result": {"content": [{"type": "text", "text": json.dumps({"ok": True, **msg["params"]})}]}}

    def usos(self):
        return [p for m, _, p in self.pedidos if m == "tools/call"]


class Sessionless(Servidor):
    """Um MCP da era sem sessão: confere os cabeçalhos de cada pedido e não conhece o initialize. mark: o campo que ele quer também num cabeçalho."""
    speaks, mark = [P.MODERN[0]], None

    def responde(self, h, msg):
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
        answer = {"error": error} if error else self.resultado(msg)
        body = json.dumps({"jsonrpc": "2.0", "id": msg["id"], **answer}).encode()
        h.send_response(400 if error else self.status or 200)
        h.send_header("Content-Type", "application/json")
        h.send_header("Content-Length", str(len(body)))
        h.end_headers()
        h.wfile.write(body)

    def resultado(self, msg):
        if msg["method"] == "server/discover":
            return {"result": {"resultType": "complete", "supportedVersions": self.speaks, "capabilities": {"tools": {}}, "ttlMs": 0, "cacheScope": "private"}}
        r = super().resultado(msg)
        if "result" in r and "resultType" not in r["result"]:
            r["result"]["resultType"] = "complete"
        return r

    def asked(self):
        return [m for m, _, _ in self.pedidos]


class ComServidor(unittest.TestCase):
    def servidor(self, **k):
        s = Servidor(**k)
        self.addCleanup(s.fechar)
        return s

    def recusa(self, frase, faz, *a):
        with self.assertRaises((ValueError, M.ErroMcp)) as e:
            faz(*a)
        self.assertIn(frase, str(e.exception))


class OCliente(ComServidor):
    def test_le_e_usa_em_json_e_em_sse(self):
        for modo in ("json", "sse"):
            s = self.servidor(modo=modo, token="tok-inventado-1")
            c = M.Cliente(s.url, "tok-inventado-1", "1.0")
            fs = c.ferramentas()
            self.assertEqual([(f["nome"], f["original"], f["grava"], f["apaga"]) for f in fs],
                             [("hass_turn_on", "HassTurnOn", True, False), ("list_automations", "list_automations", False, False), ("delete_automation", "delete_automation", True, True)], modo)
            self.assertEqual(c.usar("HassTurnOn", {"name": "Luz da sala"}), ('{"ok": true, "name": "HassTurnOn", "arguments": {"name": "Luz da sala"}}', False))
            self.assertEqual([m for m, _, _ in s.pedidos], ["server/discover", "initialize", "notifications/initialized", "tools/list", "tools/list", "tools/call"], "uma sessão só")
            cab = {k.lower(): v for k, v in s.pedidos[-1][1].items()}
            self.assertEqual((cab["mcp-protocol-version"], cab["mcp-session-id"], cab["accept"], cab["authorization"]), ("2025-06-18", "s1", "application/json, text/event-stream", "Bearer tok-inventado-1"))
            s.sessao = "s2"  # o servidor reiniciou: abre outra sessão e faz
            self.assertFalse(c.usar("HassTurnOn", {"name": "Luz"})[1])
            self.assertEqual(len(s.usos()), 3, "o 404 e o de novo")
            self.assertEqual([m for m, _, _ in s.pedidos].count("server/discover"), 1, "é de antes: não pergunta de novo")

    def test_o_que_da_errado_diz_o_que_fazer(self):
        s = self.servidor(token="certo-inventado")
        self.recusa(M.FALTA_TOKEN, M.Cliente(s.url, "", "1").ferramentas)
        self.recusa(M.TOKEN_NAO, M.Cliente(s.url, "errado", "1").ferramentas)
        s = self.servidor()
        for st, frase in ((404, M.NAO_E_MCP), (405, M.NAO_E_MCP), (302, M.NAO_E_MCP), (500, M.DEU_ERRO), (429, M.DEU_ERRO)):
            s.status = st
            self.recusa(frase, M.Cliente(s.url, "", "1").ferramentas)
        s.status = 0
        for cru in ((b"<html>oi</html>", "text/html"), (b"[]", "application/json"), (b"data: {}\n\n", "text/event-stream"), (b"", "text/event-stream")):
            s.cru = cru
            self.recusa(M.NAO_E_MCP, M.Cliente(s.url, "", "1").ferramentas)
        s.cru = (b"x" * 50, "application/json")
        with mock.patch.object(M, "MAX_BYTES", 40):
            self.recusa(M.GRANDE, M.Cliente(s.url, "", "1").ferramentas)
            s.cru = (b"data: 1\n\n" * 9, "text/event-stream")
            self.recusa(M.GRANDE, M.Cliente(s.url, "", "1").ferramentas)
        s.cru, s.lento = None, 0.6
        with mock.patch.object(M, "ESPERA_LISTA", 0.2):
            self.recusa(M.DEMOROU, M.Cliente(s.url, "", "1").ferramentas)
        self.recusa(M.SEM_CHEGAR, M.Cliente("http://127.0.0.1:1/mcp", "", "1").ferramentas)
        s.lento, s.resposta = 0, {"error": {"code": -32602, "message": "Unknown tool"}}
        self.recusa("O MCP respondeu: Unknown tool", M.Cliente(s.url, "", "1").usar, "x", {})

    def sessionless(self, **k):
        s = Sessionless(**k)
        self.addCleanup(s.fechar)
        return s

    def test_an_mcp_without_a_session(self):
        s = self.sessionless()
        c = M.Cliente(s.url, "tok-inventado-1", "1.0")
        self.assertEqual([f["original"] for f in c.ferramentas()], ["HassTurnOn", "list_automations", "delete_automation"])
        self.assertFalse(c.usar("HassTurnOn", {"name": "Luz da sala"})[1])
        self.assertEqual(s.asked(), ["server/discover", "tools/list", "tools/list", "tools/call"])
        _, headers, params = s.pedidos[-1]
        headers = {k.lower(): v for k, v in headers.items()}
        self.assertEqual((headers["mcp-protocol-version"], headers["mcp-method"], headers["mcp-name"], "mcp-session-id" in headers), (P.MODERN[0], "tools/call", "HassTurnOn", False))
        self.assertEqual((params["_meta"][P.VERSION], params["_meta"][P.CAPABILITIES], params["_meta"][P.CLIENT]["name"], params["arguments"]), (P.MODERN[0], {}, "correria", {"name": "Luz da sala"}))
        s.resposta = {"error": {"code": -32602, "message": "Unknown tool"}}
        self.recusa("O MCP respondeu: Unknown tool", c.usar, "ligação", {})
        s.resposta = {"result": {"resultType": "input_required", "inputRequests": {}}}
        self.recusa(M.ASKS_BACK, c.usar, "HassTurnOn", {})
        s.resposta = {"result": {"resultType": "complete", "content": []}}
        self.assertEqual(c.usar("HassTurnOn", {}), ("Feito, sem resposta.", False))
        s.status = 404
        self.recusa(M.NAO_E_MCP, c.ferramentas)
        self.assertEqual(s.asked().count("server/discover"), 2, "depois de uma resposta que ele não devia dar, confere a era de novo; depois de uma recusa, não")

    def test_the_fields_that_also_go_in_a_header(self):
        def tool(name, mark):
            return {**LUZ, "name": name, "inputSchema": {"type": "object", "properties": {"name": {"type": "string", "x-mcp-header": mark}}}}
        s, said = self.sessionless(ferramentas=(tool("Ligar", "Name"), tool("Quebrada", "com espaço"))), []
        s.mark = "Name"
        x = M.montar({"nome": "Casa Nova", "url": s.url}, [])
        m = M.Mcps(lambda: [x], lambda *a: said.append(" ".join(map(str, a))), "1")
        self.assertEqual([f["original"] for f in m.ler(x)], ["Ligar"])
        m.ler(x)
        self.assertEqual(len(said), 1, "a ferramenta de fora, uma vez no registro")
        self.assertIn("Quebrada", said[0])
        c = m.lidos[x["id"]]["cliente"]
        self.assertFalse(c.usar("Ligar", {"name": "Luz do sótão"})[1], "o valor com acento vai em Base64")
        s.ferr[0], s.mark = tool("Ligar", "Room"), "Room"
        self.assertFalse(c.usar("Ligar", {"name": "Luz"})[1], "o MCP trocou o cabeçalho: lê a lista e pede de novo")

    def test_which_era_each_one_speaks(self):
        s = self.sessionless()
        s.speaks = ["2099-01-01"]
        self.recusa(M.TOO_NEW, M.Cliente(s.url, "", "1").ferramentas)
        self.assertEqual(s.asked(), ["server/discover"])
        s.speaks = ["2099-01-01", P.LEGACY[0]]
        with self.assertRaises(M.ErroMcp):  # fala uma de antes: tenta o initialize (este de mentira não o conhece)
            M.Cliente(s.url, "", "1").ferramentas()
        self.assertEqual(s.asked()[-1], "initialize")
        old = self.servidor()
        c, answer = M.Cliente(old.url, "", "1"), old.responde
        old.responde = lambda h, msg: time.sleep(0.4) if msg["method"] == "server/discover" else answer(h, msg)
        with mock.patch.object(M, "PROBE", 0.1):
            self.assertEqual((len(c.ferramentas()), c.fala, c.old), (3, "2025-06-18", True), "deixou a pergunta nova sem resposta: é de antes")
        self.recusa(M.SEM_CHEGAR, M.Cliente("http://127.0.0.1:1/mcp", "", "1").ferramentas)

    def test_o_que_volta(self):
        for r, txt in (({"content": [{"type": "text", "text": "a"}, {"type": "image", "data": "x"}, {"type": "resource", "resource": {"text": "b"}}, {"type": "resource_link", "name": "L", "uri": "u"}, 3]},
                        "a\n(Veio uma imagem, que não aparece aqui.)\nb\nL: u"),
                       ({"structuredContent": {"n": 1}, "content": []}, '{"n": 1}'), ({"content": [{"type": "audio"}]}, "(Veio um áudio, que não toca aqui.)"), ({}, "Feito, sem resposta.")):
            self.assertEqual(M.texto_de(r), txt)


class AsFerramentas(unittest.TestCase):
    def test_a_entrada(self):
        e = M.entrada_limpa({"$defs": {"Cor": {"type": "string", "enum": ["azul", None]}, "Eu": {"$ref": "#/$defs/Eu"}}, "properties": {
            "cor": {"$ref": "#/$defs/Cor", "description": "a  cor"}, "n": {"type": ["null", "integer"]}, "op": {"oneOf": [{"type": "null"}, {"type": "array", "items": {"$ref": "#/$defs/Cor"}}]},
            "nome ruim!": {"type": "string"}, "eu": {"$ref": "#/$defs/Eu"}, "x": True, "o": {"properties": {"a": {"type": "number"}}, "required": ["a", "z"]}}, "required": ["cor"]})
        self.assertEqual(e, {"type": "object", "required": ["cor"], "properties": {"cor": {"type": "string", "enum": ["azul"], "description": "a cor"}, "n": {"type": "integer"},
                             "op": {"type": "array", "items": {"type": "string", "enum": ["azul"]}}, "eu": {"type": "object"}, "x": {"type": "string"},
                             "o": {"type": "object", "properties": {"a": {"type": "number"}}, "required": ["a"]}}})
        self.assertIsNone(M.entrada_limpa({"properties": {"nome ruim!": {}}, "required": ["nome ruim!"]}), "sem como ser usada")
        self.assertEqual(M.entrada_limpa(None), {"type": "object", "properties": {}})

    def test_o_nome_e_o_que_muda(self):
        us = set()
        um = lambda n, **k: M.ferramenta({"name": n, **k}, us)
        self.assertEqual([um("GetLiveContext")["grava"], um("ha_list_x")["grava"], um("getaway_start")["grava"], um("get_or_not", annotations={"readOnlyHint": False})["grava"], um("run", annotations={"readOnlyHint": True})["grava"]],
                         [False, False, True, True, False])
        a, b = um("y" * 60), um("y" * 60)
        self.assertEqual((len(a["nome"]), b["nome"]), (38, "y" * 35 + "_2"))
        self.assertEqual([um(""), um("!!!"), M.ferramenta(3, us), um("z", inputSchema={"required": ["a b"]})], [None] * 4)
        f = lambda n, **k: dict(um(n), **k)
        for nome, args, sim in (("HassTurnOn", {"name": "Luz"}, False), ("HassTurnOn", {"name": "Portão da garagem"}, True), ("call_service", {"domain": "lock", "service": "unlock"}, True), ("call_service", {"domain": "light"}, False),
                                ("ha_restart", {}, True), ("deleteArea", None, True), ("set", {"q": "desliga o alarme"}, True)):
            self.assertEqual(M.perigosa(f(nome), args), sim, (nome, args))


class OCadastro(ComServidor):
    def test_o_endereco_e_o_token(self):
        self.assertEqual([M.limpar_url(u) for u in ("192.168.1.10:8123/mcp_server/sse", " https://exemplo.com/a?b=1#c ", "http://[::1]:9/mcp", "casa.local")],
                         ["http://192.168.1.10:8123/api/mcp", "https://exemplo.com/a?b=1", "http://[::1]:9/mcp", "http://casa.local/"])
        for ruim in ("", "ftp://x/y", "http://", "http://a b/", "http://x:99999/", "http://" + "a" * 1001):
            self.assertRaises(ValueError, M.limpar_url, ruim)
        self.recusa("campo Token", M.limpar_url, "http://ana:segredo@x/mcp")
        x = M.montar({"nome": "Home  Assistant", "url": "http://10.0.0.2/priv-abc/mcp", "token": "Bearer tok-inventado-9", "assunto": "a casa"}, [])
        self.assertEqual((x["id"], x["nome"], x["token"], x["todos"]), ("homeassistant", "Home Assistant", "tok-inventado-9", False))
        y = M.montar({"id": x["id"], "nome": "HA", "todos": True, "fora": ["a", 3]}, [x])
        self.assertEqual((y["id"], y["url"], y["token"], y["fora"]), (x["id"], x["url"], x["token"], ["a"]), "vazios, ficam como estavam")
        self.recusa("Cole o token de novo", M.montar, {"id": x["id"], "nome": "HA", "url": "http://10.0.0.3/mcp"}, [x])
        self.assertEqual(M.montar({"id": x["id"], "nome": "HA", "url": "http://10.0.0.2/outro"}, [x])["token"], x["token"])
        self.recusa("começar com https", M.montar, {"nome": "B", "url": "http://exemplo.com/mcp", "token": "abc"}, [])
        self.recusa("Já existe", M.montar, {"nome": "home assistant", "url": "http://x/"}, [x])
        self.recusa("não está mais", M.montar, {"id": "sumiu", "nome": "a"}, [x])
        self.recusa("Escreva o nome", M.montar, {"url": "http://x/"}, [])
        self.recusa("incompleto", M.montar, {"nome": "B", "url": "http://x/", "token": "a b"}, [])
        self.assertEqual([M.montar({"nome": n, "url": "http://x/"}, [x])["id"] for n in ("Casa", "HomeAssistant!", "é", "!!")], ["casa2", "homeassistant2", "emcp", "mcp"])
        self.recusa(f"até {M.QUANTOS}", M.montar, {"nome": "B", "url": "http://x/"}, [x] * M.QUANTOS)
        self.assertEqual(M.limpa([x, x, 3, {"id": "casa", "nome": "x", "url": "http://x"}, {"id": "bb", "nome": "x", "url": ""}, {"id": "cc", "nome": " ", "url": "http://x"}]), [x])
        self.assertEqual(M.limpa("x"), [])

    def test_a_casa(self):
        s, diz, cad = self.servidor(token="tok-inventado-777"), [], []
        m = M.Mcps(lambda: cad, lambda *a: diz.append(" ".join(map(str, a))), "1")
        cad.append(M.montar({"nome": "Casa Nova", "url": s.url, "token": "tok-inventado-777"}, cad))
        self.assertEqual((m.ferramentas(lambda: True), m.tela()[0]["lendo"]), ([], True), "antes de ler, nada")
        m.conferir()
        perguntou = []
        self.assertEqual(m.ferramentas(lambda: perguntou.append(1) or False), [], "de início, só quem administra")
        fs = m.ferramentas(lambda: True)
        self.assertEqual(([f["id"] for f in fs], perguntou, all(f["de_fora"] and f["app"]["mcp"] for f in fs)), (["casanova_hass_turn_on", "casanova_list_automations", "casanova_delete_automation"], [1], True))
        cad[0].update(todos=True, fora=["delete_automation"], direto=["HassTurnOn", "list_automations"])
        self.assertEqual([(f["original"], f.get("direto")) for f in m.ferramentas(None)], [("HassTurnOn", True), ("list_automations", None)])
        t = json.dumps(m.tela())
        self.assertNotIn("segredo-no-caminho", t)
        self.assertNotIn("tok-inventado", t)
        self.assertIn("••••-777", m.tela()[0]["token"])
        self.assertEqual(m.usar(fs[0], {"name": "Luz", "area": None}), ('{"ok": true, "name": "HassTurnOn", "arguments": {"name": "Luz"}}', False), "o vazio não vai")
        n = len(s.pedidos)
        m.conferir()
        self.assertEqual(len(s.pedidos), n, "lida há pouco, não pergunta de novo")
        s.token = "trocaram"
        with mock.patch.object(M, "DE_NOVO", 0), mock.patch.object(M, "DEPOIS_DO_ERRO", 0):
            m.conferir()
            m.conferir()
        self.assertEqual((diz, m.tela()[0]["erro"], len(m.ferramentas(None)), m.mudo("casanova_x"), m.mudo("outro_x")), ([f"MCP Casa Nova: {M.TOKEN_NAO}"], M.TOKEN_NAO, 2, f"Casa Nova: {M.TOKEN_NAO}", ""), "o erro uma vez, e a lista de antes vale")
        self.assertEqual(m.usar(fs[0], {}), (M.TOKEN_NAO, True))
        cad.clear()
        m.conferir()
        self.assertEqual((m.lidos, m.usar(fs[0], {})), ({}, ("O MCP Casa Nova não está mais ligado.", True)))


class NaConversa(ComServidor):
    """O ia.Agente com uma IA de mentira: o Sim, o que faz na hora e o que nunca faz."""

    def setUp(self):
        self.s, self.cad = self.servidor(), []
        self.cad.append(dict(M.montar({"nome": "Home Assistant", "url": self.s.url, "assunto": "automações da casa"}, []), todos=True))
        self.m = M.Mcps(lambda: self.cad, lambda *a: None, "1")
        self.m.conferir()
        self.f = FE.Ferramentas(apps.Apps("/nao-existe", lambda *a: None), lambda *a: None, mcps=self.m)

    def pergunta(self, texto, *respostas):
        self.pedidos, fila = [], list(respostas)

        def chamar(p, *a, **k):
            self.pedidos.append(p)
            return json.dumps(fila.pop(0))
        return ia.Agente(self.f, chamar, lambda *a: None).responder([{"papel": "eu", "texto": texto}], {"nome": "Ana"})

    def chama(self, f, resumo="", **args):
        return {"chamar": [{"ferramenta": f"homeassistant_{f}", "argumentos": args, "resumo": resumo}], "resposta": ""}

    def test_ler_mudar_e_o_que_quem_administra_liberou(self):
        self.assertTrue(self.f.tem())
        r = self.pergunta("quais automações eu tenho no Home Assistant?", self.chama("list_automations"), {"resposta": "Você tem uma."})
        self.assertEqual((r["resposta"], r["apps"], len(self.s.usos())), ("Você tem uma.", ["Home Assistant"], 1))
        self.assertIn("um serviço de fora do CorrerIA", self.pedidos[0])
        ligar = self.chama("hass_turn_on", "Ligar a luz da sala", name="Luz da sala")
        r = self.pergunta("liga a luz da sala", ligar)
        self.assertEqual((r["pendente"][0]["resumo"], len(self.s.usos())), ("Ligar a luz da sala", 1), "de início, espera o Sim")
        self.cad[0]["direto"] = ["HassTurnOn", "delete_automation"]
        r = self.pergunta("liga a luz da sala", ligar)
        self.assertEqual((r["resposta"], r["pendente"], len(self.s.usos())), ("Feito!\n- Ligar a luz da sala", [], 2))
        self.assertTrue(self.pergunta("abre o portão", self.chama("hass_turn_on", "Abrir o portão", name="Portão"))["pendente"], "abrir a casa espera")
        self.assertTrue(self.pergunta("apaga a automação 7", self.chama("delete_automation", "Apagar a automação 7", id="7"))["pendente"], "apagar espera")
        r = self.pergunta("vê as automações e liga a luz", self.chama("list_automations"), ligar)
        self.assertEqual((bool(r["pendente"]), len(self.s.usos())), (True, 3), "depois de ler algo de fora, tudo espera o Sim")

    def test_criar_nunca_vai_na_hora_e_as_ias_de_fora_nao_veem(self):
        self.s.ferr = [{"name": "criar_nota", "inputSchema": {"type": "object", "properties": {"texto": {"type": "string"}}}}]
        self.m.ler(self.cad[0])
        self.assertTrue(self.pergunta("adiciona a nota comprar pão", self.chama("criar_nota", texto="comprar pão"))["pendente"])
        so = FE.SoDaqui(self.f)
        self.assertEqual((so.todas(), so.achar("homeassistant_criar_nota"), "Home Assistant" in so.instrucoes(), "Home Assistant" in self.f.instrucoes()), ([], None, False, True))
        self.assertIs(so.apps, self.f.apps)
        self.assertEqual(apps.Apps.pontos(self.m.app(self.cad[0]), "o que tem no home assistant?"), apps.NOME_VALE)


class NoServidor(Base):
    def setUp(self):
        super().setUp()
        self.s = Servidor(token="tok-inventado-321")
        self.addCleanup(self.s.fechar)
        self.addCleanup(S._admin_de.clear)
        S._admin_de.clear()
        p = mock.patch.object(S.admin_only, "administra", return_value=True)
        p.start()
        self.addCleanup(p.stop)

    def post(self, rota, corpo):
        st, r = pedir_url(self.url + "/api/mcps/" + rota, "POST", corpo, self.CAB)
        return st, json.loads(r)

    def test_do_cadastro_ao_apagar(self):
        novo = {"nome": "Home Assistant", "url": self.s.url, "token": "errado-inventado"}
        self.assertEqual(self.post("salvar", novo), (400, {"erro": M.TOKEN_NAO}))
        self.assertEqual(S.ler_config()["mcps"], [], "o que não abre não é salvo")
        st, r = self.post("salvar", dict(novo, token="tok-inventado-321"))
        self.assertEqual((st, len(r["mcps"][0]["ferramentas"]), S.MCPS.acorda.is_set()), (200, 3, True))
        n = len(self.s.pedidos)
        self.assertEqual(self.post("salvar", {"id": "homeassistant", "nome": "HA", "todos": True})[1]["mcps"][0]["nome"], "HA")
        self.assertEqual(len(self.s.pedidos), n, "só o nome: não precisa conferir de novo")
        for corpo in (json.loads(pedir_url(self.url + "/api/estado", cab=self.CAB)[1]), json.loads(pedir_url(self.url + "/api/mcps", cab=self.CAB)[1])):
            self.assertNotIn("inventado-321", json.dumps(corpo))
            self.assertNotIn("segredo-no-caminho", json.dumps(corpo))
        self.assertEqual(self.post("ler", {"id": "homeassistant"})[1]["mcps"][0]["erro"], "")
        f = S.FERR.achar("homeassistant_hass_turn_on")
        self.assertEqual(S.executar([{"ferramenta": f["id"], "argumentos": {"name": "Luz"}, "resumo": "Ligar a luz"}], {"nome": "Ana"}, "CorrerIA"), ("Feito!\n- Ligar a luz", ["HA"]))
        self.assertIsNone(S.MCP.ferr.achar(f["id"]))
        self.assertNotIn(f["id"], S._leituras())
        self.assertEqual(self.post("apagar", {"id": "homeassistant"})[1]["mcps"], [])
        self.assertEqual(self.post("desfazer", {})[1]["mcps"][0]["nome"], "HA")
        self.assertEqual((self.post("desfazer", {})[0], self.post("outra", {})[0]), (400, 404))
        self.s.ferr = []
        self.assertEqual(self.post("salvar", dict(novo, nome="Vazio", token="tok-inventado-321"))[1]["erro"], "Esse MCP não tem nenhuma ferramenta.")

    def test_so_quem_administra(self):
        self.post("salvar", {"nome": "Home Assistant", "url": self.s.url, "token": "tok-inventado-321"})
        S._admin_de.clear()
        with mock.patch.object(S.admin_only, "administra", side_effect=lambda ws, u, dev=False: u == "u-ana") as conf:
            for rota in ("salvar", "apagar", "desfazer", "ler"):
                self.assertEqual(S.recusa_dados("/api/mcps/" + rota, "u-davi"), (403, "Só quem administra mexe nos outros MCPs."))
            self.assertIsNone(S.recusa_dados("/api/mcps/salvar", "u-ana"))
            conf.reset_mock()
            for login, ve in (("u-ana", 3), ("u-davi", 0), ("", 0), ("u-ana", 3)):
                with S.como_login(login):
                    self.assertEqual(len(S.FERR.de_fora()), ve, login)
            self.assertEqual(conf.call_count, 3, "a resposta vale um minuto")
        self.assertEqual(apps.quem_pede(), "")


class NaTela(Tela166):
    foto, cabe = CasaEmDia.foto, CasaEmDia.cabe

    def test_o_cartao_e_a_janela(self):
        s = Servidor(token="tok-inventado-321")
        self.addCleanup(s.fechar)
        self.abrir(largura=1440, altura=900)
        self.pg.evaluate("CORRERIA_TESTE.S.aba = 'mcp'")
        self.ir("opcoes")
        self.pg.wait_for_selector("#mcps .vazio >> text=Nenhum MCP.")
        self.pg.click('[data-a="mc-novo"]')
        self.pg.click('[data-a="mc-salvar"]')
        self.pg.wait_for_selector('#mc-nome[aria-invalid="true"]')
        self.pg.fill("#mc-nome", "Home Assistant")
        self.pg.fill("#mc-url", s.url)
        self.pg.fill("#mc-token", "errado-inventado")
        self.pg.click('[data-a="mc-todos"]')
        self.assertEqual((self.pg.input_value("#mc-url"), self.pg.input_value("#mc-token")), (s.url, "errado-inventado"), "a tela redesenhada guarda o que se escreveu")
        self.foto("197-novo-1440")
        self.pg.click('[data-a="mc-salvar"]')
        self.pg.wait_for_function("(t) => document.querySelector('#toast').textContent.includes(t)", arg=M.TOKEN_NAO)
        self.pg.click('#mc-c-token .dobra-campo')
        self.assertNotIn("errado-inventado", self.pg.inner_text("#janela"), "o token não aparece no título do campo fechado")
        self.pg.click('#mc-c-token .dobra-campo')
        self.pg.fill("#mc-token", "tok-inventado-321")
        self.pg.click('[data-a="mc-salvar"]')
        self.pg.wait_for_selector("#mc-nome", state="detached")
        linha = '#mcps li[data-mcp="homeassistant"]'
        self.assertIn("3 ferramentas · a casa toda usa", self.pg.inner_text(linha))
        self.pg.click(f'{linha} [data-a="mc-editar"]')
        self.assertEqual((self.pg.input_value("#mc-url"), self.pg.input_value("#mc-token")), ("", ""))
        self.assertIn("••••-321", self.pg.get_attribute("#mc-token", "placeholder"))
        self.assertEqual(self.pg.locator("#mc-direto .chip").all_inner_texts(), ["Ligar"], "a que apaga e a que lê não entram")
        self.pg.click('#mc-direto [data-v="HassTurnOn"]')
        self.pg.click('#mc-ferr [data-v="delete_automation"]')
        for largura, tema in ((1440, "dark"), (390, "light"), (320, "dark")):
            self.pg.set_viewport_size({"width": largura, "height": 900})
            self.pg.emulate_media(color_scheme=tema)
            self.pg.wait_for_timeout(150)
            self.cabe()
            self.foto(f"197-editar-{largura}")
        self.pg.click('#janela [data-a="janela-fechar"]')
        self.pg.click('[data-a="sair-salvar"]')
        self.pg.wait_for_selector("#mc-nome", state="detached")
        self.assertEqual((S.ler_config()["mcps"][0]["direto"], S.ler_config()["mcps"][0]["fora"]), (["HassTurnOn"], ["delete_automation"]))
        self.assertIn("2 ferramentas", self.pg.inner_text(linha))
        self.assertEqual(self.pg.evaluate("() => Math.round(document.querySelector('#mcps .dados-acoes').getBoundingClientRect().top - document.querySelector('#mcps .zips').getBoundingClientRect().bottom)"), 18)
        self.foto("197-cartao-320")
        s.token = "trocaram"
        self.pg.evaluate("fetch('api/mcps/ler', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: 'homeassistant' }) }).then(() => 1)")
        self.pg.click('[data-a="aba"][data-v="dados"]')
        self.pg.click('[data-a="aba"][data-v="mcp"]')  # a aba lê de novo
        self.pg.wait_for_function("([l, t]) => document.querySelector(l).innerText.includes(t)", arg=[linha, M.TOKEN_NAO])
        s.token = "tok-inventado-321"
        self.pg.click(f'{linha} [data-a="mc-ler"]')
        self.pg.wait_for_function("(l) => document.querySelector(l).innerText.includes('2 ferramentas')", arg=linha)
        self.pg.click(f'{linha} [data-a="mc-editar"]')
        self.pg.click('[data-a="mc-apagar"]')
        self.pg.wait_for_selector("#mcps .vazio >> text=Nenhum MCP.")
        self.pg.click("#toast button")
        self.pg.wait_for_selector(linha)


del Base, Tela166, CasaEmDia

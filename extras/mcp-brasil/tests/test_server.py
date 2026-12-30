"""O servidor com o mcp-brasil de verdade e sem internet: o que ele oferece, para onde fala e o que devolve quando o serviço falha.

Pede os pacotes do requirements.txt (o README diz como)."""
import ast
import asyncio
import importlib
import json
import os
import signal
import sys
import tempfile
import time
import unittest
import unittest.mock as mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import outbound  # noqa: E402
import server  # noqa: E402  (troca o httpx.AsyncClient)
import httpx  # noqa: E402
import run  # noqa: E402

LOG = []


def ask(app, method, params=None, client="127.0.0.1", headers=None):
    """Um pedido MCP ao programa inteiro, sem abrir porta."""
    async def go():
        transport = httpx.ASGITransport(app=app, client=(client, 1))
        async with app.router.lifespan_context(app), PLAIN(transport=transport, base_url="http://mcp-brasil:8099") as http:
            return await http.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}, headers={"Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-11-25", **(headers or {})})
    return asyncio.run(go())


PLAIN = outbound.Client.__mro__[1]  # o httpx.AsyncClient de antes da troca


class WithService(unittest.TestCase):
    """Os serviços de fora são de mentira: reply(pedido) → httpx.Response."""

    def setUp(self):
        LOG.clear()
        self.app, self.seen, self.reply = server.load(lambda *w: LOG.append(" ".join(map(str, w))), "127.0.0.0/8"), [], lambda request: httpx.Response(200, json={})
        test = self

        async def answer(transport, request):
            test.seen.append(request)
            reply = test.reply(request)
            return await reply if asyncio.iscoroutine(reply) else reply
        for p in (mock.patch.object(httpx.AsyncHTTPTransport, "handle_async_request", answer), mock.patch("mcp_brasil._shared.http_client.HTTP_BACKOFF_BASE", 0)):
            p.start()
            self.addCleanup(p.stop)

    def call(self, name, **arguments):
        result = ask(self.app, "tools/call", {"name": name, "arguments": arguments}).json()["result"]
        return "\n".join(c["text"] for c in result["content"]), bool(result.get("isError"))


class TheTwoEras(WithService):
    def test_the_same_tools_with_and_without_a_session(self):
        """O CorrerIA pergunta primeiro na versão sem sessão do MCP (server/discover) e segue nela: o que ele lê e chama aqui tem de ser o mesmo."""
        version = "2026-07-28"
        meta = {"io.modelcontextprotocol/protocolVersion": version, "io.modelcontextprotocol/clientCapabilities": {}}

        def modern(method, params=None, name=None):
            headers = {"MCP-Protocol-Version": version, "Mcp-Method": method, **({"Mcp-Name": name} if name else {})}
            return ask(self.app, method, {**(params or {}), "_meta": meta}, headers=headers).json()
        self.assertIn(version, modern("server/discover")["result"]["supportedVersions"])
        before = [t["name"] for t in ask(self.app, "tools/list").json()["result"]["tools"]]
        self.assertEqual([t["name"] for t in modern("tools/list")["result"]["tools"]], before)
        refused = modern("tools/call", {"name": "listar_features", "arguments": {}}, "listar_features")
        self.assertTrue("error" in refused or refused["result"].get("isError"), "a que o catálogo não oferece continua recusada")


class TheTools(WithService):
    def test_only_what_the_catalog_offers_and_all_of_it_reads(self):
        tools = ask(self.app, "tools/list").json()["result"]["tools"]
        self.assertEqual({t["name"] for t in tools}, {f"{part}_{name}" for part, names in catalog.OFFERED.items() for name in names})
        for t in tools:
            self.assertEqual((t["annotations"]["readOnlyHint"], t["annotations"]["destructiveHint"]), (True, False), t["name"])
            self.assertTrue(t["title"] and t["description"], t["name"])
        self.assertLess(len(json.dumps(tools, ensure_ascii=False)), 45000, "tudo isto vai para a IA em cada pergunta do assunto")
        for name in ("listar_features", "recomendar_tools", "planejar_consulta", "executar_lote", "anvisa_buscar_medicamento", "brasilapi_buscar_veiculos_fipe"):
            self.assertTrue(self.call(name)[1], name)
        self.assertEqual(self.seen, [])

    def test_a_new_tool_of_the_project_needs_a_reader(self):
        for part in [*catalog.OFFERED, *catalog.PARTS_LEFT_OUT]:
            there = {t.name for t in asyncio.run(importlib.import_module(f"mcp_brasil.data.{part}.server").mcp.list_tools())}
            if part in catalog.OFFERED:
                listed = [*catalog.OFFERED[part], *catalog.TOOLS_LEFT_OUT.get(part, {})]
                self.assertEqual(sorted(listed), sorted(there), f"{part}: leia a ferramenta e ponha numa das listas do catalog.py")

    def test_the_code_of_the_parts_only_asks(self):
        """O código das partes oferecidas não grava, não roda programa e não lê o ambiente; e só o Diário Oficial pergunta por POST (a busca é um formulário)."""
        builtin = {"open", "exec", "eval", "compile", "__import__"}
        methods = {"open", "write", "write_text", "write_bytes", "unlink", "rmtree", "system", "popen", "Popen", "run", "put", "delete", "patch", "getenv"}
        posts = set()
        for part in catalog.OFFERED:
            for file in Path(importlib.import_module(f"mcp_brasil.data.{part}").__file__).parent.glob("*.py"):
                for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
                    plain, name = (getattr(node.func, "id", ""), getattr(node.func, "attr", "")) if isinstance(node, ast.Call) else ("", "")
                    zip_member = part == "inpe" and name == "open"  # abre o arquivo de dentro de um ZIP baixado, na memória
                    self.assertFalse(plain in builtin or name in methods and not zip_member, f"{file.name} de {part}: {plain or name}")
                    if "post" in (plain, name) or plain == "http_post" or (isinstance(node, ast.Constant) and node.value == "POST"):
                        posts.add(part)
                    if isinstance(node, (ast.Import, ast.ImportFrom)):
                        names = {a.name.split(".")[0] for a in node.names} if isinstance(node, ast.Import) else {(node.module or "").split(".")[0]}
                        self.assertEqual(names & {"os", "subprocess", "shutil", "socket", "pickle", "ctypes", "tempfile", "sqlite3", "duckdb", "anthropic"}, set(), f"{file.name} de {part}")
        self.assertEqual(posts, {"diario_oficial"})


class TheWayOut(WithService):
    def test_answers_with_the_source(self):
        self.reply = lambda r: httpx.Response(200, json={"cep": "70150900", "state": "DF", "city": "Brasília", "neighborhood": "Zona Cívico-Administrativa", "street": "Praça dos Três Poderes"})
        text, bad = self.call("brasilapi_consultar_cep", cep="70150-900")
        self.assertEqual((bad, "Praça dos Três Poderes" in text, text.split("\n")[-1]), (False, True, "Fonte: BrasilAPI, https://brasilapi.com.br"))
        self.assertEqual([r.url.host for r in self.seen], ["brasilapi.com.br"])
        self.assertRegex(" ".join(LOG), r"^brasilapi_consultar_cep: \d+\.\d s$", "o CEP não vai para o registro")

    def test_never_leaves_the_list(self):
        for location in ("https://exemplo.com/x", "http://brasilapi.com.br/x", "https://192.168.1.10/x", "https://brasilapi.com.br:8443/x"):
            self.seen.clear()
            self.reply = lambda r, to=location: httpx.Response(302, headers={"Location": to})
            self.assertEqual(self.call("brasilapi_consultar_cep", cep="70150900"), (server.AWAY, True), location)
            self.assertEqual({str(r.url.copy_with(path="/", query=None)) for r in self.seen}, {"https://brasilapi.com.br/"}, location)

    def test_a_reply_that_grows(self):
        self.reply = lambda r: httpx.Response(200, content=b"x" * 5000)
        with mock.patch.object(outbound, "MAX_BYTES", 4000):
            self.assertEqual(self.call("inpe_buscar_focos_queimadas", estado="MT"), (server.TOO_BIG, True))

    def test_when_the_service_fails(self):
        blocked = "<!DOCTYPE html><title>Bloqueado · IP 203.0.113.7</title>"
        for status, says in ((403, server.AWAY), (404, server.NOT_FOUND), (400, server.NOT_FOUND), (500, server.AWAY), (429, server.AWAY)):
            self.reply = lambda r, s=status: httpx.Response(s, headers={"Content-Type": "text/html"}, text=blocked)
            self.assertEqual(self.call("brasilapi_consultar_cnpj", cnpj="00000000000191"), (says, True), status)
        self.reply = lambda r: httpx.Response(200, headers={"Content-Type": "text/html"}, text=blocked)
        for name, arguments in (("brasilapi_consultar_cnpj", {"cnpj": "00000000000191"}), ("saude_buscar_por_tipo", {"codigo_tipo": "73"}), ("bacen_indicadores_atuais", {})):
            text = self.call(name, **arguments)[0]
            for leak in ("203.0.113.7", "<", "https://api", "https://apidados", "00000000000191"):
                self.assertNotIn(leak, text, name)
        self.assertNotIn("00000000000191", " ".join(LOG))

    def test_too_slow(self):
        async def slow():
            await asyncio.sleep(5)
        self.reply = lambda r: slow()
        start = time.monotonic()
        with mock.patch.object(server, "MAX_SECONDS", 0.2):
            self.assertEqual(self.call("brasilapi_consultar_ddd", ddd="13"), (server.SLOW, True))
        self.assertLess(time.monotonic() - start, 4)

    def test_the_wrong_question_says_what_is_missing(self):
        text, bad = self.call("brasilapi_consultar_cotacao", moeda="USD")
        self.assertTrue(bad and text.startswith("O pedido não vale") and "data" in text, text)
        self.assertEqual(self.seen, [])

    def test_a_long_answer_is_cut(self):
        self.reply = lambda r: httpx.Response(200, json={"state": "SP", "cities": [f"CIDADE {n}" for n in range(40)]})
        with mock.patch.object(server, "MAX_TEXT", 50):
            text = self.call("brasilapi_consultar_ddd", ddd="13")[0]
        self.assertEqual((text.index(server.CUT), text.split("\n")[-1]), (50, "Fonte: BrasilAPI, https://brasilapi.com.br"))


class TheFixes(WithService):
    def test_the_city_code_of_the_health_ministry(self):
        self.reply = lambda r: httpx.Response(200, json={"estabelecimentos": []})
        self.call("saude_buscar_por_tipo", codigo_tipo="73", codigo_municipio="3548500")
        self.assertEqual(self.seen[0].url.params["codigo_municipio"], "354850")


class TurningOff(unittest.TestCase):
    def test_leaves_nothing_behind(self):
        """O docker stop manda o SIGTERM, que o uvicorn repassa no fim: o arquivo some, e o CorrerIA deixa de oferecer."""
        there = []

        def serve(app, host, port):
            there.append((json.loads(file.read_text(encoding="utf-8"))["url"], host, port))
            signal.raise_signal(signal.SIGTERM)
        before = signal.getsignal(signal.SIGTERM)
        self.addCleanup(signal.signal, signal.SIGTERM, before)
        with tempfile.TemporaryDirectory() as share, mock.patch.dict(os.environ, {"EXTRA_SHARE": share, "EXTRA_DEV": "1", "EXTRA_PORT": "8123"}), \
             mock.patch.object(server, "load"), mock.patch.object(server, "serve", serve), mock.patch.object(run, "log"):
            file = Path(share) / "mcp_brasil" / "integracao.json"
            with self.assertRaises(SystemExit) as e:
                run.main()
            self.assertEqual((there, e.exception.code, file.exists()), ([("http://127.0.0.1:8123", "127.0.0.1", 8123)], 0, False))


class WhoAsks(WithService):
    def test_only_the_network_of_the_modules(self):
        app = server.load(lambda *w: None, "172.30.32.0/23")
        for client, status in (("172.30.33.9", 200), ("172.30.32.2", 200), ("::ffff:172.30.33.9", 200), ("127.0.0.1", 403), ("192.168.1.20", 403), ("172.17.0.1", 403), ("", 403)):
            self.assertEqual(ask(app, "tools/list", client=client).status_code, status, client)


if __name__ == "__main__":
    unittest.main()

"""mcp.py: o protocolo MCP (JSON-RPC 2.0 pelo POST /mcp): initialize, ping, tools/list e tools/call com as ferramentas
dos apps (de mentira: FakeApp), notificações, listas de pedidos e erros; e a era sem sessão, com a versão em cada pedido."""
import json
import unittest
from email.message import Message
from types import SimpleNamespace

from tests.base import FakeApp, temp_folder, free_port
from integrations import apps as A
from ai import tools_correria as F
from ai import mcp as M
from integrations import mcp_protocol as P

WHO = {"pessoa": {"id": "person.ana", "nome": "Ana"}, "cliente": "Claude"}


def rpc(method, params=None, mid=1):
    m = {"jsonrpc": "2.0", "method": method, **({"params": params} if params is not None else {})}
    if mid is not None:
        m["id"] = mid
    return m


class TestMcp(unittest.TestCase):
    def setUp(self):
        self.share = temp_folder(self)
        self.app = FakeApp("GerencIA")
        self.addCleanup(self.app.close)
        self.app.publish(self.share, "gerencia")
        self.written = []
        self.s = M.Server(F.Tools(A.Apps(self.share, print, cache=0), print), "0.4.0", "Base.",
                            on_write=lambda *a: self.written.append(a))

    def test_initialize(self):
        r = self.s.handle(rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "claude-ai"}}), WHO)
        res = r["result"]
        self.assertEqual((r["id"], res["protocolVersion"], res["serverInfo"]["name"], res["serverInfo"]["version"]), (1, "2025-06-18", "correria", "0.4.0"))
        self.assertEqual(res["capabilities"], {"tools": {"listChanged": False}})
        self.assertIn("Base.", res["instructions"])
        self.assertIn("- GerencIA (um assunto): GerencIA: dicas.", res["instructions"])
        r = self.s.handle(rpc("initialize", {"protocolVersion": "2099-01-01"}), WHO)
        self.assertEqual(r["result"]["protocolVersion"], "2025-06-18", "versão desconhecida: a nossa")
        self.assertEqual(self.s.handle(rpc("initialize", {"protocolVersion": "2025-03-26"}), WHO)["result"]["protocolVersion"], "2025-03-26")

    def test_lista(self):
        tools = self.s.handle(rpc("tools/list"), WHO)["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["gerencia_resumo", "gerencia_lancar", "gerencia_apagar"])
        t = tools[1]
        self.assertEqual((t["title"], t["description"]), ("Lançar gasto (GerencIA)", "GerencIA: Lança um gasto."))
        self.assertEqual(t["inputSchema"]["required"], ["descricao", "valor"])
        self.assertEqual({k: tools[0]["annotations"][k] for k in ("readOnlyHint", "destructiveHint")}, {"readOnlyHint": True, "destructiveHint": False})
        self.assertEqual({k: tools[2]["annotations"][k] for k in ("readOnlyHint", "destructiveHint")}, {"readOnlyHint": False, "destructiveHint": True})

    def test_chamar(self):
        r = self.s.handle(rpc("tools/call", {"name": "gerencia_resumo", "arguments": {}}), WHO)["result"]
        self.assertEqual(r, {"content": [{"type": "text", "text": "Hoje no GerencIA: 3 contas, R$ 120,00."}], "isError": False})
        self.assertEqual(self.written, [], "ler não vai para o registro")
        r = self.s.handle(rpc("tools/call", {"name": "gerencia_lancar", "arguments": {"descricao": "Feira", "valor": 12}}), WHO)["result"]
        self.assertFalse(r["isError"])
        self.assertEqual(self.app.done[-1]["pessoa"], {"id": "person.ana", "nome": "Ana"}, "quem aprovou a conexão")
        self.assertEqual(self.app.done[-1]["cliente"], "Claude")
        self.assertEqual(len(self.written), 1)
        r = self.s.handle(rpc("tools/call", {"name": "gerencia_lancar", "arguments": {"descricao": "Feira"}}), WHO)["result"]
        self.assertEqual(r, {"content": [{"type": "text", "text": "Falta o valor."}], "isError": True}, "a IA vê o erro e tenta de novo")
        r = self.s.handle(rpc("tools/call", {"name": "gerencia_sacar"}), WHO)
        self.assertEqual(r["error"]["code"], -32602)
        r = self.s.handle(rpc("tools/call", {"name": "gerencia_resumo", "arguments": [1]}), WHO)
        self.assertEqual(r["error"]["code"], -32602)

    def test_o_app_que_nao_respondeu(self):
        """Com o app fechado há mais de um minuto, a ferramenta dele não está na lista: a IA lia «Ferramenta desconhecida» e dizia que não existe.
        Agora ela sabe qual app não respondeu; voltando, a chamada seguinte já funciona."""
        call_fn = lambda name: self.s.handle(rpc("tools/call", {"name": name, "arguments": {}}), WHO)  # noqa: E731
        is_online = self.app.url
        self.app.url = f"http://127.0.0.1:{free_port()}"
        self.app.publish(self.share, "gerencia")
        says = {"content": [{"type": "text", "text": "O GerencIA não respondeu agora."}], "isError": True}
        self.assertEqual(call_fn("gerencia_resumo")["result"], says)
        self.assertEqual(self.written, [])
        self.assertEqual(call_fn("odisseia_adicionar")["error"]["code"], -32602, "um app que não está ligado")
        self.app.url = is_online
        self.app.publish(self.share, "gerencia")
        self.assertFalse(call_fn("gerencia_resumo")["result"]["isError"])
        self.assertEqual(call_fn("gerencia_sacar")["error"]["message"], "Ferramenta desconhecida: gerencia_sacar.", "o app está no ar: ela não existe mesmo")

    def test_o_que_espera_o_sim_nao_e_feito_por_aqui(self):
        # A ferramenta nem é chamada, a IA recebe o que dizer e o registro guarda o pedido
        spoken_list = []
        self.s.awaits_yes = lambda f, a: spoken_list.append((f["id"], a)) or a.get("descricao") == "Portão"
        r = self.s.handle(rpc("tools/call", {"name": "gerencia_lancar", "arguments": {"descricao": "Portão", "valor": 1}}), WHO)["result"]
        self.assertEqual(r, {"content": [{"type": "text", "text": M.CONVERSATION_ONLY}], "isError": True})
        self.assertIn("Peça na Conversa do CorrerIA.", M.CONVERSATION_ONLY)
        self.assertEqual(self.app.done, [], "não chegou ao app")
        _who, f, args, text, error = self.written[-1]
        self.assertEqual((f["id"], args["descricao"], text, error), ("gerencia_lancar", "Portão", M.CONVERSATION_ONLY, True))
        self.assertFalse(self.s.handle(rpc("tools/call", {"name": "gerencia_lancar", "arguments": {"descricao": "Feira", "valor": 1}}), WHO)["result"]["isError"])
        self.assertEqual((spoken_list[-1], len(self.app.done)), (("gerencia_lancar", {"descricao": "Feira", "valor": 1}), 1))

    def test_notificacoes_ping_e_desconhecidos(self):
        self.assertIsNone(self.s.handle(rpc("notifications/initialized", mid=None), WHO))
        self.assertEqual(self.s.handle(rpc("ping", mid="a"), WHO), {"jsonrpc": "2.0", "id": "a", "result": {}})
        self.assertEqual(self.s.handle(rpc("sampling/x"), WHO)["error"]["code"], -32601)
        self.assertEqual(self.s.handle(rpc("prompts/list"), WHO)["result"], {"prompts": []})
        self.assertEqual(self.s.handle({"id": 3, "method": "ping"}, WHO)["error"]["code"], -32600)
        self.assertIsNone(self.s.handle({"jsonrpc": "2.0", "id": 9, "result": {}}, WHO), "resposta do cliente: ignora")

    def test_http(self):
        self.assertEqual(self.s.http(b"{x", WHO)[0], 400)
        self.assertEqual(self.s.http(json.dumps(rpc("notifications/initialized", mid=None)).encode(), WHO), (202, None))
        st, r = self.s.http(json.dumps([rpc("ping", mid=1), rpc("notifications/initialized", mid=None), rpc("tools/list", mid=2)]).encode(), WHO)
        self.assertEqual((st, [x["id"] for x in r]), (200, [1, 2]))
        self.assertEqual(self.s.http(b"[]", WHO)[0], 400)

    # ---- a era sem sessão
    def ask(self, method, params=None, mid=1, version=P.MODERN[0], who=None, abilities=None, **headers):
        """Um pedido da era nova: headers troca um cabeçalho (None tira)."""
        params = {**(params or {}), "_meta": {P.VERSION: version, P.CAPABILITIES: abilities or {}}}
        name = params.get(P.NAMED_BY.get(method, ""))
        sent = {P.VERSION_HEADER: version, P.METHOD_HEADER: method, **({P.NAME_HEADER: P.encode_header(name)} if name else {}), **{k.replace("_", "-"): v for k, v in headers.items()}}
        return self.s.http(json.dumps(rpc(method, params, mid)).encode(), who or WHO, {k: v for k, v in sent.items() if v is not None})

    def test_each_request_says_its_version(self):
        st, r = self.ask("server/discover")
        found = r["result"]
        self.assertEqual((st, r["id"], found["supportedVersions"], found["capabilities"], found["resultType"], found["cacheScope"]), (200, 1, [*P.MODERN, *P.LEGACY], {"tools": {"listChanged": False}}, "complete", "private"))
        self.assertEqual((found["ttlMs"], found["_meta"][P.SERVER]["version"]), (M.FRESH_MS, "0.4.0"))
        self.assertIn("Base.", found["instructions"])
        old = self.s.handle(rpc("tools/list"), WHO)["result"]
        self.assertEqual((self.ask("tools/list")[1]["result"]["tools"], sorted(old)), (old["tools"], ["tools"]), "as mesmas ferramentas, e a era antiga sem nada a mais")
        st, r = self.ask("tools/call", {"name": "gerencia_resumo", "arguments": {}})
        self.assertEqual((st, r["result"]["resultType"], r["result"]["isError"], "ttlMs" in r["result"]), (200, "complete", False, False))
        self.assertEqual(self.ask("notifications/x", mid=None), (202, None))

    def test_what_does_not_match_the_headers_is_refused(self):
        call = {"name": "gerencia_resumo", "arguments": {}}
        for why, (st, r), status, code in (
                ("sem a versão", self.ask("tools/list", MCP_Protocol_Version=None), 400, P.HEADER_MISMATCH), ("outra versão", self.ask("tools/list", MCP_Protocol_Version=P.LEGACY[0]), 400, P.HEADER_MISMATCH),
                ("outro método", self.ask("tools/list", Mcp_Method="tools/call"), 400, P.HEADER_MISMATCH), ("outro nome", self.ask("tools/call", call, Mcp_Name="gerencia_lancar"), 400, P.HEADER_MISMATCH),
                ("sem o nome", self.ask("tools/call", call, Mcp_Name=None), 400, P.HEADER_MISMATCH), ("Base64 estragado", self.ask("tools/call", call, Mcp_Name="=?base64?%?="), 400, P.HEADER_MISMATCH),
                ("versão do futuro", self.ask("tools/list", version="2099-01-01"), 400, P.UNSUPPORTED_VERSION), ("initialize", self.ask("initialize"), 404, -32601), ("ping", self.ask("ping"), 404, -32601),
                ("ferramenta que não há", self.ask("tools/call", {"name": "não_há"}), 200, -32602), ("recurso que não há", self.ask("resources/read", {"uri": "ui://nada"}), 200, -32602),
                ("sem dizer o nome", self.ask("tools/call", {"arguments": {}}), 400, -32602), ("id que não vale", self.ask("tools/list", mid=True), 400, -32600)):
            with self.subTest(why):
                self.assertEqual((st, r["error"]["code"]), (status, code))
        self.assertEqual(self.ask("tools/list", version="2099-01-01")[1]["error"]["data"], {"supported": [*P.MODERN, *P.LEGACY], "requested": "2099-01-01"})
        self.assertNotIn("id", self.ask("tools/list", mid=1.5)[1])
        modern = {P.VERSION_HEADER: P.MODERN[0], P.METHOD_HEADER: "tools/list"}
        self.assertEqual(self.s.http(json.dumps(rpc("tools/list")).encode(), WHO, modern)[1]["error"]["code"], -32602, "o cabeçalho diz a versão nova, e o pedido não")
        self.assertEqual(self.s.http(json.dumps(rpc("tools/list", {"_meta": {P.VERSION: P.MODERN[0]}})).encode(), WHO, modern)[0], 400, "falta o que a IA sabe fazer")
        self.assertEqual(self.s.http(json.dumps([rpc("tools/list")]).encode(), WHO, modern)[0], 400, "a lista de pedidos é da era antiga")
        self.assertEqual(self.s.http(json.dumps(rpc("initialize", {"protocolVersion": P.LEGACY[0]})).encode(), WHO, modern)[1]["result"]["protocolVersion"], P.LEGACY[0], "o initialize abre a era antiga")
        self.assertEqual(self.s.http(json.dumps(rpc("ping")).encode(), WHO, {P.VERSION_HEADER: P.LEGACY[0]})[0], 200)
        two = Message()
        for value in ("tools/list", "tools/call"):
            two[P.METHOD_HEADER] = value
        two[P.VERSION_HEADER] = P.MODERN[0]
        body = json.dumps(rpc("tools/list", {"_meta": {P.VERSION: P.MODERN[0], P.CAPABILITIES: {}}})).encode()
        self.assertEqual(self.s.http(body, WHO, two)[1]["error"]["code"], P.HEADER_MISMATCH, "o mesmo cabeçalho duas vezes")

    def test_the_read_only_connection_and_the_screens(self):
        only = {**WHO, "so_ver": True}
        self.assertNotIn("gerencia_lancar", [t["name"] for t in self.ask("tools/list", who=only)[1]["result"]["tools"]])
        self.assertIn(M.VIEW_INSTRUCTIONS_ONLY, self.ask("server/discover", who=only)[1]["result"]["instructions"])
        self.s.screen_list = SimpleNamespace(names=(), address="ui://x", shows=lambda abilities: bool(abilities.get("extensions")), is_valid=lambda who: who.get("shows"), item_list=list, features=list)
        self.assertEqual([self.ask("server/discover", abilities=a)[1]["result"]["capabilities"].get("resources") for a in ({"extensions": {"x": {}}}, {})], [{}, None], "vale o que este pedido disse, e não o de antes")

    def test_who_asks_to_be_told_of_changes(self):
        st, text = self.ask("subscriptions/listen", {"notifications": {"toolsListChanged": True}}, mid="a1")
        said = [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]
        self.assertEqual((st, said[0]["method"], said[0]["params"]["notifications"], said[0]["params"]["_meta"][P.SUBSCRIPTION]), (200, "notifications/subscriptions/acknowledged", {}, "a1"))
        self.assertEqual((said[1]["id"], said[1]["result"]["resultType"], said[1]["result"]["_meta"][P.SUBSCRIPTION]), ("a1", "complete", "a1"))


FIELDS = {"nome": {"type": "string"}, "valor": {"type": "number"}, "parcelas": {"type": "integer"}, "pago": {"type": "boolean"},
          "comodos": {"type": "array", "items": {"type": "string"}}, "tipo": {"type": "string", "enum": ["despesa", "receita"]},
          "quando": {"type": "string", "enum": ["dia", "fim_de_semana"]}, "livre": {"type": "object"},
          "itens": {"type": "array", "items": {"type": "object", "properties": {"nome": {"type": "string"}, "valor": {"type": "number"}}, "additionalProperties": False}}}


class TestCheck(unittest.TestCase):
    """Os argumentos que uma IA de fora manda: o que só tem um jeito de ler chega certo ao app, o que não serve volta com o que mandar (dava erro
    500) e o que era ignorado calado é dito. O que os apps já aceitavam continua a passar."""

    def setUp(self):
        share = temp_folder(self)
        input_data = {"type": "object", "properties": FIELDS, "additionalProperties": False}
        self.app = FakeApp("GerencIA", [{"nome": "editar_tarefa", "titulo": "Editar", "descricao": "Edita.", "entrada": input_data, "grava": True, "apaga": False},
                                         {"nome": "resumo", "titulo": "Resumo", "descricao": "O que tem.", "entrada": input_data, "grava": False, "apaga": False}])
        self.addCleanup(self.app.close)
        self.app.publish(share, "gerencia")
        self.of_home, self.written = [], []
        home = SimpleNamespace(use=lambda name, args, person: self.of_home.append((name, args)) or f"Feito: {name}.")
        tool_def = F.Tools(A.Apps(share, print, cache=0), print, home=lambda: home)
        self.s = M.Server(tool_def, "1.170.1", "Base.", on_write=lambda *a: self.written.append(a))

    def call_fn(self, name, args):
        r = self.s.handle(rpc("tools/call", {"name": name, "arguments": args}), WHO)["result"]
        return r["content"][0]["text"], r["isError"]

    def test_o_que_so_tem_um_jeito_de_ler(self):
        for field, came, goes in (("pago", "false", False), ("pago", "TRUE", True), ("pago", "não", False), ("pago", 1, True), ("pago", "yes", True), ("pago", "No", False),
                                 ("parcelas", "3", 3), ("parcelas", 3.0, 3),
                                 ("valor", "12,50", 12.5), ("valor", " 12.5 ", 12.5), ("nome", ["Ana", "Beto"], "Ana, Beto"), ("tipo", "Despesa", "despesa"),
                                 ("quando", "fim de semana", "fim_de_semana"), ("itens", [{"nome": "Arroz", "valor": "3"}], [{"nome": "Arroz", "valor": 3}])):
            with self.subTest(field, veio=came):
                self.assertEqual(self.call_fn("gerencia_editar_tarefa", {field: came}), ("Tarefa mudada.", False))
                arrived = self.app.done[-1]["argumentos"][field]
                self.assertEqual((arrived, type(arrived)), (goes, type(goes)))

    def test_o_que_os_apps_ja_aceitavam_vai_como_veio(self):
        for field, v in (("valor", "R$ 1.234,56"), ("valor", "1.234"), ("valor", -5), ("nome", 7), ("nome", ""), ("nome", None), ("pago", None), ("parcelas", ""),
                         ("comodos", "Sala; Cozinha"), ("itens", ["Arroz"]), ("tipo", ""), ("livre", {"a": 1}), ("inventado", {"a": 1})):
            with self.subTest(field, v=v):
                self.assertEqual(self.call_fn("gerencia_editar_tarefa", {field: v}), ("Tarefa mudada.", False))
                self.assertEqual(self.app.done[-1]["argumentos"], {field: v}, "o campo que não existe, o app recusa com a frase dele")

    def test_o_que_nao_serve_volta_com_o_que_mandar(self):
        for args, says in (({"nome": {"a": 1}}, "nome tem de ser um texto"), ({"nome": [{"a": 1}]}, "nome tem de ser um texto"),
                          ({"valor": "doze"}, "valor tem de ser um número"), ({"valor": True}, "valor tem de ser um número"),
                          ({"parcelas": "3x"}, "parcelas tem de ser um número inteiro"), ({"pago": "talvez"}, "pago tem de ser true ou false"),
                          ({"comodos": {"a": 1}}, "comodos tem de ser uma lista"), ({"itens": 5}, "itens tem de ser uma lista"),
                          ({"itens": [{"nome": {"a": 1}}, 5]}, "itens[1].nome tem de ser um texto; itens[2] tem de ser um objeto")):
            with self.subTest(args=args):
                self.assertEqual(self.call_fn("gerencia_editar_tarefa", args), (f"Não fiz: {says}.", True))
        self.assertEqual((self.app.done, self.written), ([], []), "nem chegou ao app, nem foi para as Últimas mudanças")

    def test_a_opcao_que_nao_existe_e_dita(self):
        """O app aceita mais do que declara em alguns campos e ignora calado em outros: a resposta dele vem, com o aviso na frente."""
        self.assertEqual(self.call_fn("gerencia_resumo", {"tipo": "gasto"}),
                         ("Atenção: tipo não tem a opção «gasto» (tem: despesa, receita). Se a resposta não levou isso em conta, chame de novo com o que vale."
                          "\n\nHoje no GerencIA: 3 contas, R$ 120,00.", False))
        text, error = self.call_fn("gerencia_editar_tarefa", {"tipo": "gasto"})
        self.assertEqual((text, error), ("Atenção: tipo não tem a opção «gasto» (tem: despesa, receita). Já foi feito assim: se ficou errado, corrija o que "
                                         "foi feito, sem fazer outro.\n\nTarefa mudada.", False), "numa que muda, chamar de novo faria duas")
        self.assertEqual([c["argumentos"] for c in self.app.done], [{"tipo": "gasto"}] * 2)
        self.assertEqual(self.written[-1][3], "Tarefa mudada.", "nas Últimas mudanças, só o que o app disse")

    def test_nas_daqui_o_campo_que_nao_existe_nao_passa_calado(self):
        self.assertEqual(self.call_fn("casa_tempo", {"dias": "2", "diaz": 3}),
                         ("Atenção: diaz não existe nesta ferramenta (os campos: dias). Se a resposta não levou isso em conta, chame de novo com o que vale."
                          "\n\nFeito: tempo.", False))
        self.assertEqual(self.of_home.pop(), ("tempo", {"dias": 2, "diaz": 3}))
        self.assertEqual(self.call_fn("casa_manutencao", {"x": 1})[0].split(". ")[0], "Atenção: x não existe nesta ferramenta (os campos: nenhum)")
        self.of_home.clear()
        self.assertEqual(self.call_fn("casa_avisar", {"para": "Ana", "mensagem": "Oi", "quando": "18:00"}),
                         ("Não fiz: quando não existe nesta ferramenta (os campos: para, mensagem).", True), "o recado iria agora, e não às 18:00")
        self.assertEqual(self.of_home, [])
        self.assertEqual(self.call_fn("casa_estado", {"busca": None, "ligados": "", "comodo": ["Sala"], "tipo": "luz", "x": None}), ("Feito: estado.", False))
        self.assertEqual(self.of_home, [("estado", {"comodo": "Sala", "tipo": "luz"})], "o null e o vazio são o mesmo que não mandar; a opção, a casa confere")


if __name__ == "__main__":
    unittest.main()

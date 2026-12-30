"""O servidor MCP (Model Context Protocol) do CorrerIA: as IAs chamam POST /mcp (Streamable HTTP, sem sessão) com JSON-RPC 2.0. Aqui só o
protocolo: tools/list e tools/call, com as ferramentas de todos os apps, e resources/list e resources/read, com a página das telas
(chat_apps.py). Quem abre com o initialize é atendido pelo `tratar`; quem diz a versão em cada pedido (da 2026-07-28 em diante), pelo
`modern` (as duas eras: integrations/mcp_protocol.py). O login fica no oauth.py; o HTTP, no public_door.py."""
import json

from ai import tools_correria as F
from ai.tool_scope import FROM_MCP
from integrations import mcp_protocol as P

# Quanto tempo (em ms) a IA pode usar a lista que já leu, na era sem sessão. É de quem conectou: a de outra conexão pode ser outra (o Só ver)
FRESH_MS = 300_000
CACHED = {"server/discover", "tools/list", "resources/list", "resources/read", "resources/templates/list", "prompts/list"}
# O que espera o Sim da pessoa (Servidor.espera_sim) não é feito por aqui: numa IA de fora não há onde tocar no Sim
CONVERSATION_ONLY = "Não fiz: abrir, destrancar e mexer no alarme esperam o Sim da pessoa. Peça na Conversa do CorrerIA."
# A conexão aprovada em Só ver lê e não muda nada: as ferramentas que mudam não vão na lista dela, e a chamada direta (de uma lista que a IA
# guardou) para aqui. Sem a escolha guardada, vale Ver e mudar
_WHERE_SWAP = "pedir na Conversa do CorrerIA ou trocar esta conexão para Ver e mudar no CorrerIA, em Configurações › MCP."
VIEW_ONLY = "Não fiz: esta conexão é de Só ver, ela lê e não muda nada. Diga para a pessoa " + _WHERE_SWAP
VIEW_INSTRUCTIONS_ONLY = ("Esta conexão é de Só ver: você lê os módulos e a casa, mas não grava, não apaga e não mexe em nada. Se a pessoa pedir uma "
                     "mudança, diga para ela " + _WHERE_SWAP)
# O F.LIDO_ASSIM de uma que muda
DONE_THIS_WAY = "Já foi feito assim: se ficou errado, corrija o que foi feito, sem fazer outro."


class Err(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def _error(mid, code, msg):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": msg}}


def _one(headers, name):
    """O cabeçalho, quando veio uma vez só: com dois, cada um no caminho pode ler um."""
    every = headers.get_all(name) or [] if hasattr(headers, "get_all") else [headers[name]] if name in headers else []
    return every[0].strip() if len(every) == 1 else None


def _says_version(message, headers):
    """O pedido é da era sem sessão? É quando diz a versão no _meta ou, sem ela, no cabeçalho."""
    params = message.get("params") if isinstance(message, dict) else None
    meta = params.get("_meta") if isinstance(params, dict) else None
    if isinstance(meta, dict) and P.VERSION in meta:
        return True
    return P.is_modern(headers.get(P.VERSION_HEADER)) and not (isinstance(message, dict) and message.get("method") == "initialize")


def change(f):
    """A ferramenta grava ou apaga num app, ou age sem gravar (age: o vídeo que abre na TV; a pergunta à IA de um app, que pode
    gravar lá; a de um app que não diz se grava). É o que o Só ver deixa de fora."""
    return bool(f["grava"] or f["apaga"] or f.get("age"))


def mcp_tool(f, on_phone=False):
    """Uma ferramenta de app no formato do MCP, com o app no nome, no título e na descrição. on_phone: o Aprovar no celular está ligado."""
    app_name = f["app"]["nome"]
    # direto: a ferramenta da casa (casa_comando), que na Conversa faz na hora menos o que espera o sim
    there_only = ("" if not f.get("direto") else
             " Por este conector, o que espera o sim vai ao celular de quem aprova, e o que volta daqui diz se a pessoa deixou." if on_phone else
             " Por este conector, o que espera o sim não é feito: diga para a pessoa pedir na Conversa do CorrerIA.")
    return {"name": f["id"], "title": f"{f['titulo']} ({app_name})", "description": f"{app_name}: {f['descricao']}{there_only}",
            "inputSchema": f["entrada"],
            "annotations": {"title": f"{f['titulo']} ({app_name})", "readOnlyHint": not f["grava"], "destructiveHint": bool(f["apaga"]),
                            "idempotentHint": not f["grava"], "openWorldHint": False}}


class Server:
    """handle(mensagem, quem) → a resposta (ou None para notificações). quem: {id, pessoa, cliente, so_ver, claude} da conexão."""

    def __init__(self, tools, version, base_instructions, on_write=None, memories=None, awaits_yes=None, approvals=None, on_read=None, screen_list=None):
        self.tool_def, self.version, self.base = tools, version, base_instructions  # base: o texto, ou uma função que o devolve
        self.memories = memories  # Lembrancas -> o que a casa pediu para lembrar, também para a IA conectada
        self.on_write = on_write  # on_write(quem, ferramenta, argumentos, texto, erro): o registro da tela
        self.awaits_yes = awaits_yes  # Espera_sim(ferramenta, argumentos) -> este pedido só com o Sim da pessoa?
        self.approvals = approvals  # Aprovar.Aprovacoes, o Sim no celular; sem ele, a recusa de sempre
        self.on_read = on_read  # Ao_ler(quem, ferramenta): uma leitura que deu certo; nunca o que veio nem o pedido
        self.screen_list = screen_list  # Telas_ia.Telas, para as IAs que mostram uma tela na conversa; None na voz

    def instructions(self, view_only=False):
        apps = self.tool_def.instructions()
        fact_list = [x for x in (self.memories() if self.memories else []) if str(x).strip()]
        base = self.base() if callable(self.base) else self.base
        return ((VIEW_INSTRUCTIONS_ONLY + "\n\n" if view_only else "") + base + ("\n\nOs módulos:\n" + apps if apps else "\n\nNenhum módulo ligado ainda: em cada módulo, ligue a opção CorrerIA.")
                + ("\n\nO que a casa pediu para lembrar (vale em toda conversa):\n" + "\n".join(f"- {x}" for x in fact_list) if fact_list else ""))

    def handle(self, msg, who):
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
            if isinstance(msg, dict) and ("result" in msg or "error" in msg):
                return None  # resposta do cliente a algo que não pedimos: ignora
            return _error(msg.get("id") if isinstance(msg, dict) else None, -32600, "Pedido inválido.")
        mid, method, params = msg.get("id"), msg["method"], msg.get("params") if isinstance(msg.get("params"), dict) else {}
        notification = "id" not in msg
        try:
            r = self._method(method, params, who)
        except Err as e:
            return None if notification else _error(mid, e.code, str(e))
        if notification:
            return None
        return {"jsonrpc": "2.0", "id": mid, "result": r}

    def _info(self):
        return {"name": "correria", "title": "CorrerIA", "version": self.version}

    def _capabilities(self, who):
        return {"tools": {"listChanged": False}, **({"resources": {}} if self._with_screens(who) else {})}

    def _with_screens(self, who):
        return bool(self.screen_list) and self.screen_list.is_valid(who)

    def _method(self, method, params, who):
        view_only = who.get("so_ver") is True
        if method == "initialize":
            requested = str(params.get("protocolVersion") or "")
            if self.screen_list:
                self.screen_list.announced(params, who)
            return {"protocolVersion": requested if requested in P.LEGACY else P.LEGACY[1],
                    "capabilities": self._capabilities(who),
                    "serverInfo": self._info(),
                    "instructions": self.instructions(view_only)}
        if method == "ping":
            return {}
        if method.startswith("notifications/"):
            return {}
        if method == "tools/list":
            # As que recebem a foto da conversa ficam de fora: por aqui não há como mandar a foto. A de anexo opcional (criar uma tarefa)
            # também vai: por aqui ela só não leva foto
            on_phone = bool(self.approvals) and self.approvals.is_enabled()
            return {"tools": [mcp_tool(f, on_phone) for f in self.tool_def.every_one() if (not f.get("anexo") or f.get("anexo_opcional")) and not (view_only and change(f))]
                    + (self.screen_list.item_list() if self._with_screens(who) else [])}
        if method == "tools/call":
            name, args = params.get("name"), params.get("arguments")
            if args is not None and not isinstance(args, dict):
                raise Err(-32602, "arguments deve ser um objeto.")
            if self.screen_list and name in self.screen_list.names:  # também quando a IA chama por uma lista guardada, com a chave desligada: ela diz o porquê
                return self.screen_list.open_(name, args, who)
            f = self.tool_def.find(str(name or ""))
            if not f:
                is_muted = self.tool_def.is_muted(str(name or ""))  # A ferramenta existe, o app dela é que não respondeu
                if is_muted:
                    return {"content": [{"type": "text", "text": is_muted}], "isError": True}
                raise Err(-32602, f"Ferramenta desconhecida: {name}.")
            refused = view_only and change(f)
            note_down = f["grava"] or refused
            args, bad, notices = (args or {}, [], []) if refused else F.check(f, args or {}, change(f))
            if refused:
                text, error = VIEW_ONLY, True
            elif bad:  # Nem chegou ao app: volta só para a IA, sem ir para as Últimas mudanças
                text, error, note_down = f"Não fiz: {'; '.join(bad[:8])}.", True, False
            elif self.awaits_yes and self.awaits_yes(f, args):
                # Com o Aprovar no celular, o Sim ou o Não de quem aprova; quem foi perguntado ele mesmo anota
                text, error, note_down = (self.approvals and self.approvals.ask_for(who, args.get("pedido"))) or (CONVERSATION_ONLY, True, True)
            else:
                if f.get("internet") and f["grava"]:  # aqui não há conversa onde conferir se o link é da pessoa: ela confere na tela
                    args = {**args, FROM_MCP: who.get("cliente") or "MCP"}
                text, error = self.tool_def.use(f, args, who.get("pessoa"), who.get("cliente") or "MCP")
            if note_down and self.on_write:
                self.on_write(who, f, args, text, error)
            if self.on_read and not error and (not change(f) or f["nome"] == F.ASK):  # a pergunta à IA de um app também é leitura
                self.on_read(who, f)
            if notices and not error:
                text = f"Atenção: {'; '.join(notices[:8])}. {DONE_THIS_WAY if change(f) else F.READ_AS}\n\n{text}"
            return {"content": [{"type": "text", "text": text}], "isError": bool(error)}
        if method == "resources/list" and self._with_screens(who):
            return {"resources": self.screen_list.features()}
        if method == "resources/read":  # sem as telas, nenhum endereço existe
            if self._with_screens(who) and params.get("uri") == self.screen_list.address:
                return {"contents": [self.screen_list.feature()]}
            raise Err(-32002, "Não achei esse recurso.")
        if method in ("resources/list", "resources/templates/list"):
            return {"resources" if method == "resources/list" else "resourceTemplates": []}
        if method == "prompts/list":
            return {"prompts": []}
        raise Err(-32601, f"Método desconhecido: {method}.")

    # ---- a era sem sessão
    def modern(self, msg, who, headers):
        """Um pedido que diz a própria versão → (status, resposta). O que não confere com os cabeçalhos é recusado: um porteiro no meio do
        caminho pode ter decidido por eles."""
        mid = msg.get("id") if isinstance(msg, dict) else None
        named = isinstance(mid, (str, int)) and not isinstance(mid, bool)

        def no(status, code, text, data=None):
            return status, {"jsonrpc": "2.0", **({"id": mid} if named else {}), "error": {"code": code, "message": text, **({"data": data} if data else {})}}
        method = msg.get("method") if isinstance(msg, dict) else None
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(method, str) or ("id" in msg and not named):
            return no(400, -32600, "Pedido inválido: mande um pedido só, com um id que seja texto ou número inteiro.")
        params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
        meta = params.get("_meta") if isinstance(params.get("_meta"), dict) else {}
        version, abilities = meta.get(P.VERSION), meta.get(P.CAPABILITIES)
        if not isinstance(version, str):
            return no(400, -32602, f"Falta {P.VERSION} no _meta do pedido.")
        if _one(headers, P.VERSION_HEADER) != version and "id" in msg:
            return no(400, P.HEADER_MISMATCH, f"O cabeçalho {P.VERSION_HEADER} não confere com a versão do pedido.")
        if version not in P.MODERN:
            return no(400, P.UNSUPPORTED_VERSION, "O CorrerIA não fala essa versão do MCP.", {"supported": [*P.MODERN, *P.LEGACY], "requested": version})
        if "id" not in msg:
            return 202, None
        if not isinstance(abilities, dict):
            return no(400, -32602, f"Falta {P.CAPABILITIES} no _meta do pedido.")
        if _one(headers, P.METHOD_HEADER) != method:
            return no(400, P.HEADER_MISMATCH, f"O cabeçalho {P.METHOD_HEADER} não confere com o pedido.")
        if method in P.NAMED_BY:
            target = params.get(P.NAMED_BY[method])
            if not isinstance(target, str):
                return no(400, -32602, f"Falta {P.NAMED_BY[method]} no pedido.")
            if P.decode_header(_one(headers, P.NAME_HEADER)) != target:
                return no(400, P.HEADER_MISMATCH, f"O cabeçalho {P.NAME_HEADER} não confere com o pedido.")
        who = {**who, "shows": bool(self.screen_list) and self.screen_list.shows(abilities)}
        if method == "subscriptions/listen":
            return 200, self._no_subscriptions(mid)
        if method == "server/discover":
            r = {"supportedVersions": [*P.MODERN, *P.LEGACY], "capabilities": self._capabilities(who), "instructions": self.instructions(who.get("so_ver") is True)}
        elif method in CACHED or method == "tools/call":
            try:
                r = self._method(method, params, who)
            except Err as e:
                return no(200, -32602 if e.code == -32002 else e.code, str(e))
        else:  # também os que saíram desta versão: initialize, ping, logging/setLevel…
            return no(404, -32601, f"Método desconhecido: {method}.")
        fresh = {"ttlMs": FRESH_MS, "cacheScope": "private"} if method in CACHED else {}
        return 200, {"jsonrpc": "2.0", "id": mid, "result": {"resultType": "complete", **r, **fresh, "_meta": {**(r.get("_meta") or {}), P.SERVER: self._info()}}}

    def _no_subscriptions(self, mid):
        """Quem quer ser avisado de mudanças: o CorrerIA não avisa de nenhuma, e diz isso no começo e no fim da mesma resposta (em SSE)."""
        meta = {P.SUBSCRIPTION: mid}
        return "".join(f"event: message\ndata: {json.dumps(m, ensure_ascii=False)}\n\n" for m in (
            {"jsonrpc": "2.0", "method": "notifications/subscriptions/acknowledged", "params": {"_meta": meta, "notifications": {}}},
            {"jsonrpc": "2.0", "id": mid, "result": {"resultType": "complete", "_meta": {**meta, P.SERVER: self._info()}}}))

    def http(self, body, who, headers=None):
        """O corpo de um POST /mcp → (status, a resposta: um objeto, um texto em SSE ou None). Aceita um pedido ou, na era do initialize, uma lista."""
        headers = headers or {}
        try:
            data = json.loads(body or b"null")
        except ValueError:
            return 400, _error(None, -32700, "JSON inválido.")
        if _says_version(data, headers):
            return self.modern(data, who, headers)
        if isinstance(data, list):
            if not data:
                return 400, _error(None, -32600, "Lista vazia.")
            resp = [r for r in (self.handle(m, who) for m in data[:50]) if r is not None]
            return (200, resp) if resp else (202, None)
        r = self.handle(data, who)
        return (200, r) if r is not None else (202, None)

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
SO_NA_CONVERSA = "Não fiz: abrir, destrancar e mexer no alarme esperam o Sim da pessoa. Peça na Conversa do CorrerIA."
# A conexão aprovada em Só ver lê e não muda nada: as ferramentas que mudam não vão na lista dela, e a chamada direta (de uma lista que a IA
# guardou) para aqui. Sem a escolha guardada, vale Ver e mudar
_ONDE_TROCA = "pedir na Conversa do CorrerIA ou trocar esta conexão para Ver e mudar no CorrerIA, em Configurações › MCP."
SO_VER = "Não fiz: esta conexão é de Só ver, ela lê e não muda nada. Diga para a pessoa " + _ONDE_TROCA
SO_VER_INSTRUCOES = ("Esta conexão é de Só ver: você lê os módulos e a casa, mas não grava, não apaga e não mexe em nada. Se a pessoa pedir uma "
                     "mudança, diga para ela " + _ONDE_TROCA)
# O F.LIDO_ASSIM de uma que muda
FEITO_ASSIM = "Já foi feito assim: se ficou errado, corrija o que foi feito, sem fazer outro."


class Erro(Exception):
    def __init__(self, codigo, msg):
        super().__init__(msg)
        self.codigo = codigo


def _erro(mid, codigo, msg):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": codigo, "message": msg}}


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


def muda(f):
    """A ferramenta grava ou apaga num app, ou age sem gravar (age: o vídeo que abre na TV; a pergunta à IA de um app, que pode
    gravar lá; a de um app que não diz se grava). É o que o Só ver deixa de fora."""
    return bool(f["grava"] or f["apaga"] or f.get("age"))


def ferramenta_mcp(f, no_celular=False):
    """Uma ferramenta de app no formato do MCP, com o app no nome, no título e na descrição. no_celular: o Aprovar no celular está ligado."""
    nome_app = f["app"]["nome"]
    # direto: a ferramenta da casa (casa_comando), que na Conversa faz na hora menos o que espera o sim
    so_la = ("" if not f.get("direto") else
             " Por este conector, o que espera o sim vai ao celular de quem aprova, e o que volta daqui diz se a pessoa deixou." if no_celular else
             " Por este conector, o que espera o sim não é feito: diga para a pessoa pedir na Conversa do CorrerIA.")
    return {"name": f["id"], "title": f"{f['titulo']} ({nome_app})", "description": f"{nome_app}: {f['descricao']}{so_la}",
            "inputSchema": f["entrada"],
            "annotations": {"title": f"{f['titulo']} ({nome_app})", "readOnlyHint": not f["grava"], "destructiveHint": bool(f["apaga"]),
                            "idempotentHint": not f["grava"], "openWorldHint": False}}


class Servidor:
    """tratar(mensagem, quem) → a resposta (ou None para notificações). quem: {id, pessoa, cliente, so_ver, claude} da conexão."""

    def __init__(self, ferramentas, versao, instrucoes_base, ao_gravar=None, lembrancas=None, espera_sim=None, aprovacoes=None, ao_ler=None, telas=None):
        self.ferr, self.versao, self.base = ferramentas, versao, instrucoes_base  # base: o texto, ou uma função que o devolve
        self.lembrancas = lembrancas  # Lembrancas -> o que a casa pediu para lembrar, também para a IA conectada
        self.ao_gravar = ao_gravar  # ao_gravar(quem, ferramenta, argumentos, texto, erro): o registro da tela
        self.espera_sim = espera_sim  # Espera_sim(ferramenta, argumentos) -> este pedido só com o Sim da pessoa?
        self.aprovacoes = aprovacoes  # Aprovar.Aprovacoes, o Sim no celular; sem ele, a recusa de sempre
        self.ao_ler = ao_ler  # Ao_ler(quem, ferramenta): uma leitura que deu certo; nunca o que veio nem o pedido
        self.telas = telas  # Telas_ia.Telas, para as IAs que mostram uma tela na conversa; None na voz

    def instrucoes(self, so_ver=False):
        apps = self.ferr.instrucoes()
        fatos = [x for x in (self.lembrancas() if self.lembrancas else []) if str(x).strip()]
        base = self.base() if callable(self.base) else self.base
        return ((SO_VER_INSTRUCOES + "\n\n" if so_ver else "") + base + ("\n\nOs módulos:\n" + apps if apps else "\n\nNenhum módulo ligado ainda: em cada módulo, ligue a opção CorrerIA.")
                + ("\n\nO que a casa pediu para lembrar (vale em toda conversa):\n" + "\n".join(f"- {x}" for x in fatos) if fatos else ""))

    def tratar(self, msg, quem):
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
            if isinstance(msg, dict) and ("result" in msg or "error" in msg):
                return None  # resposta do cliente a algo que não pedimos: ignora
            return _erro(msg.get("id") if isinstance(msg, dict) else None, -32600, "Pedido inválido.")
        mid, metodo, params = msg.get("id"), msg["method"], msg.get("params") if isinstance(msg.get("params"), dict) else {}
        notificacao = "id" not in msg
        try:
            r = self._metodo(metodo, params, quem)
        except Erro as e:
            return None if notificacao else _erro(mid, e.codigo, str(e))
        if notificacao:
            return None
        return {"jsonrpc": "2.0", "id": mid, "result": r}

    def _info(self):
        return {"name": "correria", "title": "CorrerIA", "version": self.versao}

    def _capabilities(self, quem):
        return {"tools": {"listChanged": False}, **({"resources": {}} if self._com_telas(quem) else {})}

    def _com_telas(self, quem):
        return bool(self.telas) and self.telas.vale(quem)

    def _metodo(self, metodo, params, quem):
        so_ver = quem.get("so_ver") is True
        if metodo == "initialize":
            pedida = str(params.get("protocolVersion") or "")
            if self.telas:
                self.telas.anunciou(params, quem)
            return {"protocolVersion": pedida if pedida in P.LEGACY else P.LEGACY[1],
                    "capabilities": self._capabilities(quem),
                    "serverInfo": self._info(),
                    "instructions": self.instrucoes(so_ver)}
        if metodo == "ping":
            return {}
        if metodo.startswith("notifications/"):
            return {}
        if metodo == "tools/list":
            # As que recebem a foto da conversa ficam de fora: por aqui não há como mandar a foto. A de anexo opcional (criar uma tarefa)
            # também vai: por aqui ela só não leva foto
            no_celular = bool(self.aprovacoes) and self.aprovacoes.ligado()
            return {"tools": [ferramenta_mcp(f, no_celular) for f in self.ferr.todas() if (not f.get("anexo") or f.get("anexo_opcional")) and not (so_ver and muda(f))]
                    + (self.telas.lista() if self._com_telas(quem) else [])}
        if metodo == "tools/call":
            nome, args = params.get("name"), params.get("arguments")
            if args is not None and not isinstance(args, dict):
                raise Erro(-32602, "arguments deve ser um objeto.")
            if self.telas and nome in self.telas.nomes:  # também quando a IA chama por uma lista guardada, com a chave desligada: ela diz o porquê
                return self.telas.abrir(nome, args, quem)
            f = self.ferr.achar(str(nome or ""))
            if not f:
                mudo = self.ferr.mudo(str(nome or ""))  # A ferramenta existe, o app dela é que não respondeu
                if mudo:
                    return {"content": [{"type": "text", "text": mudo}], "isError": True}
                raise Erro(-32602, f"Ferramenta desconhecida: {nome}.")
            recusada = so_ver and muda(f)
            anotar = f["grava"] or recusada
            args, ruins, avisos = (args or {}, [], []) if recusada else F.conferir(f, args or {}, muda(f))
            if recusada:
                texto, erro = SO_VER, True
            elif ruins:  # Nem chegou ao app: volta só para a IA, sem ir para as Últimas mudanças
                texto, erro, anotar = f"Não fiz: {'; '.join(ruins[:8])}.", True, False
            elif self.espera_sim and self.espera_sim(f, args):
                # Com o Aprovar no celular, o Sim ou o Não de quem aprova; quem foi perguntado ele mesmo anota
                texto, erro, anotar = (self.aprovacoes and self.aprovacoes.pedir(quem, args.get("pedido"))) or (SO_NA_CONVERSA, True, True)
            else:
                if f.get("internet") and f["grava"]:  # aqui não há conversa onde conferir se o link é da pessoa: ela confere na tela
                    args = {**args, FROM_MCP: quem.get("cliente") or "MCP"}
                texto, erro = self.ferr.usar(f, args, quem.get("pessoa"), quem.get("cliente") or "MCP")
            if anotar and self.ao_gravar:
                self.ao_gravar(quem, f, args, texto, erro)
            if self.ao_ler and not erro and (not muda(f) or f["nome"] == F.PERGUNTAR):  # a pergunta à IA de um app também é leitura
                self.ao_ler(quem, f)
            if avisos and not erro:
                texto = f"Atenção: {'; '.join(avisos[:8])}. {FEITO_ASSIM if muda(f) else F.LIDO_ASSIM}\n\n{texto}"
            return {"content": [{"type": "text", "text": texto}], "isError": bool(erro)}
        if metodo == "resources/list" and self._com_telas(quem):
            return {"resources": self.telas.recursos()}
        if metodo == "resources/read":  # sem as telas, nenhum endereço existe
            if self._com_telas(quem) and params.get("uri") == self.telas.endereco:
                return {"contents": [self.telas.recurso()]}
            raise Erro(-32002, "Não achei esse recurso.")
        if metodo in ("resources/list", "resources/templates/list"):
            return {"resources" if metodo == "resources/list" else "resourceTemplates": []}
        if metodo == "prompts/list":
            return {"prompts": []}
        raise Erro(-32601, f"Método desconhecido: {metodo}.")

    # ---- a era sem sessão
    def modern(self, msg, quem, headers):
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
        quem = {**quem, "shows": bool(self.telas) and self.telas.shows(abilities)}
        if method == "subscriptions/listen":
            return 200, self._no_subscriptions(mid)
        if method == "server/discover":
            r = {"supportedVersions": [*P.MODERN, *P.LEGACY], "capabilities": self._capabilities(quem), "instructions": self.instrucoes(quem.get("so_ver") is True)}
        elif method in CACHED or method == "tools/call":
            try:
                r = self._metodo(method, params, quem)
            except Erro as e:
                return no(200, -32602 if e.codigo == -32002 else e.codigo, str(e))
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

    def http(self, corpo, quem, headers=None):
        """O corpo de um POST /mcp → (status, a resposta: um objeto, um texto em SSE ou None). Aceita um pedido ou, na era do initialize, uma lista."""
        headers = headers or {}
        try:
            dados = json.loads(corpo or b"null")
        except ValueError:
            return 400, _erro(None, -32700, "JSON inválido.")
        if _says_version(dados, headers):
            return self.modern(dados, quem, headers)
        if isinstance(dados, list):
            if not dados:
                return 400, _erro(None, -32600, "Lista vazia.")
            resp = [r for r in (self.tratar(m, quem) for m in dados[:50]) if r is not None]
            return (200, resp) if resp else (202, None)
        r = self.tratar(dados, quem)
        return (200, r) if r is not None else (202, None)

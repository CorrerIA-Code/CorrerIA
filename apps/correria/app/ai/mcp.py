"""O servidor MCP (Model Context Protocol) do CorrerIA: as IAs chamam POST /mcp (Streamable HTTP, só com respostas JSON, sem sessão) com
JSON-RPC 2.0. Aqui só o protocolo: initialize, ping, tools/list e tools/call, com as ferramentas de todos os apps, e resources/list e
resources/read, com a página das telas (chat_apps.py). O login fica no oauth.py; o HTTP, no mcp_server.py."""
import json

from ai import tools_correria as F
from ai.tool_scope import FROM_MCP

VERSOES = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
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

    def _com_telas(self, quem):
        return bool(self.telas) and self.telas.vale(quem)

    def _metodo(self, metodo, params, quem):
        so_ver = quem.get("so_ver") is True
        if metodo == "initialize":
            pedida = str(params.get("protocolVersion") or "")
            if self.telas:
                self.telas.anunciou(params, quem)
            return {"protocolVersion": pedida if pedida in VERSOES else VERSOES[1],
                    "capabilities": {"tools": {"listChanged": False}, **({"resources": {}} if self._com_telas(quem) else {})},
                    "serverInfo": {"name": "correria", "title": "CorrerIA", "version": self.versao},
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

    def http(self, corpo, quem):
        """O corpo de um POST /mcp → (status, corpo da resposta ou None). Aceita um pedido ou uma lista (2025-03-26)."""
        try:
            dados = json.loads(corpo or b"null")
        except ValueError:
            return 400, _erro(None, -32700, "JSON inválido.")
        if isinstance(dados, list):
            if not dados:
                return 400, _erro(None, -32600, "Lista vazia.")
            resp = [r for r in (self.tratar(m, quem) for m in dados[:50]) if r is not None]
            return (200, resp) if resp else (202, None)
        r = self.tratar(dados, quem)
        return (200, r) if r is not None else (202, None)

"""Os MCPs de fora: o CorrerIA como cliente do Model Context Protocol (Streamable HTTP). Cada MCP cadastrado vira mais um app da Conversa:
as ferramentas dele entram na lista do ferramentas.py com o id «<mcp>_<ferramenta>». O que protege a casa:

- o que muda espera o Sim da pessoa. Lê sem o Sim só a que o MCP diz que é de leitura (readOnlyHint) ou, quando ele não diz nada, a que
tem nome de leitura (get_, list_…). Quem administra pode dispensar o Sim de uma; apagar, abrir, destrancar e o alarme nunca dispensam;
- o que volta é material de fora (de_fora): depois dele, nada é feito na hora na mesma conversa;
- de início, só quem administra usa (todos: a casa toda);
- o endereço e o token não vão para a tela, para o registro nem para a IA (há MCP com a senha dentro do endereço). O token só vai para o
endereço com que foi salvo: sem seguir desvio, e fora da rede de casa só por https.

As listas são lidas num fio (`laco`): a tela e a Conversa usam a última que deu certo."""
import ipaddress
import json
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from integrations import house_assist
from integrations import mcp_protocol as P

QUANTOS = 10             # MCPs
MAX_FERRAMENTAS = 200    # de cada um
MAX_BYTES = 4 * 1024 * 1024
MAX_DESCRICAO, MAX_CAMPO = 500, 200
ESPERA_LISTA, ESPERA_USO = 20, 60
PROBE = 10               # segundos: um MCP de antes pode deixar sem resposta a pergunta que não conhece
MAX_ERROR = 64 * 1024
DE_NOVO, DEPOIS_DO_ERRO = 1800, 120  # segundos entre uma leitura da lista e outra
RESERVADOS = {"casa", "correria", "youtube", "internet", "arquivo", "cronologia", "economia", "gerencia", "inventario", "memoria", "odisseia", "resolvia"}
LE_RE = re.compile(r"^(?:ha|hass|mcp)?_?(?:get|list|search|read|find|fetch|describe|show|query|count|status)(?:_|$)")
ID_RE = re.compile(r"^[a-z0-9]{2,20}$")
CAMPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
TIPOS = ("string", "integer", "number", "boolean", "array", "object")
# abrir, destrancar, o alarme e apagar, no nome da ferramenta ou no que ela recebe (o casa.precisa_sim vê as frases em português)
PERIGO_RE = re.compile(r"\b(?:locks?|unlock\w*|covers?|garages?|gates?|doors?|alarm\w*|disarm\w*|sirens?|valves?|delete\w*|remove\w*|destroy\w*|purge\w*|wipe\w*|"
                       r"restart\w*|reboot\w*|shutdown|restore\w*|apag\w*|exclu\w*|remov\w*|portao|portoes|garagem|portas?|fechadura\w*)\b")

SEM_CHEGAR = "Não consegui chegar no endereço. Confira se o MCP está ligado."
NAO_E_MCP = "O endereço respondeu, mas não é de um MCP. Confira o fim dele: muitos terminam em /mcp."
FALTA_TOKEN = "Este MCP pede um token. Cole o token e tente de novo."
TOKEN_NAO = "O MCP não aceitou o token. Confira e cole de novo."
DEU_ERRO = "O MCP deu erro agora. Tente de novo."
DEMOROU = "O MCP não respondeu a tempo."
TOO_NEW = "Este MCP só fala uma versão mais nova do que a do CorrerIA. Atualize o CorrerIA e tente de novo."
ASKS_BACK = "O MCP pediu mais informações no meio da resposta, e o CorrerIA não tem como mandar."
GRANDE = "A resposta do MCP é grande demais. Peça menos coisas de uma vez."


class ErroMcp(Exception):
    """A frase que a pessoa (ou a IA) lê. code e data: os do erro do JSON-RPC, quando foi o MCP que recusou."""

    def __init__(self, text, code=0, data=None):
        super().__init__(text)
        self.code, self.data = code, data if isinstance(data, dict) else {}


class _Http(Exception):
    """O MCP respondeu com um erro do HTTP. error: o do JSON-RPC que veio no corpo, ou vazio."""

    def __init__(self, status, error):
        super().__init__(status)
        self.status, self.error = status, error


def _dobrar(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn").lower()


def _nome_curto(t, maximo, junta="_"):
    """O nome no formato dos ids: entityRegistry.Get → entity_registry_get."""
    t = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", str(t or ""))
    return re.sub(r"[^a-z0-9]+", junta, _dobrar(t)).strip("_")[:maximo].strip("_")


# ---------------------------------------------------------------- o cadastro

def na_rede_de_casa(host):
    h = str(host or "").strip("[]").lower()
    try:
        ip = ipaddress.ip_address(h)
        return ip.is_private or ip.is_loopback or ip.is_link_local
    except ValueError:
        return "." not in h or h.endswith((".local", ".lan", ".home", ".internal", ".home.arpa"))


def limpar_url(v):
    """O endereço inteiro, como a pessoa colou; ValueError com o que fazer."""
    u = str(v or "").strip()
    if not u:
        raise ValueError("Cole o endereço do MCP.")
    if "://" not in u:
        u = "http://" + u
    try:
        p = urllib.parse.urlsplit(u)
        porta = p.port
    except ValueError:
        p, porta = None, None
    if not p or p.scheme not in ("http", "https") or not p.hostname or re.search(r"[\s\x00-\x1f]", u) or len(u) > 1000:
        raise ValueError("Esse endereço não vale. Exemplo: http://192.168.1.10:8123/api/mcp.")
    if p.username or p.password:
        raise ValueError("Tire o usuário e a senha do endereço e use o campo Token.")
    # o endereço antigo do Home Assistant (SSE) virou o /api/mcp
    caminho = "/api/mcp" if p.path.rstrip("/") == "/mcp_server/sse" else p.path or "/"
    host = f"[{p.hostname}]" if ":" in p.hostname else p.hostname
    return urllib.parse.urlunsplit((p.scheme, host + (f":{porta}" if porta else ""), caminho, p.query, ""))


def onde(url):
    """O pedaço do endereço que a tela mostra: o caminho pode ter a senha dentro."""
    p = urllib.parse.urlsplit(url)
    return p.netloc


def origem(url):
    p = urllib.parse.urlsplit(url)
    return p.scheme, p.hostname, p.port or (443 if p.scheme == "https" else 80)


def _nomes(v):
    return list(dict.fromkeys(x for x in v if isinstance(x, str) and 0 < len(x) <= 200))[:MAX_FERRAMENTAS] if isinstance(v, list) else []


def limpa(v):
    """A lista guardada: só o que vale."""
    out = []
    for x in v if isinstance(v, list) else []:
        if not isinstance(x, dict) or not ID_RE.match(str(x.get("id") or "")) or x["id"] in RESERVADOS or x["id"] in {y["id"] for y in out}:
            continue
        try:
            url = limpar_url(x.get("url"))
        except ValueError:
            continue
        nome = re.sub(r"\s+", " ", str(x.get("nome") or "")).strip()[:40]
        if nome:
            out.append({"id": x["id"], "nome": nome, "url": url, "token": str(x.get("token") or "")[:4000], "assunto": re.sub(r"\s+", " ", str(x.get("assunto") or "")).strip()[:200],
                        "todos": x.get("todos") is True, "fora": _nomes(x.get("fora")), "direto": _nomes(x.get("direto"))})
    return out[:QUANTOS]


def montar(corpo, lista):
    """O MCP que a tela mandou (sem id: um novo), conferido contra os guardados. O endereço e o token vazios ficam como estavam."""
    antes = next((x for x in lista if x["id"] == corpo.get("id")), None)
    if corpo.get("id") and not antes:
        raise ValueError("Esse MCP não está mais na lista.")
    if not antes and len(lista) >= QUANTOS:
        raise ValueError(f"São até {QUANTOS} MCPs. Apague um para pôr outro.")
    nome = re.sub(r"\s+", " ", str(corpo.get("nome") or "")).strip()[:40]
    if not nome:
        raise ValueError("Escreva o nome do MCP.")
    if any(_dobrar(x["nome"]) == _dobrar(nome) for x in lista if x is not antes):
        raise ValueError(f"Já existe um MCP chamado {nome}.")
    url = antes["url"] if antes and not str(corpo.get("url") or "").strip() else limpar_url(corpo.get("url"))
    token = re.sub(r"(?i)^bearer\s+", "", str(corpo.get("token") or "").strip())
    if re.search(r"[^\x21-\x7e]", token) or len(token) > 4000:
        raise ValueError("Esse token parece incompleto. Copie de novo, inteiro.")
    if not token and antes and antes["token"]:
        if origem(url) != origem(antes["url"]):  # o token de um lugar nunca vai para outro
            raise ValueError("O endereço mudou. Cole o token de novo.")
        token = antes["token"]
    if token and not url.startswith("https://") and not na_rede_de_casa(urllib.parse.urlsplit(url).hostname):
        raise ValueError("Fora da rede de casa, o endereço de um MCP com token precisa começar com https.")
    base = _nome_curto(nome, 16, "") or "mcp"
    mid, n = base if len(base) > 1 else base + "mcp", 2
    while not antes and (mid in RESERVADOS or mid in {x["id"] for x in lista}):
        mid, n = f"{base}{n}", n + 1
    return limpa([{"id": antes["id"] if antes else mid, "nome": nome, "url": url, "token": token, "assunto": corpo.get("assunto"), "todos": corpo.get("todos"),
                   "fora": corpo["fora"] if "fora" in corpo else (antes or {}).get("fora"), "direto": corpo["direto"] if "direto" in corpo else (antes or {}).get("direto")}])[0]


# ---------------------------------------------------------------- as ferramentas dele

def entrada_limpa(esquema):
    """O JSON Schema do MCP no que as três IAs e o ia.validar entendem: os $ref no lugar, um tipo só, as descrições curtas. Um campo com o
    nome que as IAs não aceitam sai; se ele é obrigatório, None (a ferramenta não tem como ser usada)."""
    esquema = esquema if isinstance(esquema, dict) else {}
    defs = {**(esquema.get("definitions") or {}), **(esquema.get("$defs") or {})} if all(isinstance(esquema.get(k) or {}, dict) for k in ("definitions", "$defs")) else {}

    def um(s, fundo):
        if not isinstance(s, dict) or fundo > 6:
            return {"type": "string"} if fundo <= 6 else {"type": "object"}
        if isinstance(s.get("$ref"), str):
            alvo = defs.get(s["$ref"].rsplit("/", 1)[-1])
            s = {**(alvo if isinstance(alvo, dict) else {}), **{k: v for k, v in s.items() if k != "$ref"}}
            if "$ref" in s:
                return um(s, fundo + 1)
        opcoes = next((s[k] for k in ("anyOf", "oneOf", "allOf") if isinstance(s.get(k), list)), None)
        if opcoes and "type" not in s:
            certa = next((x for x in opcoes if isinstance(x, dict) and x.get("type") != "null"), {})
            return um({**certa, **{k: v for k, v in s.items() if k in ("description", "default")}}, fundo + 1)
        tipo = s.get("type")
        tipo = next((t for t in tipo if t in TIPOS), None) if isinstance(tipo, list) else tipo
        tipo = tipo if tipo in TIPOS else "object" if isinstance(s.get("properties"), dict) else "string"
        out = {"type": tipo}
        if s.get("description"):
            out["description"] = " ".join(str(s["description"]).split())[:MAX_CAMPO]
        if isinstance(s.get("enum"), list) and tipo in ("string", "integer", "number"):
            out["enum"] = [x for x in s["enum"] if x is not None][:100]
        if tipo == "array":
            out["items"] = um(s.get("items") or {}, fundo + 1)
        if tipo == "object" and isinstance(s.get("properties"), dict):
            out["properties"] = {k: um(v, fundo + 1) for k, v in s["properties"].items() if CAMPO_RE.match(str(k))}
            pede = [k for k in s.get("required") or [] if isinstance(k, str)] if isinstance(s.get("required") or [], list) else []
            if [k for k in pede if k in out["properties"]]:
                out["required"] = [k for k in pede if k in out["properties"]]
        return out

    pede = esquema.get("required") if isinstance(esquema.get("required"), list) else []
    if any(not CAMPO_RE.match(str(k)) for k in pede):
        return None
    out = um({**esquema, "type": "object"}, 0)
    out.setdefault("properties", {})
    return out


def perigosa(f, args=None):
    """Abrir, destrancar, o alarme, apagar e reiniciar: sempre com o Sim, mesmo na que quem administra liberou."""
    t = _dobrar(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", f"{f['original']} " + (json.dumps(args, ensure_ascii=False) if args else "")))
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return bool(f.get("apaga")) or bool(PERIGO_RE.search(t)) or house_assist.precisa_sim(t)


def ferramenta(t, usados):
    """Uma ferramenta do tools/list no formato da casa, ou None."""
    if not isinstance(t, dict) or not isinstance(t.get("name"), str) or not t["name"].strip() or len(t["name"]) > 200:
        return None
    entrada = entrada_limpa(t.get("inputSchema"))
    nome = _nome_curto(t["name"], 38)
    if entrada is None or not nome:
        return None
    base, n = nome, 2
    while nome in usados:
        nome, n = f"{base[:35]}_{n}", n + 1
    usados.add(nome)
    dicas = t.get("annotations") if isinstance(t.get("annotations"), dict) else {}
    diz = dicas.get("readOnlyHint")
    le = diz if isinstance(diz, bool) else bool(LE_RE.match(nome))
    titulo = " ".join(str(t.get("title") or dicas.get("title") or t["name"]).split())[:80]
    return {"nome": nome, "original": t["name"], "titulo": titulo, "descricao": " ".join(str(t.get("description") or titulo).split())[:MAX_DESCRICAO], "entrada": entrada,
            "grava": not le, "apaga": not le and (dicas.get("destructiveHint") is True and isinstance(diz, bool) or bool(re.search(r"(?:^|_)(?:delete|remove|purge|destroy|apagar)(?:_|$)", nome))),
            "de_fora": True}


def texto_de(r):
    """O resultado do tools/call em texto."""
    partes = []
    for c in r.get("content") if isinstance(r.get("content"), list) else []:
        if not isinstance(c, dict):
            continue
        if c.get("type") == "text":
            partes.append(str(c.get("text") or ""))
        elif c.get("type") == "resource" and isinstance(c.get("resource"), dict) and c["resource"].get("text"):
            partes.append(str(c["resource"]["text"]))
        elif c.get("type") == "resource_link":
            partes.append(f"{c.get('title') or c.get('name') or 'Link'}: {c.get('uri') or ''}")
        elif c.get("type") in ("image", "audio"):
            partes.append("(Veio uma imagem, que não aparece aqui.)" if c["type"] == "image" else "(Veio um áudio, que não toca aqui.)")
    t = "\n".join(p for p in partes if p.strip())
    if not t and r.get("structuredContent") is not None:
        t = json.dumps(r["structuredContent"], ensure_ascii=False)
    return t or "Feito, sem resposta."


# ---------------------------------------------------------------- a conversa com o servidor dele

class _SemDesvio(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_abrir = urllib.request.build_opener(_SemDesvio).open


class Cliente:
    """A conversa com um MCP, nas duas eras (mcp_protocol.py). A primeira pergunta é o server/discover, da nova: quem responde a ela segue sem
    sessão. Quem não conhece é de antes: abre com o initialize, guarda a versão e o Mcp-Session-Id, e abre outra quando ele esquece a sessão
    (404). A era de cada um fica lembrada, e é conferida de novo quando ele para de responder como antes."""

    def __init__(self, url, token, versao, abrir=None):
        self.url, self.token, self.versao, self.abrir = url, token, versao, abrir or _abrir
        self.trava, self.sessao, self.fala, self.n = threading.RLock(), "", "", 0
        self.old = False      # é de antes da era sem sessão
        self.fields = {}      # {ferramenta: os campos que vão também num cabeçalho}
        self.left_out = []    # [(ferramenta, por quê)]: as que a especificação manda deixar de fora

    def _post(self, msg, espera, headers=None):
        cab = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": "CorrerIA", **(headers or {})}
        if self.token:
            cab["Authorization"] = f"Bearer {self.token}"
        if self.fala:
            cab[P.VERSION_HEADER] = self.fala
        if self.sessao:
            cab["Mcp-Session-Id"] = self.sessao
        ped, fim = urllib.request.Request(self.url, data=json.dumps(msg, ensure_ascii=False).encode(), headers=cab, method="POST"), time.monotonic() + espera
        try:
            with self.abrir(ped, timeout=espera) as r:
                if msg.get("method") == "initialize":
                    self.sessao = str(r.headers.get("Mcp-Session-Id") or "")
                return self._resposta(r, msg["id"], fim) if "id" in msg else None
        except urllib.error.HTTPError as e:
            error = self._error_in(e) if self.fala in P.MODERN else {}
            e.close()
            raise _Http(e.code, error) from None
        except TimeoutError:
            raise ErroMcp(DEMOROU) from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise ErroMcp(DEMOROU if isinstance(getattr(e, "reason", None), TimeoutError) else SEM_CHEGAR) from None

    @staticmethod
    def _error_in(answer):
        """O erro do JSON-RPC no corpo de um 400 ou 404: na era sem sessão, o porquê da recusa vem ali."""
        try:
            m = json.loads(answer.read(MAX_ERROR))
        except (OSError, ValueError):
            return {}
        return m["error"] if isinstance(m, dict) and isinstance(m.get("error"), dict) else {}

    def _resposta(self, r, mid, fim):
        """A mensagem com o id do pedido, do JSON ou do SSE (os avisos e os pedidos dele no meio não interessam)."""
        def serve(texto):
            try:
                m = json.loads(texto)
            except ValueError:
                return None
            return next((x for x in (m if isinstance(m, list) else [m]) if isinstance(x, dict) and x.get("id") == mid and ("result" in x or "error" in x)), None)
        lido = 0
        if "text/event-stream" not in str(r.headers.get("Content-Type") or ""):
            corpo = r.read(MAX_BYTES + 1)
            if len(corpo) > MAX_BYTES:
                raise ErroMcp(GRANDE)
            m = serve(corpo.decode("utf-8", "replace"))
        else:
            m, dados = None, []
            while m is None:
                linha = r.readline(MAX_BYTES)
                lido += len(linha)
                if lido > MAX_BYTES:
                    raise ErroMcp(GRANDE)
                if time.monotonic() > fim:
                    raise ErroMcp(DEMOROU)
                t = linha.decode("utf-8", "replace").rstrip("\r\n")
                if t.startswith("data:"):
                    dados.append(t[5:].removeprefix(" "))
                elif not t:  # o fim de um evento, ou da resposta
                    m, dados = serve("\n".join(dados)) if dados else None, []
                    if not linha:
                        break
        if m is None:
            raise ErroMcp(NAO_E_MCP)
        return m

    def _pedir(self, metodo, params, espera, extra=None):
        self.n += 1
        modern, headers = self.fala in P.MODERN, None
        if modern:
            headers = {P.METHOD_HEADER: metodo, **({P.NAME_HEADER: P.encode_header(params[P.NAMED_BY[metodo]])} if metodo in P.NAMED_BY else {}), **(extra or {})}
            params = {**params, "_meta": {P.VERSION: self.fala, P.CLIENT: self._info(), P.CAPABILITIES: {}}}
        try:
            m = self._post({"jsonrpc": "2.0", "id": self.n, "method": metodo, "params": params}, espera, headers)
        except _Http as e:
            if e.status == 404 and self.sessao:
                raise _Esqueceu() from None
            if not e.error or e.status in (401, 403):
                raise ErroMcp((TOKEN_NAO if self.token else FALTA_TOKEN) if e.status in (401, 403) else DEU_ERRO if e.status >= 500 or e.status == 429 else NAO_E_MCP) from None
            m = {"error": e.error}
        if "error" in m:
            e = m["error"] if isinstance(m["error"], dict) else {}
            raise ErroMcp("O MCP respondeu: " + (" ".join(str(e.get("message") or "erro").split())[:300]), e.get("code"), e.get("data"))
        r = m["result"] if isinstance(m["result"], dict) else {}
        if modern and r.get("resultType", "complete") != "complete":
            raise ErroMcp(ASKS_BACK)
        return r

    def _info(self):
        return {"name": "correria", "title": "CorrerIA", "version": self.versao}

    def _discover(self):
        """Ele fala uma versão sem sessão? Só a resposta certa vale como sim; sem ela, vale o jeito de antes. ErroMcp: não chegou, ou não aceitou o token."""
        self.fala = P.MODERN[0]
        try:
            theirs = self._pedir("server/discover", {}, PROBE).get("supportedVersions")
        except ErroMcp as e:
            self.fala = ""
            if str(e) in (SEM_CHEGAR, TOKEN_NAO, FALTA_TOKEN):
                raise
            theirs = e.data.get("supported") if e.code == P.UNSUPPORTED_VERSION else None
            if isinstance(theirs, list) and theirs and not set(map(str, theirs)) & {*P.MODERN, *P.LEGACY}:
                raise ErroMcp(TOO_NEW) from None
        theirs = theirs if isinstance(theirs, list) else []
        self.fala = next((v for v in P.MODERN if v in theirs), "")
        return bool(self.fala)

    def _entrar(self):
        self.sessao = self.fala = ""
        if not self.old and self._discover():
            return
        self.old = False  # se o initialize não der certo, a próxima vez pergunta de novo
        r = self._pedir("initialize", {"protocolVersion": P.LEGACY[0], "capabilities": {}, "clientInfo": self._info()}, ESPERA_LISTA)
        self.fala = str(r.get("protocolVersion") or P.LEGACY[0])[:20]
        self.old = True
        try:
            self._post({"jsonrpc": "2.0", "method": "notifications/initialized"}, ESPERA_LISTA)
        except _Http as e:
            raise ErroMcp(DEU_ERRO if e.status >= 500 or e.status == 429 else NAO_E_MCP) from None

    def pedir(self, metodo, params, espera, extra=None):
        with self.trava:  # um pedido por vez em cada MCP
            if not self.fala:
                self._entrar()
            try:
                return self._pedir(metodo, params, espera, extra)
            except _Esqueceu:
                self._entrar()
                try:
                    return self._pedir(metodo, params, espera)
                except _Esqueceu:
                    self.fala = ""
                    raise ErroMcp(DEU_ERRO) from None
            except ErroMcp as e:
                if self.fala not in P.MODERN or not e.code or e.code == P.UNSUPPORTED_VERSION:  # a recusa de um pedido só não muda a era
                    self.fala = ""  # a próxima vez começa de novo
                raise

    def ferramentas(self):
        out, usados, cursor, fields, left_out = [], set(), None, {}, []
        for _ in range(20):
            r = self.pedir("tools/list", {} if cursor is None else {"cursor": cursor}, ESPERA_LISTA)
            for t in r.get("tools") if isinstance(r.get("tools"), list) else []:
                f = ferramenta(t, usados)
                if f and self.fala in P.MODERN:
                    try:
                        fields[f["original"]] = P.header_fields(t.get("inputSchema"))
                    except ValueError as e:
                        left_out.append((f["original"], str(e)))
                        continue
                out += [f] if f else []
            cursor = r.get("nextCursor")
            # na era sem sessão, um cursor vazio ainda é um cursor; nas de antes, há quem mande o vazio para dizer que acabou
            if cursor is None or not (cursor or self.fala in P.MODERN) or len(out) >= MAX_FERRAMENTAS:
                break
        self.fields, self.left_out = fields, left_out
        return out[:MAX_FERRAMENTAS]

    def usar(self, original, args):
        def call():
            return self.pedir("tools/call", {"name": original, "arguments": args}, ESPERA_USO, P.field_headers(self.fields.get(original) or {}, args))
        try:
            r = call()
        except ErroMcp as e:
            if e.code != P.HEADER_MISMATCH:
                raise
            self.ferramentas()  # os campos que vão no cabeçalho mudaram desde a última leitura
            r = call()
        return texto_de(r), r.get("isError") is True


class _Esqueceu(Exception):
    """O servidor não conhece mais a sessão (404)."""


# ---------------------------------------------------------------- os MCPs da casa

class Mcps:
    """lista → os cadastrados (limpa). O que foi lido de cada um fica na memória, com o endereço e o token de quando foi lido."""

    def __init__(self, lista, log, versao, abrir=None):
        self.lista, self.log, self.versao, self.abrir = lista, log, versao, abrir
        self.lidos, self.trava, self.acorda = {}, threading.Lock(), threading.Event()

    def _estado(self, x):
        e = self.lidos.get(x["id"])
        return e if e and e["de"] == (x["url"], x["token"]) else None

    def ler(self, x):
        """Lê a lista de um (também o Salvar, antes de guardar); ErroMcp quando não deu. A última que deu certo continua valendo."""
        antes = self._estado(x)
        cli = antes["cliente"] if antes else Cliente(x["url"], x["token"], self.versao, self.abrir)
        novo = {"de": (x["url"], x["token"]), "cliente": cli, "ferramentas": antes["ferramentas"] if antes else [], "erro": "", "em": time.monotonic()}
        try:
            before = list(cli.left_out)
            novo["ferramentas"] = cli.ferramentas()
            for name, why in cli.left_out:
                if (name, why) not in before:
                    self.log(f"MCP {x['nome']}: deixei a ferramenta {name} de fora: {why}")
        except ErroMcp as e:
            novo["erro"] = str(e)
            raise
        finally:
            with self.trava:
                self.lidos[x["id"]] = novo
        return novo["ferramentas"]

    def conferir(self):
        """Os que faltam ler ou que já passaram da hora, ao mesmo tempo: um parado não segura os outros."""
        todos, agora = self.lista(), time.monotonic()
        with self.trava:
            for i in set(self.lidos) - {x["id"] for x in todos}:
                del self.lidos[i]
        vez = [x for x in todos for e in [self._estado(x)] if not e or agora - e["em"] >= (DEPOIS_DO_ERRO if e["erro"] else DE_NOVO)]

        def um(x):
            antes = (self._estado(x) or {}).get("erro")
            try:
                self.ler(x)
            except ErroMcp as e:
                if str(e) != antes:
                    self.log(f"MCP {x['nome']}: {e}")
        if vez:
            with ThreadPoolExecutor(len(vez)) as juntos:
                list(juntos.map(um, vez))

    def laco(self):
        while True:
            try:
                self.conferir()
            except Exception as e:  # noqa: BLE001
                self.log("MCPs:", repr(e))
            self.acorda.wait(60 if self.lista() else 3600)
            self.acorda.clear()

    def app(self, x):
        return {"app": x["id"], "nome": x["nome"], "assunto": x["assunto"] or "um MCP de fora", "ferramentas": "/interno", "rota": None, "anexos": [], "versao": "", "mcp": True}

    def ferramentas(self, admin):
        """As que quem pede pode usar, no formato do ferramentas.py. admin: quem pede administra a casa? (uma função: só pergunta se precisar)."""
        out, dono = [], None
        for x in self.lista():
            e = self._estado(x)
            if not e or not e["ferramentas"]:
                continue
            if not x["todos"]:
                dono = admin() if dono is None else dono
                if not dono:
                    continue
            app = self.app(x)
            out += [dict(f, id=f"{x['id']}_{f['nome']}", app=app, **({"direto": True} if f["grava"] and f["original"] in x["direto"] else {}))
                    for f in e["ferramentas"] if f["original"] not in x["fora"]]
        return out

    def mudo(self, fid):
        """Por que uma ferramenta dele não está na lista: o erro da última leitura, com o nome."""
        x = next((x for x in self.lista() if str(fid).startswith(x["id"] + "_")), None)
        return f"{x['nome']}: {self._estado(x)['erro']}" if x and (self._estado(x) or {}).get("erro") else ""

    def usar(self, f, args):
        """(o texto, erro)."""
        x = next((x for x in self.lista() if x["id"] == f["app"]["app"]), None)
        e = x and self._estado(x)
        if not e:
            return f"O MCP {f['app']['nome']} não está mais ligado.", True
        try:
            return e["cliente"].usar(f["original"], {k: v for k, v in (args or {}).items() if v is not None})
        except ErroMcp as erro:
            return str(erro), True

    def tela(self):
        """Para Configurações › MCP: nunca o endereço inteiro nem o token."""
        out = []
        for x in self.lista():
            e = self._estado(x)
            out.append({**{k: x[k] for k in ("id", "nome", "assunto", "todos", "fora", "direto")}, "onde": onde(x["url"]), "token": "••••" + x["token"][-4:] if len(x["token"]) >= 12 else "••••" if x["token"] else "",
                        "lendo": not e, "erro": (e or {}).get("erro", ""),
                        "ferramentas": [{"nome": f["original"], "titulo": f["titulo"], "muda": f["grava"], "sempre": f["grava"] and perigosa(f)} for f in (e or {}).get("ferramentas", [])]})
        return out

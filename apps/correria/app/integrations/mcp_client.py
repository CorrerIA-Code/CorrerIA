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

HOW_MANY = 10             # MCPs
MAX_TOOLS = 200    # de cada um
MAX_BYTES = 4 * 1024 * 1024
MAX_DESCRIPTION, MAX_FIELD = 500, 200
LIST_WAIT, USAGE_WAIT = 20, 60
PROBE = 10               # segundos: um MCP de antes pode deixar sem resposta a pergunta que não conhece
MAX_ERROR = 64 * 1024
AGAIN, AFTER_ERROR = 1800, 120  # segundos entre uma leitura da lista e outra
RESERVED = {"casa", "correria", "youtube", "internet", "arquivo", "cronologia", "economia", "gerencia", "inventario", "memoria", "odisseia", "resolvia"}
READ_RE = re.compile(r"^(?:ha|hass|mcp)?_?(?:get|list|search|read|find|fetch|describe|show|query|count|status)(?:_|$)")
ID_RE = re.compile(r"^[a-z0-9]{2,20}$")
FIELD_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
KINDS = ("string", "integer", "number", "boolean", "array", "object")
# abrir, destrancar, o alarme e apagar, no nome da ferramenta ou no que ela recebe (o casa.precisa_sim vê as frases em português)
DANGER_RE = re.compile(r"\b(?:locks?|unlock\w*|covers?|garages?|gates?|doors?|alarm\w*|disarm\w*|sirens?|valves?|delete\w*|remove\w*|destroy\w*|purge\w*|wipe\w*|"
                       r"restart\w*|reboot\w*|shutdown|restore\w*|apag\w*|exclu\w*|remov\w*|portao|portoes|garagem|portas?|fechadura\w*)\b")

NO_ARRIVAL = "Não consegui chegar no endereço. Confira se o MCP está ligado."
NOT_MCP = "O endereço respondeu, mas não é de um MCP. Confira o fim dele: muitos terminam em /mcp."
MISSING_TOKEN = "Este MCP pede um token. Cole o token e tente de novo."
TOKEN_NO = "O MCP não aceitou o token. Confira e cole de novo."
ERRORED = "O MCP deu erro agora. Tente de novo."
TIMED_OUT = "O MCP não respondeu a tempo."
TOO_NEW = "Este MCP só fala uma versão mais nova do que a do CorrerIA. Atualize o CorrerIA e tente de novo."
ASKS_BACK = "O MCP pediu mais informações no meio da resposta, e o CorrerIA não tem como mandar."
BIG = "A resposta do MCP é grande demais. Peça menos coisas de uma vez."


class McpError(Exception):
    """A frase que a pessoa (ou a IA) lê. code e data: os do erro do JSON-RPC, quando foi o MCP que recusou."""

    def __init__(self, text, code=0, data=None):
        super().__init__(text)
        self.code, self.data = code, data if isinstance(data, dict) else {}


class _Http(Exception):
    """O MCP respondeu com um erro do HTTP. error: o do JSON-RPC que veio no corpo, ou vazio."""

    def __init__(self, status, error):
        super().__init__(status)
        self.status, self.error = status, error


def _fold(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn").lower()


def _short_name(t, maximum, merge="_"):
    """O nome no formato dos ids: entityRegistry.Get → entity_registry_get."""
    t = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", str(t or ""))
    return re.sub(r"[^a-z0-9]+", merge, _fold(t)).strip("_")[:maximum].strip("_")


# ---------------------------------------------------------------- o cadastro

def on_home_network(host):
    h = str(host or "").strip("[]").lower()
    try:
        ip = ipaddress.ip_address(h)
        return ip.is_private or ip.is_loopback or ip.is_link_local
    except ValueError:
        return "." not in h or h.endswith((".local", ".lan", ".home", ".internal", ".home.arpa"))


def clean_url(v):
    """O endereço inteiro, como a pessoa colou; ValueError com o que fazer."""
    u = str(v or "").strip()
    if not u:
        raise ValueError("Cole o endereço do MCP.")
    if "://" not in u:
        u = "http://" + u
    try:
        p = urllib.parse.urlsplit(u)
        port = p.port
    except ValueError:
        p, port = None, None
    if not p or p.scheme not in ("http", "https") or not p.hostname or re.search(r"[\s\x00-\x1f]", u) or len(u) > 1000:
        raise ValueError("Esse endereço não vale. Exemplo: http://192.168.1.10:8123/api/mcp.")
    if p.username or p.password:
        raise ValueError("Tire o usuário e a senha do endereço e use o campo Token.")
    # o endereço antigo do Home Assistant (SSE) virou o /api/mcp
    full_path = "/api/mcp" if p.path.rstrip("/") == "/mcp_server/sse" else p.path or "/"
    host = f"[{p.hostname}]" if ":" in p.hostname else p.hostname
    return urllib.parse.urlunsplit((p.scheme, host + (f":{port}" if port else ""), full_path, p.query, ""))


def where(url):
    """O pedaço do endereço que a tela mostra: o caminho pode ter a senha dentro."""
    p = urllib.parse.urlsplit(url)
    return p.netloc


def origin(url):
    p = urllib.parse.urlsplit(url)
    return p.scheme, p.hostname, p.port or (443 if p.scheme == "https" else 80)


def _names(v):
    return list(dict.fromkeys(x for x in v if isinstance(x, str) and 0 < len(x) <= 200))[:MAX_TOOLS] if isinstance(v, list) else []


def clean(v):
    """A lista guardada: só o que vale."""
    out = []
    for x in v if isinstance(v, list) else []:
        if not isinstance(x, dict) or not ID_RE.match(str(x.get("id") or "")) or x["id"] in RESERVED or x["id"] in {y["id"] for y in out}:
            continue
        try:
            url = clean_url(x.get("url"))
        except ValueError:
            continue
        name = re.sub(r"\s+", " ", str(x.get("nome") or "")).strip()[:40]
        if name:
            out.append({"id": x["id"], "nome": name, "url": url, "token": str(x.get("token") or "")[:4000], "assunto": re.sub(r"\s+", " ", str(x.get("assunto") or "")).strip()[:200],
                        "todos": x.get("todos") is True, "fora": _names(x.get("fora")), "direto": _names(x.get("direto"))})
    return out[:HOW_MANY]


def build(body, item_list):
    """O MCP que a tela mandou (sem id: um novo), conferido contra os guardados. O endereço e o token vazios ficam como estavam."""
    before = next((x for x in item_list if x["id"] == body.get("id")), None)
    if body.get("id") and not before:
        raise ValueError("Esse MCP não está mais na lista.")
    if not before and len(item_list) >= HOW_MANY:
        raise ValueError(f"São até {HOW_MANY} MCPs. Apague um para pôr outro.")
    name = re.sub(r"\s+", " ", str(body.get("nome") or "")).strip()[:40]
    if not name:
        raise ValueError("Escreva o nome do MCP.")
    if any(_fold(x["nome"]) == _fold(name) for x in item_list if x is not before):
        raise ValueError(f"Já existe um MCP chamado {name}.")
    url = before["url"] if before and not str(body.get("url") or "").strip() else clean_url(body.get("url"))
    token = re.sub(r"(?i)^bearer\s+", "", str(body.get("token") or "").strip())
    if re.search(r"[^\x21-\x7e]", token) or len(token) > 4000:
        raise ValueError("Esse token parece incompleto. Copie de novo, inteiro.")
    if not token and before and before["token"]:
        if origin(url) != origin(before["url"]):  # o token de um lugar nunca vai para outro
            raise ValueError("O endereço mudou. Cole o token de novo.")
        token = before["token"]
    if token and not url.startswith("https://") and not on_home_network(urllib.parse.urlsplit(url).hostname):
        raise ValueError("Fora da rede de casa, o endereço de um MCP com token precisa começar com https.")
    base = _short_name(name, 16, "") or "mcp"
    mid, n = base if len(base) > 1 else base + "mcp", 2
    while not before and (mid in RESERVED or mid in {x["id"] for x in item_list}):
        mid, n = f"{base}{n}", n + 1
    return clean([{"id": before["id"] if before else mid, "nome": name, "url": url, "token": token, "assunto": body.get("assunto"), "todos": body.get("todos"),
                   "fora": body["fora"] if "fora" in body else (before or {}).get("fora"), "direto": body["direto"] if "direto" in body else (before or {}).get("direto")}])[0]


# ---------------------------------------------------------------- as ferramentas dele

def clean_input(schema):
    """O JSON Schema do MCP no que as três IAs e o ia.validar entendem: os $ref no lugar, um tipo só, as descrições curtas. Um campo com o
    nome que as IAs não aceitam sai; se ele é obrigatório, None (a ferramenta não tem como ser usada)."""
    schema = schema if isinstance(schema, dict) else {}
    defs = {**(schema.get("definitions") or {}), **(schema.get("$defs") or {})} if all(isinstance(schema.get(k) or {}, dict) for k in ("definitions", "$defs")) else {}

    def one(s, background):
        if not isinstance(s, dict) or background > 6:
            return {"type": "string"} if background <= 6 else {"type": "object"}
        if isinstance(s.get("$ref"), str):
            target = defs.get(s["$ref"].rsplit("/", 1)[-1])
            s = {**(target if isinstance(target, dict) else {}), **{k: v for k, v in s.items() if k != "$ref"}}
            if "$ref" in s:
                return one(s, background + 1)
        options = next((s[k] for k in ("anyOf", "oneOf", "allOf") if isinstance(s.get(k), list)), None)
        if options and "type" not in s:
            right = next((x for x in options if isinstance(x, dict) and x.get("type") != "null"), {})
            return one({**right, **{k: v for k, v in s.items() if k in ("description", "default")}}, background + 1)
        kind = s.get("type")
        kind = next((t for t in kind if t in KINDS), None) if isinstance(kind, list) else kind
        kind = kind if kind in KINDS else "object" if isinstance(s.get("properties"), dict) else "string"
        out = {"type": kind}
        if s.get("description"):
            out["description"] = " ".join(str(s["description"]).split())[:MAX_FIELD]
        if isinstance(s.get("enum"), list) and kind in ("string", "integer", "number"):
            out["enum"] = [x for x in s["enum"] if x is not None][:100]
        if kind == "array":
            out["items"] = one(s.get("items") or {}, background + 1)
        if kind == "object" and isinstance(s.get("properties"), dict):
            out["properties"] = {k: one(v, background + 1) for k, v in s["properties"].items() if FIELD_RE.match(str(k))}
            asks = [k for k in s.get("required") or [] if isinstance(k, str)] if isinstance(s.get("required") or [], list) else []
            if [k for k in asks if k in out["properties"]]:
                out["required"] = [k for k in asks if k in out["properties"]]
        return out

    asks = schema.get("required") if isinstance(schema.get("required"), list) else []
    if any(not FIELD_RE.match(str(k)) for k in asks):
        return None
    out = one({**schema, "type": "object"}, 0)
    out.setdefault("properties", {})
    return out


def dangerous(f, args=None):
    """Abrir, destrancar, o alarme, apagar e reiniciar: sempre com o Sim, mesmo na que quem administra liberou."""
    t = _fold(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", f"{f['original']} " + (json.dumps(args, ensure_ascii=False) if args else "")))
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return bool(f.get("apaga")) or bool(DANGER_RE.search(t)) or house_assist.needs_yes(t)


def tool(t, used_items):
    """Uma ferramenta do tools/list no formato da casa, ou None."""
    if not isinstance(t, dict) or not isinstance(t.get("name"), str) or not t["name"].strip() or len(t["name"]) > 200:
        return None
    input_data = clean_input(t.get("inputSchema"))
    name = _short_name(t["name"], 38)
    if input_data is None or not name:
        return None
    base, n = name, 2
    while name in used_items:
        name, n = f"{base[:35]}_{n}", n + 1
    used_items.add(name)
    tips = t.get("annotations") if isinstance(t.get("annotations"), dict) else {}
    says = tips.get("readOnlyHint")
    le = says if isinstance(says, bool) else bool(READ_RE.match(name))
    title = " ".join(str(t.get("title") or tips.get("title") or t["name"]).split())[:80]
    return {"nome": name, "original": t["name"], "titulo": title, "descricao": " ".join(str(t.get("description") or title).split())[:MAX_DESCRIPTION], "entrada": input_data,
            "grava": not le, "apaga": not le and (tips.get("destructiveHint") is True and isinstance(says, bool) or bool(re.search(r"(?:^|_)(?:delete|remove|purge|destroy|apagar)(?:_|$)", name))),
            "de_fora": True}


def text_of(r):
    """O resultado do tools/call em texto."""
    parts = []
    for c in r.get("content") if isinstance(r.get("content"), list) else []:
        if not isinstance(c, dict):
            continue
        if c.get("type") == "text":
            parts.append(str(c.get("text") or ""))
        elif c.get("type") == "resource" and isinstance(c.get("resource"), dict) and c["resource"].get("text"):
            parts.append(str(c["resource"]["text"]))
        elif c.get("type") == "resource_link":
            parts.append(f"{c.get('title') or c.get('name') or 'Link'}: {c.get('uri') or ''}")
        elif c.get("type") in ("image", "audio"):
            parts.append("(Veio uma imagem, que não aparece aqui.)" if c["type"] == "image" else "(Veio um áudio, que não toca aqui.)")
    t = "\n".join(p for p in parts if p.strip())
    if not t and r.get("structuredContent") is not None:
        t = json.dumps(r["structuredContent"], ensure_ascii=False)
    return t or "Feito, sem resposta."


# ---------------------------------------------------------------- a conversa com o servidor dele

class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_open = urllib.request.build_opener(_NoRedirects).open


class Client:
    """A conversa com um MCP, nas duas eras (mcp_protocol.py). A primeira pergunta é o server/discover, da nova: quem responde a ela segue sem
    sessão. Quem não conhece é de antes: abre com o initialize, guarda a versão e o Mcp-Session-Id, e abre outra quando ele esquece a sessão
    (404). A era de cada um fica lembrada, e é conferida de novo quando ele para de responder como antes."""

    def __init__(self, url, token, version, open_=None):
        self.url, self.token, self.version, self.open_ = url, token, version, open_ or _open
        self.lock, self.session, self.speech, self.n = threading.RLock(), "", "", 0
        self.old = False      # é de antes da era sem sessão
        self.fields = {}      # {ferramenta: os campos que vão também num cabeçalho}
        self.left_out = []    # [(ferramenta, por quê)]: as que a especificação manda deixar de fora

    def _post(self, msg, waits, headers=None):
        hdr = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": "CorrerIA", **(headers or {})}
        if self.token:
            hdr["Authorization"] = f"Bearer {self.token}"
        if self.speech:
            hdr[P.VERSION_HEADER] = self.speech
        if self.session:
            hdr["Mcp-Session-Id"] = self.session
        ped, end = urllib.request.Request(self.url, data=json.dumps(msg, ensure_ascii=False).encode(), headers=hdr, method="POST"), time.monotonic() + waits
        try:
            with self.open_(ped, timeout=waits) as r:
                if msg.get("method") == "initialize":
                    self.session = str(r.headers.get("Mcp-Session-Id") or "")
                return self._response(r, msg["id"], end) if "id" in msg else None
        except urllib.error.HTTPError as e:
            error = self._error_in(e) if self.speech in P.MODERN else {}
            e.close()
            raise _Http(e.code, error) from None
        except TimeoutError:
            raise McpError(TIMED_OUT) from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise McpError(TIMED_OUT if isinstance(getattr(e, "reason", None), TimeoutError) else NO_ARRIVAL) from None

    @staticmethod
    def _error_in(answer):
        """O erro do JSON-RPC no corpo de um 400 ou 404: na era sem sessão, o porquê da recusa vem ali."""
        try:
            m = json.loads(answer.read(MAX_ERROR))
        except (OSError, ValueError):
            return {}
        return m["error"] if isinstance(m, dict) and isinstance(m.get("error"), dict) else {}

    def _response(self, r, mid, end):
        """A mensagem com o id do pedido, do JSON ou do SSE (os avisos e os pedidos dele no meio não interessam)."""
        def serve(text):
            try:
                m = json.loads(text)
            except ValueError:
                return None
            return next((x for x in (m if isinstance(m, list) else [m]) if isinstance(x, dict) and x.get("id") == mid and ("result" in x or "error" in x)), None)
        read_data = 0
        if "text/event-stream" not in str(r.headers.get("Content-Type") or ""):
            body = r.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise McpError(BIG)
            m = serve(body.decode("utf-8", "replace"))
        else:
            m, data = None, []
            while m is None:
                row = r.readline(MAX_BYTES)
                read_data += len(row)
                if read_data > MAX_BYTES:
                    raise McpError(BIG)
                if time.monotonic() > end:
                    raise McpError(TIMED_OUT)
                t = row.decode("utf-8", "replace").rstrip("\r\n")
                if t.startswith("data:"):
                    data.append(t[5:].removeprefix(" "))
                elif not t:  # o fim de um evento, ou da resposta
                    m, data = serve("\n".join(data)) if data else None, []
                    if not row:
                        break
        if m is None:
            raise McpError(NOT_MCP)
        return m

    def _ask_for(self, method, params, waits, extra=None):
        self.n += 1
        modern, headers = self.speech in P.MODERN, None
        if modern:
            headers = {P.METHOD_HEADER: method, **({P.NAME_HEADER: P.encode_header(params[P.NAMED_BY[method]])} if method in P.NAMED_BY else {}), **(extra or {})}
            params = {**params, "_meta": {P.VERSION: self.speech, P.CLIENT: self._info(), P.CAPABILITIES: {}}}
        try:
            m = self._post({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params}, waits, headers)
        except _Http as e:
            if e.status == 404 and self.session:
                raise _Forgot() from None
            if not e.error or e.status in (401, 403):
                raise McpError((TOKEN_NO if self.token else MISSING_TOKEN) if e.status in (401, 403) else ERRORED if e.status >= 500 or e.status == 429 else NOT_MCP) from None
            m = {"error": e.error}
        if "error" in m:
            e = m["error"] if isinstance(m["error"], dict) else {}
            raise McpError("O MCP respondeu: " + (" ".join(str(e.get("message") or "erro").split())[:300]), e.get("code"), e.get("data"))
        r = m["result"] if isinstance(m["result"], dict) else {}
        if modern and r.get("resultType", "complete") != "complete":
            raise McpError(ASKS_BACK)
        return r

    def _info(self):
        return {"name": "correria", "title": "CorrerIA", "version": self.version}

    def _discover(self):
        """Ele fala uma versão sem sessão? Só a resposta certa vale como sim; sem ela, vale o jeito de antes. McpError: não chegou, ou não aceitou o token."""
        self.speech = P.MODERN[0]
        try:
            theirs = self._ask_for("server/discover", {}, PROBE).get("supportedVersions")
        except McpError as e:
            self.speech = ""
            if str(e) in (NO_ARRIVAL, TOKEN_NO, MISSING_TOKEN):
                raise
            theirs = e.data.get("supported") if e.code == P.UNSUPPORTED_VERSION else None
            if isinstance(theirs, list) and theirs and not set(map(str, theirs)) & {*P.MODERN, *P.LEGACY}:
                raise McpError(TOO_NEW) from None
        theirs = theirs if isinstance(theirs, list) else []
        self.speech = next((v for v in P.MODERN if v in theirs), "")
        return bool(self.speech)

    def _enter(self):
        self.session = self.speech = ""
        if not self.old and self._discover():
            return
        self.old = False  # se o initialize não der certo, a próxima vez pergunta de novo
        r = self._ask_for("initialize", {"protocolVersion": P.LEGACY[0], "capabilities": {}, "clientInfo": self._info()}, LIST_WAIT)
        self.speech = str(r.get("protocolVersion") or P.LEGACY[0])[:20]
        self.old = True
        try:
            self._post({"jsonrpc": "2.0", "method": "notifications/initialized"}, LIST_WAIT)
        except _Http as e:
            raise McpError(ERRORED if e.status >= 500 or e.status == 429 else NOT_MCP) from None

    def ask_for(self, method, params, waits, extra=None):
        with self.lock:  # um pedido por vez em cada MCP
            if not self.speech:
                self._enter()
            try:
                return self._ask_for(method, params, waits, extra)
            except _Forgot:
                self._enter()
                try:
                    return self._ask_for(method, params, waits)
                except _Forgot:
                    self.speech = ""
                    raise McpError(ERRORED) from None
            except McpError as e:
                if self.speech not in P.MODERN or not e.code or e.code == P.UNSUPPORTED_VERSION:  # a recusa de um pedido só não muda a era
                    self.speech = ""  # a próxima vez começa de novo
                raise

    def tools(self):
        out, used_items, cursor, fields, left_out = [], set(), None, {}, []
        for _ in range(20):
            r = self.ask_for("tools/list", {} if cursor is None else {"cursor": cursor}, LIST_WAIT)
            for t in r.get("tools") if isinstance(r.get("tools"), list) else []:
                f = tool(t, used_items)
                if f and self.speech in P.MODERN:
                    try:
                        fields[f["original"]] = P.header_fields(t.get("inputSchema"))
                    except ValueError as e:
                        left_out.append((f["original"], str(e)))
                        continue
                out += [f] if f else []
            cursor = r.get("nextCursor")
            # na era sem sessão, um cursor vazio ainda é um cursor; nas de antes, há quem mande o vazio para dizer que acabou
            if cursor is None or not (cursor or self.speech in P.MODERN) or len(out) >= MAX_TOOLS:
                break
        self.fields, self.left_out = fields, left_out
        return out[:MAX_TOOLS]

    def use(self, original, args):
        def call():
            return self.ask_for("tools/call", {"name": original, "arguments": args}, USAGE_WAIT, P.field_headers(self.fields.get(original) or {}, args))
        try:
            r = call()
        except McpError as e:
            if e.code != P.HEADER_MISMATCH:
                raise
            self.tools()  # os campos que vão no cabeçalho mudaram desde a última leitura
            r = call()
        return text_of(r), r.get("isError") is True


class _Forgot(Exception):
    """O servidor não conhece mais a sessão (404)."""


# ---------------------------------------------------------------- os MCPs da casa

class Mcps:
    """lista → os cadastrados (limpa). O que foi lido de cada um fica na memória, com o endereço e o token de quando foi lido."""

    def __init__(self, item_list, log, version, open_=None):
        self.item_list, self.log, self.version, self.open_ = item_list, log, version, open_
        self.read_set, self.lock, self.wakes = {}, threading.Lock(), threading.Event()

    def _state(self, x):
        e = self.read_set.get(x["id"])
        return e if e and e["de"] == (x["url"], x["token"]) else None

    def read(self, x):
        """Lê a lista de um (também o Salvar, antes de guardar); McpError quando não deu. A última que deu certo continua valendo."""
        earlier = self._state(x)
        cli = earlier["cliente"] if earlier else Client(x["url"], x["token"], self.version, self.open_)
        new_item = {"de": (x["url"], x["token"]), "cliente": cli, "ferramentas": earlier["ferramentas"] if earlier else [], "erro": "", "em": time.monotonic()}
        try:
            before = list(cli.left_out)
            new_item["ferramentas"] = cli.tools()
            for name, why in cli.left_out:
                if (name, why) not in before:
                    self.log(f"MCP {x['nome']}: deixei a ferramenta {name} de fora: {why}")
        except McpError as e:
            new_item["erro"] = str(e)
            raise
        finally:
            with self.lock:
                self.read_set[x["id"]] = new_item
        return new_item["ferramentas"]

    def check(self):
        """Os que faltam ler ou que já passaram da hora, ao mesmo tempo: um parado não segura os outros."""
        all_items, now = self.item_list(), time.monotonic()
        with self.lock:
            for i in set(self.read_set) - {x["id"] for x in all_items}:
                del self.read_set[i]
        occasion = [x for x in all_items for e in [self._state(x)] if not e or now - e["em"] >= (AFTER_ERROR if e["erro"] else AGAIN)]

        def one(x):
            before = (self._state(x) or {}).get("erro")
            try:
                self.read(x)
            except McpError as e:
                if str(e) != before:
                    self.log(f"MCP {x['nome']}: {e}")
        if occasion:
            with ThreadPoolExecutor(len(occasion)) as together_list:
                list(together_list.map(one, occasion))

    def loop(self):
        while True:
            try:
                self.check()
            except Exception as e:  # noqa: BLE001
                self.log("MCPs:", repr(e))
            self.wakes.wait(60 if self.item_list() else 3600)
            self.wakes.clear()

    def app(self, x):
        return {"app": x["id"], "nome": x["nome"], "assunto": x["assunto"] or "um MCP de fora", "ferramentas": "/interno", "rota": None, "anexos": [], "versao": "", "mcp": True}

    def tools(self, admin):
        """As que quem pede pode usar, no formato do ferramentas.py. admin: quem pede administra a casa? (uma função: só pergunta se precisar)."""
        out, owner = [], None
        for x in self.item_list():
            e = self._state(x)
            if not e or not e["ferramentas"]:
                continue
            if not x["todos"]:
                owner = admin() if owner is None else owner
                if not owner:
                    continue
            app = self.app(x)
            out += [dict(f, id=f"{x['id']}_{f['nome']}", app=app, **({"direto": True} if f["grava"] and f["original"] in x["direto"] else {}))
                    for f in e["ferramentas"] if f["original"] not in x["fora"]]
        return out

    def is_muted(self, fid):
        """Por que uma ferramenta dele não está na lista: o erro da última leitura, com o nome."""
        x = next((x for x in self.item_list() if str(fid).startswith(x["id"] + "_")), None)
        return f"{x['nome']}: {self._state(x)['erro']}" if x and (self._state(x) or {}).get("erro") else ""

    def use(self, f, args):
        """(o texto, erro)."""
        x = next((x for x in self.item_list() if x["id"] == f["app"]["app"]), None)
        e = x and self._state(x)
        if not e:
            return f"O MCP {f['app']['nome']} não está mais ligado.", True
        try:
            return e["cliente"].use(f["original"], {k: v for k, v in (args or {}).items() if v is not None})
        except McpError as error:
            return str(error), True

    def screen(self):
        """Para Configurações › MCP: nunca o endereço inteiro nem o token."""
        out = []
        for x in self.item_list():
            e = self._state(x)
            out.append({**{k: x[k] for k in ("id", "nome", "assunto", "todos", "fora", "direto")}, "onde": where(x["url"]), "token": "••••" + x["token"][-4:] if len(x["token"]) >= 12 else "••••" if x["token"] else "",
                        "lendo": not e, "erro": (e or {}).get("erro", ""),
                        "ferramentas": [{"nome": f["original"], "titulo": f["titulo"], "muda": f["grava"], "sempre": f["grava"] and dangerous(f)} for f in (e or {}).get("ferramentas", [])]})
        return out

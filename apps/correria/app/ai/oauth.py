"""O login das IAs (Claude, ChatGPT, Gemini…) no conector MCP: OAuth 2.1 com PKCE (S256), com o registro dinâmico de cliente (RFC 7591) ou
com o client_id que é um endereço (Client ID Metadata Document), de onde o CorrerIA lê o documento do cliente.

Sem senha: ao conectar, a página do CorrerIA mostra um código, e alguém da casa aprova o pedido no painel do Home Assistant, onde já está
logado. A conexão fica com quem aprovou. Em /data/mcp.json ficam os clientes e as conexões (os tokens só como hash, SHA-256); os pedidos
e os códigos de autorização ficam na memória e valem poucos minutos."""
import base64
import hashlib
import http.client
import ipaddress
import json
import re
import secrets
import socket
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime

from data import tables

SCOPE = "casa"
MAX_CLIENTS = 50
MAX_REQUESTS = 20         # esperando aprovação ao mesmo tempo
MAX_PER_IP = 2  # de um mesmo endereço
MAX_REGISTRATIONS = 10  # Por minuto, de um mesmo endereço (para se registrar não precisa de login)
REQUEST_VALID = 10 * 60    # para aprovar
CODE_VALID = 5 * 60     # o código de autorização, para trocar pelo token
ACCESS_VALID = 60 * 60    # o token de acesso
RENEW_VALID = 90 * 86400
MAX_CONNECTIONS = 30
CIMD_VALID = 24 * 3600    # o documento do cliente (CIMD): lido de novo depois de um dia
CIMD_MAX = 5 * 1024      # o tamanho máximo do documento
MAX_LOOPS = 10          # endereços de retorno de um cliente


class OAuthError(Exception):
    """erro e descrição do OAuth; ir: para onde mandar o navegador com o erro (None: mostra a página de erro)."""

    def __init__(self, error, description, status=400, go_to=None):
        super().__init__(description)
        self.error, self.description, self.status, self.go_to = error, description, status, go_to

    def json(self):
        return {"error": self.error, "error_description": self.description}


def _hash(t):
    return hashlib.sha256(str(t).encode()).hexdigest()


def _iso(ts):
    return datetime.fromtimestamp(ts).isoformat(timespec="seconds") if ts else None


def _uri_ok(u):
    """https, ou http só no próprio computador (localhost), sem fragmento."""
    try:
        p = urllib.parse.urlparse(u)
    except ValueError:
        return False
    if p.fragment or not p.hostname or len(u) > 500:
        return False
    return p.scheme == "https" or (p.scheme == "http" and p.hostname in ("localhost", "127.0.0.1", "::1"))


def _cimd_url(u):
    """Um client_id que é um endereço (CIMD): https, com caminho, sem fragmento, sem usuário e sem «.» nem «..» no caminho."""
    try:
        p = urllib.parse.urlparse(u)
    except ValueError:
        return False
    if p.scheme != "https" or not p.hostname or p.fragment or p.username or p.password or len(u) > 500:
        return False
    parts = p.path.split("/")
    return p.path not in ("", "/") and "." not in parts and ".." not in parts


def _host(u):
    """O endereço para onde a IA volta, que a pessoa confere antes de aprovar. Só com letras comuns: um claude.ai
    escrito com a letra de outro alfabeto aparece como xn--…, e não igual ao de verdade."""
    h = urllib.parse.urlparse(u).hostname or ""
    try:
        return h.encode("idna").decode()
    except UnicodeError:
        return h.encode("ascii", "backslashreplace").decode()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # noqa: ARG002  (o documento vem do próprio endereço, sem desvio)
        return None


def _enable(ips, port, *r):
    """Um endereço de cada vez, como o socket.create_connection faz com os de um nome: numa casa sem IPv6, o primeiro pode ser um IPv6 que
    nunca liga."""
    for ip in ips[:-1]:
        try:
            return socket.create_connection((ip, port), *r)
        except OSError:
            continue
    return socket.create_connection((ips[-1], port), *r)


class _PinnedAddressHandler(urllib.request.HTTPSHandler):
    """Conecta nos IPs que foram conferidos; o certificado continua sendo o do nome. Se o urllib resolvesse o nome de novo, um DNS que muda
    de resposta (DNS rebinding) levaria o pedido para a rede da casa."""

    def __init__(self, ips):
        super().__init__()
        self.ips = ips

    def https_open(self, req):
        ips = self.ips

        class Connection(http.client.HTTPSConnection):
            def connect(self):
                sock = _enable(ips, self.port, self.timeout)
                self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        return self.do_open(Connection, req, context=self._context)


def fetch_cimd(url):
    """Baixa o documento de um cliente (CIMD): só https, só um endereço da internet (nada da rede da casa), até 5 KB, em
    até 5 segundos e sem redirecionar."""
    p = urllib.parse.urlparse(url)
    if (p.port or 443) != 443:
        raise OAuthError("invalid_client", "O documento do cliente só vale na porta 443.")
    try:
        ips = list(dict.fromkeys(i[4][0] for i in socket.getaddrinfo(p.hostname, 443, proto=socket.IPPROTO_TCP)))
    except OSError:
        raise OAuthError("invalid_client", "Não achei o endereço do cliente.") from None
    if not ips or not all(ipaddress.ip_address(i.split("%")[0]).is_global for i in ips):
        raise OAuthError("invalid_client", "O endereço do cliente não é da internet.")
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "CorrerIA"})
    try:
        with urllib.request.build_opener(_NoRedirect, _PinnedAddressHandler(ips)).open(request, timeout=5) as r:
            body = r.read(CIMD_MAX + 1)
    except (http.client.HTTPException, OSError, ValueError):
        raise OAuthError("invalid_client", "Não consegui ler o documento do cliente.") from None
    if len(body) > CIMD_MAX:
        raise OAuthError("invalid_client", "O documento do cliente é grande demais.")
    return body


def _with_params(uri, **params):
    p = urllib.parse.urlparse(uri)
    q = urllib.parse.parse_qsl(p.query, keep_blank_values=True) + [(k, v) for k, v in params.items() if v is not None]
    return urllib.parse.urlunparse(p._replace(query=urllib.parse.urlencode(q)))


def _same_redirect(registered, uri):
    """Igual a um registrado; no localhost, a porta pode mudar a cada vez (RFC 8252)."""
    if uri in registered:
        return True
    p = urllib.parse.urlparse(uri)
    if p.scheme != "http" or p.hostname not in ("localhost", "127.0.0.1", "::1"):
        return False
    for r in registered:
        q = urllib.parse.urlparse(r)
        if q.scheme == "http" and q.hostname == p.hostname and q.path == p.path:
            return True
    return False


class Authorization:
    def __init__(self, file, write, log, on_ask=None, clock=time.time, fetch=None, has_left=None):
        self.file, self.write, self.log = file, write, log
        self.fetch = fetch or fetch_cimd   # buscar(endereço) → bytes: o documento de um cliente (CIMD)
        self.on_ask = on_ask   # on_ask(pedido): um pedido novo esperando (o aviso no Home Assistant)
        self.has_left = has_left or (lambda person: False)  # saiu(pessoa): quem aprovou a conexão não está mais na casa
        self.now = clock
        self.lock = threading.Lock()
        self.requests = {}
        self.codes = {}
        self.records = {}   # o endereço de quem se registrou → as horas do último minuto
        self._saved_used = {}

    # ---------------------------------------------------------------- arquivo
    def _read(self):
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        return {"clientes": d.get("clientes") if isinstance(d.get("clientes"), dict) else {},
                "conexoes": d.get("conexoes") if isinstance(d.get("conexoes"), dict) else {}}

    def _save(self, d):
        self.write(self.file, json.dumps(d, ensure_ascii=False, indent=1))

    # ---------------------------------------------------------------- metadados (RFC 9728 e RFC 8414)
    @staticmethod
    def feature(base):
        return {"resource": base + "/mcp", "authorization_servers": [base], "scopes_supported": [SCOPE],
                "bearer_methods_supported": ["header"], "resource_name": "CorrerIA"}

    @staticmethod
    def server(base):
        return {"issuer": base, "authorization_endpoint": base + "/autorizar", "token_endpoint": base + "/token",
                "registration_endpoint": base + "/registrar", "scopes_supported": [SCOPE], "response_types_supported": ["code"],
                "response_modes_supported": ["query"], "authorization_response_iss_parameter_supported": True, "grant_types_supported": ["authorization_code", "refresh_token"],
                "code_challenge_methods_supported": ["S256"], "client_id_metadata_document_supported": True,
                "token_endpoint_auth_methods_supported": ["none", "client_secret_post", "client_secret_basic"]}

    # ---------------------------------------------------------------- registro do cliente (RFC 7591)
    def record(self, body, ip=""):
        if not isinstance(body, dict):
            raise OAuthError("invalid_client_metadata", "Pedido inválido.")
        uris = body.get("redirect_uris")
        if not isinstance(uris, list) or not 1 <= len(uris) <= 5 or not all(isinstance(u, str) and _uri_ok(u) for u in uris):
            raise OAuthError("invalid_redirect_uri", "redirect_uris: de 1 a 5 endereços https (ou http no localhost).")
        method = body.get("token_endpoint_auth_method") or "none"
        if method not in ("none", "client_secret_post", "client_secret_basic"):
            raise OAuthError("invalid_client_metadata", "token_endpoint_auth_method não aceito.")
        kinds = body.get("grant_types") or ["authorization_code", "refresh_token"]
        if not isinstance(kinds, list) or "authorization_code" not in kinds:
            raise OAuthError("invalid_client_metadata", "grant_types precisa de authorization_code.")
        name = re.sub(r"[\x00-\x1f<>]", "", str(body.get("client_name") or "")).strip()[:40] or urllib.parse.urlparse(uris[0]).hostname
        now = int(self.now())
        cid = "c-" + secrets.token_urlsafe(16)
        cli = {"nome": name, "redirect_uris": uris, "metodo": method, "criado": now}
        resp = {"client_id": cid, "client_id_issued_at": now, "client_name": name, "redirect_uris": uris,
                "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"], "token_endpoint_auth_method": method}
        if method != "none":
            secret = secrets.token_urlsafe(32)
            cli["segredo"] = _hash(secret)
            resp.update(client_secret=secret, client_secret_expires_at=0)
        self._count_record(ip)
        self._store(cid, cli)
        return resp

    def _count_record(self, ip):
        """Até MAX_REGISTRATIONS por minuto de cada endereço (sem o endereço, sem limite)."""
        if not ip:
            return
        t = self.now()
        with self.lock:
            hour_list = {k: [x for x in v if t - x < 60] for k, v in self.records.items()}
            self.records = {k: v for k, v in hour_list.items() if v}
            if len(self.records.get(ip, ())) >= MAX_REGISTRATIONS:
                raise OAuthError("temporarily_unavailable", "Muitas tentativas do mesmo endereço. Espere um minuto e tente de novo.", 429)
            self.records.setdefault(ip, []).append(t)

    def _store(self, cid, cli):
        with self.lock:
            d = self._read()
            if cid not in d["clientes"] and len(d["clientes"]) >= MAX_CLIENTS:
                # Tira os mais velhos, menos os que têm conexão e os que estão no meio de uma (o pedido à espera da aprovação ou o código
                # por trocar): uma enxurrada de registros não derruba um pedido de verdade.
                self._clear()
                middle = [p for p in self.requests.values() if p["estado"] == "esperando"] + list(self.codes.values())
                used_items = {c.get("cliente") for c in (*d["conexoes"].values(), *middle)}
                for stale in sorted((k for k in d["clientes"] if k not in used_items), key=lambda k: d["clientes"][k].get("criado", 0)):
                    if len(d["clientes"]) < MAX_CLIENTS:
                        break
                    d["clientes"].pop(stale)
                if len(d["clientes"]) >= MAX_CLIENTS:
                    raise OAuthError("temporarily_unavailable", "Clientes demais registrados.", 503)
            d["clientes"][cid] = cli
            self._save(d)

    # ---------------------------------------------------------------- O cliente pelo endereço (CIMD)
    def _client(self, cid, ip=""):
        """O cliente registrado ou, quando o client_id é um endereço, o documento lido nele (de novo a cada dia; se não der
        para ler de novo, vale o que já foi lido)."""
        with self.lock:
            cli = self._read()["clientes"].get(cid)
        if not _cimd_url(cid) or (cli and self.now() - cli.get("lido", 0) < CIMD_VALID):
            return cli
        if not cli:
            self._count_record(ip)
        try:
            new_item = self._read_cimd(cid)
        except OAuthError as e:
            if cli and cli.get("cimd"):
                self.log("Conector MCP: não consegui ler de novo o documento de", cid, "·", e.description)
                return cli
            raise
        if cli:
            new_item["criado"] = cli.get("criado", new_item["criado"])
        self._store(cid, new_item)
        return new_item

    def _read_cimd(self, cid):
        try:
            d = json.loads(self.fetch(cid))
        except ValueError:
            raise OAuthError("invalid_client", "O documento do cliente não é um JSON.") from None
        if not isinstance(d, dict) or d.get("client_id") != cid:
            raise OAuthError("invalid_client", "O documento do cliente não é deste endereço.")
        if "client_secret" in d or (d.get("token_endpoint_auth_method") or "none") != "none":
            raise OAuthError("invalid_client", "Pelo endereço, só cliente público (token_endpoint_auth_method none).")
        uris = d.get("redirect_uris")
        if not isinstance(uris, list) or not 1 <= len(uris) <= MAX_LOOPS or not all(isinstance(u, str) and _uri_ok(u) for u in uris):
            raise OAuthError("invalid_client", f"redirect_uris: de 1 a {MAX_LOOPS} endereços https (ou http no localhost).")
        name = re.sub(r"[\x00-\x1f<>]", "", str(d.get("client_name") or "")).strip()[:40] or urllib.parse.urlparse(cid).hostname
        now = int(self.now())
        self.log("Conector MCP: li o documento do cliente", name, "em", cid)
        return {"nome": name, "redirect_uris": uris, "metodo": "none", "criado": now, "lido": now, "cimd": True}

    # ---------------------------------------------------------------- autorizar (a página espera a aprovação no painel)
    def _clear(self):
        t = self.now()
        for pid in [k for k, p in self.requests.items() if t - p["criado"] > REQUEST_VALID + 120]:
            self.requests.pop(pid)
        for h in [k for k, c in self.codes.items() if c["expira"] < t]:
            self.codes.pop(h)

    def ask_for(self, q, base, ip=""):
        """GET /autorizar: confere o pedido e deixa esperando a aprovação. Devolve o pedido (para a página)."""
        g = lambda k: str((q.get(k) or [""])[0]) if isinstance(q.get(k), list) else str(q.get(k) or "")  # noqa: E731
        cid = g("client_id")
        cli = self._client(cid, ip)
        if not cli:
            raise OAuthError("invalid_client", "Esse cliente não está registrado. Tente conectar de novo.")
        uri = g("redirect_uri") or (cli["redirect_uris"][0] if len(cli["redirect_uris"]) == 1 else "")
        if not uri or not _same_redirect(cli["redirect_uris"], uri):
            raise OAuthError("invalid_request", "Endereço de retorno diferente do registrado.")
        state = g("state")
        go_back = lambda e, d: OAuthError(e, d, go_to=_with_params(uri, error=e, error_description=d, state=state or None, iss=base))  # noqa: E731
        if g("response_type") != "code":
            raise go_back("unsupported_response_type", "Só response_type=code.")
        challenge, method = g("code_challenge"), g("code_challenge_method")
        if not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", challenge) or method != "S256":
            raise go_back("invalid_request", "PKCE com S256 é obrigatório.")
        feature = g("resource")
        if feature and urllib.parse.urlparse(feature).path.rstrip("/") not in ("", "/mcp"):
            raise go_back("invalid_target", "Recurso desconhecido.")
        with self.lock:
            self._clear()
            is_waiting = [p for p in self.requests.values() if p["estado"] == "esperando"]
            if len(is_waiting) >= MAX_REQUESTS or (ip and sum(1 for p in is_waiting if p.get("ip") == ip) >= MAX_PER_IP):
                raise go_back("temporarily_unavailable", "Muitos pedidos esperando aprovação. Tente daqui a pouco.")
            p = {"id": secrets.token_urlsafe(18), "cliente": cid, "nome": cli["nome"], "host": _host(uri),
                 "redirect_uri": uri, "state": state, "iss": base, "desafio": challenge, "codigo": str(1000 + secrets.randbelow(9000)),
                 "criado": self.now(), "estado": "esperando", "ir": None, "ip": ip}
            self.requests[p["id"]] = p
        self.log("Conector MCP:", p["nome"], "pediu para conectar (código", p["codigo"] + ")")
        if self.on_ask:
            try:
                self.on_ask(p)
            except Exception as e:  # noqa: BLE001  (o aviso é só uma ajuda)
                self.log("Não consegui avisar no Home Assistant:", e)
        return p

    def open_items(self):
        """Os pedidos esperando aprovação (para a tela)."""
        with self.lock:
            self._clear()
            t = self.now()
            return [{"id": p["id"], "nome": p["nome"], "host": p["host"], "codigo": p["codigo"], "em": _iso(p["criado"])}
                    for p in sorted(self.requests.values(), key=lambda x: x["criado"]) if p["estado"] == "esperando" and t - p["criado"] <= REQUEST_VALID]

    def decide(self, pid, approve, person, view_only=False):
        """Aprovar (ou recusar) no painel. A página do pedido vê na próxima consulta e volta para a IA. so_ver: a conexão lê e não muda nada (o
        mcp.py confere)."""
        with self.lock:
            p = self.requests.get(str(pid or ""))
            if not p or p["estado"] != "esperando" or self.now() - p["criado"] > REQUEST_VALID:
                raise LookupError("Esse pedido não está mais esperando. Conecte de novo pela IA.")
            if approve:
                code = secrets.token_urlsafe(32)
                self.codes[_hash(code)] = {"cliente": p["cliente"], "nome": p["nome"], "redirect_uri": p["redirect_uri"], "desafio": p["desafio"],
                                             "pessoa": person or {}, "so_ver": view_only is True, "expira": self.now() + CODE_VALID}
                p.update(estado="aprovado", ir=_with_params(p["redirect_uri"], code=code, state=p["state"] or None, iss=p["iss"]))
            else:
                p.update(estado="recusado", ir=_with_params(p["redirect_uri"], error="access_denied", error_description="Recusado no CorrerIA.",
                                                          state=p["state"] or None, iss=p["iss"]))
        self.log("Conector MCP:", p["nome"], "aprovado" if approve else "recusado", f"por {(person or {}).get('nome') or 'alguém'}" + (", só ver" if approve and view_only else ""))
        return p

    def situation(self, pid):
        """O que a página do pedido mostra: esperando, ou para onde ir (aprovado ou recusado), ou que venceu."""
        with self.lock:
            p = self.requests.get(str(pid or ""))
            if not p:
                return {"estado": "vencido"}
            if p["estado"] == "esperando" and self.now() - p["criado"] > REQUEST_VALID:
                return {"estado": "vencido"}
            return {"estado": p["estado"], **({"ir": p["ir"]} if p["ir"] else {})}

    # ---------------------------------------------------------------- token
    def replace(self, form, authorization=""):
        g = lambda k: str(form.get(k) or "")  # noqa: E731
        cid, secret = g("client_id"), g("client_secret")
        if authorization.startswith("Basic "):
            try:
                u, _, s = base64.b64decode(authorization[6:]).decode().partition(":")
                cid, secret = urllib.parse.unquote(u) or cid, urllib.parse.unquote(s) or secret
            except (ValueError, UnicodeDecodeError):
                raise OAuthError("invalid_client", "Autenticação inválida.", 401) from None
        kind = g("grant_type")
        if kind == "refresh_token":  # antes da trava: a pergunta vai ao Home Assistant
            with self.lock:
                d = self._read()
            con = d["conexoes"].get(self._from_renewal(d, g("refresh_token")))
            if con and self.has_left(con.get("pessoa")):
                raise OAuthError("invalid_grant", "Quem aprovou esta conexão não está mais no Home Assistant. Conecte de novo.")
        with self.lock:
            d = self._read()
            cli = d["clientes"].get(cid) if cid else None
            if cid and not cli:
                raise OAuthError("invalid_client", "Cliente desconhecido.", 401)
            if cli and secret and (not cli.get("segredo") or not secrets.compare_digest(cli["segredo"], _hash(secret))):
                raise OAuthError("invalid_client", "Segredo do cliente inválido.", 401)
            if kind == "authorization_code":
                c = self.codes.pop(_hash(g("code")), None)
                if not c or c["expira"] < self.now():
                    raise OAuthError("invalid_grant", "Código inválido ou vencido.")
                if (cid and cid != c["cliente"]) or g("redirect_uri") not in ("", c["redirect_uri"]):
                    raise OAuthError("invalid_grant", "O código não é deste cliente.")
                verif = g("code_verifier")
                calc = base64.urlsafe_b64encode(hashlib.sha256(verif.encode()).digest()).rstrip(b"=").decode()
                if not re.fullmatch(r"[A-Za-z0-9._~-]{43,128}", verif) or not secrets.compare_digest(calc, c["desafio"]):
                    raise OAuthError("invalid_grant", "code_verifier não confere.")
                self._authenticated(d, c["cliente"], secret)
                now = self.now()
                con = {"cliente": c["cliente"], "nome": c["nome"], "pessoa": c["pessoa"], "criado": int(now), "usado": int(now)}
                if c.get("so_ver"):  # sem ele, a conexão é de Ver e mudar (as de antes também)
                    con["so_ver"] = True
                conid = "x-" + secrets.token_hex(6)
                d["conexoes"][conid] = con
                if len(d["conexoes"]) > MAX_CONNECTIONS:
                    for stale in sorted(d["conexoes"], key=lambda k: d["conexoes"][k].get("usado", 0))[:len(d["conexoes"]) - MAX_CONNECTIONS]:
                        d["conexoes"].pop(stale)
                self.log("Conector MCP:", c["nome"], "conectado", f"({(c['pessoa'] or {}).get('nome') or 'sem pessoa'})")
            elif kind == "refresh_token":
                conid = self._from_renewal(d, g("refresh_token"))
                con = d["conexoes"].get(conid) if conid else None
                if not con or con.get("renovar_expira", 0) < self.now() or (cid and cid != con["cliente"]):
                    raise OAuthError("invalid_grant", "Conexão desfeita ou vencida. Conecte de novo.")
                self._authenticated(d, con["cliente"], secret)
            else:
                raise OAuthError("unsupported_grant_type", "Só authorization_code e refresh_token.")
            access, renew = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            now = self.now()
            con.update(acesso=_hash(access), acesso_expira=int(now + ACCESS_VALID), renovar=_hash(renew), renovar_expira=int(now + RENEW_VALID))
            self._save(d)
        return {"access_token": access, "token_type": "Bearer", "expires_in": ACCESS_VALID, "refresh_token": renew, "scope": SCOPE}

    @staticmethod
    def _from_renewal(d, token):
        """O código da conexão deste token de renovação, ou None."""
        h = _hash(token)
        return next((k for k, x in d["conexoes"].items() if x.get("renovar") and secrets.compare_digest(x["renovar"], h)), None)

    @staticmethod
    def _authenticated(d, client, secret):
        """O cliente registrado como confidencial precisa mandar o segredo, também quando o pedido vem sem o client_id: o código e a
        renovação dele não valem sem isso."""
        cli = d["clientes"].get(client) or {}
        if cli.get("segredo") and not (secret and secrets.compare_digest(cli["segredo"], _hash(secret))):
            raise OAuthError("invalid_client", "Segredo do cliente inválido.", 401)

    # ---------------------------------------------------------------- conexões
    def connection(self, token):
        """A conexão do token de acesso (vale até expirar, e enquanto quem aprovou está na casa), ou None."""
        if not token:
            return None
        h = _hash(token)
        with self.lock:
            cid, c = next(((k, c) for k, c in self._read()["conexoes"].items() if c.get("acesso") and secrets.compare_digest(c["acesso"], h)), (None, None))
        if not c or c.get("acesso_expira", 0) < self.now() or self.has_left(c.get("pessoa")):  # fora da trava: pergunta ao Home Assistant
            return None
        with self.lock:
            d = self._read()
            c = d["conexoes"].get(cid)
            if not c:  # desconectada no meio
                return None
            now = int(self.now())
            c["usado"] = now
            if now - self._saved_used.get(cid, 0) >= 60:  # grava o "usou há pouco" no máximo a cada minuto
                self._saved_used[cid] = now
                self._save(d)
            return dict(c, id=cid)

    def origins(self, con):
        """Os sites da IA conectada, pelos endereços de volta que ela registrou: só eles podem chamar o conector de dentro de um navegador."""
        with self.lock:
            uris = (self._read()["clientes"].get(con.get("cliente")) or {}).get("redirect_uris") or []
        return {f"{p.scheme}://{p.netloc}".lower() for p in map(urllib.parse.urlparse, uris)}

    def from_claude(self, con, d=None):
        """A conexão é a do Claude de fora (claude.ai, o do computador e o do celular), que entra pelos endereços da Anthropic?
        O Claude Code não: ele volta para o localhost e chama do computador da pessoa."""
        if d is None:
            with self.lock:
                d = self._read()
        uris = (d["clientes"].get(con.get("cliente")) or {}).get("redirect_uris") or []
        hosts = tables.claude_hosts()
        return bool(uris) and all(urllib.parse.urlparse(u).scheme == "https" and _host(u) in hosts for u in uris)

    def connections(self):
        with self.lock:
            d = self._read()
        alive = [(k, c, c.get("pessoa") or {}) for k, c in d["conexoes"].items() if c.get("renovar_expira", 0) >= self.now()]
        has_left = {pid: self.has_left(p) for pid, p in {p.get("id"): p for _k, _c, p in alive}.items()}  # uma pergunta por pessoa
        item_list = [{"id": k, "nome": c.get("nome", ""), "pessoa": p.get("nome", ""), "criado": _iso(c.get("criado")),
                  "usado": _iso(c.get("usado")), **({"so_ver": True} if c.get("so_ver") is True else {}), **({"claude": True} if self.from_claude(c, d) else {}), **({"saiu": True} if has_left[p.get("id")] else {})} for k, c, p in alive]
        return sorted(item_list, key=lambda c: c["usado"] or "", reverse=True)

    def choose(self, conid, view_only):
        """Só ver ou Ver e mudar numa conexão que já existe; vale na chamada seguinte dela."""
        with self.lock:
            d = self._read()
            c = d["conexoes"].get(str(conid or ""))
            if not c:
                raise LookupError("Essa conexão não existe mais.")
            if (c.get("so_ver") is True) != (view_only is True):
                c.pop("so_ver", None)
                if view_only is True:
                    c["so_ver"] = True
                self._save(d)
        self.log("Conector MCP:", c.get("nome"), "em", "Só ver" if view_only is True else "Ver e mudar")
        return c

    def disconnect(self, conid):
        with self.lock:
            d = self._read()
            c = d["conexoes"].pop(str(conid or ""), None)
            if not c:
                raise LookupError("Essa conexão não existe mais.")
            self._save(d)
        self.log("Conector MCP:", c.get("nome"), "desconectado")
        return c

    def forget_all(self):
        """O Desconectar todas: as conexões, os pedidos e os códigos aprovados que ninguém trocou saem; para voltar, cada IA conecta de novo. Devolve
        quantas eram."""
        with self.lock:
            d = self._read()
            n = len(d["conexoes"])
            d["conexoes"] = {}
            self._save(d)
            self.requests.clear()
            self.codes.clear()
        self.log("Conector MCP: todas as IAs desconectadas", f"({n})")
        return n


def page(title, body, script=""):
    """A página do pedido (pública, na porta do webhook): simples, no claro ou no escuro do aparelho."""
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><meta name="robots" content="noindex"><title>{title} · CorrerIA</title><style>
:root{{--bg:#0f1318;--card:#151a21;--tx:#e9ebef;--mut:#9aa1ad;--cor:#FFB547;--bd:#242b35}}
@media (prefers-color-scheme:light){{:root{{--bg:#f2f4f7;--card:#fff;--tx:#14171c;--mut:#5d6470;--bd:#e3e7ec;--cor:#80591f}}}}
*{{box-sizing:border-box}}body{{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:var(--bg);color:var(--tx);
font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;padding:16px}}
main{{width:100%;max-width:420px;background:var(--card);border:1px solid var(--bd);border-radius:18px;padding:28px 22px;text-align:center}}
.marca{{font-weight:800;letter-spacing:-.02em;font-size:20px;margin:0 0 18px;color:var(--tx)}}.marca span{{color:var(--cor)}}
h1{{font-size:21px;margin:0 0 10px}}p{{color:var(--mut);margin:0 0 14px}}b{{color:var(--tx)}}
.codigo{{font:800 44px/1 ui-monospace,Menlo,monospace;letter-spacing:.18em;color:var(--cor);margin:18px 0 20px}}
.espera{{display:inline-flex;gap:6px;margin-top:6px}}.espera i{{width:8px;height:8px;border-radius:50%;background:var(--mut);animation:p 1.2s infinite}}
.espera i:nth-child(2){{animation-delay:.2s}}.espera i:nth-child(3){{animation-delay:.4s}}@keyframes p{{0%,80%,100%{{opacity:.25}}40%{{opacity:1}}}}
</style></head><body><main><p class="marca">Correr<span>IA</span></p>{body}</main>{script}</body></html>"""

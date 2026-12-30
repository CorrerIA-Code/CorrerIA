"""A porta de fora: o certificado, o túnel e a conferência do endereço."""
import http.client
import ipaddress
import json
import os
import re
import secrets
import socket
import ssl
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from services import access_log
from integrations import chrome
from ai import oauth
from services import coding_queue
from integrations import whatsapp
from ai import mcp_server
import context
from data import store, tables
from integrations import alexa_devices, mcp_protocol, outside_mcp, sensors
from services import coding, config, incoming
import settings

# ---------------------------------------------------------------- o webhook da Meta (porta 8443)

def certificate():
    """Os arquivos do certificado (do Duck DNS ou do Let's Encrypt), se existirem."""
    for cert, key in (("fullchain.pem", "privkey.pem"), ("cert.pem", "key.pem")):
        a, b = os.path.join(settings.SSL_DIR, cert), os.path.join(settings.SSL_DIR, key)
        if os.path.isfile(a) and os.path.isfile(b):
            return a, b
    return None


# A última conexão que chegou de fora de casa na porta pública, e se o https fechou, para saber se o problema é o caminho até aqui (o roteador, o
# Duck DNS) ou o certificado
OUT_MARK = {"em": None, "ok": None, "erro": "", "via": ""}  # via: porta (a pública) ou tunel (o da Cloudflare)
TUNNEL = {"em": None}  # A última conexão que chegou pelo túnel
# A hora fica no /data, para não voltar ao amarelo «Nada chegou pelo túnel desde que o app abriu» a cada atualização; gravada no máximo uma vez por
# minuto
TUNNEL_PATH = os.path.join(settings.DATA_DIR, "tunel.json")
_TUNNEL_DISK = {"lido": False, "gravado": 0.0}


def tunnel_at():
    """A última conexão pelo túnel: a desta vez ou, logo depois de abrir, a guardada no /data."""
    if not _TUNNEL_DISK["lido"]:
        _TUNNEL_DISK["lido"] = True
        at = store.read_json(TUNNEL_PATH).get("em")
        if TUNNEL["em"] is None and isinstance(at, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", at):
            TUNNEL["em"] = at
    return TUNNEL["em"]


def from_outside(ip):
    """Um endereço da internet (não da rede da casa nem deste computador)."""
    try:
        a = ipaddress.ip_address(str(ip).split("%")[0])
    except ValueError:
        return False
    a = a.ipv4_mapped or a if a.version == 6 else a
    return a.is_global


def tls_reason(e):
    """O porquê de o https não fechar, em poucas palavras."""
    t = str(getattr(e, "reason", "") or e).upper()
    if "CERTIFICATE" in t or "UNKNOWN_CA" in t or "BAD_CERT" in t:
        return "o aparelho recusou o certificado"
    if "WRONG_VERSION" in t or "HTTP_REQUEST" in t:
        return "chegou sem https"
    if "TIMED OUT" in t or isinstance(e, socket.timeout):
        return "demorou demais"
    return "o https não fechou"


def note_outside(ip, ok, error="", via="porta"):
    if from_outside(ip):
        OUT_MARK.update(em=settings.now_iso(), ok=ok, erro=error, via=via)
        if via == "tunel":
            TUNNEL["em"] = OUT_MARK["em"]
            _TUNNEL_DISK["lido"] = True
            if time.monotonic() - _TUNNEL_DISK["gravado"] >= 60:
                _TUNNEL_DISK["gravado"] = time.monotonic()
                try:
                    store.write_file(TUNNEL_PATH, json.dumps({"em": TUNNEL["em"]}))
                except OSError as e:
                    settings.log(f"túnel: não gravei a hora da última conexão ({e})")


def certificate_checks(address, name):
    """O certificado é do endereço público (ou de um curinga *.dominio dele)? None: não dá para saber."""
    host = (urllib.parse.urlparse(address or "").hostname or "").lower()
    name = (name or "").lower()
    if not host or not name:
        return None
    return host == name or (name.startswith("*.") and host.endswith(name[1:]) and host.count(".") == name.count("."))


class WithCeiling(ThreadingHTTPServer):
    """A porta que a internet alcança atende até TETO ligações ao mesmo tempo, e PER_ADDRESS de um mesmo endereço de fora; a que passa disso
    fecha na hora. Sem isso, quem abrisse milhares de ligações devagar pararia o app inteiro. Um endereço da rede de casa (o túnel, o
    roteador que não diz quem chamou) só conta no total."""
    daemon_threads = True
    request_queue_size = 128
    CEILING, PER_ADDRESS = 200, 40

    def __init__(self, *a, **kw):
        self._open_ones, self._door, self._notified = {}, threading.Lock(), None
        super().__init__(*a, **kw)

    def process_request(self, request, client_address):
        src = client_address[0]
        with self._door:
            full_screen = sum(self._open_ones.values()) >= self.CEILING or (self._open_ones.get(src, 0) >= self.PER_ADDRESS and _from_internet(src))
            if not full_screen:
                self._open_ones[src] = self._open_ones.get(src, 0) + 1
            notifies = full_screen and (self._notified is None or time.monotonic() - self._notified > 3600)  # uma linha por hora no registro
            if notifies:
                self._notified = time.monotonic()
        if full_screen:
            if notifies:
                settings.log("Porta pública: ligações demais ao mesmo tempo; as que passam do limite são fechadas")
            return self.shutdown_request(request)
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._left(src)
            raise
        return None

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._left(client_address[0])

    def _left(self, src):
        with self._door:
            n = self._open_ones.get(src, 0) - 1
            if n > 0:
                self._open_ones[src] = n
            else:
                self._open_ones.pop(src, None)


def _from_internet(ip):
    try:
        return ipaddress.ip_address(ip).is_global
    except ValueError:
        return False


class WebhookServer(WithCeiling):
    """https com o certificado de /ssl (relido quando o Duck DNS renova); sem certificado, http."""
    daemon_threads = True
    _ctx, _mtime = None, None

    def context(self):
        cc = certificate()
        if not cc:
            return None
        mt = (os.path.getmtime(cc[0]), os.path.getmtime(cc[1]))
        if self._ctx is None or mt != self._mtime:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            ctx.load_cert_chain(*cc)
            self._ctx, self._mtime = ctx, mt
            settings.log("Webhook: certificado", os.path.basename(cc[0]), "carregado")
        return self._ctx

    def get_request(self):
        conn, addr = self.socket.accept()
        try:
            ctx = self.context()
        except (OSError, ssl.SSLError) as e:
            settings.log("Webhook: certificado inválido:", e)
            ctx = None
        if ctx:
            conn = ctx.wrap_socket(conn, server_side=True, do_handshake_on_connect=False)
        return conn, addr

    def handle_error(self, request, client_address):
        pass  # robôs da internet batendo na porta: sem barulho no registro


def request_page(p):
    code, pid = p["codigo"], json.dumps(p["id"])
    body = f"""<h1>Conectar o {html_esc(p['nome'])}</h1>
<p>Abra o <b>CorrerIA</b> no Home Assistant e aprove o pedido com este código:</p>
<p class="code-number" id="code-number">{code}</p>
<p id="msg"><span class="waiting" aria-label="Esperando"><i></i><i></i><i></i></span></p>"""
    script = f"""<script>(function(){{var id={pid};function ver(){{fetch('/autorizar/estado?p='+encodeURIComponent(id),{{cache:'no-store'}})
.then(function(r){{return r.json()}}).then(function(j){{if(j.ir){{document.getElementById('msg').textContent=j.estado==='aprovado'?'Aprovado. Voltando…':'Recusado.';
location.replace(j.ir);return}}if(j.estado==='vencido'){{document.getElementById('msg').textContent='O pedido venceu. Conecte de novo.';return}}
setTimeout(ver,2000)}}).catch(function(){{setTimeout(ver,4000)}})}}setTimeout(ver,1500)}})();</script>"""
    return oauth.page("Conectar", body, script)


def html_esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


class Webhook(BaseHTTPRequestHandler):
    server_version = "CorrerIA"
    sys_version = ""

    def setup(self):
        self.request.settimeout(15)
        ip = self.client_address[0] if self.client_address else ""
        if isinstance(self.request, ssl.SSLSocket):
            try:
                self.request.do_handshake()
            except (OSError, ssl.SSLError) as e:
                note_outside(ip, False, tls_reason(e))
                raise
        note_outside(ip, True)
        super().setup()

    def log_message(self, fmt, *args):
        if settings.DEV and settings.LOG_HTTP:
            settings.log("Webhook:", self.address_string(), fmt % args)

    def full_path(self):
        return urllib.parse.urlparse(self.path).path.rstrip("/") or "/"

    def who(self):
        """O IP de quem chamou (pelo túnel, o que a Cloudflare diz)."""
        return self.client_address[0] if self.client_address else ""

    def from_where(self):
        """O endereço de quem chamou, só quando dá para confiar nele (access_log.py)."""
        return access_log.from_where(self.who())

    def base(self):
        """O endereço como quem chamou escreveu (o Claude confere que o recurso é igual ao que a pessoa colou)."""
        host = re.sub(r"[^A-Za-z0-9.\-:\[\]]", "", self.headers.get("Host") or "") or f"localhost:{settings.WEBHOOK_PORT}"
        proto = "https" if isinstance(self.request, ssl.SSLSocket) else ("https" if self.headers.get("X-Forwarded-Proto") == "https" else "http")
        return f"{proto}://{host}"

    def answer(self, status, text="", kind="text/plain; charset=utf-8", extra=None):
        body = text.encode() if isinstance(text, str) else text
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def json(self, status, obj, extra=None):
        self.answer(status, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8",
                       {"Cache-Control": "no-store", **(extra or {})})

    def html(self, status, text):
        self.answer(status, text, "text/html; charset=utf-8", {
            "Cache-Control": "no-store", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'"})

    def dimension(self):
        """O Content-Length do pedido; -1 quando não é um número nem positivo (o pedido é recusado com 400)."""
        try:
            return max(-1, int(self.headers.get("Content-Length") or 0))
        except ValueError:
            return -1

    def read_body(self, maximum):
        n = self.dimension()
        if n < 0:
            raise ValueError("Tamanho do pedido inválido.")
        if n > maximum:
            raise OverflowError("O pedido é grande demais.")
        return self.rfile.read(n) if n else b""

    def mcp_enabled(self):
        return config.load_config()["mcp"]

    # ---- GET
    def do_GET(self):
        p = self.full_path()
        if p == "/webhook":
            return self.get_webhook()
        if p.startswith("/alexa/"):  # A gravação que a Amazon vem buscar
            sound = alexa_devices.ALEXA.audio(p[7:].removesuffix(".mp3"))
            return self.answer(200, sound, "audio/mpeg", {"Cache-Control": "no-store"}) if sound else self.answer(404)
        if not self.mcp_enabled():
            return self.answer(404)
        if p in ("/.well-known/oauth-protected-resource", "/.well-known/oauth-protected-resource/mcp"):
            return self.json(200, oauth.Authorization.feature(self.base()))
        if p in ("/.well-known/oauth-authorization-server", "/.well-known/openid-configuration",
                 "/.well-known/oauth-authorization-server/mcp", "/.well-known/openid-configuration/mcp"):
            return self.json(200, oauth.Authorization.server(self.base()))
        if p == "/autorizar":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try:
                return self.html(200, request_page(mcp_server.AUT.ask_for(q, self.base(), ip=self.who())))
            except oauth.OAuthError as e:
                if e.go_to:
                    return self.answer(302, "", extra={"Location": e.go_to, "Cache-Control": "no-store"})
                return self.html(400, oauth.page("Não deu", f"<h1>Não deu para conectar</h1><p>{html_esc(e.description)}</p>"))
        if p == "/autorizar/estado":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            return self.json(200, mcp_server.AUT.situation((q.get("p") or [""])[0]))
        if p == "/mcp":
            return self.answer(405, "", extra={"Allow": "POST"})
        return self.answer(404)

    def get_webhook(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        mode, tok, challenge = (q.get(k, [""])[0] for k in ("hub.mode", "hub.verify_token", "hub.challenge"))
        c = config.load_config()
        if mode == "subscribe" and tok and secrets.compare_digest(tok.encode(), str(c["verificacao"]).encode()):  # bytes: o token fora do ASCII não dá erro
            settings.STATE["verificado_em"] = settings.now_iso()
            settings.log("Webhook: a Meta confirmou o endereço")
            return self.answer(200, challenge)
        return self.answer(403)

    # ---- POST
    def do_POST(self):
        p = self.full_path()
        if p == "/webhook":
            return self.post_webhook()
        if p in ("/ajudante/entrar", "/ajudante/vez"):  # O ajudante do computador
            return self.post_helper(p)
        if not self.mcp_enabled() or p not in ("/registrar", "/token", "/mcp"):
            return self.answer(404)
        try:
            body = self.read_body(settings.MAX_MCP)
        except OverflowError:
            return self.answer(413)
        except ValueError:
            return self.answer(400)
        if p == "/mcp":
            return self.post_mcp(body)
        try:
            if p == "/registrar":
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    raise oauth.OAuthError("invalid_client_metadata", "JSON inválido.") from None
                return self.json(201, mcp_server.AUT.record(data, ip=self.who()))
            kind = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if kind == "application/json":
                try:
                    form = json.loads(body or b"{}")
                except ValueError:
                    form = {}
                form = form if isinstance(form, dict) else {}
            else:
                form = {k: v[0] for k, v in urllib.parse.parse_qs(body.decode("utf-8", "replace")).items()}
            return self.json(200, mcp_server.AUT.replace(form, self.headers.get("Authorization") or ""), {"Pragma": "no-cache"})
        except oauth.OAuthError as e:
            extra = {401: {"WWW-Authenticate": 'Basic realm="CorrerIA"'}, 429: {"Retry-After": "60"}}.get(e.status, {})
            return self.json(e.status, e.json(), extra)

    def post_helper(self, p):
        try:
            body = self.read_body(coding_queue.MAX_BODY)
        except OverflowError:
            return self.answer(413)
        except ValueError:
            return self.answer(400)
        if p == "/ajudante/entrar":
            r = coding.PROG.enter(body)
            return self.json(200, r) if r else self.answer(403)
        status, resp, subscription = coding.PROG.occasion(self.headers.get("X-Ajudante"), body)
        return self.answer(status, resp, "application/json; charset=utf-8", {"Cache-Control": "no-store", "X-Ajudante": subscription})

    def post_mcp(self, body):
        h = self.headers.get("Authorization") or ""
        token = h[7:].strip() if h.startswith("Bearer ") else ""
        con = mcp_server.AUT.connection(token)
        if not con:
            meta = f'{self.base()}/.well-known/oauth-protected-resource/mcp'
            notice = f'Bearer resource_metadata="{meta}"' + (', error="invalid_token"' if token else "")
            return self.json(401, {"erro": "Conecte pelo CorrerIA (aprovado no Home Assistant)."}, {"WWW-Authenticate": notice})
        if mcp_protocol.is_modern(self.headers.get(mcp_protocol.VERSION_HEADER)) and not self.known_origin(con):
            settings.log("Conector MCP:", con.get("nome") or "MCP", "recusado: o pedido veio de dentro de um site que não é o dele")
            return self.json(403, {"jsonrpc": "2.0", "error": {"code": -32600, "message": "Pedido de um site que não é o da IA conectada."}})
        mcp_server.check_access(con, self.from_where())
        status, resp = context.MCP.http(body, {"id": con["id"], "pessoa": con.get("pessoa") or {}, "cliente": con.get("nome") or "MCP", "so_ver": con.get("so_ver") is True,
                                         "claude": mcp_server.AUT.from_claude(con)}, self.headers)
        if resp is None:
            return self.answer(status)
        if isinstance(resp, str):
            return self.answer(status, resp, "text/event-stream", {"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
        return self.json(status, resp)

    def known_origin(self, con):
        """De dentro de um navegador, só o site da IA conectada, este endereço ou a própria máquina da pessoa. Quem não é navegador não diz a origem."""
        origin = str(self.headers.get("Origin") or "").strip().lower()
        try:
            return not origin or origin == self.base().lower() or urllib.parse.urlsplit(origin).hostname in ("localhost", "127.0.0.1", "::1") or origin in mcp_server.AUT.origins(con)
        except ValueError:  # não é um endereço
            return False

    def post_webhook(self):
        n = self.dimension()
        if n <= 0 or n > settings.MAX_BODY:
            return self.answer(413 if n > settings.MAX_BODY else 400)
        body = self.rfile.read(n)
        c = config.load_config()
        if not whatsapp.signature_ok(c["segredo"], body, self.headers.get("X-Hub-Signature-256")):
            settings.log("Webhook: assinatura inválida" + ("" if c["segredo"] else " (falta a chave secreta do aplicativo)"))
            # A Meta assina toda mensagem; assinada, mas sem conferir, a chave secreta não é a do app (o cartão do Webhook avisa). Sem o cabeçalho, é
            # outro alguém batendo no endereço: só o registro
            if str(self.headers.get("X-Hub-Signature-256") or "").startswith("sha256="):
                settings.STATE["assinatura_errada"] = settings.now_iso()
            return self.answer(401)
        try:
            data = json.loads(body)
        except ValueError:
            return self.answer(400)
        settings.STATE["ultimo_webhook"] = settings.now_iso()
        self.answer(200, "ok")  # a Meta quer o 200 logo; a resposta vai depois, pela API
        threading.Thread(target=incoming.receive, args=(data,), daemon=True).start()
        return None

    def do_DELETE(self):
        if self.full_path() == "/mcp" and self.mcp_enabled():
            return self.answer(405, "", extra={"Allow": "POST"})
        self.answer(404)
        return None

    def do_HEAD(self):
        self.answer(404)

    do_PUT = do_PATCH = do_OPTIONS = do_HEAD


def version_tuple(v):
    """"1.97.0" → (1, 97, 0); o que não é versão, (0,)."""
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", str(v).strip())
    return tuple(int(x) for x in m.groups()) if m else (0,)


# A saúde do endereço de fora. O app Duck DNS (parado, sem domínio ou com outro), se o nome existe e se leva ao IP da casa na internet. Conferida
# numa linha à parte, a cada 10 min, para a tela não esperar
OUTSIDE_IP = os.environ.get("CORRERIA_IP_DE_FORA", "")  # só para os testes: no lugar dos endereços da tabela
DUCK_SLUG = "core_duckdns"
HEALTH_SECONDS = 600
_health = {}
_health_lock = threading.Lock()
_ip_ha = {"v": "", "ate": 0.0}
# as redes de dentro de casa (o is_private do Python inclui as de exemplo da documentação, que valem nos testes)
HOME_NETWORKS = tuple(ipaddress.ip_network(r) for r in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8", "169.254.0.0/16"))


def supervisor_get(full_path, timeout=4):
    """O "data" de um GET no Supervisor (o papel padrão do app lê os /…/info)."""
    req = urllib.request.Request(f"{settings.SUPERVISOR}{full_path}", headers={"Authorization": f"Bearer {settings.TOKEN}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.loads(r.read() or b"{}")
    return d.get("data") if isinstance(d, dict) and isinstance(d.get("data"), dict) else {}


def ip_ha():
    """O IP do Home Assistant na rede de casa (a interface principal no /network/info), para o texto do app Cloudflared;
    guardado 1 hora (10 min quando não veio)."""
    now = time.time()
    if not settings.TOKEN or now < _ip_ha["ate"]:
        return _ip_ha["v"] if settings.TOKEN else ""
    ip = ""
    try:
        for i in supervisor_get("/network/info").get("interfaces") or []:
            if i.get("primary"):
                ip = next((x for x in (str(a).split("/")[0] for a in ((i.get("ipv4") or {}).get("address") or [])) if chrome.valid_ip(x)), "")
                break
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log("Não consegui o IP do Home Assistant no Supervisor:", e)
    _ip_ha.update(v=ip, ate=now + (3600 if ip else 600))
    return ip


def _ask_outside_ip(url):
    """O IP de quem pede, numa linha «ip=…» ou sozinho na resposta; "" no que não é um IPv4."""
    with urllib.request.urlopen(url, timeout=4) as r:
        lines = [line.strip() for line in r.read(4096).decode("ascii", "replace").splitlines() if line.strip()]
    found = next((line[3:].strip() for line in lines if line.startswith("ip=")), lines[0] if len(lines) == 1 else "")
    return found if chrome.valid_ip(found) else ""


def outside_ip():
    """O IP da casa na internet (IPv4), como os outros sites a veem; "" quando não veio. O segundo serviço só é perguntado quando o primeiro não responde. O IP não vai para o
    registro, e na tela só aparece para quem administra (o saudes)."""
    failed = None
    for url in [OUTSIDE_IP] if OUTSIDE_IP else [tables.address(name) for name in tables.OUTSIDE_IP]:
        try:
            if ip := _ask_outside_ip(url):
                return ip
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            failed = e
    if failed:
        raise failed
    return ""


def duck_dns(host):
    """O app Duck DNS do Home Assistant para este nome: "parado", "sem_dominio", "outro_dominio" ou "" (certo, não
    instalado ou sem como saber). Os domínios só quando o Supervisor mostra as opções do app (o token dele não sai daqui)."""
    try:
        d = supervisor_get(f"/addons/{DUCK_SLUG}/info")
    except urllib.error.HTTPError as e:
        e.close()
        return ""
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log("Não consegui ver o app Duck DNS no Supervisor:", e)
        return ""
    app_state = str(d.get("state") or "")
    if app_state in ("stopped", "error"):
        return "parado"
    op = d.get("options")
    if app_state != "started" or not isinstance(op, dict) or not isinstance(op.get("domains"), list):
        return ""
    short = lambda x: str(x).strip().lower().removesuffix(".duckdns.org")
    doms = {short(x) for x in op["domains"] if str(x).strip()}
    return "sem_dominio" if not doms else "" if short(host) in doms else "outro_dominio"


def check_address(host):
    """A saúde de um endereço de fora: duck (duck_dns), existe (o nome tem IP na internet; None sem como saber), casa (o
    IP da casa na internet) e leva (o IP do endereço, quando não é o da casa). Um nome que leva a um IP da rede de casa
    (o DNS de casa que responde o IP de dentro) não é comparado."""
    v = {"duck": duck_dns(host) if host.endswith(".duckdns.org") else "", "existe": None, "casa": "", "leva": ""}
    ips = []
    try:
        ips = sorted({a[4][0] for a in socket.getaddrinfo(host, 443, 0, socket.SOCK_STREAM)})
        v["existe"] = bool(ips)
    except socket.gaierror as e:
        if e.errno in (socket.EAI_NONAME, getattr(socket, "EAI_NODATA", socket.EAI_NONAME)):
            v["existe"] = False
    except OSError:
        pass  # sem resposta: fica sem dizer se o endereço existe
    v4 = [x for x in ips if chrome.valid_ip(x)]
    if v4 and not any(any(ipaddress.ip_address(x) in r for r in HOME_NETWORKS) for x in v4):
        try:
            v["casa"] = outside_ip()
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            settings.log("Não consegui o IP da casa na internet:", e)
        if v["casa"] and v["casa"] not in v4:
            v["leva"] = v4[0]
    return v


def _run_health(host):
    v = None
    try:
        v = check_address(host)
    finally:
        with _health_lock:
            _health[host].update(v=v, indo=False)


def address_health(host):
    """A última conferência do endereço (None antes da primeira), sem esperar: passados 10 min, outra numa linha à parte.
    Só dentro do Home Assistant."""
    if not settings.TOKEN or not host:
        return None
    now = time.time()
    with _health_lock:
        x = _health.setdefault(host, {"em": 0.0, "v": None, "indo": False})
        if not x["indo"] and now - x["em"] >= HEALTH_SECONDS:
            x.update(em=now, indo=True)
            threading.Thread(target=_run_health, args=(host,), daemon=True).start()
        return x["v"]


def _host(address):
    try:
        return (urllib.parse.urlsplit(address or "").hostname or "").lower()
    except ValueError:
        return ""


def healths(c):
    """A saúde de cada endereço de fora ligado (o do webhook e o do conector), pelo nome; o que vem pelo túnel da
    Cloudflare fica de fora (lá, o nome e o https são dela). Os IPs só para quem administra."""
    admin = outside_mcp.admin_request()
    tunnel = _host(c["endereco_mcp"]) if c["tunel"] else ""
    out = {}
    for is_enabled, end in ((config.wa_enabled(c), c["endereco"]), (c["mcp"], c["endereco_mcp"])):
        h = _host(end) if is_enabled else ""
        if h and h != tunnel and h not in out:
            v = address_health(h)
            if v:
                out[h] = v if admin else {k: x for k, x in v.items() if k not in ("casa", "leva")}
    return out


def _address_cert(cc, address):
    due, name = sensors.certificate_validity(cc[0]) if cc else (None, "")
    return {"cert_nome": name, "cert_vence": due.isoformat(timespec="seconds") if due else None,
            "cert_confere": certificate_checks(address, name)}


def screen_outlook():
    """O código do login do Outlook liga uma conta à casa: só volta para quem administra."""
    o = context.MICROSOFT.public_item()
    return o if not o["codigo"] or outside_mcp.admin_request() else dict(o, codigo="", pagina="")


class WebhookTunnel(Webhook):
    """A porta pública para o túnel da Cloudflare (o app Cloudflared do Home Assistant): as mesmas rotas, em http e
    só na rede de casa. O https e o certificado são os da Cloudflare, na porta 443 (a única que o Claude aceita), sem abrir
    porta no roteador. Quem chamou vem no CF-Connecting-IP, que só a Cloudflare põe."""

    def setup(self):
        self.request.settimeout(15)
        BaseHTTPRequestHandler.setup(self)

    def parse_request(self):
        ok = super().parse_request()
        if ok:
            note_outside((self.headers.get("CF-Connecting-IP") or "").strip(), True, via="tunel")
        return ok

    def who(self):
        return (self.headers.get("CF-Connecting-IP") or "").strip() or Webhook.who(self)

    def from_where(self):
        return access_log.from_where(Webhook.who(self), self.headers.get("CF-Connecting-IP") or "", ip_ha)

    def base(self):
        """Pelo túnel é sempre https (o da Cloudflare); sem um nome de verdade no Host, o endereço público."""
        host = re.sub(r"[^A-Za-z0-9.\-:\[\]]", "", self.headers.get("Host") or "")
        name = host.rsplit(":", 1)[0].strip("[]") if host.count(":") <= 1 or host.startswith("[") else host
        if "." not in name or _e_ip(name):
            host = urllib.parse.urlparse(config.load_config()["endereco_mcp"]).netloc or host or f"localhost:{settings.TUNNEL_PORT}"
        return f"https://{host}"


def _e_ip(t):
    try:
        ipaddress.ip_address(t)
        return True
    except ValueError:
        return False


TUNNEL_SERVER = {"s": None}
TUNNEL_LOCK = threading.Lock()


def start_tunnel(enable):
    """Abre (ou fecha) a porta do túnel. Ela não vai para a internet: o app Cloudflared chega nela pela rede de casa."""
    with TUNNEL_LOCK:
        s = TUNNEL_SERVER["s"]
        if enable and not s:
            try:
                s = WithCeiling(("0.0.0.0", settings.TUNNEL_PORT), WebhookTunnel)
            except OSError as e:
                settings.log("Túnel: não consegui abrir a porta", settings.TUNNEL_PORT, e)
                return
            TUNNEL_SERVER["s"] = s
            threading.Thread(target=s.serve_forever, daemon=True).start()
            settings.log(f"Túnel: porta {settings.TUNNEL_PORT} aberta (http, para o app Cloudflared)")
        elif not enable and s:
            TUNNEL_SERVER["s"] = None
            threading.Thread(target=lambda: (s.shutdown(), s.server_close()), daemon=True).start()
            settings.log("Túnel: porta fechada")

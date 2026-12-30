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

def certificado():
    """Os arquivos do certificado (do Duck DNS ou do Let's Encrypt), se existirem."""
    for cert, chave in (("fullchain.pem", "privkey.pem"), ("cert.pem", "key.pem")):
        a, b = os.path.join(settings.SSL_DIR, cert), os.path.join(settings.SSL_DIR, chave)
        if os.path.isfile(a) and os.path.isfile(b):
            return a, b
    return None


# A última conexão que chegou de fora de casa na porta pública, e se o https fechou, para saber se o problema é o caminho até aqui (o roteador, o
# Duck DNS) ou o certificado
FORA = {"em": None, "ok": None, "erro": "", "via": ""}  # via: porta (a pública) ou tunel (o da Cloudflare)
TUNEL = {"em": None}  # A última conexão que chegou pelo túnel
# A hora fica no /data, para não voltar ao amarelo «Nada chegou pelo túnel desde que o app abriu» a cada atualização; gravada no máximo uma vez por
# minuto
TUNEL_ARQ = os.path.join(settings.DATA_DIR, "tunel.json")
_TUNEL_DISCO = {"lido": False, "gravado": 0.0}


def tunel_em():
    """A última conexão pelo túnel: a desta vez ou, logo depois de abrir, a guardada no /data."""
    if not _TUNEL_DISCO["lido"]:
        _TUNEL_DISCO["lido"] = True
        em = store.ler_json(TUNEL_ARQ).get("em")
        if TUNEL["em"] is None and isinstance(em, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", em):
            TUNEL["em"] = em
    return TUNEL["em"]


def de_fora(ip):
    """Um endereço da internet (não da rede da casa nem deste computador)."""
    try:
        a = ipaddress.ip_address(str(ip).split("%")[0])
    except ValueError:
        return False
    a = a.ipv4_mapped or a if a.version == 6 else a
    return a.is_global


def motivo_tls(e):
    """O porquê de o https não fechar, em poucas palavras."""
    t = str(getattr(e, "reason", "") or e).upper()
    if "CERTIFICATE" in t or "UNKNOWN_CA" in t or "BAD_CERT" in t:
        return "o aparelho recusou o certificado"
    if "WRONG_VERSION" in t or "HTTP_REQUEST" in t:
        return "chegou sem https"
    if "TIMED OUT" in t or isinstance(e, socket.timeout):
        return "demorou demais"
    return "o https não fechou"


def anotar_fora(ip, ok, erro="", via="porta"):
    if de_fora(ip):
        FORA.update(em=settings.agora_iso(), ok=ok, erro=erro, via=via)
        if via == "tunel":
            TUNEL["em"] = FORA["em"]
            _TUNEL_DISCO["lido"] = True
            if time.monotonic() - _TUNEL_DISCO["gravado"] >= 60:
                _TUNEL_DISCO["gravado"] = time.monotonic()
                try:
                    store.gravar_arquivo(TUNEL_ARQ, json.dumps({"em": TUNEL["em"]}))
                except OSError as e:
                    settings.log(f"túnel: não gravei a hora da última conexão ({e})")


def certificado_confere(endereco, nome):
    """O certificado é do endereço público (ou de um curinga *.dominio dele)? None: não dá para saber."""
    host = (urllib.parse.urlparse(endereco or "").hostname or "").lower()
    nome = (nome or "").lower()
    if not host or not nome:
        return None
    return host == nome or (nome.startswith("*.") and host.endswith(nome[1:]) and host.count(".") == nome.count("."))


class ComTeto(ThreadingHTTPServer):
    """A porta que a internet alcança atende até TETO ligações ao mesmo tempo, e DO_LUGAR de um mesmo endereço de fora; a que passa disso
    fecha na hora. Sem isso, quem abrisse milhares de ligações devagar pararia o app inteiro. Um endereço da rede de casa (o túnel, o
    roteador que não diz quem chamou) só conta no total."""
    daemon_threads = True
    request_queue_size = 128
    TETO, DO_LUGAR = 200, 40

    def __init__(self, *a, **kw):
        self._abertas, self._porta, self._avisou = {}, threading.Lock(), None
        super().__init__(*a, **kw)

    def process_request(self, request, client_address):
        de = client_address[0]
        with self._porta:
            cheia = sum(self._abertas.values()) >= self.TETO or (self._abertas.get(de, 0) >= self.DO_LUGAR and _da_internet(de))
            if not cheia:
                self._abertas[de] = self._abertas.get(de, 0) + 1
            avisa = cheia and (self._avisou is None or time.monotonic() - self._avisou > 3600)  # uma linha por hora no registro
            if avisa:
                self._avisou = time.monotonic()
        if cheia:
            if avisa:
                settings.log("Porta pública: ligações demais ao mesmo tempo; as que passam do limite são fechadas")
            return self.shutdown_request(request)
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._saiu(de)
            raise
        return None

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._saiu(client_address[0])

    def _saiu(self, de):
        with self._porta:
            n = self._abertas.get(de, 0) - 1
            if n > 0:
                self._abertas[de] = n
            else:
                self._abertas.pop(de, None)


def _da_internet(ip):
    try:
        return ipaddress.ip_address(ip).is_global
    except ValueError:
        return False


class ServidorWebhook(ComTeto):
    """https com o certificado de /ssl (relido quando o Duck DNS renova); sem certificado, http."""
    daemon_threads = True
    _ctx, _mtime = None, None

    def contexto(self):
        cc = certificado()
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
            ctx = self.contexto()
        except (OSError, ssl.SSLError) as e:
            settings.log("Webhook: certificado inválido:", e)
            ctx = None
        if ctx:
            conn = ctx.wrap_socket(conn, server_side=True, do_handshake_on_connect=False)
        return conn, addr

    def handle_error(self, request, client_address):
        pass  # robôs da internet batendo na porta: sem barulho no registro


def pagina_pedido(p):
    codigo, pid = p["codigo"], json.dumps(p["id"])
    corpo = f"""<h1>Conectar o {html_esc(p['nome'])}</h1>
<p>Abra o <b>CorrerIA</b> no Home Assistant e aprove o pedido com este código:</p>
<p class="codigo" id="codigo">{codigo}</p>
<p id="msg"><span class="espera" aria-label="Esperando"><i></i><i></i><i></i></span></p>"""
    script = f"""<script>(function(){{var id={pid};function ver(){{fetch('/autorizar/estado?p='+encodeURIComponent(id),{{cache:'no-store'}})
.then(function(r){{return r.json()}}).then(function(j){{if(j.ir){{document.getElementById('msg').textContent=j.estado==='aprovado'?'Aprovado. Voltando…':'Recusado.';
location.replace(j.ir);return}}if(j.estado==='vencido'){{document.getElementById('msg').textContent='O pedido venceu. Conecte de novo.';return}}
setTimeout(ver,2000)}}).catch(function(){{setTimeout(ver,4000)}})}}setTimeout(ver,1500)}})();</script>"""
    return oauth.pagina("Conectar", corpo, script)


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
                anotar_fora(ip, False, motivo_tls(e))
                raise
        anotar_fora(ip, True)
        super().setup()

    def log_message(self, fmt, *args):
        if settings.DEV and settings.LOG_HTTP:
            settings.log("Webhook:", self.address_string(), fmt % args)

    def caminho(self):
        return urllib.parse.urlparse(self.path).path.rstrip("/") or "/"

    def quem(self):
        """O IP de quem chamou (pelo túnel, o que a Cloudflare diz)."""
        return self.client_address[0] if self.client_address else ""

    def de_onde(self):
        """O endereço de quem chamou, só quando dá para confiar nele (access_log.py)."""
        return access_log.de_onde(self.quem())

    def base(self):
        """O endereço como quem chamou escreveu (o Claude confere que o recurso é igual ao que a pessoa colou)."""
        host = re.sub(r"[^A-Za-z0-9.\-:\[\]]", "", self.headers.get("Host") or "") or f"localhost:{settings.PORTA_WEBHOOK}"
        proto = "https" if isinstance(self.request, ssl.SSLSocket) else ("https" if self.headers.get("X-Forwarded-Proto") == "https" else "http")
        return f"{proto}://{host}"

    def responder(self, status, texto="", tipo="text/plain; charset=utf-8", extra=None):
        corpo = texto.encode() if isinstance(texto, str) else texto
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)

    def json(self, status, obj, extra=None):
        self.responder(status, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8",
                       {"Cache-Control": "no-store", **(extra or {})})

    def html(self, status, texto):
        self.responder(status, texto, "text/html; charset=utf-8", {
            "Cache-Control": "no-store", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'"})

    def tamanho(self):
        """O Content-Length do pedido; -1 quando não é um número nem positivo (o pedido é recusado com 400)."""
        try:
            return max(-1, int(self.headers.get("Content-Length") or 0))
        except ValueError:
            return -1

    def ler_corpo(self, maximo):
        n = self.tamanho()
        if n < 0:
            raise ValueError("Tamanho do pedido inválido.")
        if n > maximo:
            raise OverflowError("O pedido é grande demais.")
        return self.rfile.read(n) if n else b""

    def mcp_ligado(self):
        return config.ler_config()["mcp"]

    # ---- GET
    def do_GET(self):
        p = self.caminho()
        if p == "/webhook":
            return self.get_webhook()
        if p.startswith("/alexa/"):  # A gravação que a Amazon vem buscar
            som = alexa_devices.ALEXA.audio(p[7:].removesuffix(".mp3"))
            return self.responder(200, som, "audio/mpeg", {"Cache-Control": "no-store"}) if som else self.responder(404)
        if not self.mcp_ligado():
            return self.responder(404)
        if p in ("/.well-known/oauth-protected-resource", "/.well-known/oauth-protected-resource/mcp"):
            return self.json(200, oauth.Autorizacao.recurso(self.base()))
        if p in ("/.well-known/oauth-authorization-server", "/.well-known/openid-configuration",
                 "/.well-known/oauth-authorization-server/mcp", "/.well-known/openid-configuration/mcp"):
            return self.json(200, oauth.Autorizacao.servidor(self.base()))
        if p == "/autorizar":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try:
                return self.html(200, pagina_pedido(mcp_server.AUT.pedir(q, self.base(), ip=self.quem())))
            except oauth.ErroOAuth as e:
                if e.ir:
                    return self.responder(302, "", extra={"Location": e.ir, "Cache-Control": "no-store"})
                return self.html(400, oauth.pagina("Não deu", f"<h1>Não deu para conectar</h1><p>{html_esc(e.descricao)}</p>"))
        if p == "/autorizar/estado":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            return self.json(200, mcp_server.AUT.situacao((q.get("p") or [""])[0]))
        if p == "/mcp":
            return self.responder(405, "", extra={"Allow": "POST"})
        return self.responder(404)

    def get_webhook(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        modo, tok, desafio = (q.get(k, [""])[0] for k in ("hub.mode", "hub.verify_token", "hub.challenge"))
        c = config.ler_config()
        if modo == "subscribe" and tok and secrets.compare_digest(tok.encode(), str(c["verificacao"]).encode()):  # bytes: o token fora do ASCII não dá erro
            settings.ESTADO["verificado_em"] = settings.agora_iso()
            settings.log("Webhook: a Meta confirmou o endereço")
            return self.responder(200, desafio)
        return self.responder(403)

    # ---- POST
    def do_POST(self):
        p = self.caminho()
        if p == "/webhook":
            return self.post_webhook()
        if p in ("/ajudante/entrar", "/ajudante/vez"):  # O ajudante do computador
            return self.post_ajudante(p)
        if not self.mcp_ligado() or p not in ("/registrar", "/token", "/mcp"):
            return self.responder(404)
        try:
            corpo = self.ler_corpo(settings.MAX_MCP)
        except OverflowError:
            return self.responder(413)
        except ValueError:
            return self.responder(400)
        if p == "/mcp":
            return self.post_mcp(corpo)
        try:
            if p == "/registrar":
                try:
                    dados = json.loads(corpo or b"{}")
                except ValueError:
                    raise oauth.ErroOAuth("invalid_client_metadata", "JSON inválido.") from None
                return self.json(201, mcp_server.AUT.registrar(dados, ip=self.quem()))
            tipo = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if tipo == "application/json":
                try:
                    form = json.loads(corpo or b"{}")
                except ValueError:
                    form = {}
                form = form if isinstance(form, dict) else {}
            else:
                form = {k: v[0] for k, v in urllib.parse.parse_qs(corpo.decode("utf-8", "replace")).items()}
            return self.json(200, mcp_server.AUT.trocar(form, self.headers.get("Authorization") or ""), {"Pragma": "no-cache"})
        except oauth.ErroOAuth as e:
            extra = {401: {"WWW-Authenticate": 'Basic realm="CorrerIA"'}, 429: {"Retry-After": "60"}}.get(e.status, {})
            return self.json(e.status, e.json(), extra)

    def post_ajudante(self, p):
        try:
            corpo = self.ler_corpo(coding_queue.MAX_CORPO)
        except OverflowError:
            return self.responder(413)
        except ValueError:
            return self.responder(400)
        if p == "/ajudante/entrar":
            r = coding.PROG.entrar(corpo)
            return self.json(200, r) if r else self.responder(403)
        status, resp, assinatura = coding.PROG.vez(self.headers.get("X-Ajudante"), corpo)
        return self.responder(status, resp, "application/json; charset=utf-8", {"Cache-Control": "no-store", "X-Ajudante": assinatura})

    def post_mcp(self, corpo):
        h = self.headers.get("Authorization") or ""
        token = h[7:].strip() if h.startswith("Bearer ") else ""
        con = mcp_server.AUT.conexao(token)
        if not con:
            meta = f'{self.base()}/.well-known/oauth-protected-resource/mcp'
            aviso = f'Bearer resource_metadata="{meta}"' + (', error="invalid_token"' if token else "")
            return self.json(401, {"erro": "Conecte pelo CorrerIA (aprovado no Home Assistant)."}, {"WWW-Authenticate": aviso})
        if mcp_protocol.is_modern(self.headers.get(mcp_protocol.VERSION_HEADER)) and not self.known_origin(con):
            settings.log("Conector MCP:", con.get("nome") or "MCP", "recusado: o pedido veio de dentro de um site que não é o dele")
            return self.json(403, {"jsonrpc": "2.0", "error": {"code": -32600, "message": "Pedido de um site que não é o da IA conectada."}})
        mcp_server.conferir_acesso(con, self.de_onde())
        status, resp = context.MCP.http(corpo, {"id": con["id"], "pessoa": con.get("pessoa") or {}, "cliente": con.get("nome") or "MCP", "so_ver": con.get("so_ver") is True,
                                         "claude": mcp_server.AUT.do_claude(con)}, self.headers)
        if resp is None:
            return self.responder(status)
        if isinstance(resp, str):
            return self.responder(status, resp, "text/event-stream", {"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
        return self.json(status, resp)

    def known_origin(self, con):
        """De dentro de um navegador, só o site da IA conectada, este endereço ou a própria máquina da pessoa. Quem não é navegador não diz a origem."""
        origin = str(self.headers.get("Origin") or "").strip().lower()
        try:
            return not origin or origin == self.base().lower() or urllib.parse.urlsplit(origin).hostname in ("localhost", "127.0.0.1", "::1") or origin in mcp_server.AUT.origins(con)
        except ValueError:  # não é um endereço
            return False

    def post_webhook(self):
        n = self.tamanho()
        if n <= 0 or n > settings.MAX_CORPO:
            return self.responder(413 if n > settings.MAX_CORPO else 400)
        corpo = self.rfile.read(n)
        c = config.ler_config()
        if not whatsapp.assinatura_ok(c["segredo"], corpo, self.headers.get("X-Hub-Signature-256")):
            settings.log("Webhook: assinatura inválida" + ("" if c["segredo"] else " (falta a chave secreta do aplicativo)"))
            # A Meta assina toda mensagem; assinada, mas sem conferir, a chave secreta não é a do app (o cartão do Webhook avisa). Sem o cabeçalho, é
            # outro alguém batendo no endereço: só o registro
            if str(self.headers.get("X-Hub-Signature-256") or "").startswith("sha256="):
                settings.ESTADO["assinatura_errada"] = settings.agora_iso()
            return self.responder(401)
        try:
            dados = json.loads(corpo)
        except ValueError:
            return self.responder(400)
        settings.ESTADO["ultimo_webhook"] = settings.agora_iso()
        self.responder(200, "ok")  # a Meta quer o 200 logo; a resposta vai depois, pela API
        threading.Thread(target=incoming.receber, args=(dados,), daemon=True).start()
        return None

    def do_DELETE(self):
        if self.caminho() == "/mcp" and self.mcp_ligado():
            return self.responder(405, "", extra={"Allow": "POST"})
        self.responder(404)
        return None

    def do_HEAD(self):
        self.responder(404)

    do_PUT = do_PATCH = do_OPTIONS = do_HEAD


def versao_tupla(v):
    """"1.97.0" → (1, 97, 0); o que não é versão, (0,)."""
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", str(v).strip())
    return tuple(int(x) for x in m.groups()) if m else (0,)


# A saúde do endereço de fora. O app Duck DNS (parado, sem domínio ou com outro), se o nome existe e se leva ao IP da casa na internet. Conferida
# numa linha à parte, a cada 10 min, para a tela não esperar
IP_DE_FORA = os.environ.get("CORRERIA_IP_DE_FORA", "")  # só para os testes: no lugar dos endereços da tabela
DUCK_SLUG = "core_duckdns"
SAUDE_SEG = 600
_saude = {}
_saude_trava = threading.Lock()
_ip_ha = {"v": "", "ate": 0.0}
# as redes de dentro de casa (o is_private do Python inclui as de exemplo da documentação, que valem nos testes)
REDES_DE_CASA = tuple(ipaddress.ip_network(r) for r in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8", "169.254.0.0/16"))


def supervisor_get(caminho, timeout=4):
    """O "data" de um GET no Supervisor (o papel padrão do app lê os /…/info)."""
    req = urllib.request.Request(f"{settings.SUPERVISOR}{caminho}", headers={"Authorization": f"Bearer {settings.TOKEN}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.loads(r.read() or b"{}")
    return d.get("data") if isinstance(d, dict) and isinstance(d.get("data"), dict) else {}


def ip_ha():
    """O IP do Home Assistant na rede de casa (a interface principal no /network/info), para o texto do app Cloudflared;
    guardado 1 hora (10 min quando não veio)."""
    agora = time.time()
    if not settings.TOKEN or agora < _ip_ha["ate"]:
        return _ip_ha["v"] if settings.TOKEN else ""
    ip = ""
    try:
        for i in supervisor_get("/network/info").get("interfaces") or []:
            if i.get("primary"):
                ip = next((x for x in (str(a).split("/")[0] for a in ((i.get("ipv4") or {}).get("address") or [])) if chrome.ip_valido(x)), "")
                break
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log("Não consegui o IP do Home Assistant no Supervisor:", e)
    _ip_ha.update(v=ip, ate=agora + (3600 if ip else 600))
    return ip


def _ask_outside_ip(url):
    """O IP de quem pede, numa linha «ip=…» ou sozinho na resposta; "" no que não é um IPv4."""
    with urllib.request.urlopen(url, timeout=4) as r:
        lines = [line.strip() for line in r.read(4096).decode("ascii", "replace").splitlines() if line.strip()]
    found = next((line[3:].strip() for line in lines if line.startswith("ip=")), lines[0] if len(lines) == 1 else "")
    return found if chrome.ip_valido(found) else ""


def ip_de_fora():
    """O IP da casa na internet (IPv4), como os outros sites a veem; "" quando não veio. O segundo serviço só é perguntado quando o primeiro não responde. O IP não vai para o
    registro, e na tela só aparece para quem administra (o saudes)."""
    failed = None
    for url in [IP_DE_FORA] if IP_DE_FORA else [tables.address(name) for name in tables.OUTSIDE_IP]:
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
    estado_app = str(d.get("state") or "")
    if estado_app in ("stopped", "error"):
        return "parado"
    op = d.get("options")
    if estado_app != "started" or not isinstance(op, dict) or not isinstance(op.get("domains"), list):
        return ""
    curto = lambda x: str(x).strip().lower().removesuffix(".duckdns.org")
    doms = {curto(x) for x in op["domains"] if str(x).strip()}
    return "sem_dominio" if not doms else "" if curto(host) in doms else "outro_dominio"


def conferir_endereco(host):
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
    v4 = [x for x in ips if chrome.ip_valido(x)]
    if v4 and not any(any(ipaddress.ip_address(x) in r for r in REDES_DE_CASA) for x in v4):
        try:
            v["casa"] = ip_de_fora()
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            settings.log("Não consegui o IP da casa na internet:", e)
        if v["casa"] and v["casa"] not in v4:
            v["leva"] = v4[0]
    return v


def _saude_rodar(host):
    v = None
    try:
        v = conferir_endereco(host)
    finally:
        with _saude_trava:
            _saude[host].update(v=v, indo=False)


def saude_endereco(host):
    """A última conferência do endereço (None antes da primeira), sem esperar: passados 10 min, outra numa linha à parte.
    Só dentro do Home Assistant."""
    if not settings.TOKEN or not host:
        return None
    agora = time.time()
    with _saude_trava:
        x = _saude.setdefault(host, {"em": 0.0, "v": None, "indo": False})
        if not x["indo"] and agora - x["em"] >= SAUDE_SEG:
            x.update(em=agora, indo=True)
            threading.Thread(target=_saude_rodar, args=(host,), daemon=True).start()
        return x["v"]


def _host(endereco):
    try:
        return (urllib.parse.urlsplit(endereco or "").hostname or "").lower()
    except ValueError:
        return ""


def saudes(c):
    """A saúde de cada endereço de fora ligado (o do webhook e o do conector), pelo nome; o que vem pelo túnel da
    Cloudflare fica de fora (lá, o nome e o https são dela). Os IPs só para quem administra."""
    admin = outside_mcp.pedido_de_admin()
    tunel = _host(c["endereco_mcp"]) if c["tunel"] else ""
    out = {}
    for ligado, end in ((config.wa_ligado(c), c["endereco"]), (c["mcp"], c["endereco_mcp"])):
        h = _host(end) if ligado else ""
        if h and h != tunel and h not in out:
            v = saude_endereco(h)
            if v:
                out[h] = v if admin else {k: x for k, x in v.items() if k not in ("casa", "leva")}
    return out


def _cert_do_endereco(cc, endereco):
    vence, nome = sensors.validade_certificado(cc[0]) if cc else (None, "")
    return {"cert_nome": nome, "cert_vence": vence.isoformat(timespec="seconds") if vence else None,
            "cert_confere": certificado_confere(endereco, nome)}


def outlook_da_tela():
    """O código do login do Outlook liga uma conta à casa: só volta para quem administra."""
    o = context.MICROSOFT.publico()
    return o if not o["codigo"] or outside_mcp.pedido_de_admin() else dict(o, codigo="", pagina="")


class WebhookTunel(Webhook):
    """A porta pública para o túnel da Cloudflare (o app Cloudflared do Home Assistant): as mesmas rotas, em http e
    só na rede de casa. O https e o certificado são os da Cloudflare, na porta 443 (a única que o Claude aceita), sem abrir
    porta no roteador. Quem chamou vem no CF-Connecting-IP, que só a Cloudflare põe."""

    def setup(self):
        self.request.settimeout(15)
        BaseHTTPRequestHandler.setup(self)

    def parse_request(self):
        ok = super().parse_request()
        if ok:
            anotar_fora((self.headers.get("CF-Connecting-IP") or "").strip(), True, via="tunel")
        return ok

    def quem(self):
        return (self.headers.get("CF-Connecting-IP") or "").strip() or Webhook.quem(self)

    def de_onde(self):
        return access_log.de_onde(Webhook.quem(self), self.headers.get("CF-Connecting-IP") or "", ip_ha)

    def base(self):
        """Pelo túnel é sempre https (o da Cloudflare); sem um nome de verdade no Host, o endereço público."""
        host = re.sub(r"[^A-Za-z0-9.\-:\[\]]", "", self.headers.get("Host") or "")
        nome = host.rsplit(":", 1)[0].strip("[]") if host.count(":") <= 1 or host.startswith("[") else host
        if "." not in nome or _e_ip(nome):
            host = urllib.parse.urlparse(config.ler_config()["endereco_mcp"]).netloc or host or f"localhost:{settings.PORTA_TUNEL}"
        return f"https://{host}"


def _e_ip(t):
    try:
        ipaddress.ip_address(t)
        return True
    except ValueError:
        return False


SERVIDOR_TUNEL = {"s": None}
TRAVA_TUNEL = threading.Lock()


def ligar_tunel(ligar):
    """Abre (ou fecha) a porta do túnel. Ela não vai para a internet: o app Cloudflared chega nela pela rede de casa."""
    with TRAVA_TUNEL:
        s = SERVIDOR_TUNEL["s"]
        if ligar and not s:
            try:
                s = ComTeto(("0.0.0.0", settings.PORTA_TUNEL), WebhookTunel)
            except OSError as e:
                settings.log("Túnel: não consegui abrir a porta", settings.PORTA_TUNEL, e)
                return
            SERVIDOR_TUNEL["s"] = s
            threading.Thread(target=s.serve_forever, daemon=True).start()
            settings.log(f"Túnel: porta {settings.PORTA_TUNEL} aberta (http, para o app Cloudflared)")
        elif not ligar and s:
            SERVIDOR_TUNEL["s"] = None
            threading.Thread(target=lambda: (s.shutdown(), s.server_close()), daemon=True).start()
            settings.log("Túnel: porta fechada")

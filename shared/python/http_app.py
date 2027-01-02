"""O servidor HTTP de um app: a resposta (segurança, compressão, arquivos da tela), o corpo do pedido, quem abre o app e quem administra.
Cada app herda de Pedido, põe o nome e as opções dele e escreve as rotas. Só biblioteca padrão."""
import gzip
import json
import os
import zlib
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from shared import access_control, admin_only, security

MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8", ".webmanifest": "application/manifest+json",
        ".txt": "text/plain; charset=utf-8", ".svg": "image/svg+xml; charset=utf-8", ".png": "image/png", ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif", ".ico": "image/x-icon", ".woff2": "font/woff2", ".woff": "font/woff",
        ".mp3": "audio/mpeg", ".pdf": "application/pdf", ".apk": "application/vnd.android.package-archive"}
HTML, JSON = MIME[".html"], MIME[".json"]
MAX_DISCARD = 64 * 1024 * 1024

_gzip = lru_cache(maxsize=64)(lambda body: gzip.compress(body, compresslevel=6))


def user_name(headers):
    """O nome de quem o Ingress diz que está na tela; "" fora dele. O http.server lê os cabeçalhos como latin-1, e o Ingress manda em UTF-8: «José» chega «JosÃ©»."""
    v = (headers.get("X-Remote-User-Display-Name") or headers.get("X-Remote-User-Name") or "").strip()
    try:
        return v.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return v


class Server(ThreadingHTTPServer):
    """A fila de 5 conexões do padrão recusa pedidos quando chegam muitos juntos (as fotos de uma lista, vários aparelhos)."""
    daemon_threads = True
    request_queue_size = 128


class Request(BaseHTTPRequestHandler):
    APP = ""  # o nome na tela
    DEV = False
    ERROR = "erro"  # o nome do campo do erro na resposta
    MAX_BODY = 1024 * 1024
    ACCESS = None  # shared/acesso.Acesso: quem abre este app
    ask_ha = None  # um comando à API WebSocket do Home Assistant (staticmethod), para saber quem administra
    DISCARD_WAIT = 2  # segundos por pedaço do corpo que se joga fora
    timeout = 15

    def log_message(self, fmt, *args):
        if self.DEV:
            super().log_message(fmt, *args)

    # ---- o pedido
    def full_path(self):
        return urlparse(self.path).path.rstrip("/") or "/"

    def user_id(self):
        """O login do Home Assistant de quem está na tela, que o Ingress informa ("" fora dele)."""
        return str(self.headers.get("X-Remote-User-Id") or "")

    def who_uses(self):
        return user_name(self.headers)

    def dimension(self):
        """O tamanho do corpo; -1 quando o Content-Length não é um número."""
        try:
            return int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return -1

    def discard(self, n=None, ceiling=MAX_DISCARD):
        """Lê e joga fora o corpo (até o teto): quem ainda está mandando recebe a resposta, não a conexão fechada no meio. Quem só diz o
        tamanho e não manda espera no máximo DISCARD_WAIT segundos."""
        n = self.dimension() if n is None else n
        before = self.connection.gettimeout()
        self.connection.settimeout(self.DISCARD_WAIT)
        try:
            missing = min(n, ceiling)
            while missing > 0:
                chunk = self.rfile.read(min(missing, 65536))
                if not chunk:
                    break
                missing -= len(chunk)
        except OSError:  # o corpo não veio a tempo (o TimeoutError é um OSError)
            self.close_connection = True
        finally:
            self.connection.settimeout(before)
        if n > ceiling or n < 0:
            self.close_connection = True

    def body(self, limit=None, big="Arquivo grande demais."):
        n, limit = self.dimension(), limit or self.MAX_BODY
        if n < 0:
            raise ValueError("Pedido inválido.")
        if n > limit:
            self.discard(n, limit * 4)
            raise ValueError(big)
        return self.rfile.read(n) if n else b""

    def json_body(self, limit=None, big="Arquivo grande demais."):
        b = self.body(limit, big)
        try:
            datum = security.external_json(b.decode("utf-8")) if b else {}
        except (ValueError, RecursionError):
            raise ValueError("Pedido inválido.") from None
        if not isinstance(datum, dict):
            raise ValueError("O pedido precisa ser um objeto JSON.")
        return datum

    # ---- a resposta
    def csp(self, body):
        return security.csp(body)

    def said(self, text):
        """A resposta como ela vai: um módulo troca aqui as frases que só valem dentro do Home Assistant."""
        return text

    def submit(self, status, body, kind=JSON, extra=None):
        if isinstance(body, (dict, list)):
            body, kind = self.said(json.dumps(body, ensure_ascii=False, separators=(",", ":"))).encode("utf-8", "ignore"), JSON  # ignore: a metade de um emoji cortado
        elif isinstance(body, str):
            body = body.encode("utf-8")
        hdr = {"Cache-Control": "no-store", **security.HEADERS, **(extra or {})}
        # o 304 vem sem corpo: a CSP dele seria sem os hashes, e o navegador trocaria a guardada por ela, parando os scripts da página
        if kind.startswith("text/html") and status != 304 and "Content-Security-Policy" not in hdr:
            hdr["Content-Security-Policy"] = self.csp(body)
        if kind.startswith(("text/", "application/javascript", "application/json", "image/svg+xml")):
            hdr.setdefault("Vary", "Accept-Encoding")  # a resposta muda com o Accept-Encoding, comprimida ou não
            if len(body) >= 1024 and "gzip" in (self.headers.get("Accept-Encoding") or "").lower():
                # o arquivo da tela (com ETag) fica guardado no nível 6; o que muda a cada pedido vai no 1, rápido no Raspberry Pi
                body = _gzip(body) if "ETag" in hdr else gzip.compress(body, compresslevel=1)
                hdr["Content-Encoding"] = "gzip"
        self.send_response(status)
        for k, v in {"Content-Type": kind, "Content-Length": str(len(body)), **hdr}.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def error(self, status, sentence, **more):
        return self.submit(status, {self.ERROR: sentence, **more})

    def download(self, body, kind, name):
        return self.submit(200, body, kind, {"Content-Disposition": f'attachment; filename="{name}"'})

    def kept(self, body, kind, cache="no-cache"):
        """Com ETag: o navegador que já tem este conteúdo recebe só o 304."""
        etag = f'W/"{len(body):x}-{zlib.crc32(body):x}"'
        extra = {"Cache-Control": cache, "ETag": etag}
        if self.headers.get("If-None-Match") == etag:
            if kind.startswith("text/html"):  # a mesma CSP da página, com os hashes dos scripts dela
                extra["Content-Security-Policy"] = self.csp(body)
            return self.submit(304, b"", kind, extra)
        return self.submit(200, body, kind, extra)

    def file(self, folder, rel):
        """Um arquivo da pasta da tela; nada de fora dela, nem uma pasta."""
        rel = "index.html" if rel in ("", "/") else rel.lstrip("/")
        root = os.path.realpath(folder)
        target = None if "\x00" in rel else os.path.realpath(os.path.join(root, rel))  # o byte nulo derrubaria o realpath
        if not target or not target.startswith(root + os.sep) or not os.path.isfile(target):
            return self.error(404, "Não encontrado.")
        with open(target, "rb") as f:
            body = f.read()
        ext = os.path.splitext(target)[1].lower()
        return self.kept(body, MIME.get(ext, "application/octet-stream"), "public, max-age=604800" if ext in (".woff", ".woff2") else "no-cache")

    def do_HEAD(self):
        # HEAD só nos arquivos da tela: numa rota da API ou num relatório, o GET inteiro rodaria à toa (montaria um PDF, um ZIP)
        p = self.full_path()
        if p.startswith(("/api/", "/relatorio")):
            return self.submit(405, {self.ERROR: "Use GET nesta rota."}, extra={"Allow": "GET, POST" if p.startswith("/api/") else "GET"})
        return self.do_GET()

    # ---- quem pode
    def is_released(self):
        """«Quem abre cada app»: a pessoa que o Ingress disse abre este? Quem não abre recebe só a página com o aviso, ou a recusa num
        pedido da tela."""
        no = self.ACCESS.bar(self.headers, self.client_address[0])
        if not no:
            return True
        st, sentence = no
        if self.command not in ("GET", "HEAD"):
            self.discard()
        if self.command == "GET" and self.full_path() in ("/", "/index.html"):
            self.submit(st, access_control.page(self.APP, sentence), HTML)
        else:
            self.error(st, sentence, codigo="sem_acesso")
        return False

    def about_access(self, does):
        try:
            return self.submit(200, does())
        except access_control.AccessError as e:
            return self.error(e.status, e.sentence)

    def refused(self, action, read_body=False):
        """Importar, restaurar, apagar tudo e as chaves da casa: só quem administra o Home Assistant. Quem não administra recebe a recusa
        daqui (True), antes de o app olhar o que veio."""
        no = admin_only.refusal(self.ask_ha, self.user_id(), action, self.DEV) if action else None
        if no:
            if not read_body:
                self.discard()
            self.error(no[0], no[1], codigo="so_adm")
        return bool(no)

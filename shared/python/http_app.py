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
MAX_DESCARTE = 64 * 1024 * 1024

_gzip = lru_cache(maxsize=64)(lambda corpo: gzip.compress(corpo, compresslevel=6))


class Servidor(ThreadingHTTPServer):
    """A fila de 5 conexões do padrão recusa pedidos quando chegam muitos juntos (as fotos de uma lista, vários aparelhos)."""
    daemon_threads = True
    request_queue_size = 128


class Pedido(BaseHTTPRequestHandler):
    APP = ""  # o nome na tela
    DEV = False
    ERRO = "erro"  # o nome do campo do erro na resposta
    MAX_CORPO = 1024 * 1024
    ACESSO = None  # shared/acesso.Acesso: quem abre este app
    perguntar_ha = None  # um comando à API WebSocket do Home Assistant (staticmethod), para saber quem administra
    ESPERA_DESCARTE = 2  # segundos por pedaço do corpo que se joga fora
    timeout = 15

    def log_message(self, fmt, *args):
        if self.DEV:
            super().log_message(fmt, *args)

    # ---- o pedido
    def caminho(self):
        return urlparse(self.path).path.rstrip("/") or "/"

    def usuario(self):
        """O login do Home Assistant de quem está na tela, que o Ingress informa ("" fora dele)."""
        return str(self.headers.get("X-Remote-User-Id") or "")

    def quem_usa(self):
        """O nome de quem está na tela ("" fora do Ingress)."""
        v = (self.headers.get("X-Remote-User-Display-Name") or self.headers.get("X-Remote-User-Name") or "").strip()
        try:
            return v.encode("latin-1").decode("utf-8")  # o http.server lê os cabeçalhos como latin-1; o Ingress manda UTF-8
        except (UnicodeEncodeError, UnicodeDecodeError):
            return v

    def tamanho(self):
        """O tamanho do corpo; -1 quando o Content-Length não é um número."""
        try:
            return int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return -1

    def descartar(self, n=None, teto=MAX_DESCARTE):
        """Lê e joga fora o corpo (até o teto): quem ainda está mandando recebe a resposta, não a conexão fechada no meio. Quem só diz o
        tamanho e não manda espera no máximo ESPERA_DESCARTE segundos."""
        n = self.tamanho() if n is None else n
        antes = self.connection.gettimeout()
        self.connection.settimeout(self.ESPERA_DESCARTE)
        try:
            falta = min(n, teto)
            while falta > 0:
                pedaco = self.rfile.read(min(falta, 65536))
                if not pedaco:
                    break
                falta -= len(pedaco)
        except OSError:  # o corpo não veio a tempo (o TimeoutError é um OSError)
            self.close_connection = True
        finally:
            self.connection.settimeout(antes)
        if n > teto or n < 0:
            self.close_connection = True

    def corpo(self, limite=None, grande="Arquivo grande demais."):
        n, limite = self.tamanho(), limite or self.MAX_CORPO
        if n < 0:
            raise ValueError("Pedido inválido.")
        if n > limite:
            self.descartar(n, limite * 4)
            raise ValueError(grande)
        return self.rfile.read(n) if n else b""

    def corpo_json(self, limite=None, grande="Arquivo grande demais."):
        b = self.corpo(limite, grande)
        try:
            dado = security.json_de_fora(b.decode("utf-8")) if b else {}
        except (ValueError, RecursionError):
            raise ValueError("Pedido inválido.") from None
        if not isinstance(dado, dict):
            raise ValueError("O pedido precisa ser um objeto JSON.")
        return dado

    # ---- a resposta
    def csp(self, corpo):
        return security.csp(corpo)

    def enviar(self, status, corpo, tipo=JSON, extra=None):
        if isinstance(corpo, (dict, list)):
            corpo, tipo = json.dumps(corpo, ensure_ascii=False, separators=(",", ":")).encode("utf-8", "ignore"), JSON  # ignore: a metade de um emoji cortado
        elif isinstance(corpo, str):
            corpo = corpo.encode("utf-8")
        cab = {"Cache-Control": "no-store", **security.CABECALHOS, **(extra or {})}
        # o 304 vem sem corpo: a CSP dele seria sem os hashes, e o navegador trocaria a guardada por ela, parando os scripts da página
        if tipo.startswith("text/html") and status != 304 and "Content-Security-Policy" not in cab:
            cab["Content-Security-Policy"] = self.csp(corpo)
        if tipo.startswith(("text/", "application/javascript", "application/json", "image/svg+xml")):
            cab.setdefault("Vary", "Accept-Encoding")  # a resposta muda com o Accept-Encoding, comprimida ou não
            if len(corpo) >= 1024 and "gzip" in (self.headers.get("Accept-Encoding") or "").lower():
                # o arquivo da tela (com ETag) fica guardado no nível 6; o que muda a cada pedido vai no 1, rápido no Raspberry Pi
                corpo = _gzip(corpo) if "ETag" in cab else gzip.compress(corpo, compresslevel=1)
                cab["Content-Encoding"] = "gzip"
        self.send_response(status)
        for k, v in {"Content-Type": tipo, "Content-Length": str(len(corpo)), **cab}.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)

    def erro(self, status, frase, **mais):
        return self.enviar(status, {self.ERRO: frase, **mais})

    def baixar(self, corpo, tipo, nome):
        return self.enviar(200, corpo, tipo, {"Content-Disposition": f'attachment; filename="{nome}"'})

    def guardado(self, corpo, tipo, cache="no-cache"):
        """Com ETag: o navegador que já tem este conteúdo recebe só o 304."""
        etag = f'W/"{len(corpo):x}-{zlib.crc32(corpo):x}"'
        extra = {"Cache-Control": cache, "ETag": etag}
        if self.headers.get("If-None-Match") == etag:
            if tipo.startswith("text/html"):  # a mesma CSP da página, com os hashes dos scripts dela
                extra["Content-Security-Policy"] = self.csp(corpo)
            return self.enviar(304, b"", tipo, extra)
        return self.enviar(200, corpo, tipo, extra)

    def arquivo(self, pasta, rel):
        """Um arquivo da pasta da tela; nada de fora dela, nem uma pasta."""
        rel = "index.html" if rel in ("", "/") else rel.lstrip("/")
        raiz = os.path.realpath(pasta)
        alvo = None if "\x00" in rel else os.path.realpath(os.path.join(raiz, rel))  # o byte nulo derrubaria o realpath
        if not alvo or not alvo.startswith(raiz + os.sep) or not os.path.isfile(alvo):
            return self.erro(404, "Não encontrado.")
        with open(alvo, "rb") as f:
            corpo = f.read()
        ext = os.path.splitext(alvo)[1].lower()
        return self.guardado(corpo, MIME.get(ext, "application/octet-stream"), "public, max-age=604800" if ext in (".woff", ".woff2") else "no-cache")

    def do_HEAD(self):
        # HEAD só nos arquivos da tela: numa rota da API ou num relatório, o GET inteiro rodaria à toa (montaria um PDF, um ZIP)
        p = self.caminho()
        if p.startswith(("/api/", "/relatorio")):
            return self.enviar(405, {self.ERRO: "Use GET nesta rota."}, extra={"Allow": "GET, POST" if p.startswith("/api/") else "GET"})
        return self.do_GET()

    # ---- quem pode
    def liberado(self):
        """«Quem abre cada app»: a pessoa que o Ingress disse abre este? Quem não abre recebe só a página com o aviso, ou a recusa num
        pedido da tela."""
        nao = self.ACESSO.barra(self.headers, self.client_address[0])
        if not nao:
            return True
        st, frase = nao
        if self.command not in ("GET", "HEAD"):
            self.descartar()
        if self.command == "GET" and self.caminho() in ("/", "/index.html"):
            self.enviar(st, access_control.pagina(self.APP, frase), HTML)
        else:
            self.erro(st, frase, codigo="sem_acesso")
        return False

    def sobre_acesso(self, faz):
        try:
            return self.enviar(200, faz())
        except access_control.ErroAcesso as e:
            return self.erro(e.status, e.frase)

    def recusado(self, acao, corpo_lido=False):
        """Importar, restaurar, apagar tudo e as chaves da casa: só quem administra o Home Assistant. Quem não administra recebe a recusa
        daqui (True), antes de o app olhar o que veio."""
        nao = admin_only.recusa(self.perguntar_ha, self.usuario(), acao, self.DEV) if acao else None
        if nao:
            if not corpo_lido:
                self.descartar()
            self.erro(nao[0], nao[1], codigo="so_adm")
        return bool(nao)

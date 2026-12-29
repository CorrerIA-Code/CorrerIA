"""O leitor de página: abre um link num Chrome escondido e devolve o que a página mostra, também a que só se monta com JavaScript. É o Chrome que já vem na
imagem do Intel/AMD (o do Chrome virtual), mas outro processo: um perfil vazio, que se apaga no fim, sem os logins de ninguém e sem mexer na tela.

A página é de fora e pode ser má: o processo roda com um usuário sem poder nenhum, sem as variáveis do app e, no Home Assistant, num perfil do AppArmor que
não vê os dados. Tudo o que ela pede passa pelo Gate, que só liga em endereço da internet, no IP conferido (o shared/internet.py). Uma verificação de robô não
se contorna: a leitura para e diz."""
import contextlib
import http.client
import json
import os
import re
import select
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from integrations import chrome
from shared import internet

PROGRAM = "/usr/bin/google-chrome"
USER = "neko"  # o usuário comum da imagem do Chrome
MAX_HTML = 4_000_000
MAX_TIME = 40  # segundos para a página inteira
QUIET = 0.7  # a página parou de mudar
ROBOT = re.compile(r"<title>\s*(?:just a moment|attention required|access denied|um momento)|cf_chl_opt|captcha-delivery\.com|px-captcha|_incapsula_resource|awswaf", re.I)
STATE = """(() => { const n = performance.getEntriesByType('navigation')[0] || {}, d = document;
  return { ready: d.readyState, size: d.documentElement ? d.documentElement.outerHTML.length : 0, status: n.responseStatus || 0, url: location.href }; })()"""
CONTENT = "({ url: location.href, title: document.title || '', html: document.documentElement ? document.documentElement.outerHTML : '' })"


class Refused(ValueError):
    """O que a tela diz quando a leitura não dá."""


class Gate(socketserver.ThreadingTCPServer):
    """A saída do Chrome para a internet, só enquanto ele lê: um proxy em 127.0.0.1 que não deixa nenhum pedido entrar na rede da casa."""
    daemon_threads = True

    class Handler(socketserver.StreamRequestHandler):
        timeout = 20

        def handle(self):
            try:
                method, target, _ = self.rfile.readline(8192).decode("latin-1").split(" ", 2)
                headers = []
                while (line := self.rfile.readline(65536)) not in (b"\r\n", b"\n", b""):
                    headers.append(line)
                part = urllib.parse.urlsplit("//" + target if method == "CONNECT" else target)
                port = part.port or (443 if method == "CONNECT" else 80)
                ips = [part.hostname] if internet.REDE_LOCAL_TESTE else internet.ips_conferidos(part.hostname or "", port)
                out = socket.create_connection((ips[0], port), timeout=15)
            except (ValueError, OSError):
                with contextlib.suppress(OSError):
                    self.wfile.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                return
            with out:
                if method == "CONNECT":
                    self.wfile.write(b"HTTP/1.1 200 OK\r\n\r\n")
                else:  # http comum: um pedido por conexão, para o seguinte passar de novo por aqui
                    path = urllib.parse.urlunsplit(("", "", part.path or "/", part.query, ""))
                    kept = [h for h in headers if h.split(b":", 1)[0].lower() not in (b"proxy-connection", b"connection")]
                    out.sendall(f"{method} {path} HTTP/1.1\r\n".encode("latin-1") + b"".join(kept) + b"Connection: close\r\n\r\n")
                self.pipe(out)

        def pipe(self, out):
            with contextlib.suppress(OSError, ValueError):
                while True:
                    for s in select.select([self.connection, out], [], [], 30)[0] or [None]:
                        data = s.recv(65536) if s else b""
                        if not data:
                            return
                        (out if s is self.connection else self.connection).sendall(data)

    def __init__(self):
        super().__init__(("127.0.0.1", 0), self.Handler)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def handle_error(self, request, client_address):
        pass  # uma ligação que caiu no meio: a página segue sem ela


class PageReader:
    def __init__(self, log, program=PROGRAM, user=USER):
        self.log, self.program, self.user = log, program, user
        self.lock = threading.Lock()  # uma página por vez: o Chrome pesa

    def available(self):
        return os.path.exists(self.program)

    def _start(self, profile, gate):
        args = [self.program, "--headless=new", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage", "--no-first-run", "--no-default-browser-check",
                "--disable-extensions", "--disable-background-networking", "--disable-sync", "--mute-audio", "--lang=pt-BR", "--window-size=1280,1600",
                "--disable-features=Translate,WebRtcHideLocalIpsWithMdns", "--force-webrtc-ip-handling-policy=disable_non_proxied_udp", "--disable-quic",
                f"--user-data-dir={profile}", f"--proxy-server=http://127.0.0.1:{gate.server_address[1]}", "--proxy-bypass-list=<-loopback>",
                "--remote-debugging-port=0", "--remote-debugging-address=127.0.0.1", "--remote-allow-origins=*", "about:blank"]
        env = {k: v for k, v in os.environ.items() if k in ("PATH", "LANG", "TZ", "SYSTEMROOT", "TEMP", "TMP")} | {"HOME": profile}
        extra = {}
        if self.user and hasattr(os, "geteuid") and os.geteuid() == 0:
            shutil.chown(profile, self.user, self.user)
            extra = {"user": self.user, "group": self.user, "extra_groups": []}
        return subprocess.Popen(args, env=env, cwd=profile, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=sys.platform != "win32", **extra)

    @staticmethod
    def _port(profile, process, until):
        path = os.path.join(profile, "DevToolsActivePort")
        while time.monotonic() < until and process.poll() is None:
            with contextlib.suppress(OSError, ValueError, IndexError), open(path, encoding="ascii") as f:
                return int(f.read().split()[0])
            time.sleep(0.05)
        raise Refused("O leitor de página não abriu. Tente de novo.")

    @staticmethod
    def _run(tab, expression):
        got = chrome._cdp_comando(tab["webSocketDebuggerUrl"], "Runtime.evaluate", {"expression": expression, "returnByValue": True}, timeout=10)
        return ((got or {}).get("result") or {}).get("value") or {}

    def _wait(self, tab, until):
        """Espera a página abrir e parar de crescer; no fim do tempo, vale o que já apareceu."""
        size, since, state = -1, time.monotonic(), {}
        while time.monotonic() < until:
            with contextlib.suppress(OSError, ValueError):
                state = self._run(tab, STATE)
            now = time.monotonic()
            if state.get("size") != size or state.get("ready") != "complete" or str(state.get("url") or "").startswith("about:"):
                size, since = state.get("size"), now
            elif now - since >= QUIET:
                break
            time.sleep(0.15)
        return state

    def read(self, url):
        """{url, title, html, status} do que a página mostra depois de pronta."""
        address = str(url or "").strip()
        part = urllib.parse.urlsplit(address)
        if part.scheme not in ("http", "https") or not part.hostname:
            raise Refused("Esse link não é de uma página da internet.")
        if not internet.REDE_LOCAL_TESTE:
            try:
                internet.ips_conferidos(part.hostname, part.port or (443 if part.scheme == "https" else 80))
            except (internet.EnderecoBloqueado, ValueError):
                raise Refused("Não achei essa página. Confira o link.") from None
        if not self.available():
            raise Refused("O leitor de página só existe em computadores Intel/AMD.")
        if not self.lock.acquire(timeout=MAX_TIME):
            raise Refused("O leitor está ocupado com outra página. Tente de novo.")
        profile, process, gate = tempfile.mkdtemp(prefix="reader-"), None, None
        try:
            until = time.monotonic() + MAX_TIME
            gate = Gate()
            process = self._start(profile, gate)
            port = self._port(profile, process, until)
            new = urllib.request.Request(f"http://127.0.0.1:{port}/json/new?{urllib.parse.quote(address, safe='')}", method="PUT")
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(new, timeout=10) as r:
                tab = json.loads(r.read(100_000))
            state = self._wait(tab, until)
            page = self._run(tab, CONTENT)
            html = str(page.get("html") or "")[:MAX_HTML]
            if ROBOT.search(html[:60_000]):
                raise Refused("Esse site pediu verificação de robô, e o app não passa por ela.")
            if str(page.get("url") or "").startswith("chrome-error:") or not re.search(r"<body[^>]*>\s*\S", html):
                raise Refused("Essa página não abriu. Confira o link e tente de novo.")
            return {"url": str(page.get("url") or address), "title": str(page.get("title") or ""), "html": html, "status": int(state.get("status") or 0)}
        except (OSError, http.client.HTTPException, subprocess.SubprocessError) as e:
            self.log("Leitor de página:", type(e).__name__, e)
            raise Refused("Não consegui ler essa página agora. Tente de novo.") from e
        finally:
            if process:
                self._stop(process)
            if gate:
                gate.shutdown()
                gate.server_close()
            shutil.rmtree(profile, ignore_errors=True)
            self.lock.release()

    @staticmethod
    def _stop(process):
        """O Chrome e os processos dele."""
        with contextlib.suppress(OSError):
            if sys.platform == "win32":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, check=False)
            else:
                os.killpg(process.pid, 9)
        with contextlib.suppress(subprocess.SubprocessError):
            process.wait(5)

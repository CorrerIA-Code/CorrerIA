"""A única saída do Chrome do leitor de página para a internet: um proxy em 127.0.0.1, que vive só enquanto uma página é lida.

Tudo o que a página pede passa por aqui (a própria página, as imagens, os pedidos dos scripts, o WebSocket), e só sai o que vai a um endereço da internet,
nas portas de um site. O IP de cada nome é conferido uma vez e vale até o fim: um nome que muda no meio, do site para o roteador, continua indo ao site.
Só IPv4: no IPv6, um aparelho da casa também tem endereço da internet, e nada o distingue de um site."""
import contextlib
import select
import socket
import socketserver
import threading
import urllib.parse

from shared import internet

PORTS = (80, 443)
MAX_BYTES = 80 * 1024 * 1024  # o que uma página pode baixar ao todo: a que não acaba para aqui
MAX_OPEN = 96  # ligações ao mesmo tempo
MAX_HEADERS = 200
CONNECT_TIME = 15
IDLE = 30


class Gate(socketserver.ThreadingTCPServer):
    daemon_threads = True

    class Handler(socketserver.StreamRequestHandler):
        timeout = 20
        rbufsize = 0  # o começo do corpo, que chega junto do cabeçalho, segue para o site em vez de ficar guardado aqui

        def handle(self):
            try:
                method, target, _ = self.rfile.readline(16384).decode("latin-1").split(" ", 2)
                headers = self.read_headers()
                part = urllib.parse.urlsplit("//" + target if method == "CONNECT" else target)
                if method != "CONNECT" and part.scheme != "http":
                    raise ValueError("só http e https")
                out = self.server.connect(part.hostname or "", part.port or (443 if method == "CONNECT" else 80))
            except (ValueError, OSError):
                with contextlib.suppress(OSError):
                    self.wfile.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                return
            with out, contextlib.suppress(OSError, ValueError):
                if method == "CONNECT":
                    self.wfile.write(b"HTTP/1.1 200 OK\r\n\r\n")
                else:  # http comum: um pedido por ligação, para o seguinte passar de novo por aqui
                    path = urllib.parse.urlunsplit(("", "", part.path or "/", part.query, ""))
                    kept = [h for h in headers if h.split(b":", 1)[0].strip().lower() not in (b"proxy-connection", b"connection", b"proxy-authorization")]
                    out.sendall(f"{method} {path} HTTP/1.1\r\n".encode("latin-1") + b"".join(kept) + b"Connection: close\r\n\r\n")
                self.pipe(out)

        def read_headers(self):
            headers = []
            while (line := self.rfile.readline(65536)) not in (b"\r\n", b"\n", b""):
                headers.append(line)
                if len(headers) > MAX_HEADERS:
                    raise ValueError("cabeçalho grande demais")
            return headers

        def pipe(self, out):
            while True:
                ready = select.select([self.connection, out], [], [], IDLE)[0]
                if not ready:
                    return
                for side in ready:
                    data = side.recv(65536)
                    if not data or not self.server.spend(len(data)):
                        return
                    (out if side is self.connection else self.connection).sendall(data)

    def __init__(self):
        self.lock, self.slots = threading.Lock(), threading.BoundedSemaphore(MAX_OPEN)
        self.pinned, self.bytes = {}, 0  # {nome: o IP que atendeu}
        super().__init__(("127.0.0.1", 0), self.Handler)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def connect(self, host, port):
        """A ligação com o site, no IP conferido; ValueError ou OSError no que não é da internet."""
        if internet.REDE_LOCAL_TESTE:
            return socket.create_connection((host, port), timeout=CONNECT_TIME)
        if port not in PORTS or not host:
            raise ValueError("porta que não é de um site")
        with self.lock:
            known = self.pinned.get(host)
        for ip in [known] if known else [x for x in internet.ips_conferidos(host, port) if ":" not in x][:3]:
            with contextlib.suppress(OSError):
                out = socket.create_connection((ip, port), timeout=CONNECT_TIME)
                with self.lock:
                    first = self.pinned.setdefault(host, ip)
                if first == ip:
                    return out
                out.close()  # outra ligação chegou antes, por outro IP do mesmo nome: vale o dela
                return socket.create_connection((first, port), timeout=CONNECT_TIME)
        raise OSError("o site não atendeu")

    def spend(self, size):
        """Soma o que passou; False quando a página já baixou demais."""
        with self.lock:
            self.bytes += size
            return self.bytes <= MAX_BYTES

    def process_request(self, request, client_address):
        if self.slots.acquire(blocking=False):
            super().process_request(request, client_address)
        else:
            self.shutdown_request(request)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def handle_error(self, request, client_address):
        """Uma ligação que caiu no meio: a página segue sem ela."""

    def close(self):
        self.shutdown()
        self.server_close()

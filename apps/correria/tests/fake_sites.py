"""Sites inventados para o leitor de página. Os nomes têm um IP da internet na resposta do DNS, e a ligação com esse IP cai num servidor daqui: assim a
conferência de endereço roda como na casa (o internet.REDE_LOCAL_TESTE fica desligado), e o que aponta para a rede da casa aparece em `home`."""
import contextlib
import socket
import socketserver
import threading
import unittest.mock as mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SHOP_IP, OTHER_IP, HOME_IP = "9.9.9.9", "8.8.4.4", "192.168.0.1"
NAMES = {"loja.exemplo.com": [SHOP_IP], "outro.exemplo.com": [OTHER_IP], "roteador.exemplo.com": [HOME_IP], "misto.exemplo.com": [SHOP_IP, HOME_IP],
         "seis.exemplo.com": ["2606:4700:4700::1111"], "nat64.exemplo.com": ["64:ff9b::c0a8:1"]}


class Site:
    """pages: {caminho: o corpo | (status, corpo, {cabeçalho: valor}) | função(handler)}; hits: os caminhos pedidos."""

    def __init__(self, pages=None):
        self.pages, self.hits = pages or {}, []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                path = self.path.split("?")[0]
                outer.hits.append(self.path)
                page = outer.pages.get(path, (404, "não há", {}))
                if callable(page):
                    page(self)
                    return
                status, body, headers = page if isinstance(page, tuple) else (200, page, {})
                data = body if isinstance(body, bytes) else body.encode("utf-8")
                self.send_response(status)
                for key, value in {"Content-Type": "text/html; charset=utf-8", "Content-Length": str(len(data)), **headers}.items():
                    self.send_header(key, value)
                self.end_headers()
                with contextlib.suppress(OSError):
                    self.wfile.write(data)

            def log_message(self, *a):
                pass
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class UdpEar:
    """Um servidor UDP que só escuta: o que o WebRTC mandaria por fora do proxy."""

    def __init__(self):
        self.heard = []
        outer = self

        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                outer.heard.append(self.request[0])
        self.server = socketserver.UDPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@contextlib.contextmanager
def internet_of(sites, names=None):
    """sites: {IP: Site}. O DNS inventado, e as ligações com esses IPs indo para os servidores daqui. Devolve as ligações tentadas."""
    table, tried = {**NAMES, **(names or {})}, []
    ask, connect = socket.getaddrinfo, socket.create_connection

    def getaddrinfo(host, port, *a, **k):
        found = table.get(host)
        if found is None:
            if host and not str(host).replace(".", "").isdigit() and ":" not in str(host) and host != "localhost":
                raise socket.gaierror("não existe")
            return ask(host, port, *a, **k)
        found = found() if callable(found) else found
        return [(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)) for ip in found]

    def create_connection(address, *a, **k):
        if address[0] not in sites:
            if address[0] != "127.0.0.1":
                tried.append(address)
                raise OSError("sem saída neste teste")
            return connect(address, *a, **k)
        tried.append(address)
        if sites[address[0]] is None:
            raise OSError("não atendeu")
        return connect(("127.0.0.1", sites[address[0]].port), *a, **k)
    with mock.patch.object(socket, "getaddrinfo", getaddrinfo), mock.patch.object(socket, "create_connection", create_connection):
        yield tried

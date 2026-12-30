"""De mentira, para os testes: a API WebSocket do Home Assistant, um servidor HTTP com respostas prontas e o leitor dos PDF feitos pelo pdf.py."""
import base64
import hashlib
import json
import socket
import socketserver
import struct
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def closed_port():
    """Uma porta onde nada escuta."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class FakeWS:
    """A API WebSocket do Home Assistant, só o bastante para o ws_ha.py: aperto de mão, auth e um comando.
    responder(comando) devolve a lista do que mandar: dicts (texto JSON), ("ping", b""), ("fechar",),
    ("partes", dict) (a mensagem em dois pedaços), ("cortar",) (cai sem aviso) ou ("bytes", b"...") (cru). Guarda o que chegou em .recebido."""

    def __init__(self, answer, token="token-teste", http101=True):
        self.answer, self.token, self.http101 = answer, token, http101
        self.received = []
        owner = self

        class H(socketserver.BaseRequestHandler):
            def handle(self):
                owner._serve(self.request)

        self.srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        self.url = f"ws://127.0.0.1:{self.srv.server_address[1]}/api/websocket"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()

    @staticmethod
    def board(data, op=1, end=True):
        n = len(data)
        hdr = bytes([(0x80 if end else 0) | op])
        if n < 126:
            hdr += bytes([n])
        elif n < 65536:
            hdr += bytes([126]) + struct.pack(">H", n)
        else:
            hdr += bytes([127]) + struct.pack(">Q", n)
        return hdr + data

    def _read_board(self, s, buf):
        def receive(n):
            while len(buf) < n:
                p = s.recv(65536)
                if not p:
                    raise ConnectionError("fechou")
                buf.extend(p)
            out = bytes(buf[:n])
            del buf[:n]
            return out
        b1, b2 = receive(2)
        n = b2 & 0x7F
        if n == 126:
            n = struct.unpack(">H", receive(2))[0]
        elif n == 127:
            n = struct.unpack(">Q", receive(8))[0]
        mask = receive(4) if b2 & 0x80 else b"\0\0\0\0"
        data = bytes(c ^ mask[i % 4] for i, c in enumerate(receive(n)))
        self.received.append((b1 & 0x0F, bool(b2 & 0x80), data))
        return b1 & 0x0F, data

    def _serve(self, s):
        try:
            request = b""
            while b"\r\n\r\n" not in request:
                request += s.recv(4096)
            key = next((l.split(b":", 1)[1].strip() for l in request.split(b"\r\n") if l.lower().startswith(b"sec-websocket-key")), b"")
            if not self.http101:
                s.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
                return
            acceptance = base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
            s.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + acceptance + b"\r\n\r\n"
                      + self.board(json.dumps({"type": "auth_required"}).encode()))
            buf = bytearray()
            _, auth = self._read_board(s, buf)
            ok = json.loads(auth).get("access_token") == self.token
            s.sendall(self.board(json.dumps({"type": "auth_ok" if ok else "auth_invalid"}).encode()))
            if not ok:
                self._read_board(s, buf)
                return
            _, cmd = self._read_board(s, buf)
            for x in self.answer(json.loads(cmd)):
                if isinstance(x, dict):
                    s.sendall(self.board(json.dumps(x).encode()))
                elif x[0] == "ping":
                    s.sendall(self.board(x[1], op=9))
                    self._read_board(s, buf)  # o pong
                elif x[0] == "fechar":
                    s.sendall(self.board(b"", op=8))
                elif x[0] == "cortar":  # cai a conexão, sem aviso
                    return
                elif x[0] == "partes":
                    t = json.dumps(x[1]).encode()
                    s.sendall(self.board(t[:5], op=1, end=False) + self.board(t[5:], op=0))
                elif x[0] == "bytes":
                    s.sendall(x[1])
            self._read_board(s, buf)  # o fechamento do app
        except (ConnectionError, OSError, ValueError):
            pass  # o app já tinha fechado a ligação
        finally:
            s.close()


class FakeServer:
    """Um servidor HTTP numa porta livre; rotas = {caminho: (status, corpo)} ou {caminho: função(handler, corpo) -> (status,
    corpo)}. Guarda os pedidos em .pedidos (método, caminho com a busca, cabeçalhos, o corpo; JSON = True: já lido, quando der)."""
    JSON = False
    NOTHING = {"erro": "não achei"}

    def __init__(self, route_list=None):
        self.route_list = route_list if route_list is not None else {}
        self.requests = []
        owner = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _answer(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n) if n else b""
                try:
                    j = (json.loads(body) if body else None) if owner.JSON else body
                except ValueError:
                    j = body
                owner.requests.append((self.command, self.path, dict(self.headers), j))
                r, self.header_map = owner.route_list.get(self.path.split("?")[0]), {}  # a função da rota põe aqui um cabeçalho a mais
                if callable(r):
                    r = r(self, j)
                status, resp, *hdr = r if r else (404, owner.NOTHING)  # (status, corpo, {cabeçalhos})
                data = resp if isinstance(resp, (bytes, str)) else json.dumps(resp)
                data = data.encode() if isinstance(data, str) else data
                self.send_response(status)
                for k, v in (hdr[0] if hdr else self.header_map).items():
                    self.send_header(k, v)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = _answer

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def read_pdf(data):
    """Os textos de um PDF feito pelo pdf.py, página por página (descompacta cada página e junta os "(...) Tj")."""
    import re
    import zlib
    pages = []
    for m in re.finditer(rb"/Length (\d+) /Filter /FlateDecode >>\nstream\n", data):
        ops = zlib.decompress(data[m.end():m.end() + int(m.group(1))])
        texts = []
        for t in re.findall(rb"\(((?:\\.|[^\\)])*)\) Tj", ops):
            texts.append(re.sub(rb"\\(.)", rb"\1", t).decode("cp1252"))
        pages.append(texts)
    return pages

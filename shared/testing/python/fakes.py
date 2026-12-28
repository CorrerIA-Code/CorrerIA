"""De mentira, para os testes: a API WebSocket do Home Assistant, um servidor HTTP com respostas prontas e o leitor dos PDF feitos pelo pdf.py."""
import base64
import hashlib
import json
import socket
import socketserver
import struct
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def porta_fechada():
    """Uma porta onde nada escuta."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class WSFalso:
    """A API WebSocket do Home Assistant, só o bastante para o ws_ha.py: aperto de mão, auth e um comando.
    responder(comando) devolve a lista do que mandar: dicts (texto JSON), ("ping", b""), ("fechar",),
    ("partes", dict) (a mensagem em dois pedaços), ("cortar",) (cai sem aviso) ou ("bytes", b"...") (cru). Guarda o que chegou em .recebido."""

    def __init__(self, responder, token="token-teste", http101=True):
        self.responder, self.token, self.http101 = responder, token, http101
        self.recebido = []
        dono = self

        class H(socketserver.BaseRequestHandler):
            def handle(self):
                dono._atender(self.request)

        self.srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        self.url = f"ws://127.0.0.1:{self.srv.server_address[1]}/api/websocket"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def fechar(self):
        self.srv.shutdown()
        self.srv.server_close()

    @staticmethod
    def quadro(dados, op=1, fim=True):
        n = len(dados)
        cab = bytes([(0x80 if fim else 0) | op])
        if n < 126:
            cab += bytes([n])
        elif n < 65536:
            cab += bytes([126]) + struct.pack(">H", n)
        else:
            cab += bytes([127]) + struct.pack(">Q", n)
        return cab + dados

    def _ler_quadro(self, s, buf):
        def receber(n):
            while len(buf) < n:
                p = s.recv(65536)
                if not p:
                    raise ConnectionError("fechou")
                buf.extend(p)
            out = bytes(buf[:n])
            del buf[:n]
            return out
        b1, b2 = receber(2)
        n = b2 & 0x7F
        if n == 126:
            n = struct.unpack(">H", receber(2))[0]
        elif n == 127:
            n = struct.unpack(">Q", receber(8))[0]
        mascara = receber(4) if b2 & 0x80 else b"\0\0\0\0"
        dados = bytes(c ^ mascara[i % 4] for i, c in enumerate(receber(n)))
        self.recebido.append((b1 & 0x0F, bool(b2 & 0x80), dados))
        return b1 & 0x0F, dados

    def _atender(self, s):
        try:
            pedido = b""
            while b"\r\n\r\n" not in pedido:
                pedido += s.recv(4096)
            chave = next((l.split(b":", 1)[1].strip() for l in pedido.split(b"\r\n") if l.lower().startswith(b"sec-websocket-key")), b"")
            if not self.http101:
                s.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
                return
            aceite = base64.b64encode(hashlib.sha1(chave + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
            s.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + aceite + b"\r\n\r\n"
                      + self.quadro(json.dumps({"type": "auth_required"}).encode()))
            buf = bytearray()
            _, auth = self._ler_quadro(s, buf)
            ok = json.loads(auth).get("access_token") == self.token
            s.sendall(self.quadro(json.dumps({"type": "auth_ok" if ok else "auth_invalid"}).encode()))
            if not ok:
                self._ler_quadro(s, buf)
                return
            _, cmd = self._ler_quadro(s, buf)
            for x in self.responder(json.loads(cmd)):
                if isinstance(x, dict):
                    s.sendall(self.quadro(json.dumps(x).encode()))
                elif x[0] == "ping":
                    s.sendall(self.quadro(x[1], op=9))
                    self._ler_quadro(s, buf)  # o pong
                elif x[0] == "fechar":
                    s.sendall(self.quadro(b"", op=8))
                elif x[0] == "cortar":  # cai a conexão, sem aviso
                    return
                elif x[0] == "partes":
                    t = json.dumps(x[1]).encode()
                    s.sendall(self.quadro(t[:5], op=1, fim=False) + self.quadro(t[5:], op=0))
                elif x[0] == "bytes":
                    s.sendall(x[1])
            self._ler_quadro(s, buf)  # o fechamento do app
        except (ConnectionError, OSError, ValueError):
            pass  # o app já tinha fechado a ligação
        finally:
            s.close()


class ServidorFalso:
    """Um servidor HTTP numa porta livre; rotas = {caminho: (status, corpo)} ou {caminho: função(handler, corpo) -> (status,
    corpo)}. Guarda os pedidos em .pedidos (método, caminho com a busca, cabeçalhos, o corpo; JSON = True: já lido, quando der)."""
    JSON = False
    NADA = {"erro": "não achei"}

    def __init__(self, rotas=None):
        self.rotas = rotas if rotas is not None else {}
        self.pedidos = []
        dono = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _responder(self):
                n = int(self.headers.get("Content-Length") or 0)
                corpo = self.rfile.read(n) if n else b""
                try:
                    j = (json.loads(corpo) if corpo else None) if dono.JSON else corpo
                except ValueError:
                    j = corpo
                dono.pedidos.append((self.command, self.path, dict(self.headers), j))
                r, self.cabecalhos = dono.rotas.get(self.path.split("?")[0]), {}  # a função da rota põe aqui um cabeçalho a mais
                if callable(r):
                    r = r(self, j)
                status, resp, *cab = r if r else (404, dono.NADA)  # (status, corpo, {cabeçalhos})
                dados = resp if isinstance(resp, (bytes, str)) else json.dumps(resp)
                dados = dados.encode() if isinstance(dados, str) else dados
                self.send_response(status)
                for k, v in (cab[0] if cab else self.cabecalhos).items():
                    self.send_header(k, v)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(dados)))
                self.end_headers()
                self.wfile.write(dados)

            do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = _responder

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def fechar(self):
        self.srv.shutdown()
        self.srv.server_close()


def ler_pdf(dados):
    """Os textos de um PDF feito pelo pdf.py, página por página (descompacta cada página e junta os "(...) Tj")."""
    import re
    import zlib
    paginas = []
    for m in re.finditer(rb"/Length (\d+) /Filter /FlateDecode >>\nstream\n", dados):
        ops = zlib.decompress(dados[m.end():m.end() + int(m.group(1))])
        textos = []
        for t in re.findall(rb"\(((?:\\.|[^\\)])*)\) Tj", ops):
            textos.append(re.sub(rb"\\(.)", rb"\1", t).decode("cp1252"))
        paginas.append(textos)
    return paginas

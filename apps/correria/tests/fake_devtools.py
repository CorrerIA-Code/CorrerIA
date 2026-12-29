"""Um Chrome de mentira para o leitor de página: o DevTools (WebSocket) com respostas combinadas, sem navegador nenhum."""
import base64
import hashlib
import json
import os
import socket
import struct
import threading

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def _read(conn, size):
    data = b""
    while len(data) < size:
        piece = conn.recv(size - len(data))
        if not piece:
            raise OSError("fechou")
        data += piece
    return data


class FakeChrome:
    """page: {url, title, text, html, status}; states: as medidas antes da final; went: o que o Page.navigate devolve; events: avisos antes de cada resposta.
    É também o processo (pid, poll, wait, kill), para entrar no lugar do subprocess.Popen."""
    pid = 4242

    def __init__(self, page=None, states=(), went=None, events=(), answers=None, idle=True, opens=True):
        self.page = {"url": "http://loja.exemplo.com/", "title": "Loja", "text": "oi", "html": "<html><body>oi</body></html>", "status": 200, **(page or {})}
        self.states, self.went, self.events, self.answers, self.idle, self.opens = list(states), went or {}, list(events), answers or {}, idle, opens
        self.calls, self.dead, self.args, self.options = [], False, None, None
        self.server = socket.create_server(("127.0.0.1", 0))
        threading.Thread(target=self._serve, daemon=True).start()

    # ---- o processo
    def __call__(self, args, **options):
        self.args, self.options = args, options
        if self.opens:
            with open(os.path.join(options["cwd"], "DevToolsActivePort"), "w", encoding="ascii") as f:
                f.write(f"{self.server.getsockname()[1]}\n/devtools/browser/x")
        return self

    def poll(self):
        return None if self.opens else 1

    def kill(self):
        self.dead = True

    def wait(self, timeout=None):
        return 0

    def close(self):
        self.server.close()

    # ---- o DevTools
    def _serve(self):
        try:
            conn, _ = self.server.accept()
            with conn:
                head = b""
                while b"\r\n\r\n" not in head:
                    head += conn.recv(4096)
                self.head = head.decode()
                key = next(x.split(": ")[1] for x in self.head.split("\r\n") if x.lower().startswith("sec-websocket-key"))
                accept = base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()
                conn.sendall(f"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {accept}\r\n\r\n".encode())
                while True:
                    self._answer(conn, self._receive(conn))
        except (OSError, StopIteration):
            pass

    @staticmethod
    def _receive(conn):
        size = _read(conn, 2)[1] & 127
        size = struct.unpack("!H", _read(conn, 2))[0] if size == 126 else struct.unpack("!Q", _read(conn, 8))[0] if size == 127 else size
        mask, data = _read(conn, 4), _read(conn, size)
        return json.loads(bytes(b ^ mask[i & 3] for i, b in enumerate(data)))

    @staticmethod
    def send(conn, body):
        data = json.dumps(body).encode()
        conn.sendall(b"\x81" + (bytes([len(data)]) if len(data) < 126 else b"\x7e" + struct.pack("!H", len(data)) if len(data) < 65536 else b"\x7f" + struct.pack("!Q", len(data))) + data)

    def _answer(self, conn, asked):
        method, params = asked["method"], asked["params"]
        self.calls.append((method, params, asked.get("sessionId")))
        for event in self.events:
            self.send(conn, event)
        self.events = []
        result = {"Target.createBrowserContext": {"browserContextId": "c1"}, "Target.createTarget": {"targetId": "t1"}, "Target.attachToTarget": {"sessionId": "s1"},
                  "Page.navigate": {"frameId": "f1", "loaderId": "l1", **self.went}, "Page.createIsolatedWorld": {"executionContextId": 7}}.get(method, {})
        if method == "Page.navigate" and self.idle:
            self.send(conn, {"method": "Page.lifecycleEvent", "params": {"frameId": "f1", "name": "init"}, "sessionId": "s1"})
            self.send(conn, {"method": "Page.lifecycleEvent", "params": {"frameId": "f1", "name": "networkIdle"}, "sessionId": "s1"})
        if method == "Runtime.evaluate":
            value = {k: self.page[k] for k in ("title", "text", "html")} if "outerHTML" in params["expression"] else \
                self.states.pop(0) if self.states else {"ready": "complete", "size": 10, "status": self.page["status"], "url": self.page["url"]}
            result = {"result": {"type": "object", "value": value}}
        reply = self.answers.get(method, {"result": result})
        if reply is not None:
            self.send(conn, {"id": asked["id"], **reply})

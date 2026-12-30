"""A API WebSocket do Home Assistant, falada à mão: uma pergunta (perguntar), um evento ouvido (ouvir) ou a conexão aberta
(WsConnection). O resto usa a API REST. Só a biblioteca padrão."""
import base64
import json
import os
import select
import socket
import ssl
import struct
from urllib.parse import urlparse


class WsError(Exception):
    refused = False  # o Home Assistant respondeu que não (um pedido que ele não conhece): não é falta de resposta


class WsConnection:
    """Uma conexão com a API WebSocket do Home Assistant, falada à mão: aperto de mão, autenticação, mandar e ler
    mensagens JSON (o ping do Home Assistant é respondido sozinho)."""

    def __init__(self, url, token, timeout=10):
        u = urlparse(url)
        safe = u.scheme == "wss"
        port = u.port or (443 if safe else 80)
        self.s = socket.create_connection((u.hostname, port), timeout=timeout)
        self.buf = bytearray()
        try:
            if safe:
                context = ssl.create_default_context()
                context.minimum_version = ssl.TLSVersion.TLSv1_2
                self.s = context.wrap_socket(self.s, server_hostname=u.hostname)
            key = base64.b64encode(os.urandom(16)).decode()
            full_path = (u.path or "/") + (f"?{u.query}" if u.query else "")
            self.s.sendall((f"GET {full_path} HTTP/1.1\r\nHost: {u.netloc.rpartition('@')[2]}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
            resp = b""
            while b"\r\n\r\n" not in resp:
                chunk = self.s.recv(4096)
                if not chunk:
                    raise WsError("O Home Assistant não aceitou a conexão.")
                resp += chunk
            hdr, rest = resp.split(b"\r\n\r\n", 1)
            if b" 101" not in hdr.split(b"\r\n", 1)[0]:
                raise WsError("O Home Assistant não aceitou a conexão.")
            self.buf.extend(rest)
            m = self.read()
            if m.get("type") == "auth_required":
                self.submit({"type": "auth", "access_token": token})
                m = self.read()
            if m.get("type") != "auth_ok":
                raise WsError("O Home Assistant recusou o acesso do módulo.")
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _receive(self, n):
        while len(self.buf) < n:
            chunk = self.s.recv(65536)
            if not chunk:
                raise WsError("O Home Assistant fechou a conexão.")
            self.buf.extend(chunk)
        out = bytes(self.buf[:n])
        del self.buf[:n]
        return out

    def submit(self, data, op=1):
        if isinstance(data, (dict, list)):
            data = json.dumps(data).encode()
        mask = os.urandom(4)
        n = len(data)
        hdr = bytes([0x80 | op])
        if n < 126:
            hdr += bytes([0x80 | n])
        elif n < 65536:
            hdr += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            hdr += bytes([0x80 | 127]) + struct.pack(">Q", n)
        self.s.sendall(hdr + mask + bytes(c ^ mask[i % 4] for i, c in enumerate(data)))

    def read(self, waits=None):
        """A próxima mensagem (dict). Com espera (segundos), devolve None se nenhuma começar a chegar nesse tempo."""
        text = b""
        while True:
            if waits is not None and not text and not self.buf and not (hasattr(self.s, "pending") and self.s.pending()):
                if not select.select([self.s], [], [], waits)[0]:
                    return None
            b1, b2 = self._receive(2)
            op, n = b1 & 0x0F, b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._receive(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._receive(8))[0]
            mask = self._receive(4) if b2 & 0x80 else None
            data = self._receive(n)
            if mask:
                data = bytes(c ^ mask[i % 4] for i, c in enumerate(data))
            if op == 8:
                raise WsError("O Home Assistant fechou a conexão.")
            if op == 9:
                self.submit(data, 10)  # ping: responde pong
                if waits is not None and not text:
                    return None
                continue
            if op in (0, 1):
                text += data
                if b1 & 0x80:
                    return json.loads(text.decode("utf-8"))

    def close(self):
        for f in (lambda: self.submit(b"", 8), self.s.close):
            try:
                f()
            except Exception:  # noqa: BLE001
                pass


def _accepted(m):
    if not m.get("success"):
        e = WsError((m.get("error") or {}).get("message") or "O Home Assistant recusou o pedido.")
        e.refused = True
        raise e
    return m.get("result")


def ask(url, token, command, timeout=10):
    """Uma pergunta à API WebSocket do Home Assistant: conecta, autentica, manda o comando e devolve o resultado."""
    with WsConnection(url, token, timeout) as c:
        c.submit({"id": 1, **command})
        while True:
            m = c.read()
            if m.get("id") == 1 and m.get("type") == "result":
                return _accepted(m)


def listen(url, token, event, is_ready, arrived, follows, timeout=10):
    """Ouve um tipo de evento. pronto: o Home Assistant aceitou, e daqui em diante nada se perde; chegou(o evento) a cada um; segue de segundo em
    segundo, e quando ele diz False, acaba. WsError ou OSError quando a conexão cai."""
    with WsConnection(url, token, timeout) as c:
        c.submit({"id": 1, "type": "subscribe_events", "event_type": event})
        while follows():
            m = c.read(1.0)
            if not isinstance(m, dict) or m.get("id") != 1:
                continue
            if m.get("type") == "result":
                _accepted(m)
                is_ready()
            elif m.get("type") == "event" and isinstance(m.get("event"), dict):
                arrived(m["event"])

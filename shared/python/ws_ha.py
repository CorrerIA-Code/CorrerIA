"""A API WebSocket do Home Assistant, falada à mão: uma pergunta (perguntar), um evento ouvido (ouvir) ou a conexão aberta
(ConexaoWS). O resto usa a API REST. Só a biblioteca padrão."""
import base64
import json
import os
import select
import socket
import ssl
import struct
from urllib.parse import urlparse


class ErroWS(Exception):
    recusou = False  # o Home Assistant respondeu que não (um pedido que ele não conhece): não é falta de resposta


class ConexaoWS:
    """Uma conexão com a API WebSocket do Home Assistant, falada à mão: aperto de mão, autenticação, mandar e ler
    mensagens JSON (o ping do Home Assistant é respondido sozinho)."""

    def __init__(self, url, token, timeout=10):
        u = urlparse(url)
        seguro = u.scheme == "wss"
        porta = u.port or (443 if seguro else 80)
        self.s = socket.create_connection((u.hostname, porta), timeout=timeout)
        self.buf = bytearray()
        try:
            if seguro:
                contexto = ssl.create_default_context()
                contexto.minimum_version = ssl.TLSVersion.TLSv1_2
                self.s = contexto.wrap_socket(self.s, server_hostname=u.hostname)
            chave = base64.b64encode(os.urandom(16)).decode()
            caminho = (u.path or "/") + (f"?{u.query}" if u.query else "")
            self.s.sendall((f"GET {caminho} HTTP/1.1\r\nHost: {u.netloc.rpartition('@')[2]}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                            f"Sec-WebSocket-Key: {chave}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
            resp = b""
            while b"\r\n\r\n" not in resp:
                pedaco = self.s.recv(4096)
                if not pedaco:
                    raise ErroWS("O Home Assistant não aceitou a conexão.")
                resp += pedaco
            cab, resto = resp.split(b"\r\n\r\n", 1)
            if b" 101" not in cab.split(b"\r\n", 1)[0]:
                raise ErroWS("O Home Assistant não aceitou a conexão.")
            self.buf.extend(resto)
            m = self.ler()
            if m.get("type") == "auth_required":
                self.enviar({"type": "auth", "access_token": token})
                m = self.ler()
            if m.get("type") != "auth_ok":
                raise ErroWS("O Home Assistant recusou o acesso do módulo.")
        except BaseException:
            self.fechar()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.fechar()

    def _receber(self, n):
        while len(self.buf) < n:
            pedaco = self.s.recv(65536)
            if not pedaco:
                raise ErroWS("O Home Assistant fechou a conexão.")
            self.buf.extend(pedaco)
        out = bytes(self.buf[:n])
        del self.buf[:n]
        return out

    def enviar(self, dados, op=1):
        if isinstance(dados, (dict, list)):
            dados = json.dumps(dados).encode()
        mascara = os.urandom(4)
        n = len(dados)
        cab = bytes([0x80 | op])
        if n < 126:
            cab += bytes([0x80 | n])
        elif n < 65536:
            cab += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            cab += bytes([0x80 | 127]) + struct.pack(">Q", n)
        self.s.sendall(cab + mascara + bytes(c ^ mascara[i % 4] for i, c in enumerate(dados)))

    def ler(self, espera=None):
        """A próxima mensagem (dict). Com espera (segundos), devolve None se nenhuma começar a chegar nesse tempo."""
        texto = b""
        while True:
            if espera is not None and not texto and not self.buf and not (hasattr(self.s, "pending") and self.s.pending()):
                if not select.select([self.s], [], [], espera)[0]:
                    return None
            b1, b2 = self._receber(2)
            op, n = b1 & 0x0F, b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._receber(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._receber(8))[0]
            mascara = self._receber(4) if b2 & 0x80 else None
            dados = self._receber(n)
            if mascara:
                dados = bytes(c ^ mascara[i % 4] for i, c in enumerate(dados))
            if op == 8:
                raise ErroWS("O Home Assistant fechou a conexão.")
            if op == 9:
                self.enviar(dados, 10)  # ping: responde pong
                if espera is not None and not texto:
                    return None
                continue
            if op in (0, 1):
                texto += dados
                if b1 & 0x80:
                    return json.loads(texto.decode("utf-8"))

    def fechar(self):
        for f in (lambda: self.enviar(b"", 8), self.s.close):
            try:
                f()
            except Exception:  # noqa: BLE001
                pass


def _aceito(m):
    if not m.get("success"):
        e = ErroWS((m.get("error") or {}).get("message") or "O Home Assistant recusou o pedido.")
        e.recusou = True
        raise e
    return m.get("result")


def perguntar(url, token, comando, timeout=10):
    """Uma pergunta à API WebSocket do Home Assistant: conecta, autentica, manda o comando e devolve o resultado."""
    with ConexaoWS(url, token, timeout) as c:
        c.enviar({"id": 1, **comando})
        while True:
            m = c.ler()
            if m.get("id") == 1 and m.get("type") == "result":
                return _aceito(m)


def ouvir(url, token, evento, pronto, chegou, segue, timeout=10):
    """Ouve um tipo de evento. pronto: o Home Assistant aceitou, e daqui em diante nada se perde; chegou(o evento) a cada um; segue de segundo em
    segundo, e quando ele diz False, acaba. ErroWS ou OSError quando a conexão cai."""
    with ConexaoWS(url, token, timeout) as c:
        c.enviar({"id": 1, "type": "subscribe_events", "event_type": evento})
        while segue():
            m = c.ler(1.0)
            if not isinstance(m, dict) or m.get("id") != 1:
                continue
            if m.get("type") == "result":
                _aceito(m)
                pronto()
            elif m.get("type") == "event" and isinstance(m.get("event"), dict):
                chegou(m["event"])

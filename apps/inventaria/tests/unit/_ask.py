"""Um pedido ao servidor sem abrir porta: o Handler de verdade lê e responde na memória, para o teste rápido percorrer a rota inteira."""
import io
import json

from _boot import server as S


class _Wire:
    """A conexão de mentira: o que o pedido manda e o que o servidor responde."""

    def __init__(self, sent: bytes):
        self.sent, self.answer = sent, bytearray()

    def makefile(self, *a, **k):
        return io.BytesIO(self.sent)

    def sendall(self, b):
        self.answer += b

    def settimeout(self, *a):
        """Na memória não há espera."""

    def gettimeout(self):
        return None


def ask_raw(data: bytes, ip="127.0.0.1") -> bytes:
    """Os bytes de um pedido e os bytes da resposta."""
    wire = _Wire(data)
    S.Handler(wire, (ip, 1), None)
    return bytes(wire.answer)


def ask(method: str, path: str, body=None, raw: bytes | None = None, ip="127.0.0.1", **headers):
    """(status, a resposta: em JSON quando é JSON, senão em bytes). Um cabeçalho com - no nome vai com _: X_Remote_User_Id."""
    data = raw if raw is not None else b"" if body is None else json.dumps(body).encode()
    lines = [f"{method} {path} HTTP/1.1", "Host: casa", "Connection: close", f"Content-Length: {len(data)}", *(f"{k.replace('_', '-')}: {v}" for k, v in headers.items())]
    head, _, answer = ask_raw("\r\n".join(lines).encode() + b"\r\n\r\n" + data, ip).partition(b"\r\n\r\n")
    status = int(head.split()[1])
    return status, json.loads(answer or b"null") if b"application/json" in head else answer

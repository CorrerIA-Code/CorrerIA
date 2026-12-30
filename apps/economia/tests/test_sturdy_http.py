"""server.py: o que o servidor faz com pedidos fora do comum (o HEAD numa rota da API, o byte nulo, o corpo vazio, o
tamanho que não é número, o corpo grande demais) e com as respostas (o gzip, o Vary) e a gravação dos arquivos (o
temporário que não sobra, uma vez por arquivo, a pasta no cartão)."""
import http.client
import json
import socket
from unittest import mock

from test_api_routes import RouteList


def raw(port, request):
    """O pedido escrito à mão: o urllib não deixa mandar um byte nulo nem um Content-Length que não é número."""
    with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
        s.sendall(request)
        data = b""
        while True:
            part = s.recv(65536)
            if not part:
                return data
            data += part


class TestRobustHttp(RouteList):
    def uncooked(self, method, full_path, hdr=None):
        """O pedido sem ler o JSON: o HEAD não tem corpo e o gzip chega comprimido."""
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        c.request(method, full_path, headers=hdr or {})
        r = c.getresponse()
        self.hdr, d = r.headers, r.read()
        c.close()
        return r.status, d

    def test_o_tamanho_do_pedido(self):
        self.assertEqual(self.asks("PUT", "/api/config", raw=b""), (400, {"erro": "O pedido veio vazio."}))
        r = raw(self.port, b"PUT /api/config HTTP/1.0\r\nContent-Length: -3\r\nConnection: close\r\n\r\n")
        self.assertTrue(r.startswith(b"HTTP/1.0 400"), r[:60])
        self.assertIn("Tamanho do pedido inválido.".encode(), r)
        # o corpo grande de verdade é lido e jogado fora: quem mandou recebe o 413
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        c.request("PUT", "/api/config", body=b"x" * (8 * self.S.MAX_BODY + 10), headers={"Content-Type": "application/json"})
        r = c.getresponse()
        self.assertEqual((r.status, json.loads(r.read())), (413, {"erro": "O pedido é grande demais."}))
        c.close()



"""server.py: o que o servidor faz com pedidos fora do comum (o HEAD numa rota da API, o byte nulo, o tamanho que não é
número, o corpo grande demais) e com as respostas (o gzip, o Vary) e a gravação dos arquivos (o temporário que não
sobra, a pasta no cartão)."""
import http.client
import json
import socket
import time
import unittest
import unittest.mock as mock
from urllib.parse import urlparse

from tests import apoio
from tests.apoio import S


def bruto(porta, pedido):
    """O pedido escrito à mão: o urllib não deixa mandar um byte nulo nem um Content-Length que não é número."""
    with socket.create_connection(("127.0.0.1", porta), timeout=10) as s:
        s.sendall(pedido)
        dados = b""
        while True:
            parte = s.recv(65536)
            if not parte:
                return dados
            dados += parte


class TestHttpRobusto(unittest.TestCase):
    def setUp(self):
        apoio.limpar()
        self.porta = urlparse(apoio.Servidor.subir()).port

    def cru(self, metodo, caminho, corpo=None, cab=None):
        """O pedido sem ler o JSON: o HEAD não tem corpo e o gzip chega comprimido."""
        c = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=20)
        c.request(metodo, caminho, body=corpo, headers=cab or {})
        r = c.getresponse()
        self.cab, d = r.headers, r.read()
        c.close()
        return r.status, d

    def test_o_tamanho_do_pedido(self):
        for tam in (b"abc", b"-5"):
            r = bruto(self.porta, b"POST /api/tmdb HTTP/1.0\r\nContent-Length: " + tam + b"\r\nConnection: close\r\n\r\n")
            self.assertTrue(r.startswith(b"HTTP/1.0 400"), r[:60])
            self.assertIn("Pedido inválido.".encode(), r)
        # o corpo grande de verdade é lido e jogado fora: quem mandou recebe a resposta, não a conexão caída
        st, d = self.cru("POST", "/api/tmdb", corpo=b"x" * (S.MAX_CORPO + 10), cab={"Content-Type": "application/json"})
        self.assertEqual((st, json.loads(d)), (400, {"erro": "Arquivo grande demais."}))

    def test_quem_diz_o_tamanho_e_nao_manda_espera_pouco(self):
        # quem diz um tamanho grande e não manda o corpo não segura o servidor: ele espera pouco e responde
        with mock.patch.object(S.Handler, "ESPERA_DESCARTE", 0.3):
            t = time.monotonic()
            r = bruto(self.porta, b"POST /api/tmdb HTTP/1.0\r\nContent-Length: " + str(S.MAX_CORPO + 10).encode()
                      + b"\r\nConnection: close\r\n\r\n")
        self.assertTrue(r.startswith(b"HTTP/1.0 400"), r[:60])
        self.assertIn("Arquivo grande demais.".encode(), r)
        self.assertLess(time.monotonic() - t, 3)
        # 0.60.0 (os textos da família): no Importar, o erro diz o máximo do arquivo (o base64 do pedido é 4/3 dele)
        with mock.patch.object(S.Handler, "ESPERA_DESCARTE", 0.3):
            r = bruto(self.porta, b"POST /api/dados/importar HTTP/1.0\r\nContent-Length: " + str(S.MAX_IMPORTAR + 10).encode()
                      + b"\r\nConnection: close\r\n\r\n")
        self.assertTrue(r.startswith(b"HTTP/1.0 400"), r[:60])
        self.assertIn("O arquivo passa de 90 MB, o máximo para importar.".encode(), r)


if __name__ == "__main__":
    unittest.main()

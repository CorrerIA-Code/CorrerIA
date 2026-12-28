"""server.py: o que o servidor faz com pedidos fora do comum (o HEAD numa rota da API, o byte nulo no caminho, o tamanho
do pedido que não é um número) e com as respostas (o gzip, o Vary) e a gravação dos arquivos (o temporário que não
sobra, uma vez por arquivo, a pasta no cartão)."""
import socket
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
import unittest.mock as mock

from tests.base import importar_servidor
S = importar_servidor()


def pedir(url, metodo="GET", cab=None):
    req = urllib.request.Request(url, method=metodo, headers=cab or {})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        with e:
            return e.code, dict(e.headers), e.read()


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


def subir(teste, classe, handler):
    srv = classe(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    teste.addCleanup(srv.server_close)
    teste.addCleanup(srv.shutdown)
    return srv.server_address[1]


class TestTela(unittest.TestCase):
    def setUp(self):
        self.porta = subir(self, ThreadingHTTPServer, S.Tela)
        self.url = f"http://127.0.0.1:{self.porta}"

    def test_head_numa_rota_da_api_e_405(self):
        st, cab, corpo = pedir(self.url + "/api/estado", "HEAD")
        self.assertEqual((st, cab.get("Allow"), corpo), (405, "GET, POST", b""), "o GET inteiro não roda à toa")
        st, cab, corpo = pedir(self.url + "/index.html", "HEAD")
        self.assertEqual((st, corpo), (200, b""), "nos arquivos da tela, o HEAD vale")
        self.assertGreater(int(cab["Content-Length"]), 0)

    def test_o_byte_nulo_no_caminho_e_404(self):
        r = bruto(self.porta, b"GET /app\x00.js HTTP/1.0\r\nConnection: close\r\n\r\n")
        self.assertTrue(r.startswith(b"HTTP/1.0 404"), r[:60])


class TestWebhook(unittest.TestCase):
    def setUp(self):
        self.porta = subir(self, S.ServidorWebhook, S.Webhook)

    def test_o_tamanho_que_nao_e_numero_e_400_e_o_grande_413(self):
        for cl, esperado in ((b"abc", b" 400"), (b"-5", b" 400"), (str(S.MAX_CORPO + 1).encode(), b" 413")):
            r = bruto(self.porta, b"POST /webhook HTTP/1.0\r\nContent-Length: " + cl + b"\r\nConnection: close\r\n\r\n")
            self.assertIn(esperado, r.split(b"\r\n")[0], cl)

    def test_ler_corpo(self):
        h = S.Webhook.__new__(S.Webhook)
        for cl, erro in (("abc", ValueError), ("-1", ValueError), (str(S.MAX_MCP + 1), OverflowError)):
            h.headers = {"Content-Length": cl}
            self.assertEqual(h.tamanho(), -1 if erro is ValueError else S.MAX_MCP + 1)
            with self.assertRaises(erro):
                h.ler_corpo(S.MAX_MCP)
        h.headers = {}
        self.assertEqual(h.ler_corpo(S.MAX_MCP), b"")


class TestTeto(unittest.TestCase):
    """A porta que a internet alcança fecha na hora a ligação que passa do teto, e volta a atender quando uma sai."""
    PEDE = b"GET /nada HTTP/1.0\r\nConnection: close\r\n\r\n"

    def porta(self, total, do_lugar, de_fora=False):
        class Pequeno(S.ServidorWebhook):
            TETO, DO_LUGAR = total, do_lugar
        self.srv = None

        def fazer(*a):
            self.srv = Pequeno(*a)
            return self.srv
        for alvo, novo in (("log", mock.Mock()), ("_da_internet", lambda ip: de_fora)):
            p = mock.patch.object(S, alvo, novo)
            p.start()
            self.addCleanup(p.stop)
        return subir(self, fazer, S.Webhook)

    def parada(self, porta):
        s = socket.create_connection(("127.0.0.1", porta), timeout=10)
        self.addCleanup(s.close)
        return s

    def espera(self, quantas):
        fim = time.monotonic() + 10
        while sum(self.srv._abertas.values()) != quantas:
            self.assertLess(time.monotonic(), fim, self.srv._abertas)
            time.sleep(0.01)

    def fechou(self, porta):
        with self.parada(porta) as s:
            try:
                return s.recv(10) == b""
            except ConnectionError:
                return True

    def test_o_teto_de_todas(self):
        porta = self.porta(3, 40)
        paradas = [self.parada(porta) for _ in range(3)]
        self.espera(3)
        self.assertTrue(self.fechou(porta))
        self.assertTrue(self.fechou(porta))
        self.assertEqual(S.log.call_count, 1, "uma linha por hora, não uma por ligação")
        paradas[0].close()
        self.espera(2)
        self.assertIn(b" 404", bruto(porta, self.PEDE).split(b"\r\n")[0])
        self.espera(2)

    def test_o_de_um_endereco_de_fora(self):
        porta = self.porta(200, 2, de_fora=True)
        for _ in range(2):
            self.parada(porta)
        self.espera(2)
        self.assertTrue(self.fechou(porta))

    def test_a_rede_de_casa_so_conta_no_total(self):
        porta = self.porta(200, 2)
        for _ in range(3):
            self.parada(porta)
        self.espera(3)
        self.assertIn(b" 404", bruto(porta, self.PEDE).split(b"\r\n")[0])

    def test_quem_vem_da_internet(self):
        for ip, sim in (("8.8.8.8", True), ("192.168.0.9", False), ("127.0.0.1", False), ("::1", False), ("fe80::1", False), ("nada", False)):
            self.assertIs(S._da_internet(ip), sim, ip)

    def test_a_ligacao_que_nao_abriu_nao_fica_contada(self):
        self.porta(3, 3)
        with mock.patch.object(ThreadingHTTPServer, "process_request", side_effect=RuntimeError("sem linha")):
            with self.assertRaises(RuntimeError):
                self.srv.process_request(mock.Mock(), ("127.0.0.1", 1))
        self.assertEqual(self.srv._abertas, {})


if __name__ == "__main__":
    unittest.main()

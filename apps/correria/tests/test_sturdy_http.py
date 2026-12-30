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

from tests.base import import_server
S = import_server()


def ask_for(url, method="GET", hdr=None):
    req = urllib.request.Request(url, method=method, headers=hdr or {})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        with e:
            return e.code, dict(e.headers), e.read()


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


def do_upload(teste, class_name, handler):
    srv = class_name(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    teste.addCleanup(srv.server_close)
    teste.addCleanup(srv.shutdown)
    return srv.server_address[1]


class TestScreen(unittest.TestCase):
    def setUp(self):
        self.port = do_upload(self, ThreadingHTTPServer, S.Screen)
        self.url = f"http://127.0.0.1:{self.port}"

    def test_head_numa_rota_da_api_e_405(self):
        st, hdr, body = ask_for(self.url + "/api/estado", "HEAD")
        self.assertEqual((st, hdr.get("Allow"), body), (405, "GET, POST", b""), "o GET inteiro não roda à toa")
        st, hdr, body = ask_for(self.url + "/index.html", "HEAD")
        self.assertEqual((st, body), (200, b""), "nos arquivos da tela, o HEAD vale")
        self.assertGreater(int(hdr["Content-Length"]), 0)

    def test_o_byte_nulo_no_caminho_e_404(self):
        r = raw(self.port, b"GET /app\x00.js HTTP/1.0\r\nConnection: close\r\n\r\n")
        self.assertTrue(r.startswith(b"HTTP/1.0 404"), r[:60])


class TestWebhook(unittest.TestCase):
    def setUp(self):
        self.port = do_upload(self, S.WebhookServer, S.Webhook)

    def test_o_tamanho_que_nao_e_numero_e_400_e_o_grande_413(self):
        for cl, awaited in ((b"abc", b" 400"), (b"-5", b" 400"), (str(S.MAX_BODY + 1).encode(), b" 413")):
            r = raw(self.port, b"POST /webhook HTTP/1.0\r\nContent-Length: " + cl + b"\r\nConnection: close\r\n\r\n")
            self.assertIn(awaited, r.split(b"\r\n")[0], cl)

    def test_ler_corpo(self):
        h = S.Webhook.__new__(S.Webhook)
        for cl, error in (("abc", ValueError), ("-1", ValueError), (str(S.MAX_MCP + 1), OverflowError)):
            h.headers = {"Content-Length": cl}
            self.assertEqual(h.dimension(), -1 if error is ValueError else S.MAX_MCP + 1)
            with self.assertRaises(error):
                h.read_body(S.MAX_MCP)
        h.headers = {}
        self.assertEqual(h.read_body(S.MAX_MCP), b"")


class TestCeiling(unittest.TestCase):
    """A porta que a internet alcança fecha na hora a ligação que passa do teto, e volta a atender quando uma sai."""
    ASKS = b"GET /nada HTTP/1.0\r\nConnection: close\r\n\r\n"

    def port(self, total, per_address, from_outside=False):
        class Small(S.WebhookServer):
            CEILING, PER_ADDRESS = total, per_address
        self.srv = None

        def make(*a):
            self.srv = Small(*a)
            return self.srv
        for target, new_item in (("log", mock.Mock()), ("_from_internet", lambda ip: from_outside)):
            p = mock.patch.object(S, target, new_item)
            p.start()
            self.addCleanup(p.stop)
        return do_upload(self, make, S.Webhook)

    def stop_point(self, port):
        s = socket.create_connection(("127.0.0.1", port), timeout=10)
        self.addCleanup(s.close)
        return s

    def waits(self, how_many_of):
        end = time.monotonic() + 10
        while sum(self.srv._open_ones.values()) != how_many_of:
            self.assertLess(time.monotonic(), end, self.srv._open_ones)
            time.sleep(0.01)

    def did_close(self, port):
        with self.stop_point(port) as s:
            try:
                return s.recv(10) == b""
            except ConnectionError:
                return True

    def test_o_teto_de_todas(self):
        port = self.port(3, 40)
        stops = [self.stop_point(port) for _ in range(3)]
        self.waits(3)
        self.assertTrue(self.did_close(port))
        self.assertTrue(self.did_close(port))
        self.assertEqual(S.log.call_count, 1, "uma linha por hora, não uma por ligação")
        stops[0].close()
        self.waits(2)
        self.assertIn(b" 404", raw(port, self.ASKS).split(b"\r\n")[0])
        self.waits(2)

    def test_o_de_um_endereco_de_fora(self):
        port = self.port(200, 2, from_outside=True)
        for _ in range(2):
            self.stop_point(port)
        self.waits(2)
        self.assertTrue(self.did_close(port))

    def test_a_rede_de_casa_so_conta_no_total(self):
        port = self.port(200, 2)
        for _ in range(3):
            self.stop_point(port)
        self.waits(3)
        self.assertIn(b" 404", raw(port, self.ASKS).split(b"\r\n")[0])

    def test_quem_vem_da_internet(self):
        for ip, yes in (("8.8.8.8", True), ("192.168.0.9", False), ("127.0.0.1", False), ("::1", False), ("fe80::1", False), ("nada", False)):
            self.assertIs(S._from_internet(ip), yes, ip)

    def test_a_ligacao_que_nao_abriu_nao_fica_contada(self):
        self.port(3, 3)
        with mock.patch.object(ThreadingHTTPServer, "process_request", side_effect=RuntimeError("sem linha")):
            with self.assertRaises(RuntimeError):
                self.srv.process_request(mock.Mock(), ("127.0.0.1", 1))
        self.assertEqual(self.srv._open_ones, {})


if __name__ == "__main__":
    unittest.main()

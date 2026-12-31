"""server.py: o que o servidor faz com pedidos fora do comum (o HEAD numa rota da API, o byte nulo, o tamanho que não é
número, o corpo grande demais) e com as respostas (o gzip, o Vary) e a gravação dos arquivos (o temporário que não
sobra, uma vez por arquivo, a pasta no cartão). O servidor no mesmo processo, para trocar o que precisa no meio."""
import errno
import http.client
import io
import json
import socket
import threading
import time
import unittest
import zipfile
from http.server import ThreadingHTTPServer
import unittest.mock as mock

from tests.base import import_server

S = import_server()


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


class TestRobustHttp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Handler)
        cls.srv.daemon_threads = True
        cls.srv.handle_error = lambda *a: None
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def uncooked(self, method, full_path, hdr=None):
        """O pedido sem ler o JSON: o HEAD não tem corpo e o gzip chega comprimido."""
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        c.request(method, full_path, headers=hdr or {})
        r = c.getresponse()
        self.hdr, d = r.headers, r.read()
        c.close()
        return r.status, d

    def size_only(self, dimension):
        """Diz o tamanho e não manda o corpo: o servidor responde sem esperar por ele."""
        r = raw(self.port, b"POST /api/memoria-ia HTTP/1.0\r\nContent-Length: " + dimension + b"\r\nConnection: close\r\n\r\n")
        hdr, _, body = r.partition(b"\r\n\r\n")
        return int(hdr.split()[1]), json.loads(body)

    def test_o_erro_que_o_app_nao_previu_vira_frase(self):
        """O texto do programa, em inglês, ia parar na tela: «No space left on device», «IncompleteRead(…)»."""
        def ask_for(method, full_path, name, error):
            with mock.patch.object(S, name, side_effect=error):
                c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
                c.request(method, full_path, body=b"{}", headers={"Content-Type": "application/json"})
                r = c.getresponse()
                st, d = r.status, json.loads(r.read())
                c.close()
                return st, d["erro"]
        for method, full_path, name in (("GET", "/relatorio", "read_correctly"), ("PUT", "/api/indices", "read_correctly"), ("POST", "/api/importar", "do_import")):
            with self.subTest(caminho=full_path), mock.patch.object(S.Handler, "put_indices", lambda h, body: S.read_correctly()):
                for error, sentence in ((KeyError("valor"), S.FAILED_MSG), (http.client.IncompleteRead(b"x", 9), S.FAILED_MSG), (S.HaError(""), S.FAILED_MSG),
                                    (OSError(errno.ENOSPC, "No space left on device"), S.DISK_FULL), (S.HaError(S.HA_MUTE), S.HA_MUTE),
                                    (S.stock_quotes.Err("Sem resposta da brapi."), "Sem resposta da brapi.")):
                    self.assertEqual(ask_for(method, full_path, name, error), (500, sentence))
        self.assertEqual(ask_for("POST", "/api/importar", "do_import", LookupError("Conta não encontrada.")), (404, "Conta não encontrada."))

    def test_a_resposta_cortada_no_meio(self):
        """O IncompleteRead do Python não é OSError: passava pelos except, e a pessoa via um erro sem o que fazer."""
        class Truncated(io.BytesIO):
            headers = http.client.HTTPMessage()

            def read(self, *a):
                raise http.client.IncompleteRead(b"{", 90)
        with mock.patch("urllib.request.urlopen", lambda *a, **k: Truncated()), mock.patch.object(S, "TOKEN", "x"):
            for f, error, sentence in ((lambda: S.ha_request("GET", "/states"), S.HaError, S.HA_MUTE), (lambda: S.brasilapi._get("/banks/v1"), S.brasilapi.Err, "A BrasilAPI não respondeu"),
                                   (lambda: S.exchange_rates.ptax("USD"), S.exchange_rates.Err, "Sem resposta do Banco Central."), (lambda: S.stock_quotes.quote("PETR4", "t"), S.stock_quotes.Err, "Sem resposta da brapi.")):
                with self.assertRaises(error) as e:
                    f()
                self.assertIn(sentence, str(e.exception))

    def test_head_num_relatorio_e_405(self):
        """Os relatórios ficam fora do /api: o HEAD montava o PDF inteiro só para mandar os cabeçalhos."""
        with mock.patch.object(S, "generate_report_pdf") as pdf, mock.patch.object(S, "generate_ob_report_pdf") as pdf_ob,                 mock.patch.object(S, "generate_report") as page_no:
            for full_path in ("/relatorio.pdf", "/relatorio-oportunidades.pdf", "/relatorio", "/relatorio-oportunidades.html?tema=claro"):
                with self.subTest(caminho=full_path):
                    st, d = self.uncooked("HEAD", full_path)
                    self.assertEqual((st, self.hdr.get("Allow"), d), (405, "GET", b""))
        self.assertEqual((pdf.call_count, pdf_ob.call_count, page_no.call_count), (0, 0, 0), "nada foi montado")

    def test_o_tamanho_do_pedido(self):
        for size in (b"abc", b"-5"):
            self.assertEqual(self.size_only(size), (400, {"erro": "Pedido inválido."}))
        # quem diz um tamanho grande e não manda o corpo não segura o servidor: ele espera pouco e responde
        with mock.patch.object(S.Handler, "DISCARD_WAIT", 0.3):
            t = time.monotonic()
            self.assertEqual(self.size_only(str(S.MAX_BODY + 1).encode()), (400, {"erro": "Arquivo grande demais."}))
        self.assertLess(time.monotonic() - t, 3)

    def test_importar_maior_que_o_maximo_com_senha_e_outra_compressao(self):
        """O Importar diz o tamanho máximo de verdade; o .zip com senha e
        o compactado de um jeito que o GerencIA não lê dizem o que fazer, com o texto dos outros apps."""
        with mock.patch.object(S.Handler, "DISCARD_WAIT", 0.3):
            r = raw(self.port, b"POST /api/importar HTTP/1.0\r\nContent-Length: " + str(S.MAX_BODY + 1).encode() + b"\r\nConnection: close\r\n\r\n")
        hdr, _, body = r.partition(b"\r\n\r\n")
        self.assertEqual((int(hdr.split()[1]), json.loads(body)), (400, {"erro": "O arquivo é grande demais para ir de uma vez. Atualize a página e importe de novo."}))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("gerencia.json", "{}")
        with mock.patch.object(S.zipfile.ZipFile, "read", side_effect=RuntimeError("File is encrypted, password required")):
            with self.assertRaisesRegex(ValueError, "^O .zip tem senha. Use um backup sem senha.$"):
                S.do_import(buf.getvalue(), "x.zip")
        with mock.patch.object(S.zipfile.ZipFile, "read", side_effect=NotImplementedError("That compression method is not supported")):
            with self.assertRaisesRegex(ValueError, "^O arquivo foi compactado de um jeito que o GerencIA não lê. Use o arquivo do Exportar como veio.$"):
                S.do_import(buf.getvalue(), "x.zip")


if __name__ == "__main__":
    unittest.main()

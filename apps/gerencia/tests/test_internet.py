"""Abrir uma página sem entrar na rede da casa: o internet.py e o Ler página dos benefícios. Nada aqui sai para a internet: os nomes e os endereços
são de mentira e as páginas ficam num servidor desta máquina."""
import pathlib
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest.mock as mock

from tests.base import import_server

S = import_server()
from shared import internet  # noqa: E402


class _Pages:
    """Páginas de mentira: {caminho: texto} ou {caminho: ("ir", endereço)}. Guarda o que foi pedido e com que Host."""

    def __init__(self, route_list):
        self.route_list, self.requests = route_list, []
        owner = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                owner.requests.append((self.path, self.headers.get("Host")))
                r = owner.route_list.get(self.path, "")
                if isinstance(r, tuple):
                    self.send_response(302)
                    self.send_header("Location", r[1])
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                body = r.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


class TestReadPage(unittest.TestCase):
    """O endereço que a pessoa cola no Ler página dos benefícios."""

    def test_da_casa_pede_um_print(self):
        p = _Pages({"/config": "Página do roteador com um texto bem comprido, para passar do mínimo de letras."})
        self.addCleanup(p.close)
        S.save(S.empty(), version=False)
        with mock.patch.object(internet, "LOCAL_TEST_NETWORK", False), self.assertRaisesRegex(ValueError, r"^Não consegui abrir a página\. Tente um print dela\.$"):
            S.benefits_read({"texto": f"http://127.0.0.1:{p.port}/config"})
        self.assertEqual(p.requests, [])
        self.assertFalse(S._site_opens("file:///etc/passwd"))

    def test_a_tabela_de_exemplo_do_tesouro_abre(self):
        """Os testes visuais leem as taxas de um arquivo: o endereço do Tesouro é fixo, não vem da pessoa nem da IA."""
        file = pathlib.Path(__file__).resolve().parent / "e2e" / "fixtures" / "treasury_invest.csv"
        with mock.patch.object(S, "TREASURY_URL", file.as_uri()):
            t = S.refresh_treasury({})["tesouro"]
        self.assertEqual((t["fonte"], t["erro"]), ("investir", None))
        self.assertGreater(len(t["titulos"]), 5)


if __name__ == "__main__":
    unittest.main()

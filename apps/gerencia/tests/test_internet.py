"""Abrir uma página sem entrar na rede da casa: o internet.py e o Ler página dos benefícios. Nada aqui sai para a internet: os nomes e os endereços
são de mentira e as páginas ficam num servidor desta máquina."""
import pathlib
import threading
import unittest
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from tests.base import importar_servidor

S = importar_servidor()
from shared import internet  # noqa: E402


class _Paginas:
    """Páginas de mentira: {caminho: texto} ou {caminho: ("ir", endereço)}. Guarda o que foi pedido e com que Host."""

    def __init__(self, rotas):
        self.rotas, self.pedidos = rotas, []
        dono = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                dono.pedidos.append((self.path, self.headers.get("Host")))
                r = dono.rotas.get(self.path, "")
                if isinstance(r, tuple):
                    self.send_response(302)
                    self.send_header("Location", r[1])
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                corpo = r.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.porta = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def fechar(self):
        self.srv.shutdown()
        self.srv.server_close()


class TestLerPagina(unittest.TestCase):
    """O endereço que a pessoa cola no Ler página dos benefícios."""

    def test_da_casa_pede_um_print(self):
        p = _Paginas({"/config": "Página do roteador com um texto bem comprido, para passar do mínimo de letras."})
        self.addCleanup(p.fechar)
        S.salvar(S.vazio(), versao=False)
        with mock.patch.object(internet, "REDE_LOCAL_TESTE", False), self.assertRaisesRegex(ValueError, r"^Não consegui abrir a página\. Tente um print dela\.$"):
            S.beneficios_ler({"texto": f"http://127.0.0.1:{p.porta}/config"})
        self.assertEqual(p.pedidos, [])
        self.assertFalse(S._site_abre("file:///etc/passwd"))

    def test_a_tabela_de_exemplo_do_tesouro_abre(self):
        """Os testes visuais leem as taxas de um arquivo: o endereço do Tesouro é fixo, não vem da pessoa nem da IA."""
        arq = pathlib.Path(__file__).resolve().parent / "e2e" / "fixtures" / "tesouro-investir.csv"
        with mock.patch.object(S, "TESOURO_URL", arq.as_uri()):
            t = S.atualizar_tesouro({})["tesouro"]
        self.assertEqual((t["fonte"], t["erro"]), ("investir", None))
        self.assertGreater(len(t["titulos"]), 5)


if __name__ == "__main__":
    unittest.main()

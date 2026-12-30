"""Abrir uma página sem entrar na rede da casa (o internet.py).
Nada aqui sai para a internet: os nomes e os endereços são de mentira e as páginas ficam num servidor desta máquina."""
import socket
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest.mock as mock

from shared import internet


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


def _names(table):
    """O DNS de mentira: {nome: [ips]}; o que não está na tabela não existe."""
    def getaddrinfo(host, port, *a, **k):
        if host not in table:
            raise socket.gaierror(11001, "getaddrinfo failed")
        return [(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)) for ip in table[host]]
    return mock.patch.object(internet.socket, "getaddrinfo", getaddrinfo)


class TestCheckedIp(unittest.TestCase):
    def test_da_internet(self):
        with _names({"banco.exemplo": ["8.8.8.8", "2001:4860:4860::8888", "8.8.8.8"]}):
            self.assertEqual(internet.checked_ips("banco.exemplo", 443), ["8.8.8.8", "2001:4860:4860::8888"])

    def test_da_casa_nao(self):
        for ip in ("127.0.0.1", "192.168.0.1", "10.0.0.5", "172.30.32.1", "169.254.169.254", "100.64.0.1", "0.0.0.0", "::1", "fd00::1", "fe80::1%eth0",
                   "::ffff:192.168.0.1"):
            with self.subTest(ip), _names({"site.exemplo": [ip]}), self.assertRaises(internet.BlockedAddress):
                internet.checked_ips("site.exemplo", 80)

    def test_um_da_casa_no_meio_ja_nao_abre(self):
        with _names({"site.exemplo": ["8.8.8.8", "192.168.0.1"]}), self.assertRaises(internet.BlockedAddress):
            internet.checked_ips("site.exemplo", 80)

    def test_nome_que_nao_existe(self):
        with _names({}), self.assertRaises(internet.BlockedAddress):
            internet.checked_ips("nada.exemplo", 80)


class TestOpen(unittest.TestCase):
    def setUp(self):
        self.p = _Pages({"/oi": "Olá"})
        self.addCleanup(self.p.close)
        self.inside = f"http://127.0.0.1:{self.p.port}"
        # como na casa de quem usa (nos testes do resto, as páginas de mentira podem abrir)
        t = mock.patch.object(internet, "LOCAL_TEST_NETWORK", False)
        t.start()
        self.addCleanup(t.stop)

    def public_item(self, *ips):
        """site.exemplo passa como da internet e leva ao servidor de mentira; os outros nomes são conferidos de verdade."""
        for_real = internet.checked_ips
        return mock.patch.object(internet, "checked_ips", lambda host, port: list(ips or ["127.0.0.1"]) if host == "site.exemplo" else for_real(host, port))

    def test_o_endereco_da_casa_nao_recebe_o_pedido(self):
        for url in (self.inside + "/oi", f"http://localhost:{self.p.port}/oi", f"http://[::1]:{self.p.port}/oi", f"http://2130706433:{self.p.port}/oi"):
            with self.subTest(url), self.assertRaises(urllib.error.URLError):
                internet.open_(url, timeout=5)
        self.assertEqual(self.p.requests, [])

    def test_um_nome_que_leva_para_a_casa_tambem_nao(self):
        with _names({"parece-banco.exemplo": ["127.0.0.1"]}), self.assertRaises(internet.BlockedAddress):
            internet.open_(f"http://parece-banco.exemplo:{self.p.port}/oi", timeout=5)
        self.assertEqual(self.p.requests, [])

    def test_da_internet_abre_com_o_nome_no_pedido(self):
        with self.public_item(), internet.open_(urllib.request.Request(f"http://site.exemplo:{self.p.port}/oi", headers={"User-Agent": "x"}), timeout=5) as r:
            self.assertEqual(r.read().decode(), "Olá")
        self.assertEqual(self.p.requests, [("/oi", f"site.exemplo:{self.p.port}")])

    def test_o_primeiro_endereco_sem_caminho(self):
        """Um nome com IPv6 e IPv4, na casa sem IPv6: o segundo endereço abre (antes, «Network is unreachable»)."""
        for_real = socket.create_connection

        def enable(end, *r):
            if ":" in end[0]:
                raise OSError(101, "Network is unreachable")
            return for_real(end, *r)
        with mock.patch.object(internet.socket, "create_connection", enable):
            with self.public_item("2001:4860:4860::8888", "127.0.0.1"), internet.open_(f"http://site.exemplo:{self.p.port}/oi", timeout=5) as r:
                self.assertEqual(r.read().decode(), "Olá")
            with self.public_item("2001:4860:4860::8888"), self.assertRaisesRegex(urllib.error.URLError, "unreachable"):
                internet.open_(f"http://site.exemplo:{self.p.port}/oi", timeout=5)

    def test_o_redirecionamento_e_conferido_de_novo(self):
        self.p.route_list.update({"/outra": ("ir", f"http://site.exemplo:{self.p.port}/oi"), "/casa": ("ir", self.inside + "/oi"),
                             "/arquivo": ("ir", "file:///etc/passwd"), "/ftp": ("ir", "ftp://site.exemplo/x")})
        base = f"http://site.exemplo:{self.p.port}"
        with self.public_item():
            with internet.open_(base + "/outra", timeout=5) as r:
                self.assertEqual(r.read().decode(), "Olá")
            for c in ("/casa", "/arquivo", "/ftp"):
                with self.subTest(c), self.assertRaises(urllib.error.URLError):
                    internet.open_(base + c, timeout=5)
        self.assertEqual([x[0] for x in self.p.requests], ["/outra", "/oi", "/casa", "/arquivo", "/ftp"], "o /oi da casa não foi pedido")

    def test_a_request_with_a_key_does_not_follow_the_redirect(self):
        self.p.route_list["/outra"] = ("ir", self.inside + "/oi")
        request = urllib.request.Request(self.inside + "/outra", headers={"Authorization": "Bearer chave-inventada"})
        with self.assertRaises(urllib.error.HTTPError) as refused:
            urllib.request.build_opener(internet.NoRedirect).open(request, timeout=5)
        self.assertEqual((refused.exception.code, [x[0] for x in self.p.requests]), (302, ["/outra"]), "quem pede recebe o 302, e o outro endereço não recebe nada")
        refused.exception.close()

    def test_endereco_torto_e_https_da_casa(self):
        with _names({"parece-banco.exemplo": ["192.168.0.1"], "site.exemplo": ["8.8.8.8"]}):
            for url in ("http://site.exemplo:99999/oi", "http://:80/oi", "https://parece-banco.exemplo/oi"):
                with self.subTest(url), self.assertRaises(internet.BlockedAddress):
                    internet.open_(url, timeout=5)

    def test_so_http_e_https(self):
        for turns_on in (False, True):  # nem nos testes
            internet.LOCAL_TEST_NETWORK = turns_on
            for url in ("file:///etc/passwd", "ftp://site.exemplo/x", "data:text/plain,oi"):
                with self.subTest(url, liga=turns_on), self.assertRaises(urllib.error.URLError):
                    internet.open_(url, timeout=5)

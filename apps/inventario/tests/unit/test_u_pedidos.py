"""Um pedido escondido no corpo de outro. Um GET não leva corpo: o que viesse nele sobrava na ligação e era lido como outro pedido, com a pessoa que
o corpo dissesse. Tudo inventado."""
import socket
import threading
import unittest
from http.server import ThreadingHTTPServer

from _boot import UnitBase, server as S


class Escondido(UnitBase):
    def setUp(self):
        super().setUp()
        self.veio = veio = []

        class H(S.Handler):
            def dispatch(self, method):
                veio.append((method, self.path, self.headers.get("X-Remote-User-Id")))
                self.send_bytes(200, b"{}", "application/json")

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def manda(self, bruto):
        with socket.create_connection(self.srv.server_address, timeout=1) as c:
            c.sendall(bruto)
            c.shutdown(socket.SHUT_WR)
            while c.recv(4096):
                pass

    def test_o_corpo_de_um_get_nao_vira_outro_pedido(self):
        outro = b"POST /api/acesso HTTP/1.1\r\nHost: x\r\nX-Remote-User-Id: u-ana\r\nContent-Length: 0\r\n\r\n"
        for metodo in (b"GET", b"HEAD"):
            for cab in (b"Content-Length: %d" % len(outro), b"Transfer-Encoding: chunked"):
                self.veio.clear()
                self.manda(metodo + b" /a.js HTTP/1.1\r\nHost: x\r\nX-Remote-User-Id: u-beto\r\n" + cab + b"\r\n\r\n" + outro)
                self.assertEqual(self.veio, [("GET", "/a.js", "u-beto")], (metodo, cab))
        # sem corpo, a ligação continua a servir os pedidos seguintes
        self.veio.clear()
        self.manda(b"GET /a.js HTTP/1.1\r\nHost: x\r\nContent-Length: 0\r\n\r\nGET /b.js HTTP/1.1\r\nHost: x\r\n\r\n")
        self.assertEqual([v[1] for v in self.veio], ["/a.js", "/b.js"])


if __name__ == "__main__":
    unittest.main()

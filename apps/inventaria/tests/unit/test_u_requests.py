"""Um pedido escondido no corpo de outro. Um GET não leva corpo: o que viesse nele sobrava na ligação e era lido como outro pedido, com a pessoa que
o corpo dissesse. Tudo inventado."""
import socket
import threading
import unittest
from http.server import ThreadingHTTPServer

from _boot import UnitBase, server as S


class Hidden(UnitBase):
    def setUp(self):
        super().setUp()
        self.came = came = []

        class H(S.Handler):
            def dispatch(self, method):
                came.append((method, self.path, self.headers.get("X-Remote-User-Id")))
                self.send_bytes(200, b"{}", "application/json")

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def send(self, raw):
        with socket.create_connection(self.srv.server_address, timeout=1) as c:
            c.sendall(raw)
            c.shutdown(socket.SHUT_WR)
            while c.recv(4096):
                pass

    def test_o_corpo_de_um_get_nao_vira_outro_pedido(self):
        other = b"POST /api/acesso HTTP/1.1\r\nHost: x\r\nX-Remote-User-Id: u-ana\r\nContent-Length: 0\r\n\r\n"
        for method in (b"GET", b"HEAD"):
            for hdr in (b"Content-Length: %d" % len(other), b"Transfer-Encoding: chunked"):
                self.came.clear()
                self.send(method + b" /a.js HTTP/1.1\r\nHost: x\r\nX-Remote-User-Id: u-beto\r\n" + hdr + b"\r\n\r\n" + other)
                self.assertEqual(self.came, [("GET", "/a.js", "u-beto")], (method, hdr))
        # sem corpo, a ligação continua a servir os pedidos seguintes
        self.came.clear()
        self.send(b"GET /a.js HTTP/1.1\r\nHost: x\r\nContent-Length: 0\r\n\r\nGET /b.js HTTP/1.1\r\nHost: x\r\n\r\n")
        self.assertEqual([v[1] for v in self.came], ["/a.js", "/b.js"])


if __name__ == "__main__":
    unittest.main()

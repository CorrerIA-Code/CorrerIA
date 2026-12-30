"""O servidor HTTP de um app (o http_app.py): os pedidos fora do comum, a compressão, os arquivos da tela, quem abre e quem administra."""
import gzip
import http.client
import json
import os
import shutil
import socket
import tempfile
import threading
import time
import unittest
import unittest.mock as mock

from shared import http_app as H

PASSWORD = {"senha": "x" * 2000}


class Access:
    """Quem abre o app: a Bia não abre."""

    def bar(self, headers, ip):
        return (403, "Você não abre este app.") if headers.get("X-Remote-User-Id") == "u-bia" else None


class App(H.Request):
    APP, MAX_BODY, ACCESS, FOLDER = "Teste", 5000, Access(), ""
    ask_ha = staticmethod(lambda command: [{"id": "u-ana", "is_owner": True, "group_ids": ["system-admin"]}, {"id": "u-beto", "group_ids": ["system-users"]}])

    def do_GET(self):
        p = self.full_path()
        if not self.is_released():
            return None
        if p == "/api/grande":
            return self.submit(200, PASSWORD)
        if p == "/api/quem":
            return self.submit(200, {"id": self.user_id(), "nome": self.who_uses()})
        if p == "/api/baixar":
            return self.download(b"a,b", "text/csv", "x.csv")
        if p.startswith("/api/"):
            return self.error(404, "Rota desconhecida.")
        return self.file(self.FOLDER, p)

    def do_POST(self):
        if not self.is_released():
            return None
        if self.full_path() == "/api/apagar" and self.refused("zerar"):
            return None
        try:
            return self.submit(200, {"veio": self.json_body()})
        except ValueError as e:
            return self.error(400, str(e))


class TestHttpApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp(prefix="http-teste-")
        cls.addClassCleanup(shutil.rmtree, cls.folder, ignore_errors=True)
        for name, text in (("index.html", "<html><script>window.a = 1;</script>" + " " * 1200 + "</html>"), ("app.js", "function a() {}\n" * 100), ("f.woff2", "fonte")):
            with open(os.path.join(cls.folder, name), "w", encoding="utf-8") as f:
                f.write(text)
        with open(cls.folder + ".segredo", "w", encoding="utf-8") as f:
            f.write("de fora")
        cls.addClassCleanup(os.remove, cls.folder + ".segredo")
        App.FOLDER = cls.folder
        cls.srv = H.Server(("127.0.0.1", 0), App)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.srv.server_close)
        cls.addClassCleanup(cls.srv.shutdown)

    def ask_for(self, method, full_path, body=None, **hdr):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        self.addCleanup(c.close)
        c.request(method, full_path, body=body, headers={k.replace("_", "-"): v for k, v in hdr.items()})
        r = c.getresponse()
        self.hdr = r.headers
        return r.status, r.read()

    def raw(self, request):
        """O pedido escrito à mão: um byte nulo, um Content-Length que não é número."""
        with socket.create_connection(("127.0.0.1", self.port), timeout=10) as s:
            s.sendall(request)
            data = b""
            while part := s.recv(65536):
                data += part
        return data

    def test_head_so_nos_arquivos_da_tela(self):
        self.assertEqual((*self.ask_for("HEAD", "/api/grande"), self.hdr["Allow"]), (405, b"", "GET, POST"), "o GET inteiro não roda à toa")
        self.assertEqual(self.ask_for("HEAD", "/relatorio/x")[0], 405)
        self.assertEqual(self.ask_for("HEAD", "/"), (200, b""))
        self.assertGreater(int(self.hdr["Content-Length"]), 0)

    def test_nada_de_fora_da_pasta_da_tela(self):
        self.assertTrue(self.raw(b"GET /a\x00.js HTTP/1.0\r\n\r\n").startswith(b"HTTP/1.0 404"), "o byte nulo não derruba")
        outside = os.path.basename(self.folder)
        for p in (f"/../{outside}.segredo", f"/%2e%2e/{outside}.segredo", "/..", "/nada.js"):
            with self.subTest(p):
                st, d = self.ask_for("GET", p)
                self.assertEqual((st, json.loads(d)), (404, {"erro": "Não encontrado."}))

    def test_o_gzip_e_o_vary(self):
        st, d = self.ask_for("GET", "/api/nada", Accept_Encoding="gzip")
        self.assertEqual((st, d, self.hdr["Vary"], self.hdr["Content-Encoding"]), (404, '{"erro":"Rota desconhecida."}'.encode(), "Accept-Encoding", None), "menos de 1 KB vai sem comprimir")
        with mock.patch.object(H.gzip, "compress", wraps=gzip.compress) as comp:
            st, d = self.ask_for("GET", "/api/grande", Accept_Encoding="gzip")
            self.assertEqual((json.loads(gzip.decompress(d)), comp.call_args.kwargs), (PASSWORD, {"compresslevel": 1}), "o que muda a cada pedido, no nível 1")
            H._gzip.cache_clear()
            comp.reset_mock()
            for _ in range(2):
                self.assertIn(b"function", gzip.decompress(self.ask_for("GET", "/app.js", Accept_Encoding="gzip")[1]))
            comp.assert_called_once()  # o arquivo da tela, uma vez só
            self.assertEqual(comp.call_args.kwargs, {"compresslevel": 6})

    def test_o_que_o_navegador_ja_tem(self):
        self.ask_for("GET", "/")
        etag, csp = self.hdr["ETag"], self.hdr["Content-Security-Policy"]
        self.assertIn("'sha256-", csp)
        self.assertEqual(self.ask_for("GET", "/index.html", If_None_Match=etag), (304, b""))
        self.assertEqual(self.hdr["Content-Security-Policy"], csp, "a mesma política, com os hashes dos scripts")
        self.assertEqual(self.ask_for("GET", "/f.woff2")[0], 200)
        self.assertEqual((self.hdr["Cache-Control"], self.hdr["Content-Type"]), ("public, max-age=604800", "font/woff2"))
        self.ask_for("GET", "/api/grande")
        self.assertEqual((self.hdr["Cache-Control"], self.hdr["X-Content-Type-Options"]), ("no-store", "nosniff"))

    def test_baixar(self):
        self.assertEqual(self.ask_for("GET", "/api/baixar"), (200, b"a,b"))
        self.assertEqual(self.hdr["Content-Disposition"], 'attachment; filename="x.csv"')

    def test_o_corpo_do_pedido(self):
        self.assertEqual(json.loads(self.ask_for("POST", "/api/x", b'{"a": 1}')[1]), {"veio": {"a": 1}})
        self.assertEqual(json.loads(self.ask_for("POST", "/api/x")[1]), {"veio": {}})
        for bad, sentence in ((b"{", "Pedido inválido."), (b'{"a": NaN}', "Pedido inválido."), (b"\xff", "Pedido inválido."), (b"[1]", "O pedido precisa ser um objeto JSON."),
                            (b"[" * 4000, "Pedido inválido."), (b"x" * 5010, "Arquivo grande demais.")):
            with self.subTest(bad[:12]):
                st, d = self.ask_for("POST", "/api/x", bad)
                self.assertEqual((st, json.loads(d)), (400, {"erro": sentence}))
        for size in (b"abc", b"-5"):
            r = self.raw(b"POST /api/x HTTP/1.0\r\nContent-Length: " + size + b"\r\n\r\n")
            self.assertTrue(r.startswith(b"HTTP/1.0 400"), r[:60])
            self.assertIn("Pedido inválido.".encode(), r)

    def test_quem_so_diz_o_tamanho_nao_prende_o_servidor(self):
        t = time.monotonic()
        with mock.patch.object(App, "DISCARD_WAIT", 0.3):
            r = self.raw(b"POST /api/x HTTP/1.0\r\nContent-Length: 6000\r\n\r\n")
        self.assertIn("Arquivo grande demais.".encode(), r)
        self.assertLess(time.monotonic() - t, 3)

    def test_quem_esta_na_tela(self):
        name = "José".encode().decode("latin-1")  # o Ingress manda UTF-8, e o http.server lê latin-1
        self.assertEqual(json.loads(self.ask_for("GET", "/api/quem", X_Remote_User_Id="u-ana", X_Remote_User_Display_Name=name)[1]), {"id": "u-ana", "nome": "José"})
        self.assertEqual(json.loads(self.ask_for("GET", "/api/quem")[1]), {"id": "", "nome": ""})

    def test_quem_nao_abre_o_app(self):
        st, d = self.ask_for("GET", "/", X_Remote_User_Id="u-bia")
        self.assertEqual(st, 403)
        self.assertIn("Você não abre este app.", d.decode())
        for method, body in (("GET", None), ("POST", b'{"a": 1}')):
            st, d = self.ask_for(method, "/api/grande", body, X_Remote_User_Id="u-bia")
            self.assertEqual((st, json.loads(d)), (403, {"erro": "Você não abre este app.", "codigo": "sem_acesso"}))

    def test_so_quem_administra(self):
        st, d = self.ask_for("POST", "/api/apagar", b'{"a": 1}', X_Remote_User_Id="u-beto")
        self.assertEqual((st, json.loads(d)["codigo"]), (403, "so_adm"))
        self.assertEqual(json.loads(self.ask_for("POST", "/api/apagar", b'{"a": 1}', X_Remote_User_Id="u-ana")[1]), {"veio": {"a": 1}})


if __name__ == "__main__":
    unittest.main()

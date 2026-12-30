"""A CSP das páginas (security.py, igual nos apps em Python): só os scripts do próprio app rodam, pelo hash."""
import base64
import glob
import hashlib
import os
import re
import unittest

from shared import security

APPS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "apps")


def h(text):
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode() + "'"


def script_src(pol):
    return re.search(r"script-src ([^;]*);", pol).group(1).split()


class TestCsp(unittest.TestCase):
    def test_sem_script_na_pagina_so_os_arquivos_do_app(self):
        pol = security.csp(b"<html><script src=\"app.js\"></script></html>")
        self.assertEqual(script_src(pol), ["'self'"])
        for part in ("default-src 'self'", "object-src 'none'", "base-uri 'none'", "frame-ancestors 'self'",
                      "form-action 'self'", "img-src 'self' blob: data:;", "connect-src 'self' blob: data:;"):
            self.assertIn(part, pol)
        self.assertNotIn("unsafe-inline';", pol.split("style-src")[0])
        self.assertEqual(security.csp(), security.csp(b""))

    def test_o_script_escrito_na_pagina_entra_pelo_hash(self):
        body = ("<script>window.a = 'Baixando…';</script>\r\n<SCRIPT type=\"module\">x()\r\n</SCRIPT>"
                 "<script type=\"application/json\">{\"a\": 1}</script><script>window.a = 'Baixando…';</script>")
        src = script_src(security.csp(body.encode("utf-8")))
        self.assertEqual(src, ["'self'", h("window.a = 'Baixando…';"), h("x()\n")])  # o \r\n vira \n, sem repetir
        self.assertNotIn("'unsafe-inline'", src)
        self.assertNotIn("'unsafe-hashes'", src)

    def test_o_onclick_entra_pelo_hash_do_texto_que_o_navegador_le(self):
        body = (b"<a onclick=\"if(history.length>1){history.back();return false}\">v</a>"
                 b"<select onchange='location.replace(&quot;?a=1&amp;b=2&quot;)'></select>"
                 b"<b ONCLICK=\"x&#39;y&#x27;\"></b>")
        src = script_src(security.csp(body))
        self.assertEqual(src, ["'self'", "'unsafe-hashes'", h("if(history.length>1){history.back();return false}"),
                               h('location.replace("?a=1&b=2")'), h("x'y'")])

    def test_mais_origens_de_imagem_e_de_conexao(self):
        pol = security.csp(b"", img="https:", connect="ws: wss:")
        self.assertIn("img-src 'self' blob: data: https:;", pol)
        self.assertIn("connect-src 'self' blob: data: ws: wss:;", pol)

    def test_os_cabecalhos_de_toda_resposta(self):
        self.assertEqual(security.HEADERS["X-Content-Type-Options"], "nosniff")
        self.assertEqual(security.HEADERS["Cross-Origin-Resource-Policy"], "same-origin")

    def test_a_pagina_do_app_roda_com_a_csp(self):
        # cada <script> sem src da página de verdade tem o hash na política, e nada de 'unsafe-inline' nos scripts
        for file in glob.glob(os.path.join(APPS, "*", "app", "w[ew][bw]", "index.html")):
            with self.subTest(file):
                with open(file, "rb") as f:
                    body = f.read().replace(b"%%V%%", b"1")
                src = script_src(security.csp(body))
                self.assertNotIn("'unsafe-inline'", src)
                for m in re.finditer(rb"<script\b([^>]*)>(.*?)</script[^>]*>", body, re.S | re.I):
                    if b"src=" not in m.group(1) and b"application/json" not in m.group(1):
                        self.assertIn(h(m.group(2).replace(b"\r\n", b"\n").decode("utf-8")), src)

    def test_json_de_fora_sem_nan_nem_infinito(self):
        """O json do Python aceita e gravaria assim; o JSON.parse da tela recusaria o arquivo todo, e o app não abriria mais."""
        self.assertEqual(security.external_json('{"a": 1.5, "b": [2]}'), {"a": 1.5, "b": [2]})
        for bad in ('{"a": NaN}', '{"a": Infinity}', '{"a": -Infinity}', '{"a": 1e999}'):
            with self.subTest(bad), self.assertRaises(ValueError):
                security.external_json(bad)

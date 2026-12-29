"""A página que só se monta num navegador (rendered_page.py), lida pelo CorrerIA: o contrato da rota da Central, os motivos da recusa e o que parece uma página
vazia. A Central é de mentira."""
import json
import os
import sys
import tempfile
import threading
import unittest
import unittest.mock as mock
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

APP = str(Path(__file__).resolve().parents[1] / "app")
if APP not in sys.path:
    sys.path.insert(0, APP)
from shared import rendered_page as R  # noqa: E402

PAGE = {"url": "https://loja.exemplo.com/p", "titulo": "Cafeteira", "texto": "R$ 199,90", "html": "<p>R$ 199,90</p>", "status": 200, "leitor": "chrome", "nome": "Chrome do CorrerIA"}


class Read(unittest.TestCase):
    def setUp(self):
        self.reply, self.asked = (200, PAGE), []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(handler):
                body = json.loads(handler.rfile.read(int(handler.headers["Content-Length"])))
                self.asked.append((handler.path, handler.headers["Authorization"], handler.headers["X-App"], body))
                data = json.dumps(self.reply[1]).encode()
                handler.send_response(self.reply[0])
                handler.send_header("Content-Length", str(len(data)))
                handler.end_headers()
                handler.wfile.write(data)

            def log_message(handler, *a):
                pass
        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = os.path.join(folder.name, "central.json")
        self.publish(pagina={"rota": "/api/central/pagina"})

    def publish(self, **more):
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"versao": 1, "url": f"http://127.0.0.1:{self.server.server_port}", "ip_url": None, **more}, f)

    def unread(self, reason, text):
        with self.assertRaises(R.Unread) as e:
            R.read(self.file, "chave", "economia", "https://loja.exemplo.com/p")
        self.assertEqual((e.exception.reason, str(e.exception)), (reason, text))

    def test_the_page(self):
        self.assertTrue(R.is_on(self.file))
        self.assertEqual(R.read(self.file, "chave", "economia", "https://loja.exemplo.com/p"),
                         {"url": "https://loja.exemplo.com/p", "title": "Cafeteira", "text": "R$ 199,90", "html": "<p>R$ 199,90</p>"})
        self.assertEqual(self.asked, [("/api/central/pagina", "Bearer chave", "economia", {"url": "https://loja.exemplo.com/p"})])

    def test_off(self):
        self.publish(gerar={"rota": "/api/central/gerar"})  # um CorrerIA sem o leitor, ou com ele desligado
        self.assertFalse(R.is_on(self.file))
        self.unread("off", "Essa página só aparece num navegador. No CorrerIA, ligue Mais › Configurações › Integrações › Leitor de página.")
        self.assertFalse(R.is_on(None))
        with self.assertRaisesRegex(R.Unread, "Ligue Usar com o CorrerIA em Mais › Configurações › Integrações › CorrerIA e, no CorrerIA, o Leitor de página"):
            R.read(None, "", "economia", "https://loja.exemplo.com/p")
        os.remove(self.file)
        self.assertFalse(R.is_on(self.file))
        self.assertEqual(self.asked, [])

    def test_what_the_correria_refuses(self):
        self.reply = (502, {"erro": "O site não deixa programas lerem essa página.", "motivo": "robots"})
        self.unread("robots", "O site não deixa programas lerem essa página.")
        self.reply = (503, {"erro": "O leitor está ocupado.", "motivo": "ocupado", "espera": 30})
        self.unread("ocupado", "O leitor está ocupado.")
        self.reply = (429, {"erro": "O limite acabou.", "espera": 7200})
        self.unread("limit", "O limite do dia no CorrerIA acabou. Tente de novo em 2 h.")
        self.reply = (500, {})
        self.unread("nao_abriu", "O Leitor de página pelo CorrerIA não respondeu. Tente de novo.")
        self.reply = (200, {"html": ""})
        self.unread("nao_abriu", "O Leitor de página não respondeu no formato esperado. Tente de novo.")


class Pace(unittest.TestCase):
    def test_so_many_in_an_hour(self):
        now, pace = [1000.0], R.Pace(2)
        with mock.patch.object(R.time, "time", lambda: now[0]):
            self.assertEqual([pace.take(), pace.take(), pace.take()], [True, True, False])
            now[0] += 3601
            self.assertTrue(pace.take())


class NeedsBrowser(unittest.TestCase):
    def test_a_page_that_came_empty(self):
        self.assertTrue(R.needs_browser('<html><head><title>Loja</title></head><body><div id="root"></div><script src="/app.js"></script></body></html>'))
        self.assertTrue(R.needs_browser("<body><noscript>" + "Ligue o JavaScript. " * 60 + "</noscript><p>Carregando…</p><script>x</script></body>"))
        self.assertTrue(R.needs_browser("<body>" + "menu " * 200 + "<div class=x id=app> </div><script>x</script>"))
        self.assertFalse(R.needs_browser("<body><p>" + "Uma página de verdade. " * 40 + "</p><script>x</script></body>"))
        self.assertFalse(R.needs_browser("<body><p>Curta, sem script.</p></body>"))
        self.assertFalse(R.needs_browser(None))

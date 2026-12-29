"""A conferência semanal dos dados abertos do Tesouro Direto, com a ficha do conjunto e o arquivo de mentira."""
import contextlib
import http.server
import io
import json
import os
import sys
import tempfile
import threading
import unittest
import unittest.mock as mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import fetch  # noqa: E402
import treasury  # noqa: E402
import update  # noqa: E402

ADDRESS = "https://dados.exemplo.gov.br/ckan/dataset/taxas"
FILE = "https://dados.exemplo.gov.br/arquivo/taxas.csv"


class TreasuryTest(unittest.TestCase):
    def setUp(self):
        self.files = [{"format": "PDF", "url": "https://dados.exemplo.gov.br/a.pdf"}, {"format": "CSV", "url": FILE, "last_modified": "2026-12-29T10:22:35"}]
        self.header, self.asked = "Tipo Titulo;Data Vencimento;Data Base;Taxa Compra Manha;PU Base Manha", []

    def get(self, url, limit=0, only_start=False):
        self.asked.append((url, only_start))
        if url == treasury.api(ADDRESS):
            return json.dumps({"result": {"resources": self.files}}).encode()
        return f"{self.header}\nTesouro Selic;01/03/2027".encode("cp1252")

    def run_it(self, get=None, today="2026-12-30"):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            update.write(os.path.join(folder, "service-addresses.json"), json.dumps({"data": {treasury.ADDRESS: ADDRESS}}))
            return update.run_treasury(folder, today, True, lambda address, day: treasury.review(address, day, get or self.get))[:2]

    def test_everything_in_place(self):
        self.assertEqual(self.run_it(), ([], []))
        self.assertEqual(self.asked, [("https://dados.exemplo.gov.br/ckan/api/3/action/package_show?id=taxas", False), (FILE, True)], "do arquivo grande, só o começo")

    def test_what_changed_becomes_one_issue(self):
        for change, said in ((lambda: setattr(self, "header", "Titulo;Vencimento;Dia;Taxa"), "tipo titulo, data vencimento, data base, taxa compra"), (lambda: self.files.pop(), "não diz onde está o CSV"),
                             (lambda: self.files.append({"format": "CSV", "url": "https://outro.exemplo.org/a.csv", "last_modified": "2027-01-01"}), "mudou para outro site"),
                             (lambda: self.files[1].update(last_modified="2026-12-01T00:00:00"), "não muda desde 01/12/2026")):
            self.setUp()
            change()
            with self.subTest(said):
                found, failed = self.run_it()
                self.assertEqual((len(found), found[0]["title"], failed), (1, "Tesouro Direto: o arquivo das taxas mudou", []))
                self.assertIn(said, found[0]["body"])
                self.assertEqual(self.run_it()[0][0]["mark"], found[0]["mark"], "o mesmo problema, a mesma issue")

    def test_a_site_that_did_not_answer(self):
        def offline(*_a):
            raise fetch.FetchError("sem resposta (TimeoutError)")
        self.assertEqual(self.run_it(offline), ([], ["Tesouro Direto: sem resposta (TimeoutError)"]))

    def test_only_the_start_of_a_big_file(self):
        class Site(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                with contextlib.suppress(OSError):
                    self.wfile.write(b"x" * 3_000_000)

            def log_message(self, *_a):
                pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with mock.patch.object(fetch, "HOSTS", {"127.0.0.1"}), mock.patch.object(fetch, "SCHEMES", {"http"}):
            url = f"http://127.0.0.1:{server.server_port}/"
            self.assertEqual(len(fetch.download(url, 4096, True)), 4096)
            with self.assertRaisesRegex(fetch.FetchError, "grande demais"):
                fetch.download(url, 4096)


if __name__ == "__main__":
    unittest.main()

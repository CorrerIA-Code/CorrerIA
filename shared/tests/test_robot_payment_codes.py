"""A conferência semanal dos códigos de pagamento da nota, com o Portal e as planilhas de mentira."""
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
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import fetch  # noqa: E402
import payment_codes  # noqa: E402
import update  # noqa: E402

FILE = "https://www.nfe.fazenda.gov.br/portal/exibirArquivo.aspx?conteudo="
PAGE = """<a href="exibirArquivo.aspx?conteudo=velha=">Tabela de Meios de Pagamento - Publicada em <b>16/03/2021</b></a>
<a href="exibirArquivo.aspx?conteudo=nova=">Tabela de Meios de pagamento - Publicada em 06/03/2026</a><a href="https://exemplo.org/x">Tabela de Meios de pagamento - Publicada em 06/03/2030</a>
<a href="exibirArquivo.aspx?conteudo=cartao=">Tabela de bandeiras de Cartões de Crédito/Débito - Publicada em 16/03/2021</a>"""
KINDS = [("01", "Dinheiro"), ("02", "Cheque"), ("03", "Cartão de Crédito"), ("04", "Cartão de Débito"), ("17", "Pagamento Instantâneo (PIX) - Dinâmico"), ("99", "Outros")]
BRANDS = [("01", "Visa"), ("02", "Mastercard"), ("06", "Elo"), ("18", "JcB"), ("99", "Outros")]


def sheet(rows):
    texts, lines = [], []
    for row in [("tPag", "Descrição"), *rows]:
        cells = "".join(f'<c r="A{n}" s="1" t="s"><v>{len(texts) + n}</v></c>' for n in range(len(row)))
        lines.append(f"<row>{cells}<c r=\"C1\" s=\"2\"/><c r=\"D1\"><v>43831</v></c></row>")
        texts += row
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("xl/sharedStrings.xml", "<sst>" + "".join(f'<si><t xml:space="preserve">{t}</t></si>' for t in texts) + "</sst>")
        z.writestr("xl/worksheets/sheet1.xml", "<sheetData>" + "".join(lines) + "</sheetData>")
    return out.getvalue()


class PaymentCodesTest(unittest.TestCase):
    def setUp(self):
        self.site = {payment_codes.SOURCE: PAGE.encode(), f"{FILE}nova=": sheet(KINDS), f"{FILE}cartao=": sheet(BRANDS), f"{FILE}velha=": b"nunca"}
        self.table = {"formas": [{"codigo": c, "nome": n.replace("Outros", "Outra forma"), "oficial": n} for c, n in KINDS], "bandeiras": [{"codigo": c, "nome": n.upper(), "oficial": n} for c, n in BRANDS]}

    def get(self, url, limit=0):
        if isinstance(self.site[url], Exception):
            raise self.site[url]
        return self.site[url]

    def run_it(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            update.write(os.path.join(folder, "payment-codes.json"), json.dumps({"data": self.table}))
            return update.run_payment_codes(folder, "2026-12-30", True, lambda data: payment_codes.compare(data, self.get))[:2]

    def test_equal_to_the_portal(self):
        self.assertEqual(self.run_it(), ([], []))

    def test_what_changed_becomes_one_issue(self):
        self.site[f"{FILE}nova="] = sheet([*KINDS[1:], ("98", "Moeda nova")])
        self.site[f"{FILE}cartao="] = sheet([("01", "Visa Nova"), *BRANDS[1:]])
        found, failed = self.run_it()
        self.assertEqual((len(found), found[0]["title"], failed), (1, "Pagamento da nota fiscal: o Portal da NF-e mudou", []))
        for said in ("98 é nova: Moeda nova", "01 saiu do Portal: Dinheiro", "a bandeira 01 mudou de nome: Visa → Visa Nova"):
            self.assertIn(said, found[0]["body"])
        self.assertEqual(self.run_it()[0][0]["mark"], found[0]["mark"], "o mesmo problema, a mesma issue")

    def test_a_portal_of_another_shape(self):
        for url, content, said in ((payment_codes.SOURCE, b"<html>", "não achei"), (f"{FILE}nova=", b"%PDF-", "não entendi a planilha"), (f"{FILE}cartao=", sheet(BRANDS[:2]), "sem os códigos")):
            self.setUp()
            self.site[url] = content
            with self.subTest(said):
                self.assertIn(said, self.run_it()[0][0]["body"])

    def test_a_portal_that_did_not_answer(self):
        self.site[payment_codes.SOURCE] = fetch.FetchError("sem resposta (TimeoutError)")
        self.assertEqual(self.run_it(), ([], ["Pagamento da nota fiscal: sem resposta (TimeoutError)"]))

    def test_a_site_that_only_answers_with_its_cookie(self):
        class Site(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                known = "visto=1" in (self.headers.get("Cookie") or "")
                self.send_response(200 if known else 302)
                if not known:
                    self.send_header("Set-Cookie", "visto=1; path=/")
                    self.send_header("Location", self.path)
                self.end_headers()
                self.wfile.write(b"lista" if known else b"")

            def log_message(self, *_a):
                pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with mock.patch.object(fetch, "HOSTS", {"127.0.0.1"}), mock.patch.object(fetch, "SCHEMES", {"http"}):
            self.assertEqual(fetch.download(f"http://127.0.0.1:{server.server_port}/lista", 4096), b"lista")

    def test_the_real_table_and_the_portal_speak_the_same(self):
        with open(os.path.join(ROOT, "shared", "tables", "payment-codes.json"), encoding="utf-8") as f:
            table = json.load(f)
        self.assertEqual(table["source"], payment_codes.SOURCE)


if __name__ == "__main__":
    unittest.main()

"""A conferência semanal dos arquivos da CVM, com as pastas e o informe de mentira."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import cvm_funds  # noqa: E402
import fetch  # noqa: E402
import update  # noqa: E402

DAILY, REGISTRY = "https://dados.exemplo.gov.br/DIARIO", "https://dados.exemplo.gov.br/CAD"
HEADER = "TP_FUNDO_CLASSE;CNPJ_FUNDO_CLASSE;ID_SUBCLASSE;DT_COMPTC;VL_TOTAL;VL_QUOTA"


class FundsTest(unittest.TestCase):
    def setUp(self):
        self.names, self.registry, self.header, self.asked, self.waits = ["inf_202611.zip", "inf_202612.zip"], ["registro_classe.zip"], HEADER, [], []

    def get(self, url, limit=0, only_start=False):
        self.asked.append((url, only_start))
        if url.endswith("/"):
            return "".join(f'<a href="{n}">{n}</a>' for n in (self.names if url == DAILY + "/" else self.registry)).encode()
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("inf.csv", self.header + "\r\n" + "\r\n".join(f"CLASSES;{n};;2026-12-0{n % 9};1;{n}" for n in range(9000)))
        return out.getvalue()[:limit]

    def run_it(self, get=None, today="2026-12-30"):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            update.write(os.path.join(folder, "service-addresses.json"), json.dumps({"data": {cvm_funds.DAILY: DAILY, cvm_funds.REGISTRY: REGISTRY}}))
            return update.run_funds(folder, today, True, lambda addresses, day: cvm_funds.review(addresses, day, get or self.get, self.waits.append))[:2]

    def test_everything_in_place(self):
        self.assertEqual(self.run_it(), ([], []))
        self.assertEqual((self.asked, self.waits), ([(DAILY + "/", False), (REGISTRY + "/", False), (DAILY + "/inf_202612.zip", True)], [10, 10]), "do informe, só o começo, e com a pausa que o site pede")

    def test_the_first_days_of_the_month(self):
        self.assertEqual(self.run_it(today="2027-01-06"), ([], []), "o de janeiro ainda não saiu")
        self.assertIn("não tem o informe diário de 01/2027", self.run_it(today="2027-01-20")[0][0]["body"])

    def test_what_changed_becomes_one_issue(self):
        for change, said in ((lambda: setattr(self, "header", HEADER.replace("VL_QUOTA", "VALOR_COTA")), "não tem mais: VL_QUOTA"), (lambda: setattr(self, "names", []), "não mostra nenhum .zip"),
                             (lambda: setattr(self, "names", ["inf_202609.zip"]), "O último de lá: inf_202609.zip"), (lambda: setattr(self, "registry", ["cad_hist.zip"]), "não tem mais o cadastro das classes")):
            self.setUp()
            change()
            with self.subTest(said):
                found, failed = self.run_it()
                self.assertEqual((len(found), found[0]["title"], failed), (1, "Cota dos fundos: os arquivos da CVM mudaram", []))
                self.assertIn(said, found[0]["body"])
                self.assertEqual(self.run_it()[0][0]["mark"], found[0]["mark"], "o mesmo problema, a mesma issue")

    def test_what_is_not_a_zip(self):
        for start in (b"", b"<html>", b"PK\x03\x04" + b"\xff" * 60):
            with self.assertRaises(fetch.WrongPage):
                cvm_funds.first_line(start)

    def test_a_site_that_did_not_answer(self):
        def offline(*_a):
            raise fetch.FetchError("sem resposta (TimeoutError)")
        self.assertEqual(self.run_it(offline), ([], ["Fundos da CVM: sem resposta (TimeoutError)"]))


if __name__ == "__main__":
    unittest.main()

"""O Relatar problema do Sobre: o módulo que ele manda no endereço é, letra por letra, uma opção do formulário do GitHub."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORM = (ROOT / ".github/ISSUE_TEMPLATE/bug_report.yml").read_text(encoding="utf-8")


class ProblemForm(unittest.TestCase):
    def test_every_module_is_an_option(self):
        options = re.findall(r'^        - "(.+)"$', FORM.split("id: environment")[0], re.M)
        for path in ("shared/web/parts/about.js", "shared/lit/about.js"):
            products = re.findall(r"""\[['"](\w+IA)['"], .*['"]([^'"]+)['"]\],""", (ROOT / path).read_text(encoding="utf-8"))
            self.assertEqual(len(products), 8, path)
            for name, emoji in products:
                self.assertIn(f"{emoji} {name}", options, path)

    def test_the_fields_the_address_fills_exist(self):
        for field in ("module", "version"):
            self.assertIn(f"    id: {field}\n", FORM)

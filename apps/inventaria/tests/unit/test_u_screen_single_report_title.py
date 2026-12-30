"""Achados dos testes de tela do GitHub: o Relatório com um título h1 só (desde a 1.155.0 a tela tem o .page-title no alto, e o cabeçalho do
relatório também era h1) e, no celular, o nome dos quadros do Resumo do Agora em duas linhas em vez de cortar («Itens da casa», com a fonte do
GitHub). O app.js e o style.css lidos como texto."""
import os
import re
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


class Screen11572(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js, cls.css = helpers.screen_source(), read("style.css")

    def test_o_relatorio_com_um_h1_so(self):
        self.assertIn('<h2 class="rtit">Relatório</h2>', self.js)
        self.assertNotRegex(self.js, r"<h1>Relatório</h1>")
        self.assertNotIn("Relatório do inventário", self.js, "o mesmo nome em todo lugar")
        self.assertRegex(self.css, r"\.report \.rtit \{ margin: 4px 0; font: 700 34px/1\.05 var\(--font-c\); \}", "a letra do título de uma tela")
        self.assertNotIn(".report h1 {", self.css)

    def test_os_quadros_do_resumo_no_celular_quebram_o_nome(self):
        # Pela largura do Resumo (no computador ele também fica estreito, ao lado da etiqueta), e as linhas dos três quadros na mesma altura (o
        # subgrid)
        self.assertIn(".home-summary { container: resumo / inline-size; }", self.css)
        m = re.search(r"@container resumo \(max-width: 400px\) \{ a\.kind \{[^}]*\} a\.kind b \{ ([^}]*) \} \}", self.css)
        self.assertTrue(m, "a regra dos quadros no Resumo estreito")
        for part in ("white-space: normal", "overflow-wrap: anywhere"):
            self.assertIn(part, m.group(1))
        self.assertRegex(self.css, r"a\.kind \{[^}]*grid-template-rows: subgrid; grid-row: span 5;")


if __name__ == "__main__":
    unittest.main()

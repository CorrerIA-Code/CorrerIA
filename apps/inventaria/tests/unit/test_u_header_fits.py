"""No computador, o alto é uma grade como o do CorrerIA: o Olá e o título à esquerda, os botões à direita, que quebram a linha e, sem lugar para os
nomes (a janela estreita, o zoom), ficam só com o ícone. A coluna dos botões guarda o lugar deles só com o ícone, e um título comprido quebra em
vez de ficar embaixo deles. No celular, a caixa não existe."""
import os
import re
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return re.sub(r"\s+", " ", f.read())


class HeaderAdjusts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js, cls.css = helpers.screen_source(), read("style.css")

    def test_os_botoes_numa_caixa(self):
        self.assertEqual(self.js.count('<div class="top-acts">'), 1)
        self.assertIn(".mh-row > .top-acts { display: contents; }", self.css)

    def test_a_grade_com_o_minimo_dos_botoes(self):
        self.assertRegex(self.css, r"\.topbar \{ display: grid; grid-template-columns: minmax\(0, max-content\) minmax\(300px, 1fr\);")
        self.assertIn(".topbar > .mh-row { display: contents; }", self.css)

    def test_os_botoes_quebram_a_linha_e_medem_a_largura(self):
        self.assertRegex(self.css, r"\.topbar \.mh-row > \.top-acts \{ grid-column: 2; grid-row: 1 / span 3;[^}]*flex-wrap: wrap; justify-content: flex-end;[^}]*min-width: 0; container-type: inline-size; \}")

    def test_sem_lugar_so_o_icone(self):
        self.assertRegex(self.css, r"@container \(max-width: 420px\) \{[^@]*\.top-lbl")
        self.assertRegex(self.js, r'aria-label="Conversar com a IA" title="Conversar">\$\{ic\("chat"\)\}<span class="top-lbl">Conversar</span>')


if __name__ == "__main__":
    unittest.main()

"""EconomIA: no computador, os botões do alto à direita quebram a linha e, sem lugar para os nomes (a janela estreita, o zoom), ficam só com o ícone.
A coluna deles guarda o lugar dos botões só com o ícone, e um título comprido quebra em vez de ficar embaixo deles. Vale na fonte e na página
montada. Sem lugar para os quatro nomes, o Conversar e o Falar viram ícone primeiro; mais estreito, o Buscar ofertas também."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ['page/painel.html', 'app/www/index.html']


class TestHeaderAdjusts(unittest.TestCase):
    def test_o_alto_se_ajusta(self):
        for file in FILES:
            html = re.sub(r"\s+", " ", (ROOT / file).read_text(encoding="utf-8"))
            with self.subTest(arq=file):
                self.assertIn("header.header{display:grid;grid-template-columns:minmax(0,max-content) minmax(330px,1fr);", html)
                self.assertRegex(html, r"\.top-acts\{display:flex;grid-column:2;[^}]*flex-wrap:wrap;justify-content:flex-end;[^}]*min-width:0;container-type:inline-size\}")
                for wid, which_ones in ((499, r"\.mic-top:not\(\.search-top\)"), (389, r"\.search-top")):
                    self.assertRegex(html, r"@container \(max-width:%dpx\)\{ ?\.top-acts %s\{width:44px;padding:0;" % (wid, which_ones))
                    self.assertRegex(html, r"@container \(max-width:%dpx\)\{[^}]*\}\s?\.top-acts %s \.top-lbl\{display:none\}" % (wid, which_ones))
                # O alto sem o Ler com IA
                self.assertNotIn('data-acao="ler"', html)


if __name__ == "__main__":
    unittest.main()

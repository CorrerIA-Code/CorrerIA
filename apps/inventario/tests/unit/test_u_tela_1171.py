"""Os Gráficos na barra lateral do computador, logo antes do Relatório, fora do Mais e sem o ‹ Mais."""
import os
import re
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


class GraficosNaLateral(unittest.TestCase):
    def setUp(self):
        self.js = helpers.screen_source()

    def test_graficos_antes_do_relatorio(self):
        side = self.js[self.js.index("function renderSide"):]
        g = side.index('<a href="#/graficos" ${attrs(cr("charts"))} ${attrs(dicaLado("Gráficos"))}>${ic("bars")}<span>Gráficos</span></a>')
        rel = side.index('<a href="#/relatorio" ${attrs(cr("report"))} ${attrs(dicaLado("Relatório"))}>${ic("relatorio")}<span>Relatório</span></a>')
        self.assertLess(g, rel)
        self.assertNotIn("<a", side[g + 10:rel].split("Gráficos</span></a>", 1)[1])

    def test_fora_do_mais_e_sem_o_mais(self):
        self.assertRegex(self.js, re.escape('"#/graficos", "#/relatorio"]'))
        self.assertIn('r.name === "report" || r.name === "charts" || r.name in TIPO', self.js)
        self.assertIn('cur.name !== "report" && cur.name !== "charts"', self.js)


if __name__ == "__main__":
    unittest.main()

"""Nenhuma escolha em botões (o .seg, fora as abas) com a letra diminuída pelo no-clipping.js. Quando as opções não cabem numa linha com 14 px, a grade
vai para duas linhas (o Agrupar por do Investimentos em 2 × 2), em vez de a letra cair para uns 11 px. No celular (390 e 320 px) e no computador
(1280 px, numa linha só), nas mesmas telas do teste das alturas. Dados inventados (Ana, Beto, Banco Azul)."""
import os
import unittest

from tests import test_screen_heights as A
from tests.screen_base import Screen, base, BANKS
from tests.test_screen_cash import NET, BAKERY
from tests.test_screen_invest import INVS

FONT = "14px"
CHOICES = ":is(.seg:not(.bank-account-tabs) > button, .chips:not(.scroll) > .chip)"  # Também as grades de botões (.chips)
MEASURE_IT = """(sel) => [...document.querySelectorAll(sel)].filter(e => e.offsetParent && e.textContent.trim())
  .map(e => { const s = getComputedStyle(e); return [s.fontSize, e.scrollWidth > e.clientWidth + 1, e.closest('.seg, .chips').className + ' ' + e.textContent.replace(/\\s+/g, ' ').trim().slice(0, 24), e.classList.contains('choice-no-ic') || [...e.querySelectorAll('svg')].some(i => !i.getClientRects().length)]; })"""
ROWS = """(sel) => [...document.querySelectorAll(sel)].filter(g => g.offsetParent)
  .map(g => new Set([...g.children].filter(b => b.offsetParent).map(b => Math.round(b.getBoundingClientRect().top))).size)"""


class TestChoiceLetters(A.TestHeights):
    """As telas do TestHeights (as quatro abas de Configurações, as de Mais, as três abas e os formulários), conferidas pela
    letra das escolhas: 14 px em todas, nada passando da borda do botão."""

    def outside(self, where, inside="body", empty=False):
        self.pg.evaluate("() => window.semCorte && window.semCorte.conferir(document)")  # depois de o no-clipping.js resolver o que não cabe
        ms = self.pg.evaluate(MEASURE_IT, f"{inside} {CHOICES}")
        return [x for x in ms if x[0] != FONT or x[1] or x[3]]  # Nem sem o ícone

    def check(self, where, inside="body", empty=False):
        self.__dict__.setdefault("ruins", []).extend([where, *x] for x in self.outside(where, inside, empty))

    def every_one(self):
        """Todas as telas e, no fim, a lista das escolhas fora (de uma vez, para ver tudo o que falta)."""
        super().every_one()
        self.assertEqual(self.__dict__.get("ruins", []), [], f"as escolhas em {FONT}, sem passar da borda")


class TestGroupBy(Screen):
    """O Agrupar por do Investimentos (Banco, De quem, Vencimento, Nenhum) e o do Caixa (Data, Categoria, Conta, Situação,
    Nenhum): no celular em duas linhas e cada botão em 14 px; no computador, numa linha só."""

    def measure(self, width, ui):
        self.pg.set_viewport_size({"width": width, "height": 860})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=[BAKERY, NET]), ui=ui)
        self.pg.evaluate("() => window.semCorte && window.semCorte.conferir(document)")
        letters = self.pg.evaluate(MEASURE_IT, "#app .grouping-seg > button")
        if os.environ.get("GERENCIA_SHOTS"):  # os prints para conferir a olho
            self.pg.locator("#app .grouping-seg").first.scroll_into_view_if_needed()
            self.pg.screenshot(path=os.path.join(os.environ["GERENCIA_SHOTS"], f"agrupar-{ui['tab']}-{width}.png"))
        return letters, self.pg.evaluate(ROWS, "#app .grouping-seg")

    def test_investimentos_e_caixa(self):
        # no Investimentos, dois: o dos investimentos (Banco, De quem, Vencimento, Nenhum) e o dos bancos (Banco, De quem, Tipo, Liquidez)
        for ui, n in (({"tab": "investimentos"}, 8), ({"tab": "caixa"}, 5)):
            for width, rows in ((390, 2), (320, None), (1280, 1)):
                with self.subTest(aba=ui["tab"], largura=width):
                    letters, ls = self.measure(width, ui)
                    self.assertEqual(len(letters), n, "as opções à vista")
                    self.assertEqual([x for x in letters if x[0] != FONT or x[1]], [], "todas em 14 px, sem passar da borda")
                    if rows:
                        self.assertEqual(set(ls), {rows}, "duas linhas no celular, uma no computador")
                    else:
                        self.assertGreaterEqual(min(ls), 2)


if __name__ == "__main__":
    unittest.main()

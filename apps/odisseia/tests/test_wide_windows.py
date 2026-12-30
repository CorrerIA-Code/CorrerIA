"""OdisseIA: no computador, as janelas de adicionar e de editar até 1280 px; a Conversa, os Backups, as Versões e a coleção com os 600 px."""
import re
import unittest
from pathlib import Path

from tests.support import fonte_da_tela

ROOT = Path(__file__).resolve().parent.parent
CSS = re.sub(r"\s+", " ", (ROOT / "app/www/styles.css").read_text(encoding="utf-8"))
JS = fonte_da_tela()


class TestWideDialogs(unittest.TestCase):
    def test_so_as_de_adicionar_e_editar(self):
        self.assertIn("const WIDE_SHEETS = ['adicionar', 'titulo', 'sit-titulo', 'mao', 'cat-titulo', 'categoria', 'lote'];", JS)
        paint = JS[JS.index("function renderDialogWindow()"):JS.index("function renderDialogWindow()") + 3000]
        self.assertIn("const broad = WIDE_SHEETS.includes(f.tipo);", paint)
        self.assertIn("${broad ? ' is-wide' : ''}", paint)
        for kind in ("conversa", "backups", "versoes", "colecao"):
            self.assertNotIn(f"'{kind}'", JS[JS.index("const WIDE_SHEETS"):JS.index("function renderDialogWindow()")])

    def test_ate_1280_so_no_computador(self):
        rule_def = "@media (min-width: 1000px) { .page-sheet.is-wide { width: min(1280px, calc(100vw - var(--side-w) - 48px)); max-width: none; } }"
        self.assertIn(rule_def, CSS)
        # depois da regra dos 600 px, para valer por cima dela
        self.assertLess(CSS.index("width: 600px;"), CSS.index(rule_def))
        # dentro do CorrerIA (a janela sozinha), a folha continua na tela toda
        self.assertIn("html.window #window .page-sheet { inset: 0; width: auto;", CSS)


if __name__ == "__main__":
    unittest.main()

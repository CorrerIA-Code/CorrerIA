"""CorrerIA: no computador, a tela na largura toda ao lado da barra lateral, como a Conversa do CorrerIA; nada de largura máxima."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = re.sub(r"\s+", " ", (ROOT / "app/www/styles.css").read_text(encoding="utf-8"))


class TestFullWidth(unittest.TestCase):
    def test_a_tela_na_largura_toda(self):
        self.assertIn("body.sidebar #app { max-width: none; padding: 28px 40px 72px; }", CSS)
        self.assertNotIn("body.sidebar #app { max-width: 960px;", CSS)

    def test_os_botoes_do_alto_com_a_mesma_altura(self):
        """50 px, também redondos."""
        rule_def = "@media (min-width: 1000px) { body:not(.full-screen) .header-bts .bt-icon { height: 50px; min-width: 50px; } }"
        i = CSS.rindex(rule_def)
        self.assertNotRegex(CSS[i + len(rule_def):], r"\.header-bts [^{]*\.bt-icon[^{]*\{[^}]*height: 4\d")


if __name__ == "__main__":
    unittest.main()

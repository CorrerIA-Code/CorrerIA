"""GerencIA: no computador, a tela na largura toda ao lado da barra lateral, como a Conversa do CorrerIA; nada de largura máxima."""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CSS = re.sub(r"\s+", " ", (RAIZ / "app/www/styles.css").read_text(encoding="utf-8"))


class TestLarguraToda(unittest.TestCase):
    def test_a_tela_na_largura_toda(self):
        self.assertIn("#app { max-width: none; padding: 28px 40px 72px; }", CSS)
        self.assertNotRegex(CSS, r"#app \{ max-width: (1040|1320)px")


if __name__ == "__main__":
    unittest.main()

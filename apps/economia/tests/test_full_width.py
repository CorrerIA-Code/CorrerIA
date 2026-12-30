"""EconomIA: no computador, a tela na largura toda ao lado da barra lateral, como a Conversa do CorrerIA; nada de largura máxima."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ["page/painel.html", "app/www/index.html"]


class TestFullWidth(unittest.TestCase):
    def test_a_tela_na_largura_toda(self):
        for file in FILES:
            html = re.sub(r"\s+", " ", (ROOT / file).read_text(encoding="utf-8"))
            with self.subTest(arq=file):
                self.assertIn(".wrap{max-width:none;padding:28px 40px 72px}", html)
                self.assertNotIn(".wrap{max-width:1120px", html)

    def test_os_botoes_do_alto_com_a_mesma_altura(self):
        """50 px, também redondos."""
        rule_def = "@media (min-width:1000px){.top-acts .mic-top{height:var(--altura);min-width:var(--altura)}.top-acts .btn,.top-acts .ghost.big{font-size:14px;font-weight:600}}"
        for file in FILES:
            html = re.sub(r"\s+", " ", (ROOT / file).read_text(encoding="utf-8"))
            with self.subTest(arq=file):
                i = html.rindex(rule_def)
                self.assertNotRegex(html[i + len(rule_def):], r"\.mic-top[^{]*\{[^}]*height:4\d")


if __name__ == "__main__":
    unittest.main()

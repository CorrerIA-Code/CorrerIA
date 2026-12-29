"""InventarIA: no computador, a tela na largura toda ao lado da barra lateral, como a Conversa do CorrerIA; nada de largura máxima."""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RAIZ = RAIZ.parent
CSS = re.sub(r"\s+", " ", (RAIZ / "app/web/style.css").read_text(encoding="utf-8"))


class LarguraToda(unittest.TestCase):
    def test_a_tela_na_largura_toda(self):
        self.assertIn("@media (min-width: 1000px) { .view, .topbar { max-width: none; } }", CSS)

    def test_o_sobre_na_largura_toda(self):
        """O Sobre sem os 760 px no computador."""
        self.assertIn("@media (min-width: 1000px) { .about { max-width: none; } }", CSS)

    def test_os_botoes_do_alto_com_a_mesma_altura(self):
        """50 px, a mesma letra."""
        i = CSS.rindex("@media (min-width: 1000px) { .mh-row .top-acts > .mic-top, .mh-row .top-acts > .chat-top { height: 50px; min-width: 50px; font-size: 14px; font-weight: 600; line-height: 1; }")
        self.assertNotRegex(CSS[i:], r"\.top-acts > \.(mic|chat)-top[^{]*\{[^}]*height: 4\d")


if __name__ == "__main__":
    unittest.main()

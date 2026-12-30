"""No computador (o mouse), a rolagem fina, sem as setas, na cor do texto bem clara e sem mudar ao passar o mouse; no celular, a do aparelho. Nenhum
scrollbar-width fino fora do @supports: no Chrome 121 ou mais novo, ele passa por cima do::-webkit-scrollbar e as setas voltam."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ['app/www/styles.css']
SUPPORTS = re.compile(r"@supports not selector\(::-webkit-scrollbar\)\s*\{\s*\*\s*\{[^}]*\}\s*\}")


class TestScrolling(unittest.TestCase):
    def test_a_rolagem_fina(self):
        for file in FILES:
            css = (ROOT / file).read_text(encoding="utf-8")
            with self.subTest(arq=file):
                self.assertRegex(css, r"@media \(hover: ?hover\) and \(pointer: ?fine\)")
                self.assertRegex(css, r"\*::-webkit-scrollbar\s*\{\s*width:\s*10px;\s*height:\s*10px")
                self.assertRegex(css, r"\*::-webkit-scrollbar-thumb\s*\{[^}]*color-mix\(in srgb,\s*currentColor 22%")
                self.assertRegex(css, r"\*::-webkit-scrollbar-button\s*\{\s*display:\s*none")
                self.assertRegex(css, SUPPORTS)
                self.assertNotRegex(css, r"::-webkit-scrollbar-thumb:hover")

    def test_nenhum_scrollbar_width_fino_fora_do_supports(self):
        for file in FILES:
            outside = SUPPORTS.sub("", (ROOT / file).read_text(encoding="utf-8"))
            with self.subTest(arq=file):
                self.assertNotRegex(outside, r"scrollbar-width:\s*(thin|auto)")
                self.assertNotRegex(outside, r"scrollbar-color:")

    def test_a_pagina_do_relatorio_tambem(self):
        # o <style> do Relatório de patrimônio é uma f-string: as chaves dobradas no server.py saem simples na página
        from tests.base import import_server
        S = import_server()
        h = S.generate_report(S.empty())
        h = h.decode() if isinstance(h, bytes) else h
        self.assertIn("@media (hover:hover) and (pointer:fine){*::-webkit-scrollbar{width:10px;height:10px}", h)
        self.assertIn("*::-webkit-scrollbar-button{display:none}", h)
        self.assertRegex(h, SUPPORTS)
        self.assertNotRegex(SUPPORTS.sub("", h), r"scrollbar-width:\s*(thin|auto)")


if __name__ == "__main__":
    unittest.main()

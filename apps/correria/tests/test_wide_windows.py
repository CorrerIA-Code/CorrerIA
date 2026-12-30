"""CorrerIA: a partir de 1000 px, as janelas de editar a ronda e o quadro vão até 1280 px, sem passar da tela ao lado da barra lateral; os Backups e
as Versões ficam com os 640 px."""
import re
import unittest
from pathlib import Path

from tests.base import screen_source

ROOT = Path(__file__).resolve().parent.parent
CSS = re.sub(r"\s+", " ", (ROOT / "app/www/styles.css").read_text(encoding="utf-8"))
JS = screen_source()
WIDE = "max-width: min(1280px, calc(100vw - var(--side-w, 0px) - 48px));"


class TestWideDialogs(unittest.TestCase):
    def test_a_regra_so_no_computador(self):
        i = CSS.index(".window.is-wide {")
        ini = CSS.rindex("@media (min-width: 1000px) {", 0, i)
        self.assertNotIn("} }", CSS[ini:i], "dentro do bloco de 1000 px")
        self.assertIn(".window.is-wide { " + WIDE + " }", CSS)
        self.assertIn(".window { width: 100%; max-width: 640px;", CSS)

    def test_a_janela_do_quadro_com_a_previa_tambem(self):
        # A Prévia saiu do lado e abre na janelinha do olho
        self.assertNotIn("com-previa", CSS)
        self.assertIn(".board-view-box", CSS)
        self.assertNotIn("1120px", CSS)

    def test_so_as_de_editar_sao_largas(self):
        self.assertIn("class=\"window${j.larga ? ' is-wide' : ''}\"", JS)
        self.assertEqual(JS.count("return { larga: true, titulo:"), 3, "a ronda, o quadro e o assunto acompanhado")
        self.assertIn("if (S.tela === 'ronda-editor' && S.ed) return { larga: true,", JS)
        self.assertIn("if (S.qd && S.tela === 'quadros') return { larga: true,", JS)
        self.assertIn("if (S.janela === 'backups') return { titulo:", JS)
        self.assertIn("if (S.janela === 'versoes') return { titulo:", JS)


if __name__ == "__main__":
    unittest.main()

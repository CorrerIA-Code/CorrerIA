"""GerencIA: no computador, a janela com campos (adicionar, editar) fica com o dobro da largura; as confirmações, as listas e a Conversa, como estão."""
import re
import unittest
from pathlib import Path

from tests.base import screen_source

ROOT = Path(__file__).resolve().parent.parent
CSS = re.sub(r"\s+", " ", (ROOT / "app/www/styles.css").read_text(encoding="utf-8"))
JS = re.sub(r"\s+", " ", screen_source())


class TestWideDialogs(unittest.TestCase):
    def test_a_janela_com_campos_fica_larga(self):
        self.assertIn("el.classList.toggle('is-wide', TOP_SHEET.montar !== buildChat && !!el.querySelector('.dialog-body .form-field'));", JS)

    def test_no_computador_ate_1280_e_no_celular_como_antes(self):
        desk = CSS[CSS.index("/* as janelas viram uma janela no meio da tela */"):]
        self.assertIn(".page-sheet.is-wide { max-width: 1280px; }", desk[:desk.index("#toast")])
        self.assertRegex(CSS, r"\.page-sheet \{ position: fixed;[^}]*max-width: 640px;")


if __name__ == "__main__":
    unittest.main()

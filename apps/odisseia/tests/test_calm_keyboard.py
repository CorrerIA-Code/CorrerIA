"""O calm_keyboard tirava o foco que o navegador põe sozinho num campo, e esse blur contava como «a pessoa saiu de um campo», abrindo por 1 s o foco
do app (o teclado no celular). O comportamento tem o teste no tests/keyboard.test.mjs dos apps em Lit (o mesmo código); aqui, a linha do focusout."""
import unittest

from tests.support import fonte_da_tela


class CalmKeyboard(unittest.TestCase):
    def test_o_foco_que_o_navegador_pos_e_saiu_nao_abre_o_prazo_de_1_s(self):
        s = fonte_da_tela()
        self.assertIn("if (t === isWriting) hasLeft = Date.now(); isWriting = null;", s)
        self.assertNotIn("escrevendo = null; saiu = Date.now();", s, "a saída de qualquer campo abria o prazo")


if __name__ == "__main__":
    unittest.main()

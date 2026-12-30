"""CorrerIA: o Próprio não tem a frase embaixo; o nome do botão basta."""
import unittest

from tests.base import screen_source

APP = screen_source()


class HowToShowWithoutSentence(unittest.TestCase):
    def test_o_proprio_sem_a_frase_embaixo(self):
        self.assertNotIn("O desenho feito para este quadro", APP)
        i = APP.index('aria-label="Como mostrar"')
        excerpt = APP[i:APP.index("\n", i)]
        self.assertIn("['proprio', 'Próprio', 'sparkles']", excerpt, "o Próprio continua nas escolhas")
        self.assertNotIn('class="tip-text"', excerpt)


if __name__ == "__main__":
    unittest.main()

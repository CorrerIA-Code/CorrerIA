"""A data da linha de um consumível (o .iv-btn, que abre a Duração) sublinhada, na cor dela; o quanto dura não."""
import os
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()


class UnderlinedDate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css, cls.js = read("style.css"), helpers.screen_source()

    def test_a_data_tem_a_linha_embaixo(self):
        rule_def = self.css[self.css.index(".duration-li > .iv-btn .val { text-decoration"):]
        rule_def = rule_def[:rule_def.index("}")]
        self.assertIn("text-decoration: underline", rule_def)
        self.assertIn("text-decoration-color: currentColor", rule_def)  # o vermelho, o amarelo e a cor do mês ficam na linha também
        self.assertIn("text-underline-offset: 4px", rule_def)

    def test_so_a_data(self):
        self.assertNotIn(".iv-btn .qty { text-decoration", self.css)
        # a data é o botão que abre a Duração
        self.assertIn('class="iv-btn" data-act="linha-dur"', self.js)


if __name__ == "__main__":
    unittest.main()

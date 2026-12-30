"""A linha do consumível com duração numa grade com subgrid (a data ao lado do link, fora dos botões) e o nome do consumível no título do Substituir."""
import os
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


class Screen1174_2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = helpers.screen_source()
        cls.css = read("style.css")

    def test_a_data_fora_dos_botoes(self):
        self.assertIn('return html`<li class="ai-li duration-li"><a class="irow" href="${href}">${head}</a>${ivBtn}<div class="iacts durs">${steps}${bt("linha-comprei"', self.js)
        self.assertNotIn('<div class="iacts durs">${ivBtn}', self.js)

    def test_a_grade_com_subgrid(self):
        for rule_def in (
            ".ilist > li.ai-li.duration-li { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; grid-template-rows: 1fr auto auto 1fr auto;",
            ".ilist > li.ai-li.duration-li > .irow { grid-column: 1; grid-row: 1 / 5; grid-template-columns: auto minmax(0, 1fr); grid-template-rows: subgrid;",
            ".ilist > li.ai-li.duration-li > .irow > .ib { grid-row: 2 / 4; grid-template-columns: minmax(0, 1fr); grid-template-rows: subgrid;",
            ".ilist > li.ai-li.duration-li > .iv-btn { grid-column: 2; grid-row: 1 / 5; display: grid; grid-template-rows: subgrid;",
            ".ilist > li.ai-li.duration-li > .iv-btn > .iv { grid-row: 2 / 4; grid-template-rows: subgrid;",
            ".ilist > li.ai-li.duration-li > .irow .nm, .ilist > li.ai-li.duration-li > .iv-btn .val { align-self: baseline; margin-bottom: 4px; }",
            # Os botões embaixo em toda largura
            ".ilist > li.ai-li.duration-li > .iacts { grid-column: 1 / -1; grid-row: 5; margin: 0; padding: 0 2px 10px; justify-content: flex-end;",
            ".iacts .iv .val, .duration-li > .iv-btn .val { font:",
        ):
            self.assertIn(rule_def, self.css)
        # estreita (o celular e a linha das duas colunas do computador): os botões na linha 5, na largura toda
        for ini in ("@media (max-width: 680px) {", "@container linha (max-width: 540px) {"):
            block = self.css[self.css.index(ini):]
            block = block[:block.index("\n}\n")]
            self.assertIn(".ilist > li.ai-li.duration-li > .iacts { grid-column: 1 / -1; grid-row: 5; margin: 0; }", block)

    def test_o_nome_no_titulo_do_substituir(self):
        j = self.js[self.js.index("function openReplace(it) {"):]
        j = j[:3000]
        self.assertIn('label: `Substituir ${it.name}`', j)
        self.assertIn('<h2>${dlgT("swap", it.name)}</h2>', j)
        # Embaixo do título, nada; o «Vai para os arquivados…» saiu
        self.assertNotIn("sb-antigo", self.js)
        self.assertNotIn("Vai para os arquivados", self.js)


if __name__ == "__main__":
    unittest.main()

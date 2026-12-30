"""As escolhas das janelas com mais colunas no computador; a linha do consumível em duas linhas com a data e os botões à direita, o texto do
prazo em cima dos botões; a cor da data (vermelho no que acabou, amarelo no que acaba nesta semana, outra cor no que acaba neste mês); as
Anotações do MemorIA nos bens, como nos itens; sem a frase do http."""
import os
import re
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


class Screen1172_2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = helpers.screen_source()
        cls.css = read("style.css")
        i = cls.css.rindex("@media (min-width: 1000px) {\n  .pick-grid { grid-template-columns")
        cls.pc = cls.css[i:cls.css.index("\n}\n", i)]

    def test_mais_colunas_no_computador(self):
        self.assertIn(".pick-grid { grid-template-columns: repeat(auto-fit, minmax(min(100%, 12.5em), 1fr)); }", self.pc)
        # Num quadro estreito (o A cada do Avisar no celular), as escolhas ficam em duas colunas, e não uma por linha
        self.assertIn(".chips.columns { grid-template-columns: repeat(auto-fit, minmax(min(50% - 4px, 12.5em), 1fr)); }", self.pc)
        self.assertIn(".chips.grid.durs { grid-template-columns: repeat(auto-fit, minmax(min(100%, 8em), 1fr)); }", self.pc)
        # no celular, as duas colunas de sempre
        self.assertIn(".pick-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }", self.css)

    def test_outra_ao_lado_do_um_ano(self):
        self.assertIn(".chips.grid.durs.sb-dur { grid-template-columns: repeat(7, minmax(0, 1fr)); }", self.pc)
        self.assertIn(".chips.grid.sb-dur > .sb-dur-other-c { grid-column: auto; }", self.pc)
        self.assertIn('<div class="chips grid durs sb-dur" data-choice-grid role="radiogroup"', self.js)

    def test_data_e_botoes_a_direita(self):
        for block in (self.css[self.css.index("@media (max-width: 680px) {"):], self.css[self.css.index("@container linha (max-width: 540px) {"):]):
            block = block[:block.index("\n}\n")]
            self.assertRegex(block, r"\.iacts\.durs \{[^}]*justify-content: flex-end; flex-wrap: wrap;")
            # A data saiu de cima dos botões (vai na linha do nome, no .duration-li); os botões embaixo, na linha 5
            self.assertIn(".ilist > li.ai-li.duration-li > .iacts { grid-column: 1 / -1; grid-row: 5; margin: 0; }", block)
            self.assertNotIn("> .iv-btn { flex: 1 0 100%", block)
            self.assertNotIn("justify-content: flex-start", block)
            self.assertNotIn(".ia-subst { margin-left: auto; }", block)

    def test_cor_da_data(self):
        self.assertIn('<span class="val ate${durTone(it) ? ` ${durTone(it)}` : ""}">', self.js)
        self.assertIn('<dd data-slot="dura-ate" class=${durTone(it) || nothing}>', self.js)
        f = self.js[self.js.index("const dateTone = "):]  # A mesma conta para o Dura até e para a validade
        f = f[:f.index("\n};\n")]
        self.assertIn('if (g === "acabou") return "at-end";', f)
        self.assertIn('if (g === "semana") return "week";', f)
        self.assertIn('? "month" : ""', f)
        self.assertIn(".iv .ate.week, .props dd.week { color: var(--ends-week); font-weight: 600; }", self.css)
        self.assertIn(".iv .ate.month, .props dd.month { color: var(--ends-month); font-weight: 600; }", self.css)
        self.assertEqual(len(re.findall(r"--ends-week: #", self.css)), 3, "no claro e nos dois escuros")
        self.assertEqual(len(re.findall(r"--ends-month: #", self.css)), 3)

    def test_anotacoes_tambem_nos_bens(self):
        self.assertIn("if (memoriaOn() && !isCons(it.room)) loadNotes(it);", self.js)
        self.assertIn('${memoriaOn() && room.kind !== "consumiveis" ? html`<div class="inews itasks imemo" data-slot="item-anotacoes">', self.js)

    def test_sem_a_frase_do_http(self):
        self.assertNotIn("imp-help", self.js + self.css)
        self.assertNotIn("Em http a câmera", self.js)


if __name__ == "__main__":
    unittest.main()

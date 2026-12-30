"""O app.js e o style.css lidos como texto.

- Os grupos são cartões, nos consumíveis, nos bens, nos cômodos e nos itens deles: o .zone com o fundo, a borda e os cantos dos cartões.
- A borda no foco: o campo com o foco fica com a
  borda na cor do app, também no clique (antes, transparente).
- Fotos e IA: o quadro da IA dentro do campo das fotos.
- O Selecionar no cômodo e o item à venda pelo CorrerIA (o tipo venda do NEW_DIALOG).
"""
import os
import re
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")

def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()

class Screen1142(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js, cls.css = helpers.screen_source(), read("style.css")

    def rule_def(self, selector):
        ms = re.findall(r"(?m)^" + re.escape(selector) + r" \{([^}]*)\}", self.css)
        self.assertTrue(ms, selector)
        return ms[-1]  # a última vale por cima das de antes

    def test_grupo_e_um_cartao(self):
        z = self.rule_def(".zone")
        for p in ("background: var(--surface)", "border: 1px solid var(--line)", "border-radius: var(--r-card)"):
            self.assertIn(p, z)
        # a regra nova vem depois da antiga (.zone { margin-top: 30px; }) e vale por cima dela
        self.assertGreater(self.css.index(".zone { margin-top: 14px"), self.css.index(".zone { margin-top: 30px"))
        self.assertIn(".zone > .ilist > li:last-child", self.css, "sem a linha do fim")

    def test_borda_na_cor_do_app_com_o_foco(self):
        self.assertIn("border-color: var(--focus)", self.rule_def(".input:focus, .select:focus, .textarea:focus"))
        self.assertNotRegex(self.css, r"\.input:focus[^{]*\{[^}]*border-color: transparent", "a borda não some no foco")

    def test_fotos_e_ia_num_campo_so(self):
        ed = self.js[self.js.index('${aiOn() ? "Fotos e IA" : "Fotos"}'):]
        field = ed[:ed.index("</div>\n")]
        self.assertIn('data-slot="photos"', field)
        self.assertIn('<div class="aibox" data-slot="ai"></div>', ed[:ed.index("</div>", ed.index('data-slot="ai"') + 30) + 6])

    def test_selecionar_no_comodo(self):
        zone_list = self.js[self.js.index("function zonesHtml(id)"):self.js.index("const roomGroupOptions")]
        for s in ('screenSel("room", all, id)', "accountRow(sel, ", 'selBar(n, plural(n, "item", "itens"), "sel-venda", "tag", "Pôr à venda")', "pick: sel.has(it.id)"):
            self.assertIn(s, zone_list)
        self.assertIn('if (base.name === "room") { const z = $("#zones"); if (z) draw(zonesHtml(base.id), z); return; }', self.js)
        self.assertIn('base.name === "room" && (base.id !== SEL_ROOM || base.conferir)', self.js, "outro cômodo (e o Conferir, 1.225.0) tira a seleção")
        self.assertIn("#zones .irow", self.js, "segurar o dedo numa linha do cômodo")

    def test_venda_pelo_correria(self):
        self.assertIn('venda: ["#/vendas", () => itemsOn() || assetsOn(), () => openSaleChoose()]', self.js)
        self.assertIn('t === "venda" ? S.items.find((i) => i.sale && !onSale.has(i.id))', self.js)

if __name__ == "__main__":
    unittest.main()

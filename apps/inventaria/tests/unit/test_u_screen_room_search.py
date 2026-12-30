"""O app.js e o style.css lidos como texto.

- o Procurar dos cômodos da barra lateral, sempre à vista.
- o Abrir tudo e o Fechar tudo dos grupos na linha da contagem.
"""
import os
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()


class Screen1136(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js, cls.css = helpers.screen_source(), read("style.css")

    def test_procurar_comodo_na_barra_lateral_sempre_a_vista(self):
        self.assertIn('${itemsOn() ? html`<label class="side-search">${ic("search", "sm")}<input type="search" id="side-search" placeholder="Procurar" aria-label="Procurar cômodo"', self.js)
        self.assertNotIn("D.rooms.length > 1 ? html`<label class=\"side-search\">", self.js)
        self.assertIn('<p class="side-empty" hidden>${SEARCH_NOTHING}</p>', self.js)
        # pelo nome, pelo código e pelos itens do cômodo, sem acento nem maiúscula (o dobra)
        self.assertIn('data-busca="${fold(`${r.name} ${r.code} ${D.items.filter((it) => it.room === r.id).map((it) => it.name).join(" ")}`)}"', self.js)
        self.assertIn('const ok = !q || hasAll(a.dataset.busca || "", q);', self.js)  # Em qualquer ordem
        # filtra sem desenhar a barra de novo (o foco fica no campo) e de novo depois de cada renderSide
        self.assertIn('if (e.target && e.target.id === "side-search") { setSIDE_Q(e.target.value); applySideFilter(); }', self.js)
        self.assertRegex(self.js, r'a\.setAttribute\("data-caminho", a\.getAttribute\("href"\)\.slice\(1\)\)\);\s*applySideFilter\(\);')
        self.assertIn(".side-search { display: flex; align-items: center; gap: 8px; margin: 0 4px 8px;", self.css)
        self.assertIn(".side-room[hidden], .side-empty[hidden] { display: none !important; }", self.css)

    def test_abrir_tudo_na_linha_da_contagem(self):
        # Saiu da linha da contagem e foi para a linha da busca
        self.assertRegex(self.js, r'</form>\s+\$\{foldGroups\("#results"\)\}\s+</div>')
        self.assertIn('<span class="ssum-n">${plural(list.length, "item", "itens")}${consumablesOnly ? "" : html` · <b>${moneyR(sum)}</b>`}</span>${pickable.length ? html`<button type="button" class="sel-go"', self.js)
        for screen in ('searchField("cons", "Procurar consumível", foldGroups(".mscreen.cons"))',
                     'searchField("vendas", `Procurar ${one}`, foldGroups(".mscreen.vendas"))'):
            self.assertIn(screen, self.js)
        self.assertNotIn('${foldGroups("#results") /*', self.js)
        self.assertIn(".ssum > .fold-all-button { flex: none; margin: -8px 4px -8px auto; }", self.css)


if __name__ == "__main__":
    unittest.main()

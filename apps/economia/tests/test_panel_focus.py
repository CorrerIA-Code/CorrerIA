"""Dois padrões da família e o Abrir tudo do Agora, conferidos no código da página (page/painel.html), no keyboard-keys.js e no select-sheet.js:

- «O contorno do foco só com o teclado»: o keyboard-keys.js
  marca o jeito da última mexida no data-focus do <html>; o CSS só desenha o contorno com o teclado, e nas linhas por dentro.
- «Passar o mouse não pinta nada»: nenhum:hover
  pinta, fora as linhas da barra lateral.
- No Agora, o Abrir tudo e o Fechar tudo dos cartões que fecham, como no InventarIA.
"""
import os
import re
import unittest

from support import read_screen

PAGE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "page")


def read(name):
    with open(os.path.join(PAGE, name), encoding="utf-8") as f:
        return f.read()


CAN = {"cursor", "text-decoration", "text-decoration-line", "text-underline-offset", "opacity"}
LATERAL = re.compile(r"^\.side-link:hover,\.side-item:hover$")


def hovers(css):
    """Cada regra com:hover: (seletor, [propriedades])."""
    for m in re.finditer(r":hover", css):
        i = m.start()
        a = max(css.rfind("}", 0, i), css.rfind("{", 0, i), css.rfind(";", 0, i), css.rfind("`", 0, i))
        b = css.find("{", i)
        c = css.find("}", b)
        sel = " ".join(css[a + 1:b].split())
        yield sel, [p.split(":")[0].strip() for p in css[b + 1:c].split(";") if ":" in p]


class Focus(unittest.TestCase):
    def test_o_teclas_marca_o_jeito_da_ultima_mexida(self):
        t = read("keyboard-keys.js")
        self.assertIn('window.addEventListener("pointerdown", () => markFocus("ponteiro"), true);', t)
        self.assertIn('if (e.key === "Tab" || (/^(Arrow|Page)|^(Home|End)$/.test(e.key) && !isWriting(active()))) markFocus("teclado");', t)

    def test_o_contorno_so_com_o_teclado(self):
        p = read_screen()
        self.assertIn(":focus-visible{outline:2px solid var(--accent-text);outline-offset:2px}", p)
        self.assertIn('html:not([data-focus="teclado"]) :focus-visible,html:not([data-focus="teclado"]) :has(> input:focus-visible){outline:none!important}', p)
        self.assertIn(".menu-row:focus-visible,.side-link:focus-visible,.side-item:focus-visible,.row:focus-visible,.hist-row:focus-visible,.item:focus-visible,.deal:focus-visible{outline-offset:-2px}", p)
        self.assertIn('html[data-focus="teclado"] .ss-opt:focus-visible{background:var(--ss-soft2)}', read("select-sheet.js"))


class Mouse(unittest.TestCase):
    def test_passar_o_mouse_nao_pinta_nada(self):
        css = read_screen()
        css = css[:css.index("</style>")]
        for name, text in (("painel.html", css), ("select-sheet.js", read("select-sheet.js"))):
            for sel, props in hovers(text):
                if "@media (hover" in sel or LATERAL.search(sel):
                    continue
                with self.subTest(arquivo=name, sel=sel):
                    self.assertEqual([x for x in props if x not in CAN], [])


class Now(unittest.TestCase):
    def test_o_abrir_tudo_dos_cartoes(self):
        p = read_screen()
        self.assertIn('<div class="fold-all-line now-fold-all"><button type="button" class="fold-all-button" data-cabecas=".panel.fold > .sec-head .fold-btn" data-escopo="#v-lista" data-min="1" hidden></button></div>', p)
        item_list = p[p.index('<section class="view" id="v-lista"'):]
        self.assertLess(item_list.index("now-fold-all"), item_list.index('id="repAgora"'), "antes dos cartões")


if __name__ == "__main__":
    unittest.main()

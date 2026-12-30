"""Dois padrões da família, lidos no styles.css, no keyboard-keys.js e no select-sheet.js:

- «O contorno do foco só com o teclado»: o keyboard-keys.js
  marca o jeito da última mexida no data-foco do <html>; o CSS só desenha o contorno com o teclado (também no foco que o
  restore_focus põe de volta depois de desenhar a tela), e nas linhas por dentro.
- «Passar o mouse não pinta nada»: nenhum:hover pinta, fora as linhas da barra lateral (o X de uma conversa só aparece, não pinta).
"""
import re
import unittest
from pathlib import Path

WWW = Path(__file__).resolve().parent.parent / "app" / "www"
read = lambda name: (WWW / name).read_text(encoding="utf-8").replace("\r\n", "\n")

CAN = {"cursor", "text-decoration", "text-decoration-line", "text-underline-offset", "opacity"}
LATERAL = re.compile(r"^(\.side-link:hover, \.side-item:hover|\.side-nova:hover|\.side-todas:hover)$")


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
        css = read("styles.css")
        self.assertIn(":focus-visible { outline: 2px solid var(--accent-text); outline-offset: 2px; }", css)
        self.assertIn('html:not([data-foco="teclado"]) :focus-visible,\nhtml:not([data-foco="teclado"]) :has(> input:focus-visible) { outline: none !important; }', css)
        self.assertRegex(css, r"\.linha:focus-visible, \.conv:focus-visible, \.conv-abrir:focus-visible, \.side-link:focus-visible[^{]*\{ outline-offset: -2px; \}")
        self.assertIn('html[data-foco="teclado"] .ss-opt:focus-visible{background:var(--ss-soft2)}', read("select-sheet.js"))


class Mouse(unittest.TestCase):
    def test_passar_o_mouse_nao_pinta_nada(self):
        for name in ("styles.css", "select-sheet.js"):
            for sel, props in hovers(read(name)):
                if "@media (hover" in sel or LATERAL.search(sel):
                    continue
                with self.subTest(arquivo=name, sel=sel):
                    self.assertEqual([p for p in props if p not in CAN], [])


if __name__ == "__main__":
    unittest.main()

"""Dois padrões da família, lidos no app.js e no styles.css:

- «Escolhas em botões»:
  a barra .seg é feita de botões com a borda, a marcada cheia na cor do app; as grades de escolhas esticam até a borda.
- «O alto das telas»: o ícone e o
  nome do app, no alto e na barra lateral, são o botão que leva ao Agora.
"""
import os
import re
import unittest

from tests.base import screen_source

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
WWW = os.path.join(ROOT, "app", "www")


def read(name):
    with open(os.path.join(WWW, name), encoding="utf-8") as f:
        return f.read()


CSS = read("styles.css")
APP = screen_source()


def rule_def(sel):
    m = re.search(r"^" + re.escape(sel) + r"\s*\{([^}]*)\}", CSS, re.M)
    assert m, sel
    return m.group(1)


class Choices(unittest.TestCase):
    def test_a_barra_sem_fundo_cinza(self):
        sec = rule_def(".seg")
        self.assertNotIn("background", sec)
        self.assertNotIn("padding", sec)
        self.assertIn("gap: 8px", sec)

    def test_cada_botao_com_borda_e_o_marcado_na_cor_do_app(self):
        # Borda de 1.5px, 500 14px, 6 px entre o ícone e o nome
        self.assertIn("border: 1.5px solid var(--line-2)", rule_def(".seg button"))
        self.assertIn("font: 500 14px/1.2 var(--font)", rule_def(".seg button"))
        self.assertIn("gap: 6px", rule_def(".seg button"))
        on = rule_def(".seg button.on")
        self.assertIn("background: var(--accent)", on)
        self.assertIn("color: var(--on-accent)", on)
        self.assertNotRegex(CSS, r"\.seg button\.on \{ background: var\(--card\)")
        self.assertNotRegex(CSS, r"\.seg button\.on \{[^}]*box-shadow")

    def test_as_coloridas_ficam_cheias_na_cor_delas(self):
        for cls, color in (("out-on", "out"), ("incoming-on", "enter"), ("contribution-on", "contribution")):
            self.assertIn(f"background: var(--{color})", rule_def(f".kind-seg button.on.{cls}"))
        self.assertIn("background: var(--third)", rule_def(".owner-seg button.on.third"))

    def test_as_grades_esticam_ate_a_borda(self):
        self.assertIn("repeat(auto-fit,", rule_def(".chips:not(.scroll)"))
        self.assertIn("background: var(--accent)", rule_def(".chips:not(.scroll) > .chip.on"))


class Brand(unittest.TestCase):
    def test_o_alto_e_a_barra_lateral_levam_ao_agora(self):
        button = ('<button type="button" class="{} brand-mark" data-a="tab" data-v="inicio" tabindex="-1" '
                 'aria-label="GerencIA: ir para o Agora" title="Agora">${{appIcon()}}Gerenc<span>IA</span></button>')
        self.assertIn(button.format("brand"), APP)
        self.assertIn(button.format("side-brand").replace("Gerenc<span>IA</span>", "${SHORT ? '' : html`Gerenc<span>IA</span>`}"), APP)  # recolhida, só o ícone
        self.assertNotIn('<span class="brand">${appIcon()}', APP)
        self.assertNotIn('<div class="side-brand">', APP)

    def test_o_inicio_e_o_agora(self):
        self.assertIn("link('inicio', 'Agora', 'clock')", APP)
        self.assertIn("button.brand-mark { text-align: left;", CSS)


if __name__ == "__main__":
    unittest.main()

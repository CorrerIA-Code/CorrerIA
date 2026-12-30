"""Dois padrões da família, lidos no app.js e no style.css:

- «Escolhas em botões»:
  a barra .seg é feita de botões com a borda, a marcada cheia na cor do app; as grades de escolhas esticam até a borda.
- «O alto das telas»: o ícone e o
  nome do app, no alto e na barra lateral, são o link do Agora.
"""
import os
import re
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "app", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()


CSS = read("style.css")
APP = helpers.screen_source()


def rule_def(sel, last=False):
    """A primeira regra com o seletor (ou a última, a que vale no fim do arquivo)."""
    ms = re.findall(r"^" + re.escape(sel) + r"\s*\{([^}]*)\}", CSS, re.M)
    assert ms, sel
    return ms[-1] if last else ms[0]


class Choices(unittest.TestCase):
    def test_a_barra_sem_fundo_cinza(self):
        sec = rule_def(".seg")
        self.assertNotIn("background", sec)
        self.assertNotIn("padding", sec)
        self.assertIn("gap: 8px", sec)

    def test_cada_botao_com_borda_e_o_marcado_na_cor_do_app(self):
        # Borda de 1.5px, 500 14px/1.2
        self.assertIn("border: 1.5px solid var(--line-2)", rule_def(".seg button"))
        self.assertIn("font: 500 14px/1.2 var(--font)", rule_def(".seg button"))
        on = rule_def('.seg button[aria-pressed="true"]')
        self.assertIn("background: var(--tag)", on)
        self.assertIn("color: var(--tag-ink)", on)
        self.assertNotIn("box-shadow", on)
        self.assertIn("color: inherit", rule_def('.seg.themes button[aria-pressed="true"] .ic'))
        self.assertIn("min-height: var(--altura)", rule_def(".seg.tipo button", last=True))

    def test_as_grades_esticam_ate_a_borda(self):
        self.assertIn("repeat(auto-fit,", rule_def(".chips.grid"))


class Brand(unittest.TestCase):
    def test_o_alto_e_a_barra_lateral_levam_ao_agora(self):
        self.assertIn('<a class="brand-word" href="#/" tabindex="-1" aria-label="InventarIA: ir para o Agora" title="Agora">${APP_ICON}Inventar<span>IA</span></a>', APP)
        self.assertIn('<a class="brand" href="#/" tabindex="-1" aria-label="InventarIA: ir para o Agora" title="Agora">', APP)
        self.assertNotIn('<span class="brand-word">', APP)
        self.assertIn("a.brand-word { text-decoration: none;", CSS)


if __name__ == "__main__":
    unittest.main()

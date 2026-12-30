"""Dois padrões da família, lidos no código da página (page/painel.html):

- «Escolhas em botões»:
  a barra .seg é feita de botões com a borda, a marcada cheia na cor do app; as grades de escolhas esticam até a borda.
- «O alto das telas»: o ícone e o
  nome do app, no alto e na barra lateral, são o botão que leva ao Agora.
"""
import re
import unittest

from support import read_screen

P = read_screen()


def rule_def(sel):
    """A primeira regra com exatamente este seletor, no começo de uma linha ou logo depois de outra regra."""
    m = re.search(r"(?:^|(?<=\}))" + re.escape(sel) + r"\{([^{}]*)\}", P, re.M)
    assert m, sel
    return m.group(1)


class Choices(unittest.TestCase):
    def test_a_barra_sem_fundo_cinza(self):
        sec = rule_def(".seg")
        self.assertNotIn("background", sec)
        self.assertNotIn("padding", sec)
        self.assertIn("gap:8px", sec)

    def test_cada_botao_com_borda_e_o_marcado_na_cor_do_app(self):
        # A borda à vista, como nas escolhas do CorrerIA (a linha mais forte, 81%). A borda de 1.5 px, 500 14px na cor secundária, e o marcado em 600
        for sel in (".seg button", ".pick"):
            r = rule_def(sel)
            self.assertIn("border:1.5px solid color-mix(in srgb,var(--surface) 81%,var(--ink))", r, sel)
            self.assertIn("font-weight:500", r, sel)
            self.assertIn("color:var(--ink-2)", r, sel)
        self.assertIn("font-size:14px", rule_def(".pick"))
        for sel in ('.seg button[aria-pressed="true"]', '.seg.theme-list button[aria-checked="true"]', '.pick[aria-pressed="true"]'):
            self.assertIn("font-weight:600", rule_def(sel), sel)
        self.assertNotIn('.pick[aria-pressed="true"] span::before', P, "a marcada sem o ✓ escrito")
        for sel in ('.seg button[aria-pressed="true"]', '.seg.theme-list button[aria-checked="true"]', '.pick[aria-pressed="true"]'):
            r = rule_def(sel)
            self.assertIn("background:var(--accent)", r, sel)
            self.assertIn("color:var(--on-accent)", r, sel)
            self.assertNotIn("box-shadow", r, sel)
        self.assertNotIn('.seg.vis-list button[aria-pressed="true"]{background:var(--surface)', P)
        self.assertNotIn('.seg.theme-list button[aria-checked="true"]{background:color-mix', P)

    def test_as_grades_esticam_ate_a_borda(self):
        self.assertIn("repeat(auto-fit,", rule_def(".picks"))
        # A fileira de botões de loja (.filters) virou a caixa de seleção #filters na 1.36.0; as regras mortas saíram
        self.assertNotIn(".filters", P)


class Brand(unittest.TestCase):
    def test_o_alto_e_a_barra_lateral_levam_ao_agora(self):
        attrs = 'tabindex="-1" aria-label="EconomIA: ir para o Agora" title="Agora"'
        self.assertEqual(P.count('<button type="button" class="brand brand-mark" data-acao="agora" ' + attrs + '>'), 2, "no alto da página e no nome desenhado de novo (o #hello)")
        self.assertIn('<div class="side-upper"><button type="button" class="side-brand brand-mark" data-lado="lista" ' + attrs + ">", P)
        self.assertIn("else if (a === 'agora'){ goTo('lista');", P)
        self.assertNotIn('<span class="brand">', P)
        self.assertNotIn('<div class="side-brand">', P)

    def test_o_botao_nao_muda_o_desenho(self):
        # Só na marca (.brand e .side-brand), para não tirar a borda do .store-btn.brand-mark (Entrega aqui)
        r = rule_def("button.brand.brand-mark,button.side-brand.brand-mark")
        self.assertIn("background:none", r)
        self.assertIn("border:0", r)
        self.assertNotIn("font", r)
        self.assertNotIn("button.marca{", P)


if __name__ == "__main__":
    unittest.main()

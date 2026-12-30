"""Dois padrões da família, lidos na web/ e no styles.css:

- «Escolhas em botões»:
  as barras de escolhas (.seg, .mode, .theme-list) são feitas de botões com a borda, a marcada cheia na cor do app.
- «O alto das telas»: o ícone e o
  nome do app, no alto e na barra lateral, são o botão que leva ao Agora.
"""
import os
import re
import unittest

from tests.support import fonte_da_tela

WWW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "www")


def read(name):
    with open(os.path.join(WWW, name), encoding="utf-8") as f:
        return f.read()


CSS = read("styles.css")
APP = fonte_da_tela()


def rule_def(sel):
    m = re.search(r"^" + re.escape(sel) + r"\s*\{([^}]*)\}", CSS, re.M)
    assert m, sel
    return m.group(1)


class Choices(unittest.TestCase):
    def test_as_barras_sem_fundo_cinza(self):
        for sel in (".seg", ".mode", ".theme-list"):
            r = rule_def(sel)
            self.assertNotIn("background", r, sel)
            self.assertNotIn("padding", r, sel)

    def test_cada_botao_com_borda_e_o_marcado_na_cor_do_app(self):
        for sel in (".seg", ".mode", ".theme-list"):
            self.assertIn("border: 1.5px solid var(--line-2)", rule_def(sel + " button"), sel)
            on = rule_def(sel + " button.on")
            self.assertIn("background: var(--accent)", on, sel)
            self.assertIn("color: var(--on-accent)", on, sel)
            self.assertNotIn("box-shadow", on, sel)
            self.assertNotIn(':root[data-theme="dark"] ' + sel + " button.on", CSS)
        self.assertIn("color: inherit", rule_def(".theme-list button.on .ic"))

    def test_as_pessoas_duas_por_linha(self):
        self.assertIn("repeat(2, minmax(0, 1fr))", rule_def(".choices"))


class IconTests(unittest.TestCase):
    def test_nenhum_css_esconde_o_icone_de_um_botao(self):
        """Quem decide, medindo, é só o no-clipping.js. Só as abas das Configurações podem."""
        some = []
        for sels, body in re.findall(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)):
            if not re.search(r"display:\s*none", body):
                continue
            for s in re.split(r",(?![^()]*\))", sels):
                end = re.split(r"[\s>+~]+(?![^()]*\))", s.strip())[-1]  # o que a regra esconde: o último pedaço do seletor
                if re.match(r"svg\b", end) or re.search(r"\.(ic|[\w-]*-ic|ic-[\w-]+)(?![\w-])", re.sub(r":(not|has|is|where)\([^()]*\)", "", end)):
                    some.append(s.strip())
        self.assertEqual(some, [".tab-row-wrap.cfg .tab-row .ic-s"])


class Brand(unittest.TestCase):
    def test_o_alto_e_a_barra_lateral_levam_ao_agora(self):
        # A classe é go-start (a .brand-mark é a marca redonda do Selecionar)
        button = ('<button type="button" class="{} go-start" data-a="ir" data-v="agora" tabindex="-1" '
                 'aria-label="OdisseIA: ir para o Agora" title="Agora">${{APP_ICON}}Odisse<span>IA</span></button>')
        self.assertIn(button.format("brand"), APP)
        self.assertIn(button.format("side-brand").replace("Odisse<span>IA</span>", "${SHORT ? '' : html`Odisse<span>IA</span>`}"), APP)  # recolhida, só o ícone
        self.assertNotIn('<span class="brand">', APP)
        self.assertNotIn('<div class="side-brand">', APP)
        self.assertIn("ir: el => goTo(el.dataset.v),", APP)
        self.assertIn("tela: 'agora'", APP)

    def test_o_botao_nao_muda_o_desenho(self):
        r = rule_def("button.go-start")
        self.assertNotIn("font", r)
        self.assertIn("display: block; width: 100%", rule_def("button.side-brand.go-start"))


if __name__ == "__main__":
    unittest.main()

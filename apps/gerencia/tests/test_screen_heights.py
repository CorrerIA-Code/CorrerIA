"""Tela: uma altura só, a mesma em todos os apps da família (50 px), num Chromium de verdade, sem servidor (a prévia).
Botões, campos, caixas de seleção, botões de escolha (as abas de Configurações, o Tema, Toda semana/Todo mês...) e as
escolhas em botões: nas quatro abas de Configurações, nas telas de Mais e nos formulários, no celular e no computador.
Ficam de fora os botões só com ícone, os quadrinhos da IA, as linhas das listas, os interruptores e as cores.
Dados inventados (Ana, Beto, Banco Azul)."""
import unittest

from tests.screen_base import Screen, base, BANKS
from tests.test_screen_dates import INV

HEIGHT = 50
CONTROL_LIST = ".btn, .chip, .inp, select, .prefix, .seg, .more-tab-row, .who-p"
# Uma escolha em botões em duas linhas (no celular, quando não cabe numa com 14 px) conta cada botão: 50 px cada linha
MEASURE_IT = """(sel) => [...document.querySelectorAll(sel)].filter(e => e.offsetParent && e.getBoundingClientRect().width > 4 && (e.textContent.trim() || e.matches('input, select, .prefix')))
  .flatMap(e => { const bs = e.matches('.seg') ? [...e.children].filter(b => b.offsetParent) : [];
    const duas = new Set(bs.map(b => Math.round(b.getBoundingClientRect().top))).size > 1;
    return (duas ? bs : [e]).map(x => [x.offsetHeight, (x.className || x.tagName) + ' ' + x.textContent.replace(/\\s+/g, ' ').trim().slice(0, 30)]); })"""


class TestHeights(Screen):
    maxDiff = None
    def outside(self, where, inside="body", empty=False):
        """Os controles visíveis (de dentro de `dentro`) que não têm a altura da família."""
        self.pg.evaluate("() => window.semCorte && window.semCorte.conferir(document)")  # Depois de o no-clipping.js resolver o que não cabe
        hs = self.pg.evaluate(MEASURE_IT, ", ".join(f"{inside} {c.strip()}" for c in CONTROL_LIST.split(",")))
        self.assertTrue(hs or empty, f"{where}: achou os controles")
        return [x for x in hs if x[0] != HEIGHT]

    def check(self, where, inside="body", empty=False):
        self.assertEqual(self.outside(where, inside, empty), [], f"{where}: tudo com {HEIGHT} px")

    def every_one(self):
        d = base(bancos=BANKS, investimentos=[INV])
        for tab_name in ("integracoes", "dados", "aparencia", "opcoes"):
            self.open_(d, ui={"tab": "mais", "maisTela": "config", "maisAba": tab_name})
            self.check(f"Configurações › {tab_name}", "#app")
        for screen in ("bancos", "invest", "caixa", "beneficios"):
            self.open_(d, ui={"tab": "mais", "maisTela": screen})
            # No Bancos com bancos, só as linhas (os bancos sugeridos foram para o Novo banco, conferido abaixo)
            self.check(f"Mais › {screen}", "#app", empty=screen == "bancos")
        for tab in ("inicio", "caixa", "investimentos"):
            self.open_(d, ui={"tab": tab})
            self.check(tab, "#app", empty=True)
        for open_, where in (("T.openEntry(null, { tipo: 'despesa' })", "Nova despesa"), ("T.openInvestment(null)", "Novo investimento"),
                            ("T.openInvestment('i-cdb')", "Editar investimento"), ("T.openBank('b-azul')", "Editar banco"), ("T.openBank(null)", "Novo banco"),
                            ("T.openBenefit(null)", "Novo benefício"), ("(T.openGoal(null), T.FMETA.tipo = 'gasto', T.renderSheet())", "Nova oportunidade"),
                            ("T.openNewChoice()", "Adicionar")):
            self.open_(d)
            self.js(f"({open_}, true)")
            self.wait()
            self.check(where, "#sheets", empty=where == "Adicionar")
        self.click('#sheets .op[data-a="ia"]')
        self.check("Ler com IA", "#sheets")

    def dimension(self, w, h):
        self.pg.set_viewport_size({"width": w, "height": h})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))

    def test_celular(self):
        self.every_one()

    def test_celular_estreito(self):
        self.dimension(320, 700)
        self.every_one()

    def test_computador(self):
        self.dimension(1280, 860)
        self.every_one()


# "Igualar nos 8": o cartão com 20 px de canto; o botão, a escolha e o campo com 12; a chave de ligar 50×30, com a bolinha branca de 24
CORNERS = """() => { const um = (s) => document.querySelector(s), r = (s) => um(s) && getComputedStyle(um(s)).borderTopLeftRadius;
  const sw = um('#app .sw'), b = sw && getComputedStyle(sw, '::after');
  return [r('#app .card'), r('#app .btn'), r('#app .seg button'), r('#sheets input.inp, #sheets select'),
    sw && [sw.offsetWidth, sw.offsetHeight, b.width, b.height, b.top, b.left, b.backgroundColor]]; }"""


class TestCorners(Screen):
    def test_cantos_e_chave_iguais_nos_8(self):
        d = base(bancos=BANKS, investimentos=[INV])
        self.addCleanup(lambda: self.pg.emulate_media(color_scheme="light"))
        for theme_name in ("light", "dark"):
            self.pg.emulate_media(color_scheme=theme_name)
            seen_items = [set(), set(), set(), set()]
            keys = []
            for tab in ("dados", "aparencia", "opcoes"):
                self.open_(d, ui={"tab": "mais", "maisTela": "config", "maisAba": tab})
                *corners, key = self.js(f"({CORNERS})()")
                for i, v in enumerate(corners):
                    seen_items[i].add(v)
                if key:
                    keys.append(key)
            self.open_(d)
            self.js("(T.openBank(null), true)")
            self.wait()
            seen_items[3].add(self.js(f"({CORNERS})()")[3])
            self.assertEqual([v - {None} for v in seen_items], [{"20px"}, {"12px"}, {"12px"}, {"12px"}], f"{theme_name}: cartão, botão, escolha e campo")
            self.assertTrue(keys, f"{theme_name}: achou a chave")
            for c in keys:
                self.assertEqual(c, [50, 30, "24px", "24px", "3px", "3px", "rgb(255, 255, 255)"], f"{theme_name}: a chave")


class TestKeyboard(Screen):
    """O teclado do celular não deixa a página em volta do app (a do Home Assistant) rolada (o mesmo código dos outros apps, onde o teste roda com o
    app dentro de um quadro; aqui a tela abre do arquivo, sem quadro da mesma origem)."""

    def test_a_guarda_do_teclado_esta_ligada_e_nao_mexe_na_pagina_do_app(self):
        self.open_()
        self.assertTrue(self.pg.evaluate("window.__tecladoCalmo === true"))
        r = self.pg.evaluate("""() => { let rolou = 0; const de = window.scrollTo; window.scrollTo = () => { rolou++; };
          const i = document.createElement('textarea'); document.body.appendChild(i);
          i.dispatchEvent(new FocusEvent('focusin', { bubbles: true })); window.scrollTo = de; i.remove(); return rolou; }""")
        self.assertEqual(r, 0, "sem página em volta, nada rola")


if __name__ == "__main__":
    unittest.main()

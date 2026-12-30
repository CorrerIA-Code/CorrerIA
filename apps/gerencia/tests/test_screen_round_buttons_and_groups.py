"""O Todos e o Os que faltam na largura toda do cartão, o Usei e o Descartar redondos (só o ícone) e os grupos do Caixa como cartões do app."""
import unittest

from tests.screen_base import Screen, base, BANKS, sync_playwright
from tests.test_screen_benefits import BenScreen, VIP, CREDIT, INSURANCE
from tests.test_screen_charts import ENTRY_LIST
from tests.test_screen_invest import INVS

# a caixa de conteúdo de um cartão (sem a borda e o respiro): [esquerda, direita]
CONTENT = """(sel) => { const c = document.querySelector(sel), s = getComputedStyle(c), r = c.getBoundingClientRect();
  const e = r.left + parseFloat(s.borderLeftWidth) + parseFloat(s.paddingLeft); return [e, e + c.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight)]; }"""
CASH = """(sel) => [...document.querySelectorAll(sel)].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom, r.width, r.height]; })"""
STYLE = """(sel) => { const s = getComputedStyle(document.querySelector(sel));
  return [s.backgroundColor, s.borderTopWidth, s.borderTopStyle, s.borderTopColor, s.borderLeftWidth, s.borderRadius]; }"""


def width(t, w):
    t.pg.set_viewport_size({"width": w, "height": 900})
    t.pg.wait_for_timeout(200)


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestAllFullWidth(BenScreen):
    def test_os_dois_botoes_de_uma_borda_a_outra(self):
        self.open_asset([VIP, CREDIT, INSURANCE])
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": 390, "height": 844}))
        for w in (390, 1280):
            width(self, w)
            for c in ("#ben-cartoes", "#beneficios", "#metas"):
                e, d = self.pg.evaluate(CONTENT, c)
                b = self.pg.evaluate(CASH, f"{c} .benefit-batch > .btns-2 .btn")
                self.assertEqual(len(b), 2, (w, c))
                self.assertAlmostEqual(b[0][0], e, delta=1, msg=f"{w} {c}: o Todos na borda esquerda do conteúdo")
                self.assertAlmostEqual(b[1][1], d, delta=1, msg=f"{w} {c}: o Os que faltam na borda direita")
                self.assertAlmostEqual(b[0][4], b[1][4], delta=1, msg=f"{w} {c}: do mesmo tamanho")
                self.assertEqual(b[0][2], b[1][2], f"{w} {c}: lado a lado")
                # Sem o texto de cima
                self.assertEqual(self.pg.locator(f"{c} .benefit-batch > .help-text").count(), 0, (w, c))
                # os dois de contorno, na cor normal
                self.assertEqual(self.js(f"[...document.querySelectorAll('{c} .benefit-batch > .btns-2 .btn')].map(b => [getComputedStyle(b).backgroundColor, getComputedStyle(b).color]).map(String).filter((v, i, a) => a.indexOf(v) === i).length"), 1)


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestRoundButtons(BenScreen):
    def round_one(self, sel, name, size=40):
        r = self.js(f"""(() => {{ const b = document.querySelector('{sel}'), s = getComputedStyle(b), x = b.getBoundingClientRect(), i = b.querySelector('svg').getBoundingClientRect();
          return [Math.round(x.width), Math.round(x.height), s.borderRadius, s.borderTopStyle, b.innerText.trim(), b.getAttribute('aria-label'), b.getAttribute('title'),
            getComputedStyle(b.querySelector('.bt-t')).display, Math.round(i.width)]; }})()""")
        self.assertEqual(r, [size, size, "999px", "solid", "", name, name, "none", 18], sel)

    def test_usei_e_descartar_so_com_o_icone(self):
        self.open_asset([VIP, CREDIT])
        # o texto de cima diz o que a tela mostra: o ✓, não o nome que saiu do botão
        self.assertIn("Toque no ✓ para descontar.", self.text("#beneficios"))
        self.assertIn("Toque no ✓ para descontar.", self.text("#ben-cartoes"))
        self.round_one('#beneficios [data-a="ben-usar"][data-id="bn-cred"]', "Usei")
        self.round_one('[data-a="ben-usar"][data-id="bn-vip"]', "Usei 1")
        self.assertEqual(self.js("document.querySelector('[data-a=\"ben-usar\"][data-id=\"bn-cred\"] svg path').getAttribute('d')").startswith("M20 6"), True, "o check")
        # à direita da linha, como antes
        for b in ("bn-cred", "bn-vip"):
            r = self.js(f"""(() => {{ const b = document.querySelector('[data-a="ben-usar"][data-id="{b}"]'), l = b.closest('.benefit-row');
              return [b.getBoundingClientRect().right, l.getBoundingClientRect().right]; }})()""")
            self.assertAlmostEqual(r[0], r[1], delta=1, msg=b)
        # o Descartar do Para conferir
        self.addCleanup(lambda: self.js("(Object.defineProperty(T.S, 'loteBen', { value: null, writable: true, configurable: true, enumerable: true }), true)"))
        # a leitura do servidor pode chegar a qualquer momento e pôr a lista vazia: até o fim do teste, vale esta
        self.js("""(() => { const mine = { achados: { 'conta:k-beto': { beneficios: [{ nome: 'Sala VIP' }] } } };
          Object.defineProperty(T.S, 'loteBen', { get: () => mine, set() {}, configurable: true, enumerable: true }); T.render(); return true; })()""")
        self.pg.wait_for_selector('#ben-cartoes .finding-row [data-a="achado-tirar"]')
        self.round_one('#ben-cartoes .finding-row [data-a="achado-tirar"]', "Descartar")
        self.assertFalse(self.js("document.querySelector('#ben-cartoes [data-a=\"achado-tirar\"] svg path').getAttribute('d')").startswith("M20 6"), "o X, não o check")
        r = self.js("""(() => { const b = document.querySelector('#ben-cartoes [data-a="achado-tirar"]'), l = b.closest('.benefit-row');
          return [b.getBoundingClientRect().right, l.getBoundingClientRect().right]; })()""")
        self.assertAlmostEqual(r[0], r[1], delta=1, msg="à direita")
        # no celular estreito, 36 px (o InventarIA)
        self.pg.set_viewport_size({"width": 320, "height": 800})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": 390, "height": 844}))
        self.pg.wait_for_timeout(200)
        self.js("(T.S.loteBen = { achados: { 'conta:k-beto': { beneficios: [{ nome: 'Sala VIP' }] } } }, T.render(), true)")
        self.round_one('#ben-cartoes [data-a="achado-tirar"]', "Descartar", 36)
        self.round_one('[data-a="ben-usar"][data-id="bn-cred"]', "Usei", 36)
        self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"))
        # o Resgatei das Milhas continua com o nome
        self.assertEqual(self.account(".benefit-use:not(.round)"), 0)


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestCashGroups(Screen):
    def test_cada_grupo_e_um_cartao(self):
        self.open_(base(bancos=BANKS, lancamentos=ENTRY_LIST), ui={"tab": "caixa", "descAberto": None})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": 390, "height": 844}))
        for w in (390, 1280):
            width(self, w)
            self.assertEqual(self.account("#app .cash-group"), 2, w)
            card = self.pg.evaluate(STYLE, "#app .card.upper-list")
            self.assertEqual(card[1:4], ["1px", "solid", self.pg.evaluate(STYLE, "#app .card.upper-list")[3]])
            for g in ("#app .cash-group:first-of-type", "#app .cash-group:nth-of-type(2)"):
                self.assertEqual(self.pg.evaluate(STYLE, g), card, f"{w}: o fundo, a borda e os cantos de um cartão")
            a, b = self.pg.evaluate(CASH, "#app .cash-group")
            self.assertAlmostEqual(b[2] - a[3], 18, delta=1, msg=f"{w}: 18 px entre os grupos")
            c = self.pg.evaluate(CASH, "#app .card.upper-list")[0]
            self.assertAlmostEqual(a[0], c[0], delta=1, msg="na mesma largura dos outros cartões")
            self.assertAlmostEqual(a[1], c[1], delta=1)
            # dentro, as linhas sem o quadrinho de cada uma, com o respiro do cartão
            self.assertEqual(self.js("[...document.querySelectorAll('#app .cash-group .entry')].map(l => getComputedStyle(l).borderLeftWidth + ' ' + getComputedStyle(l).borderTopLeftRadius).filter((v, i, x) => x.indexOf(v) === i)"), ["0px 0px"], w)
            h, l = self.pg.evaluate(CASH, "#app .cash-group:first-of-type > .cash-group-h")[0], self.pg.evaluate(CASH, "#app .cash-group:first-of-type .entry")[0]
            self.assertGreater(h[0], a[0] + 10, "o título por dentro do cartão")
            self.assertGreater(l[0], a[0] + 10, "as linhas por dentro do cartão")
            self.assertLess(l[1], a[1] - 10)
            self.assertLess(b[3] - self.pg.evaluate(CASH, "#app .cash-group:nth-of-type(2) .entry")[-1][3], 20, "o respiro embaixo")
        # fechado, só o título, com o mesmo respiro em cima e embaixo
        self.click("#app .cash-group:first-of-type > .cash-group-h")
        g, h = self.pg.evaluate(CASH, "#app .cash-group:first-of-type")[0], self.pg.evaluate(CASH, "#app .cash-group:first-of-type > .cash-group-h")[0]
        self.assertAlmostEqual(h[2] - g[2], g[3] - h[3], delta=1)
        self.click("#app .cash-group:first-of-type > .cash-group-h")

    def test_os_grupos_da_carteira_ficam_dentro_do_cartao_dela(self):
        self.open_(base(bancos=BANKS, investimentos=INVS), ui={"tab": "investimentos"})
        self.assertEqual(self.pg.evaluate(STYLE, "#inv-carteira .invest-group")[1], "0px", "sem cartão dentro do cartão")


if __name__ == "__main__":
    unittest.main()

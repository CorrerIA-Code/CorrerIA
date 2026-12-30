"""Com 1000 px ou mais, os grupos da Carteira lado a lado (o aberto com os investimentos numa coluna; um grupo só, na largura toda) e as linhas de
cada grupo do Caixa em duas colunas. No celular, nada muda. Dados inventados (Ana, Beto, Carla, Banco Azul, Banco Verde)."""
import unittest

from tests.screen_base import Screen, base, BANKS, sync_playwright
from tests.test_screen_charts import ENTRY_LIST
from tests.test_screen_invest import INVS

MAILBOXES = """(sel) => [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length).map(e => {
  const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.width)]; })"""


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestTwoColumns1174(Screen):
    WIDTH, HEIGHT = 1280, 900

    def speakers(self, sel):
        return self.pg.evaluate(MAILBOXES, sel)

    def phone(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        self.wait()

    def test_carteira_os_grupos_lado_a_lado(self):
        self.open_(base(bancos=BANKS, investimentos=INVS), ui={"tab": "investimentos"})
        g = self.speakers("#inv-carteira .inv-grupo")
        self.assertEqual(len(g), 3, "por banco: Banco Azul, Banco Verde e Sem banco")
        self.assertEqual(g[0][1], g[1][1], "os dois primeiros na mesma linha")
        self.assertLess(g[0][0] + g[0][2], g[1][0], "lado a lado")
        self.assertEqual((g[2][0], g[2][2]), (g[0][0], g[0][2]), "o terceiro embaixo do primeiro, da mesma largura")
        self.assertGreater(g[2][1], g[0][1])
        # aberto, os investimentos do grupo numa coluna (a largura do grupo)
        its = self.speakers("#inv-carteira .inv-grupo:first-child .inv-lista > *")
        self.assertGreater(len(its), 1)
        self.assertEqual({x for x, _, _ in its}, {g[0][0]}, "numa coluna")
        # fechado, só o título; o do lado não muda de lugar
        self.click('#inv-carteira .inv-grupo:first-child > .cx-grupo-h')
        g2 = self.speakers("#inv-carteira .inv-grupo")
        # medido em relação ao primeiro: fechado, a página fica mais curta e a rolagem sobe junto
        self.assertEqual((g2[1][0], g2[1][1] - g2[0][1]), (g[1][0], g[1][1] - g[0][1]), "o do lado, na mesma linha do primeiro")
        self.click('#inv-carteira .inv-grupo:first-child > .cx-grupo-h')
        # um grupo só (Nenhum): na largura toda, os investimentos em duas colunas, como antes
        self.click('#app [data-a="inv-agrupar"][data-v="nenhum"]')
        one = self.speakers("#inv-carteira .inv-grupo")
        self.assertEqual(len(one), 1)
        self.assertGreater(one[0][2], g[0][2] * 1.8, "na largura toda")
        self.assertEqual(len({x for x, _, _ in self.speakers("#inv-carteira .inv-lista > *")}), 2, "em duas colunas")
        self.click('#app [data-a="inv-agrupar"][data-v="banco"]')
        self.phone()
        self.assertEqual(len({(x, w) for x, _, w in self.speakers("#inv-carteira .inv-grupo")}), 1, "no celular, um embaixo do outro")

    def test_caixa_as_linhas_de_cada_grupo_em_duas_colunas(self):
        self.open_(base(bancos=BANKS, lancamentos=ENTRY_LIST), ui={"tab": "caixa", "descAberto": None})
        # novembro, por data: o dia 1 com o Restaurante e o Mercado; o dia 5 com o Salário
        days = self.js("[...document.querySelectorAll('#app .cx-grupo')].map(g => g.querySelectorAll('.cx-it').length)")
        self.assertEqual(days, [2, 1])
        one = self.speakers("#app .cx-grupo:first-of-type .cx-it")
        self.assertEqual(one[0][1], one[1][1], "as duas linhas do dia 1 lado a lado")
        self.assertLess(one[0][0], one[1][0])
        self.assertLessEqual(abs(one[0][2] - one[1][2]), 1, "da mesma largura")
        self.assertEqual(self.js("getComputedStyle(document.querySelector('#app .cx-grupo:first-of-type .cx-it')).boxShadow") != "none", True,
                         "a linha fina em pé entre as duas colunas")
        five = self.speakers("#app .cx-grupo:nth-of-type(2) .cx-it")
        self.assertEqual(five[0][0], one[0][0], "o sozinho na esquerda")
        self.assertEqual(self.js("getComputedStyle(document.querySelector('#app .cx-grupo:nth-of-type(2) .cx-it')).boxShadow"), "none", "sem a linha em pé")
        # cada linha continua abrindo o lançamento
        self.click('#app .cx-grupo:first-of-type .cx-it:nth-child(2) .lanc')
        self.assertIsNotNone(self.sheet())
        self.js("(T.closeSheet(true), true)")
        self.phone()
        self.assertEqual(len({x for x, _, _ in self.speakers("#app .cx-grupo .lanc")}), 1, "no celular, uma coluna")
        self.assertEqual(self.js("getComputedStyle(document.querySelector('#app .cx-it')).display"), "contents", "no celular, como antes")


if __name__ == "__main__":
    unittest.main()

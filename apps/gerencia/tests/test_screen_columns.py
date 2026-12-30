"""Com 1000 px ou mais, os cartões do Bancos, dos Fixos e dos Benefícios em linhas de dois (os dois de uma linha com a altura do maior, um fechado só
com o título, o sozinho na largura toda); no sozinho, as linhas e os grupos em duas colunas, com a linha fina em pé entre elas. No celular, nada
muda. Dados inventados (Ana, Beto, Banco Azul, Banco Coral, Plano Sol)."""
import unittest

from tests.screen_base import base, BANKS, sync_playwright
from tests.test_screen_more import MoreScreen

MORE = lambda screen: {"tab": "mais", "maisTela": screen}  # noqa: E731
BANKS5 = BANKS + [{"id": "b-sol", "nome": "Banco Sol", "cor": "#F5B041", "contas": []},
                    {"id": "b-coral", "nome": "Banco Coral", "cor": "#FF7F6E", "contas": []},
                    {"id": "b-lua", "nome": "Banco Lua", "cor": "#B39DDB", "contas": []}]


def recurring(i, kind, name, value, day, **more):
    return dict({"id": i, "tipo": kind, "descricao": name, "valor": value, "dia": day, "inicio": "2026-01"}, **more)


RECEIPTS = [recurring("r-sal", "receita", "Salário da Ana", 5000, 5), recurring("r-sala", "receita", "Aluguel da sala", 800, 10)]
EXPENSES = [recurring("r-luz", "despesa", "Luz", 200, 3), recurring("r-net", "despesa", "Internet Lua", 120, 15), recurring("r-sol", "despesa", "Plano Sol", 90, 20)]
YEARLY_ONES = [recurring("r-ipva", "despesa", "Imposto do carro azul", 1200, 10, freq="anual", inicio="2026-03"),
          recurring("r-seg", "despesa", "Seguro da casa", 600, 12, freq="anual", inicio="2026-06")]


def ben(i, name, origin):
    return {"id": i, "nome": name, "origem": origin, "tipo": "vantagem", "renova": "nunca", "desde": "2026-01-01"}


BENEFITS = [ben("bn-vip", "Sala VIP", "conta:k-ana"), ben("bn-cred", "Créditos de uso", "fixo:r-sol"),
              ben("bn-cash", "Cashback Sol", "fixo:r-sol"), ben("bn-verde", "Cashback Verde", "conta:k-verde")]

MAILBOXES = """(sel) => [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length).map(e => {
  const r = e.getBoundingClientRect();
  return { id: e.id, x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height),
           linha: getComputedStyle(e).boxShadow !== 'none' };
})"""
# Os dois cartões medidos de uma vez, depois de a linha parar de crescer (o que chega depois aumenta a linha; medidos um de cada vez, saía 697 num e
# 709 no outro)
TWO = """([a, b]) => [a, b].map(s => { const r = document.querySelector(s).getBoundingClientRect();
  return { x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height) }; })"""
TOGETHER = f"(par) => {{ const [a, b] = ({TWO})(par); return a.y === b.y && a.h === b.h; }}"


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestTwoColumns(MoreScreen):
    WIDTH, HEIGHT = 1200, 900

    def speakers(self, sel):
        return self.pg.evaluate(MAILBOXES, sel)

    def dashboard(self):
        return self.speakers("#app .mais-painel")[0]

    def on_phone(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        self.wait()

    def side_by_side(self, a, b):
        """Os dois cartões numa linha: começam e terminam juntos, cada um com metade da largura."""
        try:
            self.pg.wait_for_function(TOGETHER, arg=[a, b], timeout=3000)
        except Exception:  # noqa: BLE001 - não ficaram juntos: o assert de baixo mostra a diferença
            pass
        ca, cb = self.pg.evaluate(TWO, [a, b])
        p = self.dashboard()
        self.assertEqual((ca["y"], ca["h"]), (cb["y"], cb["h"]), f"{a} e {b} começam e terminam juntos")
        self.assertLess(ca["x"] + ca["w"], cb["x"] + 1, f"{a} à esquerda de {b}")
        self.assertLess(ca["w"], p["w"] / 2 + 1)
        return ca, cb

    def full_width(self, sel):
        c, p = self.speakers(sel)[0], self.dashboard()
        self.assertEqual((c["x"], c["w"]), (p["x"], p["w"]), f"{sel} sozinho, na largura toda")
        return c

    def columns(self, sel):
        """As posições (x) de cada linha, na ordem."""
        return [c["x"] for c in self.speakers(sel)]

    def test_bancos_em_duas_colunas(self):
        self.open_(base(bancos=BANKS5), ui=MORE("bancos"))
        self.full_width("#bancos")
        xs = self.columns("#bancos > .banco-row")
        e, d = min(xs), max(xs)
        self.assertGreater(d, e)
        self.assertEqual(xs, [e, d, e, d, e], "um ao lado do outro, na ordem de sempre")
        self.assertEqual([c["linha"] for c in self.speakers("#bancos > .banco-row")], [True, False, True, False, False],
                         "a linha fina em pé à direita da coluna da esquerda; o último, sozinho na linha, sem ela")
        # a busca que deixa um só: uma coluna, sem a linha em pé
        self.fill_in('#app input[data-busca="mais-bancos"]', "coral")
        self.assertEqual([(c["x"], c["linha"]) for c in self.speakers("#bancos > .banco-row")], [(e, False)])
        self.fill_in('#app input[data-busca="mais-bancos"]', "banco")
        self.assertEqual(self.columns("#bancos > .banco-row"), [e, d, e, d, e])
        self.fill_in('#app input[data-busca="mais-bancos"]', "")
        self.on_phone()
        self.assertEqual(len(set(self.columns("#bancos > .banco-row"))), 1, "no celular, uma coluna")
        self.assertFalse(any(c["linha"] for c in self.speakers("#bancos > .banco-row")))

    def test_fixos_cada_cartao_na_sua_linha(self):
        """Os Recebimentos, os Gastos e o Uma vez por ano, um embaixo do outro na largura toda, cada um com as linhas em duas colunas."""
        self.open_(base(bancos=BANKS, recorrencias=RECEIPTS + EXPENSES + YEARLY_ONES), ui=MORE("caixa"))
        cs = [self.full_width(s) for s in ("#fixos-rec", "#fixos", "#fixos-ano")]
        self.assertTrue(cs[0]["y"] < cs[1]["y"] < cs[2]["y"], "um embaixo do outro")
        for s in ("#fixos-rec", "#fixos", "#fixos-ano"):
            self.assertEqual(len(set(self.columns(f"{s} > .banco-row"))), 2, f"{s}: as linhas em duas colunas")
        xs = self.columns("#fixos > .banco-row")
        self.assertEqual(xs, [min(xs), max(xs), min(xs)], "da esquerda para a direita, linha a linha")
        # fechado: só o título
        top_edge = self.speakers("#fixos")[0]["h"]
        self.click("#fixos-rec > .mais-head")
        self.assertTrue(self.js("document.getElementById('fixos-rec').classList.contains('fechada')"))
        self.assertLess(self.speakers("#fixos-rec")[0]["h"], top_edge / 2)
        self.assertEqual(self.speakers("#fixos")[0]["h"], top_edge)
        self.click("#fixos-rec > .mais-head")
        self.on_phone()
        cs = [self.speakers(s)[0] for s in ("#fixos-rec", "#fixos", "#fixos-ano")]
        self.assertEqual(len({(c["x"], c["w"]) for c in cs}), 1, "no celular, um embaixo do outro")
        self.assertEqual(len(set(self.columns("#fixos-ano > .banco-row"))), 1)

    def test_fixos_so_gastos(self):
        self.open_(base(bancos=BANKS, recorrencias=EXPENSES), ui=MORE("caixa"))
        self.full_width("#fixos")
        xs = self.columns("#fixos > .banco-row")
        self.assertEqual(xs, [min(xs), max(xs), min(xs)], "sozinho: as linhas em duas colunas")

    def test_beneficios_cada_um_numa_linha(self):
        """Os Benefícios Gerais e os de Cartões cada um na largura toda, os grupos em duas colunas."""
        self.open_(base(bancos=BANKS, recorrencias=[EXPENSES[2]], beneficios=BENEFITS), ui=MORE("beneficios"))
        ids = [c["id"] for c in self.speakers("#app .mais-painel > section.card")]
        self.assertEqual(ids[:2], ["beneficios", "ben-cartoes"])
        self.full_width("#beneficios")
        self.full_width("#ben-cartoes")
        xs = self.columns("#beneficios > .ben-grupo")
        self.assertEqual(len(set(xs)), 2, "na largura toda, os grupos em duas colunas")
        outside = self.js("""[...document.querySelectorAll('#app .mais-painel .btn')].filter(e => e.getClientRects().length).filter(e => {
            const r = e.getBoundingClientRect(), c = e.closest('.card').getBoundingClientRect(); return r.left < c.left || r.right > c.right; })
            .map(e => e.textContent.trim())""")
        self.assertEqual(outside, [], "os botões (o Todos e o Os que faltam) cabem no cartão")
        # a busca que deixa só os Benefícios Gerais: na largura toda, os grupos em duas colunas com a linha fina entre elas
        self.fill_in('#app input[data-busca="mais-beneficios"]', "cashback")
        self.assertEqual([c["id"] for c in self.speakers("#app .mais-painel > section.card")], ["beneficios"])
        self.full_width("#beneficios")
        gs = self.speakers("#beneficios > .ben-grupo")
        self.assertEqual(len(gs), 2)
        self.assertLess(gs[0]["x"], gs[1]["x"])
        self.assertEqual(gs[0]["y"], gs[1]["y"])
        self.assertEqual([g["linha"] for g in gs], [True, False])
        self.fill_in('#app input[data-busca="mais-beneficios"]', "")
        self.on_phone()
        cs = [self.speakers("#" + i)[0] for i in ids]
        self.assertEqual(len({(c["x"], c["w"]) for c in cs}), 1, "no celular, um embaixo do outro")
        self.assertEqual(len(set(self.columns("#beneficios > .ben-grupo"))), 1)


if __name__ == "__main__":
    unittest.main()

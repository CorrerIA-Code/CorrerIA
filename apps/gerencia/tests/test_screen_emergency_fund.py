"""Na tela: o cartão Reserva do Invest e a janela da meta; e a conta da tela contra a do emergency_fund.py. Investimentos e gastos inventados; o relógio
parado em 02/11/2026."""
import copy
import os
import unittest

from tests import test_emergency_fund as G
from tests.screen_base import BANKS, Screen, base

PHOTOS = os.environ.get("GE_FOTOS", "")
CARD_ITEM = "#inv-reserva"


class Reserve(Screen):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def photo(self, name, sel=None):
        if PHOTOS:
            self.pg.wait_for_timeout(350)
            (self.pg.locator(sel) if sel else self.pg).screenshot(path=f"{PHOTOS}/ge-rs-{name}.png")

    def invest(self, entry_list=G.SIX, invs=(G.inv(), G.inv("Ações", 9000, "acoes"), G.inv("Do Beto", 500, titular="terceiros", terceiro="Beto")), recurrings=(), **aj):
        self.open_(base(bancos=BANKS, lancamentos=copy.deepcopy(list(entry_list)), investimentos=copy.deepcopy(list(invs)), recorrencias=copy.deepcopy(list(recurrings)),
                        ajustes={"corrigir": True, **aj}))
        self.go_to("investimentos")

    def card_text(self):
        return self.pg.inner_text(CARD_ITEM).replace("\u00a0", " ")

    def test_o_cartao(self):
        self.invest()
        t = self.card_text()
        for x in ("A reserva cobre 5 meses de gastos.", "Dá para sacar", "R$ 20.000", "Faltam R$ 4.000 para 6 meses", "Gasto por mês", "R$ 4.000"):
            self.assertIn(x, t)
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=w)
            self.assertTrue(self.js("[...document.querySelectorAll('#inv-reserva b')].every(b => b.scrollWidth <= b.clientWidth + 1)"), f"{w} px: o valor cabe")
            self.photo(f"cartao-{w}", CARD_ITEM)

    def test_a_meta(self):
        self.invest()
        self.click(CARD_ITEM + ' [data-a="reserva-ajustar"]')
        self.assertEqual(self.texts('#folhas [data-a="reserva-meta"], #folhas [data-a="reserva-outro"]'), ["3 meses", "6 meses", "12 meses", "Outro"])
        self.assertIn("Caixinha", self.text("#folhas"))
        self.assertNotIn("Do Beto", self.text("#folhas"))
        self.click('#folhas [data-a="reserva-meta"][data-v="3"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.ajustes.reserva_meta === 3")
        self.assertIn("a meta é de 3 meses", self.card_text())
        self.assertEqual(self.js("document.querySelector('#inv-reserva .rot-ic').className"), "rot-ic bom")
        self.click('#folhas [data-a="reserva-outro"]')
        self.photo("janela")
        field = self.pg.locator("#folhas [data-reserva-meta]")
        field.fill("99")
        field.blur()
        self.assertEqual(self.data()["ajustes"]["reserva_meta"], 3, "fora da faixa, fica a de antes")
        field = self.pg.locator("#folhas [data-reserva-meta]")
        field.fill("9")
        field.blur()
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.ajustes.reserva_meta === 9")
        self.assertIn("Faltam R$ 16.000 para 9 meses", self.card_text())

    def test_some_com_o_filtro_e_sem_gasto(self):
        self.invest()
        for k, v in (("filtro", "terc"), ("busca", "caix")):
            self.js("(T.S.ui[a[0]] = a[1], T.render(), true)", [k, v])
            self.assertEqual(self.account(CARD_ITEM), 0, k)
            self.js("(T.S.ui[a] = a === 'filtro' ? 'todos' : '', T.render(), true)", k)
        self.assertEqual(self.account(CARD_ITEM), 1)
        self.invest(entry_list=[])
        self.assertEqual(self.account(CARD_ITEM), 0)

    def test_a_mesma_conta_do_servidor(self):
        stove = [G.expense(8, 9000, "Fogão"), G.expense(10, 250, "Troca", tipo="receita", cartao=True), G.expense(9, 500, "Aporte", aporte=True)]
        recurrings = [G.recurring("r-net", "Internet", 100), G.recurring("r-ap", "Aporte", 800, aporte=True), G.recurring("r-ipva", "IPVA", 1200, "2026-08", freq="anual")]
        cdi = G.inv("Tesouro", 5000, "tesouro", data_valor="2026-06-10", indexador="cdi_pct", taxa=100)
        for name, k in {"simples": {}, "tudo": dict(lancs=G.SIX + stove, fixos=recurrings, invs=[G.inv(), cdi], reserva_meta=12),
                        "dia 25": dict(lancs=G.SIX + stove, fixos=recurrings, mes_fecha="dia", mes_dia=25), "sem sacar": dict(invs=[G.inv(liquidity="vencimento")])}.items():
            with self.subTest(name):
                self.invest(**k)
                r = G.R.summary(G.S.normalize(self.data()), G.TODAY)
                screen = self.js("(r => [r.tem, r.gasto, r.meses, r.meta, r.falta, r.itens.map(x => x.i.nome)])(T.homeReserve())")
                self.assertEqual(screen, [r["tem"], r["gasto"], r["meses"], r["meta"], r["falta"], [n for n, _ in r["itens"]]])


if __name__ == "__main__":
    unittest.main()

"""Na tela: o cartão Reserva do Invest e a janela da meta; e a conta da tela contra a do emergency_fund.py. Investimentos e gastos inventados; o relógio
parado em 02/11/2026."""
import copy
import os
import unittest

from tests import test_emergency_fund as G
from tests.screen_base import BANCOS, Tela, base

FOTOS = os.environ.get("GE_FOTOS", "")
CARTAO = "#inv-reserva"


class Reserva(Tela):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def foto(self, nome, sel=None):
        if FOTOS:
            self.pg.wait_for_timeout(350)
            (self.pg.locator(sel) if sel else self.pg).screenshot(path=f"{FOTOS}/ge-rs-{nome}.png")

    def invest(self, lancs=G.SEIS, invs=(G.inv(), G.inv("Ações", 9000, "acoes"), G.inv("Do Beto", 500, titular="terceiros", terceiro="Beto")), fixos=(), **aj):
        self.abrir(base(bancos=BANCOS, lancamentos=copy.deepcopy(list(lancs)), investimentos=copy.deepcopy(list(invs)), recorrencias=copy.deepcopy(list(fixos)),
                        ajustes={"corrigir": True, **aj}))
        self.ir("investimentos")

    def texto_cartao(self):
        return self.pg.inner_text(CARTAO).replace("\u00a0", " ")

    def test_o_cartao(self):
        self.invest()
        t = self.texto_cartao()
        for x in ("A reserva cobre 5 meses de gastos.", "Dá para sacar", "R$ 20.000", "Faltam R$ 4.000 para 6 meses", "Gasto por mês", "R$ 4.000"):
            self.assertIn(x, t)
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=w)
            self.assertTrue(self.js("[...document.querySelectorAll('#inv-reserva b')].every(b => b.scrollWidth <= b.clientWidth + 1)"), f"{w} px: o valor cabe")
            self.foto(f"cartao-{w}", CARTAO)

    def test_a_meta(self):
        self.invest()
        self.clicar(CARTAO + ' [data-a="reserva-ajustar"]')
        self.assertEqual(self.textos('#folhas [data-a="reserva-meta"], #folhas [data-a="reserva-outro"]'), ["3 meses", "6 meses", "12 meses", "Outro"])
        self.assertIn("Caixinha", self.texto("#folhas"))
        self.assertNotIn("Do Beto", self.texto("#folhas"))
        self.clicar('#folhas [data-a="reserva-meta"][data-v="3"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.ajustes.reserva_meta === 3")
        self.assertIn("a meta é de 3 meses", self.texto_cartao())
        self.assertEqual(self.js("document.querySelector('#inv-reserva .rot-ic').className"), "rot-ic bom")
        self.clicar('#folhas [data-a="reserva-outro"]')
        self.foto("janela")
        campo = self.pg.locator("#folhas [data-reserva-meta]")
        campo.fill("99")
        campo.blur()
        self.assertEqual(self.dados()["ajustes"]["reserva_meta"], 3, "fora da faixa, fica a de antes")
        campo = self.pg.locator("#folhas [data-reserva-meta]")
        campo.fill("9")
        campo.blur()
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.ajustes.reserva_meta === 9")
        self.assertIn("Faltam R$ 16.000 para 9 meses", self.texto_cartao())

    def test_some_com_o_filtro_e_sem_gasto(self):
        self.invest()
        for k, v in (("filtro", "terc"), ("busca", "caix")):
            self.js("(T.S.ui[a[0]] = a[1], T.render(), true)", [k, v])
            self.assertEqual(self.conta(CARTAO), 0, k)
            self.js("(T.S.ui[a] = a === 'filtro' ? 'todos' : '', T.render(), true)", k)
        self.assertEqual(self.conta(CARTAO), 1)
        self.invest(lancs=[])
        self.assertEqual(self.conta(CARTAO), 0)

    def test_a_mesma_conta_do_servidor(self):
        fogao = [G.gasto(8, 9000, "Fogão"), G.gasto(10, 250, "Troca", tipo="receita", cartao=True), G.gasto(9, 500, "Aporte", aporte=True)]
        fixos = [G.fixo("r-net", "Internet", 100), G.fixo("r-ap", "Aporte", 800, aporte=True), G.fixo("r-ipva", "IPVA", 1200, "2026-08", freq="anual")]
        cdi = G.inv("Tesouro", 5000, "tesouro", data_valor="2026-06-10", indexador="cdi_pct", taxa=100)
        for nome, k in {"simples": {}, "tudo": dict(lancs=G.SEIS + fogao, fixos=fixos, invs=[G.inv(), cdi], reserva_meta=12),
                        "dia 25": dict(lancs=G.SEIS + fogao, fixos=fixos, mes_fecha="dia", mes_dia=25), "sem sacar": dict(invs=[G.inv(liquidez="vencimento")])}.items():
            with self.subTest(nome):
                self.invest(**k)
                r = G.R.resumo(G.S.normalizar(self.dados()), G.HOJE)
                tela = self.js("(r => [r.tem, r.gasto, r.meses, r.meta, r.falta, r.itens.map(x => x.i.nome)])(T.reservaDaCasa())")
                self.assertEqual(tela, [r["tem"], r["gasto"], r["meses"], r["meta"], r["falta"], [n for n, _ in r["itens"]]])


if __name__ == "__main__":
    unittest.main()

"""Na tela: o cartão Contas do ano do Caixa › Fluxo, o Ajustar e o Guardar todo mês; e a conta da tela contra a do yearly_bills.py. Contas e números
inventados; o relógio parado em 02/11/2026."""
import copy
import os
import unittest

from tests.test_yearly_bills import C, CLUB, SAFE_BOX, THIRTEENTH, TODAY, IPTU, IPVA, INSURANCE, home, recurring, paid
from tests.screen_base import BANKS, Screen, base

PHOTOS = os.environ.get("GE_FOTOS", "")
CARD_ITEM = "#cx-contas-ano"
MANY_F = [recurring(f"r-x{k}", f"Anuidade {k}", 120, 5 + k, "2026-04") for k in range(4)]


class YearBills(Screen):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def photo(self, name, sel=None):
        if PHOTOS:
            self.pg.wait_for_timeout(350)
            (self.pg.locator(sel) if sel else self.pg).screenshot(path=f"{PHOTOS}/ge-ano-{name}.png")

    def flux(self, *recurrings, entry_list=(), invs=(SAFE_BOX,), **settings):
        self.open_(base(bancos=BANKS, lancamentos=list(entry_list), recorrencias=copy.deepcopy(list(recurrings)), investimentos=copy.deepcopy(list(invs)),
                        ajustes={"corrigir": True, **settings}), ui={"cxModo": "fluxo"})
        self.go_to("caixa")

    def card(self):
        return self.pg.inner_text(CARD_ITEM).replace("\u00a0", " ")

    def test_so_com_conta_do_ano(self):
        self.flux(recurring("r-net", "Internet", 100, 5, "2026-01", 1))
        self.assertEqual(self.account(CARD_ITEM), 0)

    def test_quanto_guardar_e_onde(self):
        self.flux(IPVA, IPTU, INSURANCE, CLUB, THIRTEENTH)
        t = self.card()
        for x in ("Guarde por mês", "R$ 430", "R$ 5.160 por ano", "25 de novembro", "15 de janeiro de 2027 · a cada 3 meses"):
            self.assertIn(x, t)
        self.assertNotIn("guardado", t)
        self.assertNotIn("13º", t, "só entra na conta quando marcado")
        self.assertEqual(self.texts(CARD_ITEM + " .btns .btn"), ["Escolher onde guardar"])
        self.click(CARD_ITEM + ' [data-a="ano-ajustar"]')
        self.assertEqual(self.texts('#sheets [data-a="ano-inv"]'), ["Em nenhum", "Poupança da casa"])
        self.click('#sheets [data-a="ano-inv"][data-v="i-cofre"]')
        self.click('#sheets [data-a="ano-conta"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.ajustes.ano_conta.length === 1")
        self.photo("janela-390")
        aj = self.data()["ajustes"]
        self.assertEqual((aj["ano_inv"], aj["ano_conta"]), ("i-cofre", ["r-13"]))
        self.js("(T.closeSheet(), true)")
        t = self.card()
        for x in ("R$ 205", "R$ 5.160 por ano, menos R$ 2.700 que entram", "Já guardado", "R$ 1.500", "faltam R$ 60", "+ R$ 2.700"):
            self.assertIn(x, t)
        self.assertEqual(t.count("já guardado"), 3)
        self.photo("cartao-390", CARD_ITEM)
        for w in (320, 1280):
            self.pg.set_viewport_size({"width": w, "height": 900})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=w)  # os gráficos de cima se redesenham na largura nova
            self.photo(f"cartao-{w}", CARD_ITEM)
            wid = self.js("(s => [...document.querySelectorAll(s + ' .btns .btn')].map(b => Math.round(b.getBoundingClientRect().width)).concat(document.querySelector(s + ' .btns').clientWidth))(a)", CARD_ITEM)
            self.assertEqual(wid[:2], [280, 280] if w == 1280 else [wid[2]] * 2)
        self.pg.set_viewport_size({"width": 390, "height": 844})
        self.click(CARD_ITEM + ' [data-a="ano-ajustar"]')
        self.click('#sheets [data-a="ano-inv"][data-v=""]')
        self.click('#sheets [data-a="ano-conta"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.S.d.ajustes.ano_conta.length")
        self.assertEqual(self.data()["ajustes"]["ano_inv"], "", "o que põe também tira")

    def test_guardar_todo_mes(self):
        self.flux(IPVA, ano_inv="i-cofre")
        self.click(CARD_ITEM + ' [data-a="ano-guardar"]')
        self.pg.wait_for_selector("#sheets .page-sheet")
        self.assertEqual(self.js("[T.LF.aporte, T.LF.valor, T.LF.repete, T.LF.descricao]"), [True, 150, "mensal", "Contas do ano"])
        self.js("(T.LF.pago = false, T.LF.pagoMexido = true, T.renderSheet(), true)")
        self.click('#sheets .dialog-footer [data-a="lf-salvar"]:not([data-mais])')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.TOP_SHEET")
        r = self.data()["recorrencias"][-1]
        self.assertEqual((r["aporte"], r["valor"], r["investimento"]), (True, 150, "i-cofre"))
        self.assertIn("Os seus aportes já guardam R$ 150 por mês.", self.card())
        self.assertEqual(self.texts(CARD_ITEM + " .btns .btn"), ["Ajustar"])

    def test_a_linha_abre_a_conta_e_as_outras_ficam_recolhidas(self):
        self.flux(IPVA, IPTU, INSURANCE, *MANY_F)
        self.assertEqual(self.account(CARD_ITEM + " .bank-row"), 6)
        self.click(CARD_ITEM + ' [data-a="recolher"]')
        self.assertEqual(self.account(CARD_ITEM + " .bank-row"), 7)
        self.click(CARD_ITEM + ' [data-id="v:r-ipva:2027-01"]')
        self.assertIn("IPVA", self.pg.input_value("#sheets #lf-desc"))

    def test_sem_nada_para_escolher_diz_o_que_fazer(self):
        self.flux(IPVA, invs=())
        self.click(CARD_ITEM + ' [data-a="ano-ajustar"]')
        t = self.sheet_text()
        self.assertIn("Cadastre em Invest onde o dinheiro vai ficar", t)
        self.assertIn("cadastre um recebimento com o Repetir em Todo ano", t)

    def test_a_conta_da_tela_e_a_do_servidor(self):
        ap = recurring("r-ap", "Contas do ano", 100, 6, "2026-10", 1, aporte=True, investimento="i-cofre")
        two = recurring("r-rev", "Revisão do carro", 900, 31, "2025-04", 24)
        cases = [home(IPVA, IPTU, INSURANCE, CLUB), home(IPVA, IPTU, INSURANCE, CLUB, THIRTEENTH, ap, two, ano_inv="i-cofre", ano_conta=["r-13"]),
                 home(INSURANCE, two, entry_list=[paid(INSURANCE, "2026-11")]), home(INSURANCE, IPTU, entry_list=[paid(INSURANCE, "2026-11", pago=False, valor=1350.55)], ano_inv="i-cofre"),
                 home(IPVA, THIRTEENTH, ano_conta=["r-13"]), home(recurring("r-fim", "Curso", 700, 5, "2025-03", fim="2026-03"), THIRTEENTH)]
        for k, d in enumerate(cases):
            self.flux(*d["recorrencias"], entry_list=d["lancamentos"], ano_inv=d["ajustes"]["ano_inv"], ano_conta=d["ajustes"]["ano_conta"])
            screen = self.js("""(c => c && [c.mes, c.ano, c.entra, c.guardado, c.guarda, c.faltaMes, c.inv ? c.inv.id : '',
                c.itens.map(x => [x.id, x.data, x.valor, x.n, x.entra, x.falta ?? null])])(T.yearBills())""")
            r = C.summary(d, TODAY)
            srv = r and [r["mes"], r["ano"], r["entra"], r["guardado"], r["guarda"], r["falta_mes"], (r["inv"] or {}).get("id", ""),
                         [[x["id"], x["data"], x["valor"], x["meses"], x["entra"], x.get("falta")] for x in r["itens"]]]
            self.assertEqual(screen, srv, k)


if __name__ == "__main__":
    unittest.main()

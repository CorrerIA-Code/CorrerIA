"""A compra separada por categoria na tela: a linha e a janela dizem que o lançamento é parte de uma compra, apagar uma parte ou a compra inteira, e
o extrato, a fatura e o costume da casa comparam pela soma. As contas são as do calc.py (test_split_purchase.py). Tudo inventado."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
from services import calc  # noqa: E402
from tests.screen_base import BANKS, WIDTH, Screen, base  # noqa: E402
from tests.test_screen_statement import BankStatementScreen, ofx  # noqa: E402

VALUES = (("a", 318, "c-mercado"), ("b", 64.1, "c-saude"), ("c", 29.9, "c-moradia"))


def purchase(brand="nota-1", values=VALUES, **more):
    return [{"id": brand + "-" + i, "tipo": "despesa", "descricao": "Mercado Lume", "valor": v, "data": "2026-11-01", "categoria": c, "conta": "k-verde", "cartao": False,
             "pago": True, "obs": "", "compra": brand, **more} for i, v, c in values]


BAKERY = {"id": "p", "tipo": "despesa", "descricao": "Padaria", "valor": 12, "data": "2026-11-01", "categoria": "c-mercado", "conta": "k-verde", "cartao": False, "pago": True, "obs": ""}


def fits(self):
    """Nada passa da tela, e nenhum botão com texto fica cortado."""
    r = self.pg.evaluate(WIDTH)
    self.assertEqual((r["passa"], r["fora"]), (False, []))
    self.assertEqual(self.js("[...document.querySelectorAll('#sheets button')].filter(b => b.innerText.trim() && b.scrollWidth > b.clientWidth + 1).map(b => b.innerText)"), [])


class TestTheAccounts(Screen):
    def test_as_mesmas_do_calc(self):
        ls = purchase() + [BAKERY] + purchase("nota-2", (("a", 10, "c-mercado"), ("b", 10, "c-saude")), pago=False, parcela="1/2") + purchase("nota-2", (("c", 10.1, "c-mercado"), ("d", 9.9, "c-saude")), parcela="2/2")
        self.use(base(bancos=BANKS, lancamentos=ls))
        fields = ("id", "valor", "pago", "categoria", "parcela")
        here = [{k: l.get(k) for k in fields} | {"n": len(l.get("_partes") or [])} for l in calc.merge_purchase(ls)]
        there = [{k: l.get(k) for k in fields} | {"n": len(l.get("_partes") or [])} for l in self._raw("T.mergePurchase(T.S.d.lancamentos)")]
        self.assertEqual(there, here)
        self.assertEqual([(x["valor"], x["n"], x["pago"]) for x in there], [(412, 3, True), (12, 0, True), (20, 2, False), (20, 2, True)])
        for desc in ("Mercado Lume", "Padaria", "Mercado"):
            self.assertEqual(self.js("T.learnedCategory('despesa', a)", desc), calc.learned_category(self.data(), "despesa", desc), desc)

    def test_o_numero_que_nao_serve_sai(self):
        self.use(base(lancamentos=[dict(BAKERY, compra="a b"), dict(BAKERY, id="q", compra=7), *purchase()]))
        self.assertEqual([l.get("compra") for l in self.data()["lancamentos"]], [None, None, "nota-1", "nota-1", "nota-1"])


class TestOnList(Screen):
    fits = fits

    def open_box(self, ls):
        self.open_(base(bancos=BANKS, lancamentos=ls), {"cxModo": "lista"})
        self.go_to("caixa")

    def rows(self):
        return self.texts("#app .entry .entry-t > span")

    def open_part(self, i):
        self.click(f'#app .entry[data-id="{i}"]')

    def test_a_linha_e_a_janela_dizem_de_que_compra(self):
        self.open_box(purchase() + [BAKERY])
        parts = [t for t in self.rows() if "parte da compra de R$ 412,00" in t]
        self.assertEqual(len(parts), 3, self.rows())
        self.assertEqual(len(self.rows()), 4)
        self.open_part("nota-1-b")
        t = self.sheet_text()
        self.assertIn("Parte da compra de R$ 412,00, com Mercado (R$ 318,00) e Moradia (R$ 29,90). O dia, a conta e o pagamento mudam nas 3 partes.", t)
        self.js("T.closeSheet()")
        self.open_part("p")
        self.assertNotIn("Parte da compra", self.sheet_text())

    def test_o_valor_da_compra_acha_as_partes(self):
        self.open_box(purchase() + [BAKERY])
        self.assertEqual([self.js("T.S.d.lancamentos.filter(l => T.entryById(l, a)).length", q) for q in ("412,00", "318,00", "padaria")], [3, 1, 1])

    def test_mudar_o_dia_e_a_conta_vale_para_todas(self):
        self.open_box(purchase())
        self.open_part("nota-1-b")
        self.click('#sheets [data-a="lf-conta"][data-v="k-beto"]')
        self.fill_in("#lf-data", "2026-10-30")
        self.click('#sheets [data-a="lf-salvar"]')
        self.assertEqual({(l["conta"], l["data"], l["pago"]) for l in self.data()["lancamentos"]}, {("k-beto", "2026-10-30", True)})
        self.assertEqual([(l["valor"], l["categoria"]) for l in self.data()["lancamentos"]], [(v, c) for _, v, c in VALUES], "o valor e a categoria são de cada parte")

    def test_pagar_uma_paga_a_compra(self):
        self.open_box(purchase(pago=False))
        self.click('#app .entry[data-id="nota-1-c"] .watched')
        self.click('#sheets [data-a="pg-ok"]')
        self.assertEqual([l["pago"] for l in self.data()["lancamentos"]], [True] * 3)
        self.js("T.persist(d => T.mutBatch(d, [T.findEntry('nota-1-a')], { pago: false }), 'x')")
        self.assertEqual([l["pago"] for l in self.data()["lancamentos"]], [False] * 3)

    def test_duplicar_nao_entra_na_compra(self):
        self.open_box(purchase())
        self.open_part("nota-1-b")
        self.click('#sheets [data-a="lf-duplicar"]')
        self.assertNotIn("Parte da compra", self.sheet_text())
        self.click('#sheets [data-a="lf-salvar"].pri')
        self.assertEqual([l.get("compra") for l in self.data()["lancamentos"]], ["nota-1"] * 3 + [None])

    def test_apagar_so_a_parte_ou_a_compra(self):
        self.open_box(purchase() + [BAKERY])
        self.open_part("nota-1-b")
        self.click('#sheets [data-a="lf-excluir"]')
        self.assertIn("Mercado Lume, parte da compra de R$ 412,00.", self.sheet_text())
        self.assertEqual(self.texts("#sheets .page-sheet:last-child .choices button, #sheets .page-sheet:last-child [data-a^='esc']"), ["Só Saúde, R$ 64,10", "A compra inteira, R$ 412,00"])
        self.pg.get_by_role("button", name="Só Saúde").click()
        self.wait()
        self.assertEqual([l["id"] for l in self.data()["lancamentos"]], ["nota-1-a", "nota-1-c", "p"])
        self.open_part("nota-1-a")
        self.assertIn("Parte da compra de R$ 347,90, com Moradia (R$ 29,90)", self.sheet_text())
        self.click('#sheets [data-a="lf-excluir"]')
        self.pg.get_by_role("button", name="A compra inteira").click()
        self.wait()
        self.assertEqual([l["id"] for l in self.data()["lancamentos"]], ["p"])
        self.assertEqual(self.notice(), "Compra apagada")
        self.pg.get_by_role("button", name="Desfazer").click()
        self.wait()
        self.assertEqual(len(self.data()["lancamentos"]), 3)

    def test_apagar_numa_compra_parcelada(self):
        ls = [dict(l, id=f"{l['id']}{k}", parcela=f"{k}/2", grupo="g-" + l["id"], data=f"2026-1{k - 1}-20", cartao=True, conta="k-ana", pago=False) for k in (1, 2) for l in purchase()]
        self.open_(base(bancos=BANKS, lancamentos=ls))
        self.js("(T.openEntry('nota-1-b1'), true)")
        self.assertIn("Parte da parcela de R$ 412,00", self.sheet_text())
        self.click('#sheets [data-a="lf-excluir"]')
        for name in ("Só esta parcela", "Esta e as próximas", "A compra inteira, R$ 824,00"):
            self.assertEqual(self.pg.get_by_role("button", name=name).count(), 1, name)
        self.pg.get_by_role("button", name="Esta e as próximas").click()
        self.wait()
        self.assertEqual(len(self.data()["lancamentos"]), 4)

    def test_cabe_na_tela(self):
        self.open_box(purchase())
        self.open_part("nota-1-b")
        try:
            for w in (390, 320):
                self.pg.set_viewport_size({"width": w, "height": 844})
                self.wait()
                self.fits()
        finally:
            self.pg.set_viewport_size({"width": 390, "height": 844})


class TestTheStatement(Screen):
    def home(self, *more, **k):
        return base(bancos=BANKS, lancamentos=purchase(conta="k-ana", cartao=True, pago=False, data="2026-10-20", **k) + list(more))

    def test_a_compra_conta_uma_vez_e_a_parte_igual_nao_e_repetida(self):
        equal = purchase(conta="k-ana", cartao=True, pago=False, data="2026-10-20", values=(("a", 50, "c-mercado"), ("b", 50, "c-saude")))
        bakery = dict(BAKERY, conta="k-ana", cartao=True, pago=False, data="2026-10-20")
        self.open_(base(bancos=BANKS, lancamentos=equal + [bakery]))
        f = self.js("T.statementsOf(T.entriesBetween('2026-10', '2026-11')).map(f => [T.statementItems(f), f.total])")
        self.assertEqual(f, [["2 compras", 112]])
        leftover = "((v) => [...T.statementLeftovers(T.S.d.lancamentos, v)].map(l => l.id))(a)"
        self.assertEqual(self.js(leftover, 50), [], "as duas partes de R$ 50 são a mesma compra")
        self.assertEqual(self.js(leftover, 100), ["nota-1-a", "nota-1-b"], "a compra inteira pode ser a que sobra")

    def test_a_fatura_lida_reconhece_pela_soma(self):
        self.use(self.home())
        it = {"tipo": "despesa", "descricao": "MERCADO LUME LTDA", "valor": 412, "data": "2026-10-21"}
        dup = "T.looksEntered(T.mergePurchase(T.S.d.lancamentos), a)"
        self.assertTrue(self.js(dup, it))
        self.assertFalse(self.js(dup, dict(it, valor=318)))
        self.js("(T.AIS = { itens: [Object.assign({ marcado: true }, a), Object.assign({ marcado: true }, a, { valor: 64.1 })], invs: [] }, T.prepareCashReview(), true)", dict(it, cartao=True, banco="Banco Azul"))
        self.assertEqual(self.js("T.AIS.itens.map(i => !!i.dup)"), [True, False])
        self.js("(T.AIS = null, true)")


class TestTheBankStatement(BankStatementScreen):
    fits = fits

    def test_a_linha_do_banco_e_a_compra_inteira(self):
        self.open_(base(bancos=BANKS, ajustes={"corrigir": True, "ia": False}, lancamentos=purchase(conta="k-ana", data="2026-10-30") + purchase("nota-2", (("a", 70, "c-mercado"), ("b", 30, "c-saude")), conta="", pago=False, data="2026-10-29")))
        self.bring(ofx(("2026-10-30", -412, "MERCADO LUME LTDA"), ("2026-10-30", -100, "MERCADO LUME LTDA"), ("2026-10-31", -64.1, "FARMACIA SOL")))
        self.assertEqual(self.found(), "Achei 3 lançamentos, 1 já lançado. Desmarque o que não quiser.")
        self.assertEqual([x[2] for x in self.rows()], ["Estava a pagar: Mercado Lume, 29/10", ""])
        self.assertIn("Em 2 categorias", self.sheet_text())
        self.assertEqual(self.account('#sheets .ai-item:first-child [data-iai="categoria"]'), 0)
        self.fits()
        self.post_entry()
        ls = self.data()["lancamentos"]
        self.assertEqual([(l["descricao"], l["valor"], l["categoria"], l["pago"], l["data"], l.get("id_banco")) for l in ls[3:]],
                         [("Mercado Lume", 70, "c-mercado", True, "2026-10-30", "N0002"), ("Mercado Lume", 30, "c-saude", True, "2026-10-30", "N0002"),
                          ("FARMACIA SOL", 64.1, ls[5]["categoria"], True, "2026-10-31", "N0003")], "a baixa em todas as partes, sem mudar o valor nem a categoria")
        self.assertEqual({l["conta"] for l in ls[3:5]}, {"k-ana"})

    def test_a_compra_apagada_enquanto_conferia_entra_como_lancamento(self):
        self.open_(base(bancos=BANKS, ajustes={"corrigir": True, "ia": False}, lancamentos=purchase(conta="", pago=False, data="2026-10-29")))
        self.bring(ofx(("2026-10-30", -412, "MERCADO LUME LTDA")))
        self.js("(T.S.d.lancamentos = [], true)")
        self.assertIs(self.js("T.markPaidOff(T.S.d, T.AIS.itens[0])"), False)
        self.js("(T.closeSheet(), T.AIS = null, true)")

    def test_lancar_separado_escolhe_a_categoria(self):
        self.open_(base(bancos=BANKS, ajustes={"corrigir": True, "ia": False}, lancamentos=purchase(conta="", pago=False, data="2026-10-29")))
        self.bring(ofx(("2026-10-30", -412, "MERCADO LUME LTDA")))
        self.click('#sheets [data-a="ia-estava"]')
        self.click('#sheets [data-a="ia-estava-usar"][data-v=""]')
        self.assertEqual(self.account('#sheets .ai-item [data-iai="categoria"]'), 1)


del BankStatementScreen  # é só a base: os testes dela rodam no test_screen_statement.py

if __name__ == "__main__":
    unittest.main()

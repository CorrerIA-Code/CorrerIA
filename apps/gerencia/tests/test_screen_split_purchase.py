"""A compra separada por categoria na tela: a linha e a janela dizem que o lançamento é parte de uma compra, apagar uma parte ou a compra inteira, e
o extrato, a fatura e o costume da casa comparam pela soma. As contas são as do calc.py (test_split_purchase.py). Tudo inventado."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
from services import calc  # noqa: E402
from tests.screen_base import BANCOS, LARGURA, Tela, base  # noqa: E402
from tests.test_screen_statement import TelaExtrato, ofx  # noqa: E402

VALORES = (("a", 318, "c-mercado"), ("b", 64.1, "c-saude"), ("c", 29.9, "c-moradia"))


def compra(marca="nota-1", valores=VALORES, **mais):
    return [{"id": marca + "-" + i, "tipo": "despesa", "descricao": "Mercado Lume", "valor": v, "data": "2026-11-01", "categoria": c, "conta": "k-verde", "cartao": False,
             "pago": True, "obs": "", "compra": marca, **mais} for i, v, c in valores]


PADARIA = {"id": "p", "tipo": "despesa", "descricao": "Padaria", "valor": 12, "data": "2026-11-01", "categoria": "c-mercado", "conta": "k-verde", "cartao": False, "pago": True, "obs": ""}


def cabe(self):
    """Nada passa da tela, e nenhum botão com texto fica cortado."""
    r = self.pg.evaluate(LARGURA)
    self.assertEqual((r["passa"], r["fora"]), (False, []))
    self.assertEqual(self.js("[...document.querySelectorAll('#folhas button')].filter(b => b.innerText.trim() && b.scrollWidth > b.clientWidth + 1).map(b => b.innerText)"), [])


class TestAsContas(Tela):
    def test_as_mesmas_do_calc(self):
        ls = compra() + [PADARIA] + compra("nota-2", (("a", 10, "c-mercado"), ("b", 10, "c-saude")), pago=False, parcela="1/2") + compra("nota-2", (("c", 10.1, "c-mercado"), ("d", 9.9, "c-saude")), parcela="2/2")
        self.usar(base(bancos=BANCOS, lancamentos=ls))
        campos = ("id", "valor", "pago", "categoria", "parcela")
        aqui = [{k: l.get(k) for k in campos} | {"n": len(l.get("_partes") or [])} for l in calc.juntar_compra(ls)]
        ali = [{k: l.get(k) for k in campos} | {"n": len(l.get("_partes") or [])} for l in self._cru("T.juntarCompra(T.S.d.lancamentos)")]
        self.assertEqual(ali, aqui)
        self.assertEqual([(x["valor"], x["n"], x["pago"]) for x in ali], [(412, 3, True), (12, 0, True), (20, 2, False), (20, 2, True)])
        for desc in ("Mercado Lume", "Padaria", "Mercado"):
            self.assertEqual(self.js("T.categoriaAprendida('despesa', a)", desc), calc.categoria_aprendida(self.dados(), "despesa", desc), desc)

    def test_o_numero_que_nao_serve_sai(self):
        self.usar(base(lancamentos=[dict(PADARIA, compra="a b"), dict(PADARIA, id="q", compra=7), *compra()]))
        self.assertEqual([l.get("compra") for l in self.dados()["lancamentos"]], [None, None, "nota-1", "nota-1", "nota-1"])


class TestNaLista(Tela):
    cabe = cabe

    def abrir_caixa(self, ls):
        self.abrir(base(bancos=BANCOS, lancamentos=ls), {"cxModo": "lista"})
        self.ir("caixa")

    def linhas(self):
        return self.textos("#app .lanc .lanc-t > span")

    def abrir_parte(self, i):
        self.clicar(f'#app .lanc[data-id="{i}"]')

    def test_a_linha_e_a_janela_dizem_de_que_compra(self):
        self.abrir_caixa(compra() + [PADARIA])
        partes = [t for t in self.linhas() if "parte da compra de R$ 412,00" in t]
        self.assertEqual(len(partes), 3, self.linhas())
        self.assertEqual(len(self.linhas()), 4)
        self.abrir_parte("nota-1-b")
        t = self.folha_texto()
        self.assertIn("Parte da compra de R$ 412,00, com Mercado (R$ 318,00) e Moradia (R$ 29,90). O dia, a conta e o pagamento mudam nas 3 partes.", t)
        self.js("T.fecharFolha()")
        self.abrir_parte("p")
        self.assertNotIn("Parte da compra", self.folha_texto())

    def test_o_valor_da_compra_acha_as_partes(self):
        self.abrir_caixa(compra() + [PADARIA])
        self.assertEqual([self.js("T.S.d.lancamentos.filter(l => T.achaLanc(l, a)).length", q) for q in ("412,00", "318,00", "padaria")], [3, 1, 1])

    def test_mudar_o_dia_e_a_conta_vale_para_todas(self):
        self.abrir_caixa(compra())
        self.abrir_parte("nota-1-b")
        self.clicar('#folhas [data-a="lf-conta"][data-v="k-beto"]')
        self.preencher("#lf-data", "2026-10-30")
        self.clicar('#folhas [data-a="lf-salvar"]')
        self.assertEqual({(l["conta"], l["data"], l["pago"]) for l in self.dados()["lancamentos"]}, {("k-beto", "2026-10-30", True)})
        self.assertEqual([(l["valor"], l["categoria"]) for l in self.dados()["lancamentos"]], [(v, c) for _, v, c in VALORES], "o valor e a categoria são de cada parte")

    def test_pagar_uma_paga_a_compra(self):
        self.abrir_caixa(compra(pago=False))
        self.clicar('#app .lanc[data-id="nota-1-c"] .visto')
        self.clicar('#folhas [data-a="pg-ok"]')
        self.assertEqual([l["pago"] for l in self.dados()["lancamentos"]], [True] * 3)
        self.js("T.persistir(d => T.mutLote(d, [T.acharLanc('nota-1-a')], { pago: false }), 'x')")
        self.assertEqual([l["pago"] for l in self.dados()["lancamentos"]], [False] * 3)

    def test_duplicar_nao_entra_na_compra(self):
        self.abrir_caixa(compra())
        self.abrir_parte("nota-1-b")
        self.clicar('#folhas [data-a="lf-duplicar"]')
        self.assertNotIn("Parte da compra", self.folha_texto())
        self.clicar('#folhas [data-a="lf-salvar"].pri')
        self.assertEqual([l.get("compra") for l in self.dados()["lancamentos"]], ["nota-1"] * 3 + [None])

    def test_apagar_so_a_parte_ou_a_compra(self):
        self.abrir_caixa(compra() + [PADARIA])
        self.abrir_parte("nota-1-b")
        self.clicar('#folhas [data-a="lf-excluir"]')
        self.assertIn("Mercado Lume, parte da compra de R$ 412,00.", self.folha_texto())
        self.assertEqual(self.textos("#folhas .folha:last-child .escolhas button, #folhas .folha:last-child [data-a^='esc']"), ["Só Saúde, R$ 64,10", "A compra inteira, R$ 412,00"])
        self.pg.get_by_role("button", name="Só Saúde").click()
        self.esperar()
        self.assertEqual([l["id"] for l in self.dados()["lancamentos"]], ["nota-1-a", "nota-1-c", "p"])
        self.abrir_parte("nota-1-a")
        self.assertIn("Parte da compra de R$ 347,90, com Moradia (R$ 29,90)", self.folha_texto())
        self.clicar('#folhas [data-a="lf-excluir"]')
        self.pg.get_by_role("button", name="A compra inteira").click()
        self.esperar()
        self.assertEqual([l["id"] for l in self.dados()["lancamentos"]], ["p"])
        self.assertEqual(self.aviso(), "Compra apagada")
        self.pg.get_by_role("button", name="Desfazer").click()
        self.esperar()
        self.assertEqual(len(self.dados()["lancamentos"]), 3)

    def test_apagar_numa_compra_parcelada(self):
        ls = [dict(l, id=f"{l['id']}{k}", parcela=f"{k}/2", grupo="g-" + l["id"], data=f"2026-1{k - 1}-20", cartao=True, conta="k-ana", pago=False) for k in (1, 2) for l in compra()]
        self.abrir(base(bancos=BANCOS, lancamentos=ls))
        self.js("(T.abrirLancamento('nota-1-b1'), true)")
        self.assertIn("Parte da parcela de R$ 412,00", self.folha_texto())
        self.clicar('#folhas [data-a="lf-excluir"]')
        for nome in ("Só esta parcela", "Esta e as próximas", "A compra inteira, R$ 824,00"):
            self.assertEqual(self.pg.get_by_role("button", name=nome).count(), 1, nome)
        self.pg.get_by_role("button", name="Esta e as próximas").click()
        self.esperar()
        self.assertEqual(len(self.dados()["lancamentos"]), 4)

    def test_cabe_na_tela(self):
        self.abrir_caixa(compra())
        self.abrir_parte("nota-1-b")
        try:
            for w in (390, 320):
                self.pg.set_viewport_size({"width": w, "height": 844})
                self.esperar()
                self.cabe()
        finally:
            self.pg.set_viewport_size({"width": 390, "height": 844})


class TestAFatura(Tela):
    def casa(self, *mais, **k):
        return base(bancos=BANCOS, lancamentos=compra(conta="k-ana", cartao=True, pago=False, data="2026-10-20", **k) + list(mais))

    def test_a_compra_conta_uma_vez_e_a_parte_igual_nao_e_repetida(self):
        iguais = compra(conta="k-ana", cartao=True, pago=False, data="2026-10-20", valores=(("a", 50, "c-mercado"), ("b", 50, "c-saude")))
        padaria = dict(PADARIA, conta="k-ana", cartao=True, pago=False, data="2026-10-20")
        self.abrir(base(bancos=BANCOS, lancamentos=iguais + [padaria]))
        f = self.js("T.faturasDe(T.lancamentosEntre('2026-10', '2026-11')).map(f => [T.itensFatura(f), f.total])")
        self.assertEqual(f, [["2 compras", 112]])
        sobra = "((v) => [...T.sobrasFatura(T.S.d.lancamentos, v)].map(l => l.id))(a)"
        self.assertEqual(self.js(sobra, 50), [], "as duas partes de R$ 50 são a mesma compra")
        self.assertEqual(self.js(sobra, 100), ["nota-1-a", "nota-1-b"], "a compra inteira pode ser a que sobra")

    def test_a_fatura_lida_reconhece_pela_soma(self):
        self.usar(self.casa())
        it = {"tipo": "despesa", "descricao": "MERCADO LUME LTDA", "valor": 412, "data": "2026-10-21"}
        dup = "T.pareceLancado(T.juntarCompra(T.S.d.lancamentos), a)"
        self.assertTrue(self.js(dup, it))
        self.assertFalse(self.js(dup, dict(it, valor=318)))
        self.js("(T.IAS = { itens: [Object.assign({ marcado: true }, a), Object.assign({ marcado: true }, a, { valor: 64.1 })], invs: [] }, T.prepararRevisaoCaixa(), true)", dict(it, cartao=True, banco="Banco Azul"))
        self.assertEqual(self.js("T.IAS.itens.map(i => !!i.dup)"), [True, False])
        self.js("(T.IAS = null, true)")


class TestOExtrato(TelaExtrato):
    cabe = cabe

    def test_a_linha_do_banco_e_a_compra_inteira(self):
        self.abrir(base(bancos=BANCOS, ajustes={"corrigir": True, "ia": False}, lancamentos=compra(conta="k-ana", data="2026-10-30") + compra("nota-2", (("a", 70, "c-mercado"), ("b", 30, "c-saude")), conta="", pago=False, data="2026-10-29")))
        self.trazer(ofx(("2026-10-30", -412, "MERCADO LUME LTDA"), ("2026-10-30", -100, "MERCADO LUME LTDA"), ("2026-10-31", -64.1, "FARMACIA SOL")))
        self.assertEqual(self.achei(), "Achei 3 lançamentos, 1 já lançado. Desmarque o que não quiser.")
        self.assertEqual([x[2] for x in self.linhas()], ["Estava a pagar: Mercado Lume, 29/10", ""])
        self.assertIn("Em 2 categorias", self.folha_texto())
        self.assertEqual(self.conta('#folhas .ia-item:first-child [data-iai="categoria"]'), 0)
        self.cabe()
        self.lancar()
        ls = self.dados()["lancamentos"]
        self.assertEqual([(l["descricao"], l["valor"], l["categoria"], l["pago"], l["data"], l.get("id_banco")) for l in ls[3:]],
                         [("Mercado Lume", 70, "c-mercado", True, "2026-10-30", "N0002"), ("Mercado Lume", 30, "c-saude", True, "2026-10-30", "N0002"),
                          ("FARMACIA SOL", 64.1, ls[5]["categoria"], True, "2026-10-31", "N0003")], "a baixa em todas as partes, sem mudar o valor nem a categoria")
        self.assertEqual({l["conta"] for l in ls[3:5]}, {"k-ana"})

    def test_a_compra_apagada_enquanto_conferia_entra_como_lancamento(self):
        self.abrir(base(bancos=BANCOS, ajustes={"corrigir": True, "ia": False}, lancamentos=compra(conta="", pago=False, data="2026-10-29")))
        self.trazer(ofx(("2026-10-30", -412, "MERCADO LUME LTDA")))
        self.js("(T.S.d.lancamentos = [], true)")
        self.assertIs(self.js("T.darBaixa(T.S.d, T.IAS.itens[0])"), False)
        self.js("(T.fecharFolha(), T.IAS = null, true)")

    def test_lancar_separado_escolhe_a_categoria(self):
        self.abrir(base(bancos=BANCOS, ajustes={"corrigir": True, "ia": False}, lancamentos=compra(conta="", pago=False, data="2026-10-29")))
        self.trazer(ofx(("2026-10-30", -412, "MERCADO LUME LTDA")))
        self.clicar('#folhas [data-a="ia-estava"]')
        self.clicar('#folhas [data-a="ia-estava-usar"][data-v=""]')
        self.assertEqual(self.conta('#folhas .ia-item [data-iai="categoria"]'), 1)


del TelaExtrato  # é só a base: os testes dela rodam no test_screen_statement.py

if __name__ == "__main__":
    unittest.main()

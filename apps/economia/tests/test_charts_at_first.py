"""Os Gráficos na casa nova e no monitor: cada um começa no primeiro mês com compra, os vazios ficam num cartão só e fora do papel, e a Reposição acerta os dias
de verdade de uma vez (Telas celular 14; Telas computador 9; As outras telas 19 e 27). Casa inventada."""
import os
import unittest

from page_functions import HAS_NODE, WRITTEN, on_screen
from support import Scenario

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
TODAY = "2026-11-02"
TWO_MONTHS = {"dias": {"2026-10-05": [{"loja": "Mercado Sol", "total": 100, "fonte": "item"}], "2026-11-01": [{"loja": "Mercado Sol", "total": 50, "fonte": "item"}]}}


class Charts(Scenario):
    def drawn(self, expenses=None, items=(), purchases=None):
        C = self.S.charts_economia
        return C, C.data([], {}, expenses or {}, list(items), purchases or {}, TODAY)

    def test_o_grafico_comeca_no_primeiro_mes_com_compra(self):
        C = self.S.charts_economia
        months = [{"mes": f"2026-{m:02d}", "total": t} for m, t in ((7, 0), (8, 0), (9, 30), (10, 0), (11, 12))]
        self.assertEqual([m["mes"] for m in C.from_the_first(months, lambda m: m["total"])], ["2026-09", "2026-10", "2026-11"])
        self.assertEqual(len(C.from_the_first([{"total": 0}] * 12, lambda m: m["total"])), 12)

    def test_o_gasto_de_dois_meses_mostra_dois_meses(self):
        C, d = self.drawn(TWO_MONTHS)
        block = next(b for b in C.blocks(d) if b["id"] == "gasto")
        self.assertEqual(block["vazio"], "")
        labels = C.svg(block["desenho"], "")
        self.assertIn(">out<", labels)
        self.assertNotIn(">set<", labels)

    def test_o_papel_sai_sem_os_vazios(self):
        C, d = self.drawn(TWO_MONTHS)
        drew = []
        real = C.bars
        try:
            C.bars = lambda *a, **k: drew.append(1) or real(*a, **k)
            self.assertTrue(C.generate_pdf(d).startswith(b"%PDF"))
        finally:
            C.bars = real
        empty = [b["titulo"] for b in C.blocks(d) if b["vazio"]]
        self.assertIn("Reposição: real × planejada", empty)

    def test_a_reposicao_manda_os_dias_de_verdade(self):
        C, d = self.drawn(items=[{"nome": "Sabão", "cada": 30, "unidade": "dia"}, {"nome": "Café", "cada": 10, "unidade": "dia"}],
                          purchases={"sabao": ["2026-10-01", "2026-10-11", "2026-10-21"], "cafe": ["2026-10-01", "2026-10-11"]})
        sent = {b["id"]: b for b in C.to_screen(d)["blocos"]}
        self.assertEqual(sent["reposicao"]["ajustar"], [{"nome": "Sabão", "real": 10, "plano": 30}])
        self.assertNotIn("ajustar", sent["gasto"])


@unittest.skipUnless(HAS_NODE, "sem o Node")
class OnThePage(unittest.TestCase):
    def run_it(self, run, **cfg):
        return on_screen({"cfg": {"cep": "01001-000", "categorias": ["mercados"], "lista": [], **cfg}, "run": run})[0]

    def test_os_vazios_ficam_num_cartao_so(self):
        said = self.run_it(f"({WRITTEN})(missingCharts([{{titulo:'Gasto', vazio:'Falta uma compra.'}}, {{titulo:'Reposição', vazio:'Faltam 2 compras.'}}]))")
        self.assertIn("Os outros gráficos", said)
        self.assertIn("Falta uma compra.", said)
        self.assertEqual(self.run_it("missingCharts([])"), "")

    def test_os_dias_de_verdade_entram_de_uma_vez_e_o_apagado_fica(self):
        restock = [{"id": "aaaa1", "nome": "Sabão", "cada": 30, "unidade": "dia", "desde": TODAY}, {"id": "aaaa2", "nome": "Café", "cada": 2, "unidade": "semana", "desde": TODAY}]
        n, kept = self.run_it("(() => { var rows = daysToAdjust([{nome:'Sabao', real:10, plano:30}, {nome:'Café', real:9, plano:14}, {nome:'Saiu', real:3, plano:9}]);"
                              " var n = saveRealDays(rows, ['10', '']); return [n, state.reposicao.map(r => [r.cada, r.unidade])]; })()", reposicao=restock)
        self.assertEqual((n, kept), (1, [[10, "dia"], [2, "semana"]]))

    def test_no_monitor_sao_tres_por_linha(self):
        with open(os.path.join(WEB, "styles", "folds-and-charts.css"), encoding="utf-8") as f:
            self.assertRegex(f.read(), r"min-width:1600px\)\{#gr-body\{grid-template-columns:repeat\(3")


if __name__ == "__main__":
    unittest.main()

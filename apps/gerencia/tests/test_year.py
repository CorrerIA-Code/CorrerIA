"""O ano da casa: o que passou pelo caixa num ano (o ano.py) e a ferramenta indicadores com o ano; os valores só com dinheiro: true. A casa inventada
dos gráficos, hoje 13/12/2026."""
import copy
import json
import unittest
from datetime import date

from tests import house_charts
from tests.base import import_server
S = import_server()
from services import calc  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

A = S.home_year
TODAY = date(2026, 12, 13)


def data():
    d = S.empty()
    d.update(copy.deepcopy(house_charts.all_lists()))
    d["ajustes"].update(house_charts.SETTINGS)
    return d


class TestYear(unittest.TestCase):
    def test_o_ano(self):
        d = data()
        r = A.of_home(d, 2026, False, TODAY)
        self.assertEqual((r["app"], r["ano"], r["ate"], r["pessoas"], "dinheiro" in r), ("gerencia", 2026, "2026-12-13", {}, False))
        self.assertEqual(r["feito"]["n"], sum(r["meses"].values()))
        self.assertGreater(r["feito"]["n"], 0)
        self.assertEqual(r["desde"], min(str(l["data"])[:10] for m in r["meses"] for l in calc.date_instances(d, m)
                                         if calc.counts_in_month(dict(l, tipo="despesa"), m)))
        self.assertRegex(r["mais"][0], r"^Sobrou dinheiro em \d+ de \d+ meses\.$")
        self.assertRegex(r["mais"][1], r"^A categoria com mais gastos foi [^:]+\.$")
        self.assertNotIn("R$", json.dumps(r, ensure_ascii=False), "sem os valores")

    def test_com_o_dinheiro(self):
        d = S.empty()
        d["lancamentos"] = [house_charts.l("a", "receita", "Salário", 5000, "2026-07-05", "c-salario"), house_charts.l("b", "despesa", "Feira", 1200, "2026-07-08", "c-mercado"),
                            house_charts.l("c", "despesa", "Feira", 800, "2026-08-08", "c-mercado"), house_charts.l("e", "despesa", "Depois", 99, "2026-12-20", "c-mercado")]
        r = A.of_home(d, 2026, True, TODAY)
        self.assertEqual((r["meses"], r["desde"]), ({"2026-07": 2, "2026-08": 1}, "2026-07-05"), "o de depois de hoje não conta")
        self.assertEqual([x.replace("\u00a0", " ") for x in r["dinheiro"]], ["Entraram R$ 5.000 e saíram R$ 2.000.", "O mês com mais gastos foi julho: R$ 1.200."])

    def test_o_ano_que_passou_e_o_vazio(self):
        r = A.of_home(S.empty(), 2025, True, TODAY)
        self.assertEqual((r["feito"]["n"], r["desde"], r["ate"], r["mais"], r["dinheiro"]), (0, "2025-12-31", "2025-12-31", [], []))
        self.assertEqual(A.of_home(S.empty(), 2027, False, TODAY)["meses"], {})

    def test_pela_ferramenta(self):
        before = S.load()
        self.addCleanup(lambda: S.save(before, version=False))
        S.save(data(), version=False)
        asks = lambda **a: json.loads(S.use_tool({"nome": "indicadores", "argumentos": a, "cliente": "CorrerIA"})["texto"])  # noqa: E731
        self.assertNotIn("dinheiro", asks(ano=2026))
        self.assertIn("dinheiro", asks(ano=2026, dinheiro=True))
        for x in (26, "2026", True):
            with self.assertRaisesRegex(definitions.ToolError, "4 números"):
                asks(ano=x)


if __name__ == "__main__":
    unittest.main()

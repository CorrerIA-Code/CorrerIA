"""O ano da casa: as compras de um ano (o ano.py) e a ferramenta indicadores com o ano; os valores só com dinheiro: true. Lojas, itens e preços
inventados."""
import json
import sys
import unittest

from support import APP, Scenario

if APP not in sys.path:
    sys.path.insert(0, APP)
from services import year_economia as year  # noqa: E402

TODAY = "2026-12-14"
EXPENSES = {"dias": {"2025-12-20": [{"loja": "Mercado Lua", "total": 50, "fonte": "nota"}],
                   "2026-07-02": [{"loja": "Mercado Sol", "total": 100, "fonte": "nota"}, {"loja": "mercado sol", "total": 7, "fonte": "item"}, {"loja": "Farmácia Lume", "total": 30, "fonte": "item"}],
                   "2026-11-05": [{"loja": "Mercado Sol", "total": 70.4, "fonte": "nota"}, {"loja": "", "total": 5, "fonte": "item"}, {"total": 0}, "x"],
                   "ontem": [{"loja": "Mercado Sol", "total": 1}], "2026-11-06": "x"}}
PAID_ALL = {"cafe": [["2026-07-02", 18.0, "Mercado Sol"], ["2026-11-05", 19.0, "Mercado Sol"]], "sal": [["2026-07-02", 3, ""]], "x": "y"}
PRICES = {"cafe": {"nome": "Café Serra Azul", "dias": {"2026-07-01": [18.0, "Mercado Sol", 20.0], "2026-11-04": [18.5, "Mercado Sol", 20.5]}}}


class TestYear(unittest.TestCase):
    def test_o_ano(self):
        r = year.of_home(EXPENSES, PAID_ALL, PRICES, 2026, TODAY, True)
        self.assertEqual([x.replace("\u00a0", " ") for x in r.pop("dinheiro")], ["As compras somaram R$ 205.", "Você pagou R$ 4 a menos que a média das lojas."])
        self.assertEqual(r, {"app": "economia", "ano": 2026, "desde": "2026-01-01", "ate": TODAY, "pessoas": {}, "meses": {"2026-07": 2, "2026-11": 2},
                             "feito": {"n": 4, "um": "compra", "muitos": "compras"},
                             "mais": ["A loja mais visitada foi Mercado Sol: 2 compras.", "O que mais veio para casa foi Café Serra Azul: 2 vezes."]})
        self.assertNotIn("dinheiro", year.of_home(EXPENSES, PAID_ALL, PRICES, 2026, TODAY))

    def test_o_ano_que_passou_e_o_vazio(self):
        r = year.of_home(EXPENSES, {}, {}, 2025, TODAY, True)
        self.assertEqual((r["feito"]["n"], r["desde"], r["ate"], r["mais"], len(r["dinheiro"])), (1, "2025-12-20", "2025-12-31", [], 1))
        twice = {"dias": {"2026-02-01": [{"loja": "Feira Lume", "total": 9}], "2026-03-01": [{"loja": "Feira Lume", "total": 9}], "2026-04-01": [{"loja": "Atacadão", "total": 9}],
                          "2026-05-01": [{"loja": "atacadao", "total": 9}], "2026-06-01": [{"loja": "ATACADÃO", "total": 9}]}}
        self.assertEqual(year.of_home(twice, {}, {}, 2026, TODAY)["mais"], ["A loja mais visitada foi Atacadão: 3 compras."], "a mesma loja escrita de outro jeito")
        r = year.of_home(None, None, None, 2026, TODAY, True)
        self.assertEqual((r["feito"]["n"], r["desde"], r["dinheiro"]), (0, TODAY, []))


class TestTool(Scenario):
    def test_com_o_ano(self):
        S = self.S
        self.config(lista=[], correria=True)
        S.write_json(S.EXPENSES, EXPENSES)
        S.write_json(S.PAID_ALL, {"torto": 1})
        S.write_json(S.DAY_PRICES, {"torto": 1})
        r = json.loads(S.use_tool("indicadores", {"ano": 2026}, "CorrerIA"))
        self.assertEqual((r["feito"]["n"], "dinheiro" in r), (4, False))
        self.assertIn("dinheiro", json.loads(S.use_tool("indicadores", {"ano": 2026, "dinheiro": True}, "CorrerIA")))
        for x in (26, "2026", True):
            with self.assertRaisesRegex(S.ToolError, "4 números"):
                S.use_tool("indicadores", {"ano": x}, "CorrerIA")


if __name__ == "__main__":
    unittest.main()

"""O ano da casa: as compras de um ano (o ano.py) e a ferramenta indicadores com o ano; os valores só com dinheiro: true. Lojas, itens e preços
inventados."""
import json
import sys
import unittest

from support import APP, Cenario

if APP not in sys.path:
    sys.path.insert(0, APP)
from services import year_economia as ano  # noqa: E402

HOJE = "2026-12-14"
GASTOS = {"dias": {"2025-12-20": [{"loja": "Mercado Lua", "total": 50, "fonte": "nota"}],
                   "2026-07-02": [{"loja": "Mercado Sol", "total": 100, "fonte": "nota"}, {"loja": "mercado sol", "total": 7, "fonte": "item"}, {"loja": "Farmácia Lume", "total": 30, "fonte": "item"}],
                   "2026-11-05": [{"loja": "Mercado Sol", "total": 70.4, "fonte": "nota"}, {"loja": "", "total": 5, "fonte": "item"}, {"total": 0}, "x"],
                   "ontem": [{"loja": "Mercado Sol", "total": 1}], "2026-11-06": "x"}}
PAGOS = {"cafe": [["2026-07-02", 18.0, "Mercado Sol"], ["2026-11-05", 19.0, "Mercado Sol"]], "sal": [["2026-07-02", 3, ""]], "x": "y"}
PRECOS = {"cafe": {"nome": "Café Serra Azul", "dias": {"2026-07-01": [18.0, "Mercado Sol", 20.0], "2026-11-04": [18.5, "Mercado Sol", 20.5]}}}


class TestAno(unittest.TestCase):
    def test_o_ano(self):
        r = ano.da_casa(GASTOS, PAGOS, PRECOS, 2026, HOJE, True)
        self.assertEqual([x.replace("\u00a0", " ") for x in r.pop("dinheiro")], ["As compras somaram R$ 205.", "Você pagou R$ 4 a menos que a média das lojas."])
        self.assertEqual(r, {"app": "economia", "ano": 2026, "desde": "2026-01-01", "ate": HOJE, "pessoas": {}, "meses": {"2026-07": 2, "2026-11": 2},
                             "feito": {"n": 4, "um": "compra", "muitos": "compras"},
                             "mais": ["A loja mais visitada foi Mercado Sol: 2 compras.", "O que mais veio para casa foi Café Serra Azul: 2 vezes."]})
        self.assertNotIn("dinheiro", ano.da_casa(GASTOS, PAGOS, PRECOS, 2026, HOJE))

    def test_o_ano_que_passou_e_o_vazio(self):
        r = ano.da_casa(GASTOS, {}, {}, 2025, HOJE, True)
        self.assertEqual((r["feito"]["n"], r["desde"], r["ate"], r["mais"], len(r["dinheiro"])), (1, "2025-12-20", "2025-12-31", [], 1))
        r = ano.da_casa(None, None, None, 2026, HOJE, True)
        self.assertEqual((r["feito"]["n"], r["desde"], r["dinheiro"]), (0, HOJE, []))


class TestFerramenta(Cenario):
    def test_com_o_ano(self):
        S = self.S
        self.config(lista=[], correria=True)
        S.gravar_json(S.GASTOS, GASTOS)
        S.gravar_json(S.PAGOS, {"torto": 1})
        S.gravar_json(S.PRECOS_DIA, {"torto": 1})
        r = json.loads(S.usar_ferramenta("indicadores", {"ano": 2026}, "CorrerIA"))
        self.assertEqual((r["feito"]["n"], "dinheiro" in r), (4, False))
        self.assertIn("dinheiro", json.loads(S.usar_ferramenta("indicadores", {"ano": 2026, "dinheiro": True}, "CorrerIA")))
        for x in (26, "2026", True):
            with self.assertRaisesRegex(S.ErroFerramenta, "4 números"):
                S.usar_ferramenta("indicadores", {"ano": x}, "CorrerIA")


if __name__ == "__main__":
    unittest.main()

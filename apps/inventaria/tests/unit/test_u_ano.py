"""O ano da casa: o que entrou no inventário e o que foi vendido num ano (o ano.py) e a ferramenta indicadores com o ano; o valor das vendas só com
dinheiro: true. Itens e cômodos inventados."""
import json
import unittest
from datetime import date

from _boot import UnitBase, server as S

from services import ano_inventaria as ano
from ai import ferramentas_inventaria as F
from assistant import values_inventaria as values  # noqa: E402

HOJE = date(2026, 12, 9)
SALAS = [{"id": "coz", "name": "Cozinha"}, {"id": "sala", "name": "Sala"}]


def item(n, sala, dia, **k):
    return {"id": f"i{n}", "name": f"Item {n}", "room": sala, "createdAt": f"{dia}T10:00:00-03:00", **k}


class Ano(unittest.TestCase):
    def test_o_ano(self):
        itens = [item(1, "coz", "2026-03-02"), item(2, "coz", "2026-07-02"), item(3, "sala", "2026-07-09"), item(4, "sala", "2025-11-09"), {"id": "x", "name": "Sem dia", "room": "coz"}]
        vend = [item(5, "coz", "2025-12-01", soldAt="2026-08-01", soldValue=1250.5), item(6, "foi", "2026-07-30", soldAt="2025-08-01", soldValue=9)]
        r = ano.da_casa(SALAS, itens, vend, 2026, HOJE)
        self.assertEqual(r, {"app": "inventario", "ano": 2026, "desde": "2026-01-01", "ate": "2026-12-09", "pessoas": {}, "meses": {"2026-03": 1, "2026-07": 3},
                             "feito": {"n": 4, "um": "item cadastrado", "muitos": "itens cadastrados"},
                             "mais": ["Onde mais entrou coisa foi Cozinha: 2 itens.", "1 item vendido."]})
        self.assertEqual(ano.da_casa(SALAS, itens, vend, 2026, HOJE, True)["dinheiro"], ["As vendas renderam R$ 1.250,50."])

    def test_o_ano_que_passou_e_o_vazio(self):
        r = ano.da_casa(SALAS, [item(4, "sala", "2025-11-09")], [], 2025, HOJE, True)
        self.assertEqual((r["feito"]["n"], r["desde"], r["ate"], r["mais"], r["dinheiro"]), (1, "2025-11-09", "2025-12-31", [], []))
        self.assertEqual(ano.da_casa([], [], [], 2026, HOJE)["desde"], "2026-12-09")


class Ferramenta(UnitBase):
    def test_com_o_ano(self):
        qual = S.news_today().year
        r = json.loads(F.chamar("indicadores", {"ano": qual}, None, "CorrerIA"))
        self.assertEqual((r["app"], r["ano"], "dinheiro" in r), ("inventario", qual, False))
        self.assertIn("dinheiro", json.loads(F.chamar("indicadores", {"ano": qual, "dinheiro": True}, None, "CorrerIA")))
        for x in (26, "2026", True):
            with self.assertRaisesRegex(values.ErroFerramenta, "4 números"):
                F.chamar("indicadores", {"ano": x}, None, "CorrerIA")


if __name__ == "__main__":
    unittest.main()

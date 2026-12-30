"""O ano da casa: o que entrou no inventário e o que foi vendido num ano (o ano.py) e a ferramenta indicadores com o ano; o valor das vendas só com
dinheiro: true. Itens e cômodos inventados."""
import json
import unittest
from datetime import date

from _boot import UnitBase, server as S

from services import year_inventaria as year
from ai import tools_inventaria as F
from assistant import values_inventaria as values  # noqa: E402

TODAY = date(2026, 12, 9)
LIVING_ROOMS = [{"id": "coz", "name": "Cozinha"}, {"id": "sala", "name": "Sala"}]


def item(n, living_room, day, **k):
    return {"id": f"i{n}", "name": f"Item {n}", "room": living_room, "createdAt": f"{day}T10:00:00-03:00", **k}


class Year(unittest.TestCase):
    def test_o_ano(self):
        items = [item(1, "coz", "2026-03-02"), item(2, "coz", "2026-07-02"), item(3, "sala", "2026-07-09"), item(4, "sala", "2025-11-09"), {"id": "x", "name": "Sem dia", "room": "coz"}]
        vend = [item(5, "coz", "2025-12-01", soldAt="2026-08-01", soldValue=1250.5), item(6, "foi", "2026-07-30", soldAt="2025-08-01", soldValue=9)]
        r = year.of_home(LIVING_ROOMS, items, vend, 2026, TODAY)
        self.assertEqual(r, {"app": "inventario", "ano": 2026, "desde": "2026-01-01", "ate": "2026-12-09", "pessoas": {}, "meses": {"2026-03": 1, "2026-07": 3},
                             "feito": {"n": 4, "um": "item cadastrado", "muitos": "itens cadastrados"},
                             "mais": ["Onde mais entrou coisa foi Cozinha: 2 itens.", "1 item vendido."]})
        self.assertEqual(year.of_home(LIVING_ROOMS, items, vend, 2026, TODAY, True)["dinheiro"], ["As vendas renderam R$ 1.250,50."])

    def test_o_ano_que_passou_e_o_vazio(self):
        r = year.of_home(LIVING_ROOMS, [item(4, "sala", "2025-11-09")], [], 2025, TODAY, True)
        self.assertEqual((r["feito"]["n"], r["desde"], r["ate"], r["mais"], r["dinheiro"]), (1, "2025-11-09", "2025-12-31", [], []))
        self.assertEqual(year.of_home([], [], [], 2026, TODAY)["desde"], "2026-12-09")


class Tool(UnitBase):
    def test_com_o_ano(self):
        which = S.news_today().year
        r = json.loads(F.call_fn("indicadores", {"ano": which}, None, "CorrerIA"))
        self.assertEqual((r["app"], r["ano"], "dinheiro" in r), ("inventario", which, False))
        self.assertIn("dinheiro", json.loads(F.call_fn("indicadores", {"ano": which, "dinheiro": True}, None, "CorrerIA")))
        for x in (26, "2026", True):
            with self.assertRaisesRegex(values.ToolError, "4 números"):
                F.call_fn("indicadores", {"ano": x}, None, "CorrerIA")


if __name__ == "__main__":
    unittest.main()

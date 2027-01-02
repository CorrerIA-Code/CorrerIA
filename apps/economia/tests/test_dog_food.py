"""Quanto dura a ração pelo porte dos cachorros da casa, até haver o ritmo das compras: na tela, no servidor e no que está acabando. Casa inventada."""
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario, category

FOOD = "Ração Rex adulto 15 kg"
HOUSES = ([{"porte": "mini"}], [{"porte": "grande"}], [{"gramas": 300}], [{"porte": "medio"}, {"gramas": 120}], [{}], [{"porte": "elefante"}])


class DogFood(Scenario):
    def cfg(self, dogs, count=None, **item):
        return {"lista": [{"produto": FOOD, "compras": [], **item}], "perfil": {"pets": {"cachorro": len(dogs) if count is None else count}, "caes": dogs}, "categorias": ["petshops"]}

    def test_o_pinscher_e_o_labrador(self):
        days = [self.S.dog_food.bag_days(self.cfg(d), FOOD) for d in HOUSES]
        self.assertEqual(days, [214, 40, 50, 42, None, None])
        self.assertIsNone(self.S.dog_food.bag_days(self.cfg([{"porte": "grande"}], 2), FOOD), "falta o porte do outro")
        for other in ("Ração para gatos 10 kg", "Ração úmida Rex 100 g", "Arroz 5 kg"):
            self.assertIsNone(self.S.dog_food.bag_days(self.cfg([{"porte": "grande"}]), other))

    def test_o_primeiro_saco_ja_diz_quando_acaba(self):
        cfg = self.cfg([{"gramas": 300}], compras=["2026-11-02"])
        self.assertEqual(self.S.item_end(cfg, cfg["lista"][0]), {"quando": "2026-12-22", "desde": "2026-11-02", "de": "ritmo"})
        cfg["lista"][0]["compras"] = ["2026-10-03", "2026-11-02"]
        self.assertEqual(self.S.item_end(cfg, cfg["lista"][0])["quando"], "2026-12-02", "com duas compras, vale o ritmo")

    def test_pela_ia(self):
        self.config(lista=[{"produto": FOOD}], perfil={"adultos": 2}, correria=True)
        self.assertIn("374 g por dia", self.S.use_tool("mudar_opcoes", {"racao_dos_cachorros": ["grande"]}, "Claude"))
        self.assertEqual(self.S.load_config()["perfil"]["pets"]["cachorro"], 1)
        self.assertIn("dura uns 40 dias", self.S.use_tool("preco", {"produto": FOOD}, "Claude"))
        with self.assertRaisesRegex(self.S.schema.ToolError, "porte"):
            self.S.use_tool("mudar_opcoes", {"racao_dos_cachorros": ["enorme"]}, "Claude")

    def test_a_tabela_ruim_e_recusada(self):
        good = self.S.dog_food.DOGS
        self.S.dog_food.check_dog_food(good)
        for bad in ({"kcal": 9}, {"densidade": "4"}, {"portes": good["portes"][::-1]}, {"portes": []}):
            with self.assertRaises(ValueError):
                self.S.dog_food.check_dog_food({**good, **bad})

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_a_mesma_conta_na_tela(self):
        S = self.S
        houses = [self.cfg(d, compras=[S.dates.today_br()]) for d in HOUSES]
        of = {"versao": 2, "gerado_em": S.dates.now(), "categorias": [category("petshops", [("patas", "Pet Patas", 1)])], "lista": [{"produto": FOOD, "base": {"quantidade": 15, "unidade": "kg"}, "precos": {"patas": 150}, "tamanhos": [{"rede": "patas", "quantidade": 25, "preco": 200, "embalagem": "25 kg"}]}]}
        run = "(function(){ var it = state.lista[0], e = itemEnd(it), m = bestSize({produto:it.produto, compras:[]}, {}, pricesOf(it.produto)); return [bagDays(it.produto), e && e.quando, JSON.stringify(m.html)]; })()"
        for cfg, (days, end, shown) in zip(houses, on_screen(*[{"cfg": c, "of": of, "run": run} for c in houses]), strict=True):
            mine = S.item_end(cfg, cfg["lista"][0])
            self.assertEqual((days or None, end), (S.dog_food.bag_days(cfg, FOOD), mine and mine["quando"]), cfg["perfil"])
            self.assertEqual("1 cachorro, dura" in shown or "2 cachorros, dura" in shown, bool(days), "a embalagem diz quanto dura para os cachorros da casa")


if __name__ == "__main__":
    unittest.main()

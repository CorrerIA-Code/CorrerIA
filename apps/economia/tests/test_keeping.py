"""O que estraga antes de acabar: o prazo de cada tipo, o Estragou e o congelador, na tela e no servidor. Casa inventada."""
import copy
import json
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario, category

NAMES = ("Iogurte natural 170 g", "Queijo minas frescal", "Queijo mussarela", "Alface crespa", "Batata 5 kg", "Batata palha", "Batata congelada", "Pão de queijo", "Pão de forma", "Pão francês", "Ovos 30 un", "Leite 1 L", "Leite pasteurizado 1 L", "Fralda M 80 un",
         "Detergente 500 ml", "Cebola", "Cebolinha", "Maçã", "Pãozinho", "")


class Keeping(Scenario):
    def house(self, item=None, **routine):
        self.config(lista=[{"produto": "Iogurte Flor 1 L", **(item or {})}], categorias=["mercados"], correria=True, perfil={"adultos": 1}, cotidiano={"estoque": "normal", **routine})
        self.offers({"versao": 2, "gerado_em": self.S.dates.now(), "categorias": [category("mercados", [("sol", "Mercado Sol", 0.8)])], "lista": [
            {"produto": "Iogurte Flor 1 L", "base": {"quantidade": 1, "unidade": "L"}, "precos": {"sol": 12}, "tamanhos": [{"rede": "sol", "quantidade": 4, "preco": 24, "embalagem": "Balde 4 L"}, {"rede": "sol", "quantidade": 0.5, "preco": 7, "embalagem": "Pote 500 ml"}]}]})

    def size(self):
        run = "(function(){ var it = state.lista[0], p = pricesOf(it.produto), m = bestSize(it, pace(it), p); return {dica:m.dica && m.dica.como, fora:m.nFora, txt:m.foraTxt, menor:m.menor && m.menor.como}; })()"
        return on_screen({"cfg": self.S.load_config(), "of": self.S.read_json(self.S.OFFERS, {}), "run": run})[0]

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_o_balde_de_iogurte_so_se_acabar_antes(self):
        self.house()
        got = self.size()
        self.assertEqual((got["dica"], got["fora"]), (None, 1), got)
        self.assertIn("iogurte dura uns 14 dias", got["txt"])
        self.house({"congela": True})
        self.assertEqual(self.size()["dica"], "Balde 4 L", "no congelador, vale o estoque da casa")
        self.house(dura={"iogurte": 60})
        self.assertEqual(self.size()["dica"], "Balde 4 L", "a casa manda no prazo")

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_o_estragou_sugere_o_menor(self):
        self.house({"congela": True, "compras": [self.S.dates.today_br()]})
        self.assertIn("pacote menor", self.S.use_tool("mudar_item", {"produto": "Iogurte Flor 1 L", "estragou": True}, "Claude"))
        self.assertEqual(self.S.load_config()["lista"][0]["estragou"], {"em": self.S.dates.today_br(), "q": 1, "un": "L"})
        got = self.size()
        self.assertEqual((got["dica"], got["menor"]), (None, "Pote 500 ml"), got)
        self.assertIn("estragou da última vez", self.S.use_tool("lista", {}, "Claude"))
        self.S.use_tool("mudar_item", {"produto": "Iogurte Flor 1 L", "estragou": False}, "Claude")
        self.assertNotIn("estragou", self.S.load_config()["lista"][0])

    def test_os_dias_pela_ia(self):
        self.house()
        self.S.use_tool("mudar_opcoes", {"quanto_dura": {"Iogurte": 10, "Fralda do bebê": 45}}, "Claude")
        self.assertEqual(self.S.keeping.own_days(self.S.load_config()), {"iogurte": 10, "fralda": 45})
        self.assertEqual(json.loads(self.S.use_tool("opcoes", {}, "Claude"))["quanto_dura"]["Iogurte"], 10)
        self.S.use_tool("mudar_opcoes", {"quanto_dura": {"Iogurte": 0}}, "Claude")
        self.assertEqual(self.S.keeping.keeps_for(self.S.load_config(), "Iogurte"), 14)
        with self.assertRaisesRegex(self.S.schema.ToolError, "Iogurte"):
            self.S.use_tool("mudar_opcoes", {"quanto_dura": {"Parafuso": 3}}, "Claude")

    def test_a_tabela_ruim_e_recusada(self):
        good = {k: self.S.keeping.KEEPING[k] for k in ("tipos", "outro", "nunca")}
        self.S.keeping.check_keeping(good)
        for change in (lambda d: d["tipos"][0].update(dias=0), lambda d: d["tipos"][0].update(palavras="(.*)*"), lambda d: d["tipos"].append(dict(d["tipos"][0])), lambda d: d.update(tipos=[])):
            data = copy.deepcopy(good)
            change(data)
            with self.assertRaises(ValueError):
                self.S.keeping.check_keeping(data)

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_o_mesmo_tipo_na_tela(self):
        cfg = {"lista": [], "cotidiano": {"dura": {"iogurte": 9, "fralda": 40, "queijo": "x"}}}
        mine = [self.S.keeping.keeps_for(cfg, {"produto": n}) for n in NAMES]
        self.assertEqual(on_screen({"cfg": cfg, "run": "%s.map(function(n){ return keepsFor({produto:n}); })" % json.dumps(NAMES)})[0], mine)
        self.assertEqual(mine, [9, 14, 28, 7, 60, None, None, None, 18, None, 35, None, 7, 40, None, 30, 7, 28, None, None])


if __name__ == "__main__":
    unittest.main()

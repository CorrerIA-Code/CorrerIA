"""Quanto rende: o preço por lavagem, dose, xícara ou metro, segundo a embalagem, na tela e no servidor. Produtos e lojas inventados."""
import random
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario, category
from test_same_bill import STORES, drawn_house

SOFTENER = "Amaciante 2 L"


class Yields(Scenario):
    def test_o_que_o_nome_diz(self):
        read = self.S.yields.read_yield
        for name, want in {"Amaciante Concentrado Flor 500ml 20 Lavagens": (20, "lavagem"), "Lava Roupas Sol 3 L rende até 30 lavagens": (30, "lavagem"), "Sabão em Pó 1,6kg": None, "Café Vale 500 g 50 xícaras": (50, "xícara"),
                           "Whey Lua 900g 30 doses": (30, "dose"), "Lava Roupas Cápsulas 27 un 27 lavagens": (27, "lavagem"), "Jogo de 6 Xícaras 200 ml": None, "Copo Dosador 2 doses": None, "Papel Higiênico 12 rolos 30 m": (360, "metro"),
                           "Kit 2 un Amaciante 500 ml 20 lavagens": None, "Kit 2 un Amaciante 500 ml 20 lavagens cada": (40, "lavagem"), "Papel Alumínio 30cm x 7,5m": None, "": None, None: None}.items():
            self.assertEqual(read(name), want, name)

    def house(self, other="Amaciante Vale 2 L 20 lavagens", prices=None):
        self.config(lista=[{"produto": SOFTENER}], categorias=["mercados"], correria=True)
        self.offers({"versao": 2, "gerado_em": self.S.dates.now(), "categorias": [category("mercados", [("sol", "Mercado Sol", 0.8), ("lua", "Mercado Lua", 1)])], "lista": [
            {"produto": SOFTENER, "base": {"quantidade": 2, "unidade": "L"}, "precos": prices or {"sol": {"preco": 14, "obs": "Vale 2 L", "nome": other}},
             "tamanhos": [{"rede": "lua", "quantidade": 0.5, "preco": 12.8, "embalagem": "Flor 500 ml", "nome": "Amaciante Concentrado Flor 500 ml 20 lavagens"}]}]})

    def test_o_concentrado_contra_o_comum(self):
        self.house()
        said = self.S.use_tool("preco", {"produto": SOFTENER}, "Claude")
        self.assertIn("Por lavagem, segundo a embalagem: Amaciante Concentrado Flor 500 ml 20 lavagens (20 lavagens) R$ 0,64 no Mercado Lua; Amaciante Vale 2 L 20 lavagens (20 lavagens) R$ 0,70 no Mercado Sol.", said)
        self.house(other="Amaciante Vale 2 L")
        self.assertNotIn("Por lavagem", self.S.use_tool("preco", {"produto": SOFTENER}, "Claude"), "com um só dizendo, não dá para comparar")

    def test_o_documento_guardado_nao_muda(self):
        self.house()
        kept = self.S.read_json(self.S.OFFERS, {})
        shown = self.S.tastes.without_disliked(kept)["lista"][0]
        self.assertEqual((shown["precos"]["sol"]["rende"], shown["tamanhos"][0]["rende"]), ([20, "lavagem"], [20, "lavagem"]))
        self.assertNotIn("rende", kept["lista"][0]["tamanhos"][0])

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_a_comparacao_da_tela_usa_o_que_rende(self):
        self.house()
        run = """(function(){ var it = state.lista[0], p = pricesOf(it.produto), m = bestSize(it, pace(it), p); return [m.dica && [m.dica.como, m.dica.q, m.dica.porUn, m.dica.un], yieldTxt(p[0].v, p[0].rende).replace(/\\u00a0/g, ' ')]; })()"""
        got = on_screen({"cfg": self.S.load_config(), "of": self.S.tastes.without_disliked(self.S.read_json(self.S.OFFERS, {})), "run": run})[0]
        self.assertEqual(got[1], "R$ 0,70 por lavagem, segundo a embalagem")
        self.house(prices={"sol": {"preco": 16, "obs": "Vale 2 L", "nome": "Amaciante Vale 2 L 20 lavagens"}})
        got = on_screen({"cfg": self.S.load_config(), "of": self.S.tastes.without_disliked(self.S.read_json(self.S.OFFERS, {})), "run": run})[0]
        self.assertEqual(got[0], ["Flor 500 ml", 0.5, 0.64, "lavagem"], "a escolha leva o tamanho de verdade")

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_a_mesma_conta_nos_dois_lados(self):
        from services import cheapest
        rnd, S, houses = random.Random(5), self.S, []
        for _ in range(12):
            cfg, of, similar = drawn_house(rnd, 25)
            for entry in of["lista"]:
                for store, value in entry["precos"].items():
                    if rnd.random() < 0.6:
                        entry["precos"][store] = dict(value if isinstance(value, dict) else {"preco": value}, nome=f"Lava Roupas Rex {rnd.choice([10, 20, 30])} {rnd.choice(['lavagens', 'lavagens', 'doses'])}")
                for t in entry.get("tamanhos") or []:
                    t["embalagem"] = rnd.choice(["Rex 2 kg", "Rex 2 kg 40 lavagens"])
            cfg["lojas"]["nao_compro"] = {rnd.choice(STORES): ["Produto A0"]}
            houses.append({"cfg": cfg, "of": S.yields.mark_yields(of), "similar": similar, "run":
                "state.lista.map(function(it){ var i = itemOf(it.produto), f = i && byYield(sizeOptions(i, pricesOf(it.produto))); return f && [f.un, f.linhas.map(function(o){ return [G[o.id].nome, o.total, o.rende[0], eachByYield(o.total, o.rende)]; }).sort()]; })"})
        compared = 0
        for house, screen in zip(houses, on_screen(*houses), strict=True):
            S.write_json(S.loose.SIMILAR, house["similar"])
            book = cheapest.Prices(house["cfg"], house["of"])
            for item, theirs in zip(house["cfg"]["lista"], screen, strict=True):
                found = S.yield_price.by_yield(book, item["produto"])
                mine = found and [found["un"], sorted([list(x) for x in {(r["loja"], r["preco"], r["rende"], r["cada"]) for r in found["linhas"]}])]
                self.assertEqual(mine, theirs and [theirs[0], sorted([list(x) for x in {tuple(r) for r in theirs[1]}])], item)
                compared += bool(found)
        self.assertGreater(compared, 50)


if __name__ == "__main__":
    unittest.main()

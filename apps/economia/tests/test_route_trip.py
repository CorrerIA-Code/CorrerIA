"""A ida de hoje no Roteiro: por onde já se passa, como se vai, o peso, mais de uma lista e quanto se tem (A lista 13; O roteiro 45, 61 e 64). A conta do
servidor contra a da tela, com a função de verdade dos dois lados. Lojas inventadas."""
import random
import unittest
from datetime import datetime, timedelta

from page_functions import HAS_NODE, on_screen
from support import Scenario, category

STORES = [("sol", "Mercado Sol", 0.8), ("norte", "Atacado Norte", 1.9), ("lua", "Mercado Lua", 3.1), ("serra", "Mercado Serra", 5.2)]
GOODS = [("Arroz Vale 5 kg", 5, "kg"), ("Água Fonte 5 L", 5, "L"), ("Café Lume 500 g", 500, "g"), ("Sabão Flor 1 kg", 1, "kg"), ("Leite Serra 1 L", 1, "L"),
         ("Açúcar Sol 1 kg", 1, "kg"), ("Pilha Norte", None, None), ("Óleo Vale 900 ml", 900, "ml")]


@unittest.skipUnless(HAS_NODE, "sem o Node para rodar a página")
class TripToday(Scenario):
    def ago(self, n):
        return (datetime.strptime(self.S.today_br(), "%Y-%m-%d") - timedelta(days=n)).strftime("%Y-%m-%d")

    def house(self, seed=0, **kw):
        draw = random.Random(seed)
        items = [{"produto": name, "compras": [self.ago(d + 30), self.ago(d)], "falta": self.S.today_br(), "listas": draw.choice((["l1"], ["l2"], ["l1", "l2"]))}
                 for name, d in zip([g[0] for g in GOODS], [28, 3, 35, 20, 31, 9, 1, 25], strict=True)]
        cfg = {"lista": items, "categorias": ["mercados"], "opcoes": {"listas": True}, "listas": [{"id": "l1", "nome": "Semanal", "comprados": []}, {"id": "l2", "nome": "Churrasco", "comprados": []}],
               "roteiro": {"paradas": 3, "listas": ["l1", "l2"]}, "correria": True, **kw}
        rows = []
        for name, q, u in GOODS:
            at = [s[0] for s in STORES if draw.random() < 0.8] or ["sol"]
            rows.append({"produto": name, "base": {"quantidade": q, "unidade": u} if q else None, "precos": {s: round(draw.uniform(4, 40), 2) for s in at},
                         "vistos": {s: {"em": self.S.now()} for s in at}})
        of = {"versao": 2, "gerado_em": self.S.now(), "categorias": [category("mercados", STORES)], "lista": rows}
        self.config(**cfg)
        self.offers(of)
        return cfg, of

    def page(self, house, trip, run="(function(){ var c = computeRoute(); return [c.rec.pl.ids, c.rec.pl.total, c.porK[0].pl.total]; })()", way=""):
        cfg, of = house
        cfg = {**cfg, "roteiro": {**cfg["roteiro"], **({"como": {"casa": way}} if way else {})}}
        start = f"ui.ida = Object.assign({{dia: todayISO(), passo: [], tenho: 0, fora: [], comum: []}}, {self.S.json.dumps(trip)})"
        return on_screen({"cfg": cfg, "of": of, "run": f"({start}, {run})"})[0]

    def server(self, **trip):
        plan = self.S.itinerary(self.S.house_prices(), lists=("l1", "l2"), **trip)
        return [plan["lojas"], plan["total"], plan["so_la"]["total"]]

    def test_ja_vou_passar_em(self):
        for seed in range(6):
            house = self.house(seed)
            for via in (["lua"], ["serra", "sol"]):
                page = self.page(house, {"passo": via})
                self.assertEqual(page, self.server(via=tuple(via)), (seed, via))
                passing = [s for s in page[0] if s in via]  # a em que nada vale a pena não vira parada
                self.assertEqual(page[0][:len(passing)], passing, "elas entram primeiro")

    def test_a_pe_ficam_as_lojas_perto(self):
        for way, near in (("pe", {"sol"}), ("bici", {"sol", "norte", "lua"})):
            page = self.page(self.house(3), {}, way=way)
            self.assertEqual(page, self.server(way=way))
            self.assertLessEqual(set(page[0]), near)

    def test_sem_loja_perto_fica_a_mais_perto(self):
        self.assertEqual(self.S.within({"lua": 3.1, "serra": 5.2}, "pe"), {"lua"})
        self.assertEqual(self.S.within({"lua": 3.1, "serra": 5.2}, "carro"), {"lua", "serra"})

    def test_quanto_pesa(self):
        """O que não diz o tamanho fica de fora da soma; de carro, nada é dito."""
        house = self.house(1)
        text = self.page(house, {}, "weightTxt(computeRoute().comPreco, 'pe')", way="pe")
        self.assertRegex(text, r"^São uns \d+ quilos\. .*Água Fonte 5 L.* melhor na entrega\.$")
        self.assertIn(text, self.S.use_tool("roteiro", {"como_vai": "a pé", "listas": ["Semanal", "Churrasco"]}, "Claude"))
        self.assertEqual(self.page(house, {}, "weightTxt(computeRoute().comPreco, 'carro')"), "")

    def test_duas_listas_somam_o_que_esta_nas_duas(self):
        cfg, of = self.house(2)
        cfg["lista"][0].update(listas=["l1", "l2"], qtd=2)
        cfg["lista"][1].update(listas=["l2"])
        self.config(**cfg)
        want = {GOODS[0][0]: 4, GOODS[1][0]: 1}
        got = self.page((cfg, of), {}, "computeRoute().itens.reduce(function(o, x){ o[x.it.produto] = x.n; return o; }, {})")
        here = {t["produto"]: t["n"] for t in self.S.takes(self.S.house_prices(), lists=("l1", "l2"))}
        for name, n in want.items():
            self.assertEqual((got[name], here[name]), (n, n))
        self.assertEqual({t["produto"]: t["n"] for t in self.S.takes(self.S.house_prices(), lists=("l1",))}.get(GOODS[1][0]), None)

    def test_cada_lista_recebe_a_marca(self):
        cfg, of = self.house(2)
        cfg["lista"] = [{**cfg["lista"][0], "listas": ["l1", "l2"]}, {**cfg["lista"][1], "listas": ["l2"]}]
        marks = on_screen({"cfg": cfg, "of": of, "run": "(purchaseToday(state.lista.slice(), listsOfKey(purchaseList()).map(listObj)), state.listas.map(function(l){ return l.comprados; }))"})[0]
        rice, water = self.S.norm(GOODS[0][0]), self.S.norm(GOODS[1][0])
        self.assertEqual(marks, [[rice], [rice, water]])

    def test_o_que_cabe_no_que_eu_tenho(self):
        for seed in range(5):
            house = self.house(seed)
            whole = self.server()[1]
            for part in (0.4, 0.75):
                money = round(whole * part, 2)
                page = self.page(house, {"tenho": money}, "(fitMoney(), [ui.ida.fora.toSorted(), computeRoute().rec ? computeRoute().rec.pl.total : 0])")
                plan, later, _ = self.S.fits_money.plan(self.S.house_prices(), money, lists=("l1", "l2"))
                self.assertEqual(page, [sorted(later), plan["total"] if plan else 0], (seed, part))
                self.assertLessEqual(page[1], money)

    def test_o_que_acabou_entra_primeiro(self):
        """O que ainda dura fica para depois antes do que já acabou."""
        line = [{"item": {"produto": n}, "valor": v} for n, v in (("Acabou", 30), ("Dura muito", 5), ("Sem ritmo", 50), ("Dura pouco", 9))]
        self.assertEqual(self.S.can_wait(line, {"acabou": -2, "dura muito": 40, "dura pouco": 3}), ["dura muito", "dura pouco", "sem ritmo", "acabou"])

    def test_o_que_veio_fora_da_lista(self):
        """O roteiro 65: entra como comprado, sem passar pela lista, e o total da compra conta com ele."""
        house = self.house(1)
        run = """(function(){ setPURCHASE({chave:'sol|l1+l2', loja:'sol', lista:'l1+l2', nome:'Mercado Sol', itens:[], ok:[], extras:[{n:'Chocolate Lua', v:8.5}, {n:'Pão Sol', v:0}]});
          finishPurchase(); var h = state.historico.map(function(x){ return [x.produto, x.compras.length]; }); return [h, state.lista.length, document.getElementById('toast').textContent]; })()"""
        history, kept, said = self.page(house, {}, run)
        self.assertEqual((history, kept), ([["Chocolate Lua", 1], ["Pão Sol", 1]], len(GOODS)))
        text = self.S.use_tool("comprei", {"produto": "Chocolate Lua", "fora_da_lista": True, "preco_pago": 8.5}, "Claude")
        self.assertIn("ficou no histórico", text)
        cfg = self.S.load_config()
        self.assertEqual(([i["produto"] for i in cfg["historico"]], len(cfg["lista"])), (["Chocolate Lua"], len(GOODS)))
        self.assertEqual(self.S.paid_for("Chocolate Lua")[0][1], 8.5)
        with self.assertRaises(self.S.ToolError):
            self.S.use_tool("comprei", {"produto": "Chocolate Lua"}, "Claude")

    def test_a_ferramenta(self):
        self.house(1)
        text = self.S.use_tool("roteiro", {"ja_passo_em": ["Mercado Lua"], "tenho": 60}, "Claude")
        self.assertIn("Só por onde já passa", text)
        self.assertIn("ficam para depois", text)
        for bad in ({"como_vai": "voando"}, {"ja_passo_em": ["Loja Nenhuma"]}, {"tenho": -5}, {"listas": ["Festa"]}):
            with self.assertRaises(self.S.ToolError, msg=bad):
                self.S.use_tool("roteiro", bad, "Claude")


if __name__ == "__main__":
    unittest.main()

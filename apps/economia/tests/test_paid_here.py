"""O que a casa pagou vale como o preço da loja que a busca não trouxe, e o item sem preço nenhum vai para a loja em que costuma sair mais barato: a mesma
resposta na tela e no servidor, com a função de verdade dos dois lados e em casas sorteadas. Casa inventada."""
import random
import unittest
from collections import Counter
from datetime import datetime, timedelta

from page_functions import HAS_NODE, on_screen
from support import Scenario, category
from test_own_price import own_prices
from test_same_account import with_choices
from test_same_bill import NAMES, STORES, drawn_house

COFFEE, SOAP = "Café Lume 500 g", "Sabão Flor 1 kg"
ON_SCREEN = """(function(){
  setLastPaid(%s); setDAYPRICES(%s);
  var line = function(z){ return [z.x.it.produto, G[z.y.id].nome, z.v]; }, c = computeRoute(true), pl = c.rec && c.rec.pl, out = function(y, n){ return [G[y.id].nome, costOf(y, n), y.pago || '']; };
  var there = pl ? usualStops(c.semPreco, pl.ids, state.roteiro.paradas, function(){ return true; }) : {};
  return {itens: state.lista.map(function(it){ var t = takeOf(it); return {lista: pricesOf(it.produto, t.n).map(function(y){ return out(y, t.n); }), levar: t.p.map(function(y){ return out(y, t.n); }),
      parte: partOf(it.produto).filter(function(y){ return y.motivo === 'pago'; }).map(function(y){ return [G[y.id].nome, y.v, y.pago]; }), costuma: usualOf(it.produto)}; }),
    roteiro: pl && [pl.total, pl.online.concat.apply(pl.online, pl.ids.map(function(id){ return pl.lojas[id]; })).map(line).sort()],
    paradas: Object.keys(there).sort().map(function(id){ return [id, there[id].map(function(z){ return z.x.it.produto; })]; }), lista: usualOfList()};
})()"""


class PaidHere(Scenario):
    def day(self, back):
        return (datetime.strptime(self.S.dates.today_br(), "%Y-%m-%d") - timedelta(days=back)).strftime("%Y-%m-%d")

    def house(self, item=None, prices=None):
        self.config(lista=[{"produto": COFFEE, **(item or {})}, {"produto": SOAP}], categorias=["mercados"], correria=True)
        self.offers({"versao": 2, "gerado_em": self.S.dates.now(), "categorias": [category("mercados", [("sol", "Mercado Sol", 0.8), ("vila", "Mercadinho da Vila", 0.3)])],
                     "lista": [{"produto": COFFEE, "base": {"quantidade": 0.5, "unidade": "kg"}, "precos": {"sol": 20} if prices is None else prices}]})

    def pay(self, name, back, price, store):
        self.S.store_paid({"data": self.day(back), "loja": store, "itens": [{"produto": name, "preco": price}]})

    def coffee(self, n=1):
        from services import cheapest
        return [(r["loja"], r["total"], r.get("a_parte")) for r in cheapest.house_prices().ranked(COFFEE, n)]

    def test_a_loja_sem_site_ganha_o_que_se_pagou(self):
        self.house()
        self.pay(COFFEE, 3, 18.5, "Mercadinho da Vila")
        self.pay(COFFEE, 2, 15, "Mercado Sol")
        self.assertEqual(self.coffee(2), [("Mercadinho da Vila", 37, None), ("Mercado Sol", 40, None)], "onde a busca trouxe preço, vale o dela")
        said = self.S.use_tool("preco", {"produto": COFFEE}, "Claude")
        self.assertIn("a casa pagou, em " + self.S.dates.br_date(self.day(3)), said)
        self.assertIn("a casa pagou, em", self.S.use_tool("roteiro", {}, "Claude"))

    def test_sem_a_busca_trazer_nada(self):
        self.house(prices={})
        self.pay(COFFEE, 3, 18.5, "Mercadinho da Vila")
        self.assertEqual(self.coffee(), [("Mercadinho da Vila", 18.5, None)])

    def test_depois_de_um_mes_fica_a_vista_e_sai_da_conta(self):
        self.house()
        self.pay(COFFEE, 31, 9, "Mercadinho da Vila")
        self.assertEqual(self.coffee(), [("Mercado Sol", 20, None), ("Mercadinho da Vila", 9, "pago_antes")])
        self.pay(COFFEE, 30, 9, "Mercadinho da Vila")
        self.assertEqual(self.coffee()[0][0], "Mercadinho da Vila")

    def test_a_outra_embalagem_e_a_loja_que_a_casa_nao_conhece_ficam_de_fora(self):
        self.house({"levou": {self.day(3): {"x": 2}}})
        self.pay(COFFEE, 3, 18.5, "Mercadinho da Vila")
        self.pay(COFFEE, 4, 10, "Loja da Praia")
        self.assertEqual(self.coffee(), [("Mercado Sol", 20, None)])

    def test_nao_entra_no_historico_de_precos(self):
        self.house()
        self.pay(COFFEE, 0, 5, "Mercadinho da Vila")
        self.S.note_prices()
        kept = self.S.read_json(self.S.DAY_PRICES, {})
        self.assertEqual(kept["cafe lume 500 g"]["dias"][self.day(0)][:2], [20, "Mercado Sol"])

    def won(self, name, *stores):
        kept = self.S.read_json(self.S.DAY_PRICES, {}) or {}
        kept[self.S.text.norm(name)] = {"nome": name, "dias": {self.day(k + 1): [10, s] for k, s in enumerate(stores)}}
        self.S.write_json(self.S.DAY_PRICES, kept)

    def test_onde_costuma_sair_mais_barato(self):
        self.house()
        self.won(SOAP, *["Mercado Sol"] * 8, *["Mercadinho da Vila"] * 3)
        self.assertIn("costuma sair mais barato no Mercado Sol: em 8 de 11 vezes", self.S.use_tool("lista", {}, "Claude"))
        self.assertIn(f"{SOAP} (costuma sair mais barato ali, em 8 de 11 vezes)", self.S.use_tool("roteiro", {}, "Claude"))
        self.won(COFFEE, "Mercado Sol", "Mercado Sol")
        self.assertIn("foi Mercado Sol: 10 de 13", self.S.use_tool("historico_precos", {}, "Claude"))
        self.won(SOAP, *["Mercado Sol"] * 3, *["Mercadinho da Vila"] * 3)
        self.assertNotIn("costuma sair mais barato", self.S.use_tool("lista", {}, "Claude"), "sem uma loja que ganhe mais da metade, nada")
        self.won(SOAP, *["Mercado Sol"] * 3)
        self.assertNotIn("costuma sair mais barato", self.S.use_tool("lista", {}, "Claude"), "três dias é pouco")

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_a_mesma_conta_nos_dois_lados(self):
        import json

        from services import cheapest, paid_here, price_history, shopping_account, spending, usual_store
        rnd, S, houses, kept = random.Random(20270104), self.S, [], []
        S.tastes.home_tastes = lambda cfg, already=False: {"amados": [], "odiados": []}
        for _ in range(20):
            cfg, of, similar = drawn_house(rnd, 30)
            cfg, of = own_prices(rnd, *with_choices(rnd, cfg, of), S.dates.today_br())
            paid, days = {}, {}
            for item, entry in zip(cfg["lista"], of["lista"], strict=True):
                key = S.text.norm(item["produto"])
                if rnd.random() < 0.25:
                    entry["precos"], entry["tamanhos"] = {}, []
                if rnd.random() < 0.6:
                    paid[key] = sorted([self.day(rnd.choice([1, 5, 30, 31, 200, 400])), round(rnd.uniform(4, 16), 2), NAMES[rnd.choice(STORES)]] for _ in range(rnd.randint(1, 4)))
                    if rnd.random() < 0.2:
                        item["levou"] = {paid[key][0][0]: {"x": 3}}
                if rnd.random() < 0.7:
                    stores = [NAMES[s] for s in rnd.sample(STORES, 2)]
                    days[key] = {"nome": item["produto"], "dias": {self.day(k): [10, stores[rnd.random() < 0.3]] for k in range(1, rnd.randint(3, 110), rnd.choice([1, 9]))}}
            last = {i["produto"]: {"dia": "", "lojas": paid_here.last_by_store(paid.get(S.text.norm(i["produto"])))} for i in cfg["lista"]}
            shown = {k: [[d, *v] for d, v in sorted(h["dias"].items())] for k, h in days.items()}
            houses.append({"cfg": cfg, "of": of, "similar": similar, "run": ON_SCREEN % (json.dumps(last), json.dumps(shown))})
            kept.append((paid, days))
        seen = Counter()
        for house, (paid, days), screen in zip(houses, kept, on_screen(*houses), strict=True):
            S.write_json(S.loose.SIMILAR, house["similar"])
            S.write_json(spending.PAID_ALL, paid)
            S.write_json(price_history.DAY_PRICES, days)
            book = cheapest.Prices(house["cfg"], house["of"])
            for item, theirs in zip(house["cfg"]["lista"], screen["itens"], strict=True):
                taken = shopping_account.take(book, item)
                rows = book.ranked(item["produto"], taken["n"])
                self.assertEqual([[r["loja"], r["total"], r.get("pago") or ""] for r in rows if not r.get("a_parte")], theirs["lista"], item)
                self.assertEqual([[r["loja"], r["total"], r.get("pago") or ""] for r in taken["rows"]], theirs["levar"], item)
                self.assertEqual(sorted([r["loja"], r["preco"], r["pago"]] for r in rows if r.get("a_parte") == paid_here.OLD), sorted(theirs["parte"]), item)
                self.assertEqual(usual_store.usual_of(book.days.get(S.text.norm(item["produto"]))), theirs["costuma"], item)
                seen.update(r.get("a_parte") or "conta" for r in rows if r.get("pago"))
            plan = shopping_account.itinerary(book)
            self.assertEqual([plan["total"], sorted([x["item"]["produto"], x["loja"]["loja"], x["valor"]] for x in plan["linhas"])], screen["roteiro"])
            self.assertEqual([[k, [t["produto"] for t, _ in v]] for k, v in sorted(plan["costuma"].items())], screen["paradas"])
            self.assertEqual(usual_store.usual_of_list(house["cfg"], usual_store.kept_days()), screen["lista"])
            seen["parada"] += len(plan["costuma"])
        self.assertGreater(min(seen["conta"], seen["pago_antes"], seen["parada"]), 10, seen)


if __name__ == "__main__":
    unittest.main()

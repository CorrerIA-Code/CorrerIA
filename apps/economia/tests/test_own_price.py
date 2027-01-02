"""O que é só desta casa no preço, na tela e no servidor, com a função de verdade dos dois lados e em casas sorteadas: a faixa da quantidade, o desconto de um
produto só, o cupom guardado, o produto que não é este e o que a casa não compra numa loja. A mesma loja e o mesmo centavo na lista, no que levar e no
Roteiro. Casa inventada."""
import random
import unittest
from collections import Counter

from page_functions import HAS_NODE, on_screen
from support import Scenario
from test_same_account import with_choices
from test_same_bill import STORES, drawn_house

BENEFITS = ("10% em {}", "R$ 3 em {}", "15% de desconto", "R$ 5 de desconto", "R$ 12 acima de R$ 60", "20% em {} acima de R$ 40", "Leve 3 pague 2", "até 50% em {}", "5% em tudo")
ON_SCREEN = """(function(){
  var line = function(z){ return [z.x.it.produto, G[z.y.id].nome, z.v]; }, c = computeRoute(true), pl = c.rec && c.rec.pl;
  return {itens: state.lista.map(function(it){
      var t = takeOf(it), p = pricesOf(it.produto, t.n);
      return {lista: p.map(function(y){ return [G[y.id].nome, costOf(y, t.n), y.v, y.meu || '', nextTier(y, t.n)]; }), levar: t.p.map(function(y){ return [G[y.id].nome, costOf(y, t.n)]; })};
    }),
    roteiro: pl ? {total: pl.total, linhas: pl.online.concat.apply(pl.online, pl.ids.map(function(id){ return pl.lojas[id]; })).map(line).sort(),
      cupons: Object.keys(pl.cupons).sort().map(function(id){ var k = pl.cupons[id]; return [id, k.cupom.beneficio, k.vale, k.falta]; })} : null};
})()"""


def own_prices(rnd, cfg, of, today):
    """A casa com o que só ela sabe do preço."""
    found = {e["produto"]: e for e in of["lista"]}
    for item in cfg["lista"]:
        entry = found[item["produto"]]
        stores = list(entry["precos"])
        if rnd.random() < 0.3:
            item["desconto"] = {**rnd.choice([{"pct": 10}, {"pct": 7.5}, {"valor": 2}, {"valor": 30}]), **({"rede": rnd.choice(stores)} if rnd.random() < 0.5 else {})}
        if rnd.random() < 0.3:
            item["faixas"] = [{"rede": rnd.choice(stores), "n": rnd.choice([2, 3, 6]), "preco": round(rnd.uniform(3, 9), 2), "em": rnd.choice([today, "2020-01-01"])}]
        if rnd.random() < 0.3:
            store = rnd.choice(stores)
            value = entry["precos"][store]
            entry["precos"][store] = dict(value if isinstance(value, dict) else {"preco": value}, faixas=[{"n": 3, "preco": 6.35}, {"n": 12, "preco": 4.05}])
        if rnd.random() < 0.2:
            store = rnd.choice(stores)
            value = entry["precos"][store]
            item["recusados"] = [{"rede": store, "nome": (value.get("nome") or "") if isinstance(value, dict) else "", "link": ""}]
    names = [i["produto"] for i in cfg["lista"]]
    cfg["cupons_meus"] = [{"id": str(k), "rede": rnd.choice(STORES), "beneficio": rnd.choice(BENEFITS).format(rnd.choice(names)), **({"usado": today} if rnd.random() < 0.1 else {})} for k in range(8)]
    cfg["lojas"]["nao_compro"] = {rnd.choice(STORES): [rnd.choice(names), "carne"]}
    return cfg, of


@unittest.skipUnless(HAS_NODE, "sem o Node")
class OwnPrice(Scenario):
    HOUSES, ITEMS = 24, 30

    def test_a_mesma_conta_nos_dois_lados(self):
        from services import cheapest, item_fields, shopping_account
        rnd, S, houses = random.Random(20270103), self.S, []
        S.tastes.home_tastes = lambda cfg, already=False: {"amados": [], "odiados": []}
        for _ in range(self.HOUSES):
            cfg, of, similar = drawn_house(rnd, self.ITEMS)
            cfg, of = own_prices(rnd, *with_choices(rnd, cfg, of), S.dates.today_br())
            houses.append({"cfg": cfg, "of": of, "similar": similar, "run": ON_SCREEN})
        mine, more, order = Counter(), 0, 0
        for house, screen in zip(houses, on_screen(*houses), strict=True):
            S.write_json(S.loose.SIMILAR, house["similar"])
            book = cheapest.Prices(house["cfg"], house["of"])
            for item, theirs in zip(house["cfg"]["lista"], screen["itens"], strict=True):
                n = item_fields.price_times(item, book.entry(item["produto"]).get("base"))
                taken = shopping_account.take(book, item)
                rows = [r for r in book.ranked(item["produto"], taken["n"]) if not r.get("a_parte")]
                self.assertEqual([[r["loja"], r["total"], r["preco"], r.get("meu") or "", r.get("mais")] for r in rows], theirs["lista"], (item, n))
                self.assertEqual([[r["loja"], r["total"]] for r in taken["rows"]], theirs["levar"], item)
                for r in rows:
                    mine[r.get("meu")] += 1
                    more += bool(r.get("mais"))
            plan = shopping_account.itinerary(book)
            self.assertEqual(plan["total"], screen["roteiro"]["total"])
            self.assertEqual(sorted([line["item"]["produto"], line["loja"]["loja"], line["valor"]] for line in plan["linhas"]), screen["roteiro"]["linhas"])
            self.assertEqual([[k, c["cupom"]["beneficio"], c["vale"], c["falta"]] for k, c in sorted(plan["cupons"].items())], screen["roteiro"]["cupons"])
            order += sum(bool(c["vale"]) for c in plan["cupons"].values())
        self.assertGreater(min(more, order, mine["desconto"] // 10, mine["cupom"]), 5, f"o sorteio tem de ter o que comparar: {more} dicas, {order} cupons na compra toda, {dict(mine)}")


if __name__ == "__main__":
    unittest.main()

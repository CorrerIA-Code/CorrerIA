"""A conta da compra na tela (web/helpers/shopping-account.js) e no servidor (services/shopping_account.py), com a função de verdade dos dois lados, em
casas sorteadas: o que levar, quantos, em qual loja e quanto dá; o Roteiro; o Quanto pagou?; e quando o item acaba. Com a loja, o tamanho e o similar
escolhidos e com o item que acabou de entrar. Casa inventada."""
import random
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario, category
from test_same_bill import STORES, drawn_house

OLD, NEW, SINCE = "2026-11-02T09:00:00-03:00", "2026-11-02T10:00:00-03:00", "2026-11-02T09:30:00-03:00"
ON_SCREEN = """(function(){
  var line = function(z){ return [z.x.it.produto, z.x.n, G[z.y.id].nome, z.v]; }, c = computeRoute(true), pl = c.rec && c.rec.pl;
  return {itens: state.lista.map(function(it){
      var t = takeOf(it), paid = itemPaid(it), p = pricesOf(it.produto, qtyOf(it)), r = summaryPrice({it: it, r: pace(it)}, p);
      return {n: t.n, lojas: t.p.map(function(y){ return [G[y.id].nome, costOf(y, t.n)]; }), pagou: [paid.n, paid.loja ? G[paid.loja].nome : '', paid.loja ? paid.precos[paid.loja] : 0],
        resumida: r ? [G[r.id].nome, r.v] : [], ritmo: pace(it).media || null, levou: takenOn(Object.assign({}, it, {levou: undefined}), '2026-10-20')};
    }),
    roteiro: pl ? {total: pl.total, linhas: pl.online.concat.apply(pl.online, pl.ids.map(function(id){ return pl.lojas[id]; })).map(line).sort(), fora: pl.fora.length, sem: c.semPreco.length} : null};
})()"""


def with_choices(rnd, cfg, of):
    """A casa com o que as pessoas fazem nela: escolhem a loja, o tamanho ou o similar, e põem um item hoje."""
    found = {e["produto"]: e for e in of["lista"]}
    for item in cfg["lista"]:
        entry, what = found[item["produto"]], rnd.random()
        entry["vistos"] = {s: {"em": rnd.choice([OLD, NEW])} for s in [*entry["precos"], *[t["rede"] for t in entry.get("tamanhos") or []]]}
        store = rnd.choice(list(entry["precos"]))
        entry["similares"] = [{"rede": s, "nome": f"Parente {s}", "preco": round(rnd.uniform(4, 20), 2), "quantidade": 1, "unidade": "kg"} for s in rnd.sample(STORES, 2)]
        if what < 0.2:
            item["escolha"] = {"rede": store, "q": None, "obs": ""}
        elif what < 0.4 and entry.get("tamanhos"):
            size = rnd.choice(entry["tamanhos"])
            item["escolha"] = {"rede": size["rede"], "q": size["quantidade"], "q_base": 1, "obs": ""}
        elif what < 0.5:
            similar = entry["similares"][0]
            item.update(similares=True, escolha={"rede": similar["rede"], "sim": True, "q": 1, "obs": similar["nome"]})
        if rnd.random() < 0.25:
            item["desde"] = SINCE
        item["compras"] = sorted(rnd.sample([f"2026-10-{d:02d}" for d in range(1, 29)], rnd.randint(0, 4)))
    cfg["roteiro"] = {"paradas": rnd.randint(1, 4), "escopo": "tudo"}
    return cfg, of


@unittest.skipUnless(HAS_NODE, "sem o Node")
class SameAccount(Scenario):
    HOUSES, ITEMS = 24, 40

    def test_a_tela_e_o_servidor_dao_a_mesma_conta(self):
        from services import cheapest, item_record, shopping_account
        rnd, S, houses = random.Random(20270102), self.S, []
        S.tastes.home_tastes = lambda cfg, already=False: {"amados": [], "odiados": []}
        for _ in range(self.HOUSES):
            cfg, of, similar = drawn_house(rnd, self.ITEMS)
            cfg, of = with_choices(rnd, cfg, of)
            houses.append({"cfg": cfg, "of": of, "similar": similar, "run": ON_SCREEN})
        chosen = several = outside = 0
        for house, screen in zip(houses, on_screen(*houses), strict=True):
            S.write_json(S.loose.SIMILAR, house["similar"])
            book = cheapest.Prices(house["cfg"], house["of"])
            for item, there in zip(house["cfg"]["lista"], screen["itens"], strict=True):
                mine = shopping_account.take(book, item)
                rows, name = [[r["loja"], r["total"]] for r in mine["rows"]], (item["produto"], item.get("escolha"))
                self.assertEqual((mine["n"], rows), (there["n"], there["lojas"]), name)
                self.assertEqual(there["pagou"][:2], [mine["n"], rows[0][0] if rows else ""], name)
                self.assertEqual(there["resumida"], rows[0] if rows else [], name)
                self.assertEqual((item_record.pace(item) or {}).get("media"), there["ritmo"], name)
                chosen += mine["escolha"]
            plan, there = shopping_account.itinerary(book), screen["roteiro"]
            self.maxDiff = 2000
            self.assertEqual(sorted([x["item"]["produto"], x["item"]["n"], x["loja"]["loja"], x["valor"]] for x in plan["linhas"]), sorted(there["linhas"]))
            self.assertEqual((plan["total"], len(plan["fora"]), len(plan["sem_preco"])), (there["total"], there["fora"], there["sem"]))
            several += len(plan["lojas"]) > 1
            outside += bool(plan["fora"])
        self.assertGreater(min(chosen // 20, several, outside), 5, "o sorteio tem de ter as escolhas, as paradas e o que fica de fora")


MILK, PACK, OIL = "Leite Aurora 1 L", "Caixa com 12", "Ração Rex 10 kg"


class House(Scenario):
    """Uma casa pequena, a mesma na tela e no servidor."""

    def house(self, *items, offers, categories=("mercados",), **more):
        cfg = {"categorias": ["mercados"], "correria": True, "baixou_aviso": True, "lista": list(items), **more}
        of = {"versao": 2, "gerado_em": self.S.now(), "categorias": list(categories), "lista": offers}
        self.config(**cfg)
        self.offers(of)
        return {"cfg": cfg, "of": of}

    def screen(self, house, run):
        return on_screen({**house, "run": run})[0]

    def milk(self, **item):
        return self.house({"produto": MILK, "qtd": 3, **item}, categories=[category("mercados", [("sol", "Mercado Sol", 0.5), ("lua", "Mercado Lua", 0.7)])], offers=[
            {"produto": MILK, "base": {"quantidade": 1, "unidade": "L"}, "precos": {"sol": 5, "lua": 6},
             "tamanhos": [{"rede": "lua", "quantidade": 12, "preco": 36, "embalagem": PACK, "unidade": "L"}]}])


@unittest.skipUnless(HAS_NODE, "sem o Node")
class OneAnswer(House):
    """O que já respondeu de um jeito na tela e de outro na Conversa, no CorrerIA e no sensor."""

    def test_a_embalagem_que_compensa_e_uma_pergunta(self):
        house = self.milk()
        self.assertEqual(self.screen(house, "computeRoute(true).rec.pl.total"), 15)
        text = self.screen(house, "(function(){ var it = state.lista[0]; return packTxt(takeOf(it), bestSize(it, pace(it), pricesOf(it.produto, 3)).dica); })()")
        self.assertIn("Caixa com 12 no Mercado Lua: R$ 21,00 a mais agora, R$ 2,00 a menos por litro", text.replace("\u00a0", " "))
        self.assertIn("Roteiro recomendado: R$ 15,00 em 1 parada.\n1. Mercado Sol, R$ 15,00: 3 × Leite Aurora 1 L R$ 15,00.", self.S.use_tool("roteiro", {}, "Claude"))
        self.assertEqual(self.S.list_states()["sensor.economia_melhor_loja"]["attributes"]["total"], 15)

    def test_a_embalagem_que_a_pessoa_levou_vale_em_tudo(self):
        house = self.milk(escolha={"rede": "lua", "q": 12, "q_base": 1, "obs": PACK})
        self.assertEqual(self.screen(house, "[computeRoute(true).rec.pl.total, itemPaid(state.lista[0]).loja, itemPaid(state.lista[0]).precos.lua, itemPaid(state.lista[0]).n]"), [36, "lua", 36, 1])
        text = self.S.use_tool("roteiro", {}, "Claude")
        self.assertIn("1. Mercado Lua, R$ 36,00: Leite Aurora 1 L R$ 36,00 (a escolha da casa, Caixa com 12).", text)
        self.assertIn("a casa escolheu o Mercado Lua, Caixa com 12: R$ 36,00", self.S.use_tool("lista", {}, "Claude"))
        self.assertIn("a casa escolheu o Mercado Lua, Caixa com 12: R$ 36,00", self.S.chat_context("lista"))
        self.assertEqual(self.S.list_states()["sensor.economia_melhor_loja"]["state"], "Mercado Lua")
        self.assertEqual(self.screen(house, "(purchaseToday([state.lista[0]]), takenOn(state.lista[0], todayISO()))"), 12, "uma caixa, e não três")
        self.S.use_tool("comprei", {"produto": MILK}, "Claude")
        self.assertEqual(next(iter(self.S.load_config()["lista"][0]["levou"].values())), {"x": 12})

    def test_o_similar_leva_o_desconto_da_loja(self):
        thigh = {"rede": "sol", "nome": "Sobrecoxa", "preco": 15, "quantidade": 1, "unidade": "kg"}
        house = self.house({"produto": "Coxinha da asa", "similares": True, "escolha": {"rede": "sol", "sim": True, "q": 1, "obs": "Sobrecoxa"}},
                           categories=[category("mercados", [("sol", "Mercado Sol", 0.5)])], descontos={"sol": {"pct": 10}},
                           offers=[{"produto": "Coxinha da asa", "base": {"quantidade": 1, "unidade": "kg"}, "precos": {"sol": 20}, "similares": [thigh]}])
        self.assertEqual(self.screen(house, "computeRoute(true).rec.pl.total"), 13.5)
        self.assertIn("R$ 13,50 (a escolha da casa, Sobrecoxa)", self.S.use_tool("roteiro", {}, "Claude"))

    def test_o_pet_shop_da_racao_entra_no_roteiro(self):
        """Com muitos mercados por perto, a loja que só vende um item da lista também é uma parada."""
        markets = [(f"m{k}", f"Mercado {k}", 0.3) for k in range(18)]
        house = self.house({"produto": "Arroz"}, {"produto": "Café"}, {"produto": OIL}, categorias=["mercados", "petshops"],
                           categories=[category("mercados", markets), category("petshops", [("rex", "Pet Rex", 0.4)])],
                           offers=[{"produto": n, "precos": {m[0]: 10 + k / 100 for k, m in enumerate(markets)}} for n in ("Arroz", "Café")] + [{"produto": OIL, "precos": {"rex": 90}}])
        self.assertEqual(self.screen(house, "[computeRoute(true).rec.pl.ids.length, computeRoute(true).rec.pl.fora.length]"), [2, 0])
        self.assertIn("Pet Rex, R$ 90,00: Ração Rex 10 kg", self.S.use_tool("roteiro", {}, "Claude"))

    def test_o_item_novo_que_so_ha_em_outro_tamanho(self):
        """O preço visto depois de o item entrar vale também quando a loja só tem outro tamanho."""
        rice = {"produto": "Arroz branco 5 kg", "base": {"quantidade": 5, "unidade": "kg"}, "precos": {}, "vistos": {"sol": {"em": NEW}, "lua": {"em": OLD}},
                "tamanhos": [{"rede": "sol", "quantidade": 1, "preco": 6, "unidade": "kg"}, {"rede": "lua", "quantidade": 1, "preco": 5, "unidade": "kg"}]}
        house = self.house({"produto": "Arroz branco 5 kg", "desde": SINCE}, offers=[rice],
                           categories=[category("mercados", [("sol", "Mercado Sol", 0.5), ("lua", "Mercado Lua", 0.7)])])
        self.assertEqual(self.screen(house, "pricesOf('Arroz branco 5 kg').map(function(y){ return [y.id, y.v]; })"), [["sol", 6]])
        self.assertIn("Mercado Sol, R$ 6,00", self.S.use_tool("lista", {}, "Claude"))

    def test_o_comprar_agora_diz_o_clube_e_acha_o_preco_daqui(self):
        """O preço de sócio vem dito, e o item escolhido em outra loja mostra quanto custa nesta."""
        markets = [("sol", "Mercado Sol", 0.5), ("lua", "Mercado Lua", 0.7)]
        house = self.house({"produto": "Café"}, {"produto": "Arroz", "escolha": {"rede": "lua", "q": None, "obs": ""}}, clubes=["sol"], roteiro={"paradas": 1},
                           categories=[category("mercados", markets)], offers=[{"produto": "Café", "precos": {"sol": {"preco": 20, "clube": 17}}}, {"produto": "Arroz", "precos": {"sol": 9, "lua": 30}}])
        rows = self.screen(house, "(renderItinerary(), purchaseItems('sol').map(function(x){ return [x.n, x.v, x.g && x.g.t, x.d]; }))")
        self.assertEqual(rows, [["Arroz", 9, None, "Sua escolha é no Mercado Lua"], ["Café", 17, "Clube", ""]], "na ordem dos corredores")

    def test_uma_economia_so(self):
        house = self.house({"produto": "Café"}, {"produto": "Arroz"}, categories=[category("mercados", [("sol", "Mercado Sol", 0.5), ("lua", "Mercado Lua", 0.7)])],
                           offers=[{"produto": "Café", "precos": {"sol": 20, "lua": 26}}, {"produto": "Arroz", "precos": {"sol": 10, "lua": 14}}])
        texts = self.screen(house, "(renderItinerary(), [opportunities().total, economiaPlan(ITINERARY.pl)])")
        self.assertEqual(texts, [5, 5])


@unittest.skipUnless(HAS_NODE, "sem o Node")
class OncePerDraw(House):
    """Cada toque na lista conta o preço de cada item uma vez, e o Roteiro só de novo quando algo mudou."""

    def test_um_toque_nao_refaz_a_conta(self):
        house = self.milk()
        run = """(function(){
          var n = {precos: 0, rotas: 0}, p = countsPrices, r = countsRoute, out = [];
          countsPrices = function(a, b){ n.precos++; return p(a, b); }; countsRoute = function(a, b, c){ n.rotas++; return r(a, b, c); };
          var note = function(fn){ n.precos = n.rotas = 0; fn(); out.push([n.precos, n.rotas]); };
          note(everything); note(everything); note(function(){ state.lista[0].qtd = 2; everything(); });
          out.push(computeRoute(true).rec.pl.total);
          return out;
        })()"""
        first, again, changed, total = self.screen(house, run)
        self.assertLessEqual(max(first[0], again[0], changed[0]), 2, "o preço de uma unidade e o das unidades do item")
        self.assertEqual((again[1], total), (0, 10), "sem mudança, o Roteiro de antes; com a quantidade nova, a conta nova")
        self.assertLessEqual(changed[1], 2)


class ManyStores(Scenario):
    def test_com_lojas_demais_a_conta_continua_rapida(self):
        """40 lojas baratas, cada uma num item, e 4 paradas: seriam 91 mil combinações."""
        import time

        from services import cheapest, shopping_account
        stores = [(f"m{k}", f"Mercado {k}", 0.3) for k in range(40)]
        cfg = {"categorias": ["mercados"], "roteiro": {"paradas": 4}, "lista": [{"produto": f"Item {k}"} for k in range(40)]}
        of = {"versao": 2, "categorias": [category("mercados", stores)], "lista": [{"produto": f"Item {k}", "precos": {m[0]: 50 if i == k else 100 for i, m in enumerate(stores)}} for k in range(40)]}
        began = time.monotonic()
        plan = shopping_account.itinerary(cheapest.Prices(cfg, of), only_missing=False)
        self.assertEqual((len(plan["lojas"]), plan["total"]), (4, 3800))
        self.assertLess(time.monotonic() - began, 5)


if __name__ == "__main__":
    unittest.main()

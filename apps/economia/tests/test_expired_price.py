"""O preço do encarte acaba com ele, e o preço que a IA leu com a vírgula no lugar errado não vale sem conferir. Lojas inventadas."""
import importlib
import unittest

from page_functions import HAS_NODE, on_screen
from support import OneServer, category

TODAY = "2026-06-20"
SEEN = {"em": "2026-06-15T12:00:00+00:00", "via": "encarte"}


class Base(OneServer):
    def setUp(self):
        self.R, self.F, self.C = (importlib.import_module(m) for m in ("search.results", "search.flyer_prices", "services.cheapest"))
        self.swap(importlib.import_module("helpers.dates"), today_br=lambda: TODAY)
        self.cfg = {"lista": [{"produto": "Café"}], "categorias": ["mercados"], "raio_km": 5}

    def of(self, prices, seen, sizes=(), **store):
        cats = [category("mercados", [("merc-sol", "Mercado Sol", 1.0), ("merc-lua", "Mercado Lua", 1.0)])]
        cats[0]["lojas"][0].update(store)
        return {"gerado_em": SEEN["em"], "categorias": cats, "lista": [{"produto": "Café", "precos": prices, "vistos": seen, "base": {"quantidade": 0.5, "unidade": "kg"}, "tamanhos": list(sizes)}]}

    def cheapest(self, of):
        best = self.C.cheapest(self.C.house_prices(self.cfg, of).ranked("Café"))
        return best and (best["loja"], best["preco"])


class Expired(Base):
    def test_the_price_leaves_with_the_offer(self):
        """A oferta sumia das Ofertas, e o preço dela seguia como o mais barato na lista."""
        for until, want in ((TODAY, ("Mercado Sol", 8.0)), ("2026-06-19", ("Mercado Lua", 12.0))):
            of = self.of({"merc-sol": 8.0, "merc-lua": 12.0}, {"merc-sol": {**SEEN, "ate": until}, "merc-lua": {**SEEN, "via": "site"}})
            self.assertEqual(self.cheapest(of), want, until)
            self.assertEqual(sorted(self.S.tastes.without_disliked(of, self.cfg)["lista"][0]["precos"]), ["merc-lua", "merc-sol"] if until == TODAY else ["merc-lua"])
            self.assertEqual(len(of["lista"][0]["precos"]), 2, "o que está guardado não muda")

    def test_what_an_older_version_kept(self):
        """Sem o dia junto do preço, vale o do encarte da loja; o preço que veio do site dela não é do encarte."""
        for via, field, want in (("encarte", "folheto_ate", ("Mercado Lua", 12.0)), ("encarte", "instagram_ate", ("Mercado Lua", 12.0)), ("site", "folheto_ate", ("Mercado Sol", 8.0))):
            of = self.of({"merc-sol": 8.0, "merc-lua": 12.0}, {"merc-sol": {**SEEN, "via": via}, "merc-lua": {**SEEN, "via": "site"}}, **{field: "2026-06-19"})
            self.assertEqual(self.cheapest(of), want, (via, field))

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_when_it_was_the_only_price(self):
        """O item fica sem preço, e a lista e a ferramenta dizem que foi o encarte que venceu."""
        of = self.of({"merc-sol": 8.0}, {"merc-sol": {**SEEN, "ate": "2020-01-01"}})
        of = self.F.without_expired(of)
        self.assertEqual((of["lista"][0]["precos"], of["lista"][0]["encarte_vencido"]), ({}, {"rede": "merc-sol", "preco": 8.0}))
        for given in (of, self.of({"merc-sol": 8.0}, {"merc-sol": {**SEEN, "ate": "2020-01-01"}})):
            self.assertEqual(on_screen({"cfg": self.cfg, "of": given, "run": "[expiredOf('Café').replace(/\\u00a0/g, ' '), pricesOf('Café').length]"})[0], ["Mercado Sol, R$ 8,00", 0])
        self.assertIn("o encarte com ele venceu", self.S.price_tools._tool_price({"produto": "Café"}, self.cfg, of) if hasattr(self.S, "price_tools") else self.S._tool_price({"produto": "Café"}, self.cfg, of))

    def test_another_size(self):
        sizes = [{"rede": "merc-sol", "quantidade": 1, "preco": 9.0, "ate": "2026-06-19"}, {"rede": "merc-lua", "quantidade": 1, "preco": 20.0}]
        got = self.F.without_expired(self.of({"merc-sol": 12.0}, {"merc-sol": {**SEEN, "via": "site"}}, sizes))["lista"][0]
        self.assertEqual(([t["rede"] for t in got["tamanhos"]], list(got["precos"])), (["merc-lua"], ["merc-sol"]))

    def test_the_others_are_compared_again(self):
        """Perto do preço do encarte, o certo parecia um kit."""
        of = self.of({"merc-sol": 3.0, "merc-lua": 12.0}, {"merc-sol": {**SEEN, "ate": "2026-06-19"}})
        of["lista"][0]["a_parte"] = {"merc-lua": "kit"}
        self.assertEqual(self.cheapest(of), ("Mercado Lua", 12.0))

    def test_from_the_reading_to_the_list(self):
        """O dia vai com o preço e com o outro tamanho, e sai na busca seguinte."""
        W = importlib.import_module("flyers.weekly")
        offers = [{"produto": "Café Lume 500 g", "preco": 9.9}, {"produto": "Café Lume 1 kg", "preco": 15.0}]
        _cat, partial = W.flyer_result({"nome": "Mercado Sol", "categoria": "mercados"}, {"url": "https://f/1", "ate": "2026-06-19"}, {"ofertas": offers, "lista": []}, self.cfg)
        ent = partial["Café"]
        self.assertEqual((ent["vistos"]["merc-mercado-sol"]["ate"], [t["ate"] for t in ent["tamanhos"]]), ("2026-06-19", ["2026-06-19"]))
        self.assertEqual(importlib.import_module("search.merge")._prices_of({"lista": [dict(ent, produto="Café")], "categorias": []})["Café"]["precos"], {})

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_the_screen_left_open(self):
        run = "pricesOf('Café').map(x => [G[x.id].nome, x.v])"
        for until, want in (("2099-01-01", [["Mercado Sol", 8], ["Mercado Lua", 12]]), ("2020-01-01", [["Mercado Lua", 12]])):
            of = self.of({"merc-sol": 8.0, "merc-lua": 12.0}, {"merc-sol": {**SEEN, "ate": until}})
            self.assertEqual(on_screen({"cfg": self.cfg, "of": of, "run": run})[0], want)


class WrongComma(Base):
    """A IA lê R$ 1,89 no lugar de R$ 18,90."""

    def aside(self, price, usual=18.9, via="web", base=True):
        ent = {"precos": {"merc-sol": price}, "base": {"quantidade": 0.5, "unidade": "kg"} if base else None, "tamanhos": [], "vistos": {"merc-sol": {**SEEN, "via": via}}}
        return self.R.item_offers("Café", ent, {"cafe": usual} if usual else {}).get("a_parte")

    def test_alone_against_the_history(self):
        self.assertEqual((self.aside(1.89), self.aside(1.89, base=False), self.aside(1.89, via="encarte")), ({"merc-sol": "baixo"},) * 3)
        self.assertEqual((self.aside(6.4), self.aside(1.89, usual=None)), (None, None), "a promoção de verdade e o item sem histórico ficam")
        self.assertEqual((self.aside(1.89, via="site"), self.aside(1.89, via="api")), (None, None), "o que o site ou a API disse não é leitura da IA")

    def test_it_does_not_go_to_the_phone(self):
        """Ia como «88% abaixo da média», e ficava como o menor preço da história."""
        H = importlib.import_module("services.price_history")
        days = {f"2026-06-{d:02d}": [18.9, "Mercado Lua"] for d in range(10, 20)}
        self.S.write_json(H.DAY_PRICES, {"cafe": {"nome": "Café", "dias": days}})
        ent = {"precos": {"merc-sol": 1.89}, "base": {"quantidade": 0.5, "unidade": "kg"}, "tamanhos": [], "links": {}, "vistos": {"merc-sol": {"em": "2026-06-20T12:00:00+00:00", "via": "web"}}}
        of = dict(self.of({}, {}), gerado_em="2026-06-20T12:00:00+00:00", lista=[self.R.item_offers("Café", ent, self.R.usual_prices())])
        self.assertIsNone(self.cheapest(of))
        self.assertEqual(importlib.import_module("services.price_drop").below_average(self.cfg, of)[0], [])
        H.note_prices(self.cfg, of, TODAY)
        self.assertNotIn(TODAY, self.S.read_json(H.DAY_PRICES)["cafe"]["dias"])

    def test_with_every_one_aside(self):
        """Os outros à parte voltam a contar, como antes; o baixo demais, não."""
        ent = {"precos": {"merc-sol": 1.89, "merc-lua": 19.9}, "base": {"quantidade": 0.5, "unidade": "kg"}, "tamanhos": [], "a_parte": {"merc-lua": "tamanho"}, "vistos": {}}
        self.assertEqual(self.R.item_offers("Café", ent, {"cafe": 18.9})["a_parte"], {"merc-sol": "baixo"})


if __name__ == "__main__":
    unittest.main()

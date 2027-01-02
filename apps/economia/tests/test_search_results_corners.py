"""O que sai de uma busca, nos cantos: a loja no limite do raio, o preço que não pode estar certo, a base com mais preços e o que fica à parte. Lojas
inventadas."""
import importlib
import unittest

from support import clean, server


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.R = importlib.import_module("search.results")


class OneSearch(Base):
    def get(self, raw, cat="mercados", **cfg):
        return self.R.normalize(cat, raw, {"lista": [{"produto": "Café"}], **cfg})

    def names(self, stores, **cfg):
        return [n["nome"] for n in self.get({"lojas": stores}, **cfg)[0]["redes"]]

    def test_twice_the_radius_and_one_more(self):
        stores = [{"rede": "Mercado Sol", "distancia_km": 7}, {"rede": "Mercado Lua", "distancia_km": 7.5}]
        self.assertEqual(self.names(stores, raio_km=3), ["Mercado Sol"])

    def test_the_stores_the_house_gave_need_no_address(self):
        """O nome de três letras também vale, e um registro estragado não derruba a busca."""
        stores = [{"rede": n} for n in ("Sol", "Mercado Lua", "Outro")]
        self.assertEqual(self.names(stores, lojas={"manter": ["Sol"], "adicionar": ["estragada", {"nome": "Mercado Lua"}]}), ["Sol", "Mercado Lua"])

    def test_two_branches_at_the_same_distance(self):
        stores = [{"rede": "Mercado Sol", "distancia_km": 1, "endereco": "Rua das Flores, 10", "horario": "8h às 20h"}, {"rede": "Mercado Sol", "distancia_km": 1, "endereco": "Rua dos Ipês, 20"}]
        only, = self.get({"lojas": stores})[0]["lojas"]
        self.assertEqual((only["endereco"], only["horario"]), ("Rua das Flores, 10", "8h às 20h"))

    def test_the_price_of_the_club(self):
        """O preço do clube igual ao de todos não é desconto, e o menor preço que existe ainda vale."""
        least = self.S.MIN_PRICE
        prices = [{"rede": "Sol", "preco": 10, "preco_clube": 10}, {"rede": "Lua", "preco": 10, "preco_clube": 9}, {"rede": "Mar", "preco": least}, {"rede": "Rio", "preco": 10, "preco_clube": 10, "obs": "só hoje"}]
        got = self.get({"_via": "site", "lista": [{"item": 1, "precos": prices}]})[1]["Café"]["precos"]
        self.assertEqual(list(got.values()), [10, {"preco": 10, "clube": 9}, least, {"preco": 10, "obs": "só hoje"}])

    def test_the_site_of_a_store_off_the_map(self):
        """O preço veio do site da própria loja: o mapa não conhecer a loja não tira o preço. Da web, tira."""
        raw = {"lista": [{"item": 1, "base": {"quantidade": 500, "unidade": "g"}, "precos": [{"rede": "Mercado Novo", "preco": 20}, {"rede": "Mercado Sol", "preco": 21}],
                          "tamanhos": [{"rede": "Mercado Sol", "quantidade": 1, "unidade": "kg", "preco": 39}]}]}
        known = {"_mapa": {"mercados": ["Mercado Sol"]}}
        self.assertEqual(list(self.get({**raw, "_via": "site"}, **known)[1]["Café"]["precos"].values()), [20, 21])
        self.assertIn("2 loja(s), 0 oferta(s), 0 cupom(ns), 3 preço(s) da lista", self.log[-1])
        self.assertEqual(list(self.get(raw, **known)[1]["Café"]["precos"].values()), [21])


def found(prices, size=1, **more):
    return {"precos": prices, "base": {"quantidade": size, "unidade": "L"}, "tamanhos": [], "links": {}, "vistos": {}, **more}


class Together(Base):
    def test_the_day_of_the_new_price(self):
        dest = found({"merc-sol": 10}, vistos={"merc-sol": "ontem"})
        self.R.merge_item(dest, found({"merc-sol": 9}, vistos={"merc-sol": "hoje", "merc-lua": "hoje"}))
        self.assertEqual((dest["precos"], dest["vistos"]), ({"merc-sol": 9}, {"merc-sol": "hoje", "merc-lua": "hoje"}))

    def size(self, *parts):
        return self.R.merge_categories([{"Café": p} for p in parts])["Café"]["base"]["quantidade"]

    def test_the_size_with_more_prices(self):
        a, b = found({"farm-a": 1}, 2), found({"onli-b": 1}, 2)
        self.assertEqual(self.size(found({"merc-a": 1, "merc-b": 1, "merc-c": 1}), a, b), 1, "três preços contra dois")
        self.assertEqual(self.size(found({"merc-a": 1, "merc-b": 1}), a, b), 2, "dois a dois, o de mais categorias")


class NotRight(Base):
    """O preço que deve estar errado fica fora do mais barato."""

    def odd(self, sizes=(), usual=None, **prices):
        return self.R.unusual(found({k.replace("_", "-"): v for k, v in prices.items()}, tamanhos=list(sizes)), usual=usual)

    def test_thirty_times_less_than_the_other_size(self):
        """O galão de 2 L por R$ 100 é R$ 50 o litro: 30 vezes menos do que isso é menos de R$ 1,67."""
        big = [{"rede": "merc-lua", "preco": 100, "quantidade": 2}, {"rede": "merc-mar", "preco": None, "quantidade": 1}]
        self.assertEqual(self.odd(big, merc_sol=1.6), {"merc-sol": "baixo"})
        self.assertEqual(self.odd(big, merc_sol=1.7), {})

    def test_less_than_a_third_of_two_that_agree(self):
        self.assertEqual(self.odd(merc_a=3.9, merc_b=12, merc_c=13), {"merc-a": "baixo"})
        self.assertEqual(self.odd(merc_a=4, merc_b=12, merc_c=13), {}, "um terço certinho ainda passa")

    def test_more_than_three_times_the_middle(self):
        self.assertEqual(self.odd(merc_a=10, merc_b=20, merc_k=46), {"merc-k": "kit"}, "o meio de 10 e 20 é 15")
        for price in (45, 31):
            self.assertEqual(self.odd(merc_a=10, merc_b=20, merc_k=price), {})
        five = {"merc_a": 10, "merc_b": 12, "merc_c": 20, "merc_d": 22, "merc_e": 24}
        self.assertEqual(self.odd(**five, merc_k=61), {"merc-k": "kit"}, "o meio dos cinco é 20")
        self.assertEqual(self.odd(**five, merc_k=59), {})


class Written(Base):
    def test_what_is_apart(self):
        ent = found({"merc-a": 10, "merc-b": 11}, a_parte={"merc-a": "tamanho", "merc-saiu": "tamanho", "merc-b": "outro"})
        self.assertEqual(self.R.item_offers("Café", ent)["a_parte"], {"merc-a": "tamanho"})
        ent["a_parte"]["merc-b"] = "tamanho"
        self.assertNotIn("a_parte", self.R.item_offers("Café", ent), "todos à parte: não sobra com quem comparar")

    def test_the_other_sizes_with_the_shipping(self):
        ent = found({"merc-a": 10}, tamanhos=[{"rede": "onli-a", "preco": 10, "frete": 5, "quantidade": 1}, {"rede": "onli-b", "preco": 12, "quantidade": 1}, {"rede": "onli-c", "preco": 26, "frete": 0, "quantidade": 2}])
        self.assertEqual([t["rede"] for t in self.R.item_offers("Café", ent)["tamanhos"]], ["onli-b", "onli-c", "onli-a"])


if __name__ == "__main__":
    unittest.main()

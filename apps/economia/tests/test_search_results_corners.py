"""O que sai de uma busca, nos cantos: a loja no limite do raio, o preço que não pode estar certo, a base com mais preços e o que fica à parte. Lojas
inventadas."""
import importlib
import unittest
from unittest import mock

from support import clean, server


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.R = importlib.import_module("search.results")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)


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

    def test_half_the_name_of_a_store_of_the_house(self):
        stores = [{"rede": n} for n in ("Sol", "Mercado Lua Centro", "Outro")]
        self.assertEqual(self.names(stores, lojas={"manter": ["Mercado Sol", "Mercado Lua"]}), ["Sol", "Mercado Lua Centro"])

    def test_the_coupon_and_what_is_thrown_away(self):
        """O cupom guarda a condição dele; o sem link ou sem código sai, e o Registro diz quantos."""
        good = {"rede": "Sol", "codigo": "SOL10", "fonte": "https://sol.example/cupons", "condicao": "acima de R$ 50"}
        cat, _ = self.get({"_via": "site", "lojas": [{"rede": "Sol", "distancia_km": 1}], "cupons": [good, dict(good, fonte=None), dict(good, codigo="")]})
        self.assertEqual([(c["codigo"], c["condicao"]) for c in cat["cupons"]], [("SOL10", "acima de R$ 50")])
        self.assertIn("descartados: 2 cupom sem link ou sem código", self.log[-1])

    def test_an_offer_as_it_is(self):
        """O preço de antes igual ao de agora não é desconto; e a caixa online diz quantas unidades traz, de duas em diante."""
        rows = [{"rede": "Mar", "produto": f"Café {n}", "preco_normal": was, "preco_oferta": 10, "frete": 0, "unidades": units, "fonte": "https://mar.example/x"} for n, was, units in (("A", 10, 1), ("B", 12, 2))]
        cat, _ = self.get({"_via": "api", "lojas": [{"rede": "Mar"}], "ofertas": rows}, cat="online")
        self.assertEqual([(o["preco_normal"], o.get("unidades")) for o in cat["ofertas"]], [(None, None), (12, 2)])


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

    def test_thirty_times_to_the_cent(self):
        """Trinta vezes certinho ainda passa; trinta e meia, não."""
        for other, out in ((30, {}), (30.5, {"merc-sol": "baixo"})):
            self.assertEqual(self.odd([{"rede": "merc-lua", "preco": other, "quantidade": 1}], merc_sol=1), out)

    def test_a_third_of_the_usual(self):
        """De costume R$ 30: a R$ 10, um terço certinho, ainda passa."""
        for price, out in ((10, {}), (9.9, {"merc-a": "baixo"})):
            self.assertEqual(self.odd(usual=30, merc_a=price, merc_b=40, merc_c=41), out)

    def test_when_two_stores_agree(self):
        """Uma até três vezes a outra concorda com ela; mais que isso, não dá para saber qual está errada, e a mais cara é que parece um kit."""
        self.assertEqual(self.odd(merc_a=1, merc_b=4, merc_c=12), {"merc-a": "baixo"})
        self.assertEqual(self.odd(merc_a=1, merc_b=4, merc_c=14), {"merc-c": "kit"})

    def test_the_usual_price(self):
        """O do meio dos dias guardados, sem o de hoje; com dois dias só, nenhum."""
        self.swap(self.R.dates, "today_br", lambda: "2026-06-20")
        days = {f"2026-06-{d:02}": [p, "Sol"] for d, p in ((1, 50), (2, 10), (3, 40), (4, 20), (5, 30), (20, 1))}
        self.S.write_json(self.R.price_history.DAY_PRICES, {"cafe": {"dias": days}, "sal": {"dias": {d: days[d] for d in list(days)[:2]}}})
        self.assertEqual(self.R.usual_prices(), {"cafe": 30})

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
    def test_only_the_stores_of_the_kind(self):
        ent = found({"merc-a": 10, "farm-b": 9, "onli-c": 8}, links={"merc-a": "https://a.example", "farm-b": "https://b.example"}, vistos={"merc-a": {"via": "site"}, "farm-b": {"via": "site"}},
                    tamanhos=["torto", {"rede": "merc-a"}, {"rede": "farm-b"}])
        got = self.R.department_only(ent, "mercados")
        self.assertEqual((got["precos"], got["tamanhos"], got["links"], got["vistos"]), ({"merc-a": 10, "onli-c": 8}, [{"rede": "merc-a"}], {"merc-a": "https://a.example"}, {"merc-a": {"via": "site"}}))

    def test_the_likes_of_one_store(self):
        """Dois produtos da mesma loja ficam os dois; do mesmo produto, o mais recente."""
        row = lambda n, price: {"rede": "merc-a", "nome": n, "preco": price, "quantidade": 1}  # noqa: E731
        got = self.R.item_offers("Café", found({"merc-a": 10}, similares=[row("Café Sol", 9), row("Café Lua", 8), row("Café Sol", 7)]))
        self.assertEqual([(x["nome"], x["preco"]) for x in got["similares"]], [("Café Sol", 7), ("Café Lua", 8)])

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

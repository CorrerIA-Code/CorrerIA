"""Uma oferta contra as outras lojas e contra o item da lista, nos cantos: o preço por medida, a própria loja, quem é mais barato e o que a casa não vê.
Lojas e preços inventados."""
import importlib
import unittest
from datetime import datetime
from unittest import mock

from support import CEP, category, clean, server


def noon(day):
    """O meio-dia de um dia, no relógio da casa, com o fuso: cai nesse dia em qualquer lugar."""
    return datetime.fromisoformat(day + "T12:00:00").astimezone().isoformat()


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.C, cls.O = importlib.import_module("search.compare"), importlib.import_module("services.offers")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)


class Comparing(Base):
    def test_for_a_house_with_a_child_and_a_baby(self):
        diaper = {"produto": "Fralda", "rede": "farm-sol", "tags": ["bebe"]}
        for who, hidden in (({"criancas": 1, "bebes": 1}, False), ({"bebes": 1}, False), ({}, True)):
            self.assertEqual(self.C.hidden_offer({"perfil": who}, diaper), hidden)

    def test_without_a_name_nobody_is_another(self):
        self.assertFalse(self.C.other_product("Creme de barbear 4 em 1", ""))
        self.assertTrue(self.C.other_product("Creme de barbear 4 em 1", "Creme de barbear"))

    def test_the_store_of_the_offer_is_out(self):
        """A mesma loja com outro nome é reconhecida pela rede."""
        ent = {"precos": {"merc-sol": 9, "merc-lua": 12}, "base": {}}
        got = self.C.compare_prices(ent, {"merc-sol": "Sol Mercados", "merc-lua": "Lua"}, {"produto": "Café", "rede": "merc-sol"}, "Mercado do Sol")
        self.assertEqual([(p["loja"], p["preco"]) for p in got], [("Lua", 12)])

    def verdict(self, *prices):
        """A oferta custa R$ 10 mais R$ 5 de frete."""
        self.swap(self.C.config, "raw_config", lambda: {"cep": CEP, "categorias": ["mercados"]})
        self.swap(self.C, "find_offer", lambda oid: ("mercados", {"produto": "Café Sol", "rede": "onli-sol", "preco_oferta": 10, "frete": 5}, "Sol"))
        self.swap(self.C.options, "is_ai_enabled", lambda cfg=None: False)
        self.swap(self.C.site_age, "ask_sites", lambda *a: None)
        self.swap(self.C.queue, "_release", lambda turn: None)
        cat = category("mercados", [(f"merc-{i}", f"Loja {i}", 1) for i in range(len(prices))])
        cat["redes"].append("estragada")
        ent = {"Café Sol": {"precos": {f"merc-{i}": p for i, p in enumerate(prices)}, "base": None, "tamanhos": [], "links": {}, "vistos": {}}}
        self.swap(self.C.without_ai, "search_scripts", lambda *a, **k: ([(cat, ent)], None, None))
        self.C.compare_offer("x")
        self.assertIsNone(self.C.state.SEARCH["erro"])
        self.assertEqual(self.C.comparisons()["x"]["preco"], 15)
        return self.C.state.SEARCH["avisos"]

    def test_who_is_cheaper(self):
        self.assertEqual(self.verdict(15, 16), ["Café Sol: a oferta é o menor preço."])
        self.assertEqual(self.verdict(14.5, 16), ["Café Sol: mais barato em Loja 0."])


    def test_who_did_not_reply(self):
        """«A oferta é o menor preço» era dito também com a outra loja fora do ar; sem nenhum preço, nada era dito."""
        def scripts(*a, **k):
            self.S.silent_stores._searched("Café Sol", "Shopee", "falhou")
            self.S.silent_stores._searched("Café Sol", "Sol", "falhou")
            return [], None, None
        self.verdict()
        self.assertEqual((self.C.state.SEARCH["avisos"], "sem_resposta" in self.C.comparisons()["x"]), ([], False))
        self.swap(self.C.without_ai, "search_scripts", scripts)
        self.C.compare_offer("x")
        self.assertEqual((self.C.state.SEARCH["avisos"], self.C.comparisons()["x"]["sem_resposta"]), (["Café Sol: Shopee não respondeu."], ["Shopee"]), "a loja da oferta não entra")


class Offers(Base):
    def test_by_the_measure(self):
        for size, said in (((2, "kg"), "R$ 5,00 por kg"), ((.5, "L"), "R$ 20,00 por litro"), ((1, "kg"), None), ((0, "kg"), None), (None, None)):
            self.assertEqual(self.O.by_measure_txt(10, size), said)

    def test_an_item_with_no_words(self):
        rows = [{"produto": "Arroz Sol 5 kg"}, {"produto": "Feijão Sol 5 kg"}]
        self.assertEqual(self.O.offers_for_item("5 kg", rows), ([], []))
        self.assertEqual(self.O.offers_for_item("Arroz", rows), (rows[:1], []))

    def test_the_usual_size_of_each(self):
        good = {"produto": "Café", "base": {"quantidade": 500, "unidade": "g"}}
        self.assertEqual(self.O._list_bases({"lista": ["estragada", {"produto": "Chá", "base": "torta"}, good]}), {"cafe": (.5, "kg")})

    def test_the_line_of_prices(self):
        """Duas unidades; a loja que saiu da casa não atrapalha o dia das outras."""
        of = {"gerado_em": noon("2026-06-20"), "categorias": [category("mercados", [("merc-sol", "Sol", 1)])],
              "lista": [{"produto": "Arroz", "vistos": {"merc-sol": {"em": noon("2026-06-18")}, "merc-saiu": {"em": noon("2026-06-10")}}}]}
        row = self.O._prices_row({"produto": "Arroz", "quantidade": 2, "precos": [{"loja": "Sol", "preco": 24, "total": 48}]}, of, (5, "kg"))
        self.assertTrue(row.startswith("Arroz (na lista, 5 kg, 2 unidades), "), row)
        self.assertIn("de 18/06", row)


if __name__ == "__main__":
    unittest.main()

"""O que uma busca pergunta: as consultas do plano da casa, só pelo que falta comprar; e a última pergunta à IA, cada item na sua vez. Casa inventada."""
import unittest
from unittest import mock

from support import Scenario, category

SEARCHED = {"mercados": [("merc-supermercado-mar", "Supermercado Mar", 1.0)]}


def house(**kinds):
    return {"versao": 2, "categorias": [category(c, rows) for c, rows in kinds.items()], "lista": []}


class ThePlanOfTheHouse(Scenario):
    def setUp(self):
        super().setUp()
        self.S.write_secrets({"serpapi": {"key": "chave-de-teste", "amazon": False, "ml": False}})
        self.offers(house(**SEARCHED))

    def test_what_was_already_bought_does_not_spend_the_plan(self):
        """E o preço de antes do comprado continua, também na busca com IA, que refaz a lista."""
        S, today = self.S, self.S.today_br()
        cfg = self.config(categorias=["mercados"], lista=[{"produto": "Café Lume 500 g", "compras": [today]}, {"produto": "Leite integral 1 L"}])
        S.reset_query()
        with mock.patch.object(S.serpapi, "serpapi_shopping_products", return_value=[]) as asks:
            S.search_serpapi_shopping(cfg, ["mercados"])
            self.assertEqual([c.args[0] for c in asks.call_args_list], ["Leite integral 1 L"])
            S.search_serpapi_shopping(cfg, ["mercados"], items=["Café Lume 500 g"])
            self.assertEqual(asks.call_args.args[0], "Café Lume 500 g", "o Buscar preço do item pergunta")
        before = dict(house(**SEARCHED), lista=[{"produto": p, "precos": {"merc-supermercado-mar": 9.9}, "vistos": {"merc-supermercado-mar": {"via": "api"}}} for p in S.list_names(cfg)])
        stays, _ = S._what_stays(before, {c["id"]: c for c in before["categorias"]}, ["mercados"], [], set(S.list_names(cfg)))
        self.assertEqual(list(stays), ["Café Lume 500 g"])


class TheLastQuestion(Scenario):
    def test_every_item_gets_its_turn(self):
        """A pergunta à IA leva 8 por busca: em duas buscas, os dez; e quem entra na lista depois vai na frente."""
        names, S = [f"Item raro {i}" for i in range(10)], self.S
        first = S.next_ones("ia", names, 8)
        S.took_turn("ia", first, names)
        second = S.next_ones("ia", names, 8)
        self.assertEqual((first, second[-2:], len(second)), (names[:8], names[8:], 8))
        self.assertEqual(S.next_ones("ia", ["Novo", *first], 1), ["Novo"])
        S.took_turn("ia", ["Novo"], ["Novo"])
        self.assertEqual(list(S.read_json(S.turns.TURNS)["ia"][""]), ["novo"], "o que saiu da lista sai da fila")


if __name__ == "__main__":
    unittest.main()

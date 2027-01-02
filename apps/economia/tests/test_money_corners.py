"""As contas de dinheiro e de medida nos cantos: o frete de um pedido, o desconto da loja, o tamanho quase igual e o do meio. E o nome mais curto e o
mais comprido de um site de folhetos, e o aviso de teste. Tudo inventado."""
import copy
import importlib
import unittest
from unittest import mock

from support import clean, server


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)


class Money(Base):
    def setUp(self):
        self.M = importlib.import_module("helpers.money")

    def test_an_amount_of_nothing(self):
        self.assertEqual([self.M.qty_ok(v) for v in (0, -1, 0.0035, "2", None)], [None, None, 0.0035, 2, None])

    def test_the_discount_of_the_store(self):
        """Dez por cento dos R$ 10, e o frete de R$ 5 fica inteiro; sem preço não há desconto."""
        cfg = {"descontos": {"onli-mar": {"pct": 10}}}
        self.assertEqual([self.M.store_value(cfg, "onli-mar", v) for v in ({"preco": 10, "frete": 5}, 10, None, {"frete": 5})], [14, 9, None, None])

    def test_one_shipping_for_the_order(self):
        """Três de R$ 10 com um frete de R$ 5: R$ 35."""
        self.assertEqual([self.M.cost_of(15, {"preco": 10, "frete": 5}, n) for n in (1, 2, 3)], [15, 25, 35])

    def test_almost_the_same_size(self):
        self.assertEqual([self.M.same_size(q, 100) for q in (101, 99, 101.5)], [True, True, False])

    def test_the_one_in_the_middle(self):
        self.assertEqual((self.M._median([5, 1, 4, 2, 3]), self.M._median([1, 2, 3, 10])), (3, 2.5))


class FlyerSite(Base):
    def test_the_name_of_a_site(self):
        """De uma a 40 letras; e a tabela com um site só vale."""
        sites = importlib.import_module("flyers.flyer_sites")
        one = copy.deepcopy(self.S.TABLES.data(sites.TABLE))["sites"][0]
        for size, ok in ((1, True), (40, True), (41, False)):
            table = {"sites": [{**one, "nome": "S" * size}]}
            if ok:
                sites.check_table(table)
            else:
                with self.assertRaises(ValueError):
                    sites.check_table(table)


class TestNotice(Base):
    def test_the_last_club_found(self):
        """O teste diz o clube achado por último; o que não tem dia ou veio estragado não atrapalha."""
        notices = importlib.import_module("services.notices")
        said = []
        people = mock.Mock(people_list=lambda force: [{"user_id": "u1", "celulares": ["ana"]}], submit=lambda phones, message, *a, **k: said.append(message) or True)
        self.S.write_json(notices.benefits.CLUBS_FILE, {"a": {"loja": "Sol", "clube": "Clube Sol"}, "b": {"loja": "Lua", "clube": "Clube Lua", "em": "2026-06-02"}, "c": "torto", "d": {"loja": "Mar", "em": "2026-06-09"}})
        with mock.patch.object(notices, "NOTICES", people), mock.patch.object(notices.home_assistant, "ha_token", lambda: "x"):
            self.assertEqual(notices.testar_aviso("u1", "beneficios"), {"enviados": 1})
        self.assertIn("Lua: Clube Lua", said[0]["message"])


if __name__ == "__main__":
    unittest.main()

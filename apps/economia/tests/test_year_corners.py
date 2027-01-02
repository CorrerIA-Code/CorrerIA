"""O ano das compras, o que já há em casa pelo nome, a pergunta à IA dos itens sem preço e os sensores, nos cantos. Compras, itens e lojas inventados."""
import importlib
import unittest
from unittest import mock

from support import clean, server


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)

    def setUp(self):
        self.log.clear()

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)


class Year(Base):
    def setUp(self):
        super().setUp()
        self.Y = importlib.import_module("services.year_economia")

    def test_what_counts_as_a_purchase(self):
        """A de cinquenta centavos conta; a do dia que não existe e a estragada, não."""
        days = {"2026-06-01": [{"loja": "Sol", "total": 0.5}, {"loja": "Lua", "total": 0}], "2026-13-40": [{"loja": "Sol", "total": 9}], "2026-06-02": None, "2026-06-03": {}}
        got = self.Y.of_home({"dias": days}, {}, {}, 2026, "2026-06-20")
        self.assertEqual((got["feito"]["n"], got["meses"], got["desde"]), (1, {"2026-06": 1}, "2026-06-01"))

    def test_what_came_home_most(self):
        """O que veio uma vez só não é dito, e a linha estragada não atrapalha."""
        paid = {"cafe": [["2026-06-01", 10], 5, ["2026-06-09", 10], ["2025-06-09", 10]], "sal": [["2026-06-01", 3]]}
        self.assertEqual(self.Y.of_home({}, paid, {"cafe": {"nome": "Café"}}, 2026, "2026-06-20")["mais"], ["O que mais veio para casa foi Café: 2 vezes."])
        self.assertEqual(self.Y.of_home({}, {"sal": paid["sal"]}, {}, 2026, "2026-06-20")["mais"], [])

    def test_less_than_the_average(self):
        """De um real em diante. Conta só o do ano, e só onde havia uma média."""
        row = lambda day, paid, mean: {"data": day, "pago": paid, "media": mean}  # noqa: E731
        for rows, said in (([row("2026-06-01", 9, 10)], ["Você pagou R$ 1 a menos que a média das lojas."]), ([row("2026-06-01", 9.5, 10)], []),
                           ([row("2026-06-01", 8, 10), row("2025-06-01", 1, 50), row("2026-06-02", 8, None)], ["Você pagou R$ 2 a menos que a média das lojas."])):
            self.swap(self.Y.G, "comparisons", lambda *a, rows=rows: rows)
            self.assertEqual([x.replace("\xa0", " ") for x in self.Y.of_home({}, {}, {}, 2026, "2026-06-20", money=True)["dinheiro"]], said)


class AtHome(Base):
    def test_the_singular(self):
        one = importlib.import_module("services.at_home_rules")._one
        for word, single in (("botoes", "botao"), ("aneis", "anel"), ("cores", "cor"), ("reis", "rei"), ("luas", "lua"), ("gas", "gas"), ("sal", "sal")):
            self.assertEqual(one(word), single)

    def test_when_it_is_the_same_thing(self):
        """O da casa com duas palavras já serve para um pedido mais certo; com uma só, não."""
        matches = importlib.import_module("services.at_home_rules").matches
        for request, name, same in (("Fita crepe larga", "Fita crepe", True), ("Caneta para lousa", "Caneta", False), ("Fita crepe", "Fita crepe Lume", True), ("Fita", "Caneta", False)):
            self.assertEqual(matches(request, name), same, (request, name))


class AskTheAi(Base):
    def setUp(self):
        super().setUp()
        self.F = importlib.import_module("search.focused")

    def test_where_to_look(self):
        """O raio da casa, e os mercados que entregam só quando o Online está na busca."""
        text = self.F.focused_instructions({"cep": "99999-000", "raio_km": 5}, ["Café"], ["mercados"])
        self.assertIn("num raio de 5 km do CEP", text)
        self.assertNotIn("mercados que entregam", text)
        self.assertIn("mercados que entregam", self.F.focused_instructions({"cep": "99999-000"}, ["Café"], ["mercados", "online"]))
        self.assertIn("num raio de 2 km", self.F.focused_instructions({"cep": "99999-000"}, ["Café"], ["mercados", "online"]))

    def test_each_price_to_its_item(self):
        """A resposta pode trazer só o número do item."""
        row = lambda n, price: {"item": n, "precos": [{"rede": "Sol", "preco": price, "categoria": "mercados"}]}  # noqa: E731
        self.swap(self.F.requests, "call_ai_task", lambda *a, **k: {"lista": [row(1, 20), row(2, 3)]})
        (_, got), = self.F.focused_search({"cep": "99999-000", "categorias": ["mercados"]}, ["Café", "Sal"], ["mercados"])
        self.assertEqual({n: list(p["precos"].values()) for n, p in got.items()}, {"Café": [20], "Sal": [3]})


class Sensors(Base):
    def setUp(self):
        super().setUp()
        self.T = importlib.import_module("integrations.sensors")
        self.swap(self.T, "_sensor_list", {"sig": None, "em": 0.0, "erro": False, "pub": set(), "visto": 0.0})
        self.calls = []
        self.swap(self.T.home_assistant, "ha_api", lambda method, path, *a: self.calls.append((method, path)))

    def test_the_week_ahead(self):
        """O que volta daqui a sete dias já aparece; o do oitavo, não."""
        cfg = {"reposicao": [{"id": n, "nome": n, "cada": d, "unidade": "dia", "desde": "2026-06-20"} for n, d in (("Café", 10), ("Sal", 11))]}
        self.assertEqual(self.T.restock_time_state(cfg, "2026-06-23")["attributes"]["proximos_7_dias"], [{"nome": "Café", "quando": "2026-06-30"}])

    def publish(self, now):
        self.swap(self.T.options, "enabled_sensors", lambda cfg: True)
        self.swap(self.T, "list_states", lambda cfg: {"sensor.x": {"state": 1}})
        self.swap(self.T.time, "time", lambda: now)
        self.T._publishes_list_sensors(False)

    def test_every_quarter_of_an_hour(self):
        for now, sent in ((10_000, 1), (10_899, 1), (10_900, 2)):
            self.publish(now)
            self.assertEqual(len([c for c in self.calls if c[0] == "POST"]), sent, now)

    def test_the_error_is_said_once(self):
        def broken(*_):
            raise OSError("fora do ar")
        self.swap(self.T.home_assistant, "ha_api", broken)
        for _ in range(2):
            self.publish(10_000)
            self.assertEqual(self.log, ["sensores da lista: fora do ar"])

    def test_every_five_minutes_it_looks(self):
        self.swap(self.T.home_assistant, "ha_token", lambda: "x")
        self.swap(self.T, "sent_sensors", lambda: ["sensor.x"])
        self.swap(self.T, "publishes_list_sensors", lambda: None)
        for now, looked in ((1000, 1), (1299, 1), (1300, 2)):
            self.T.sensors_iteration(now)
            self.assertEqual(self.calls, [("GET", "/states/sensor.x")] * looked, now)


if __name__ == "__main__":
    unittest.main()

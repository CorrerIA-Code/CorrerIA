"""O que era feito em dois lugares tem uma função só: as contas que antes podiam discordar respondem igual. Casa inventada."""
import importlib
import json
import unittest

from support import Scenario

COFFEE = "Café Sol 500 g"


class OneWay(Scenario):
    def test_the_distance_of_the_house(self):
        """Vazia ou estragada, a distância é a de início."""
        M = self.S.money
        self.assertEqual([M.home_radius(c) for c in (None, {}, {"raio_km": 0}, {"raio_km": "x"}, {"raio_km": []}, {"raio_km": float("nan")}, {"raio_km": "3.5"}, {"raio_km": 7})], [2, 2, 2, 2, 2, 2, 3.5, 7])

    def test_every_option_the_ai_changes_it_also_reads(self):
        S = self.S
        self.config(correria=True)
        told = json.loads(S.use_tool("opcoes", {}, "Claude"))
        fields = next(f["entrada"]["properties"] for f in S.CORRERIA_TOOLS if f["nome"] == "mudar_opcoes")
        self.assertEqual(set(fields), set(S.option_tools.CHANGES), "a ferramenta e a tabela têm as mesmas opções")
        self.assertEqual([k for k in fields if k not in told and k not in told["casa"] and k != "cep"], [])
        for name, kind in ((k, v["type"]) for k, v in fields.items()):
            if kind == "boolean":
                new = not told[name]
                if name in ("lojas_diretas", "listas_prontas"):  # não há mais o que desligar: as chaves saíram
                    continue
                S.use_tool("mudar_opcoes", {name: new}, "Claude")
                self.assertEqual(json.loads(S.use_tool("opcoes", {}, "Claude"))[name], new, name)

    def test_every_how_many_days(self):
        """25 dias entre três compras são 12,5: a planilha e a Conversa dizem 13, como a tela."""
        item = {"produto": COFFEE, "compras": ["2026-08-01", "2026-08-10", "2026-08-26"]}
        self.config(lista=[item])
        self.assertEqual(self.S.list_data()[0][0]["compra_a_cada_dias"], self.S.pace(item)["media"])
        self.assertEqual(self.S.pace(item)["media"], 13)

    def test_the_receipt_counts_once(self):
        """A nota vale pelo todo, com o nome que a casa dá à loja, nos Gráficos e na conta do ano."""
        Y = importlib.import_module("services.year_economia")
        spent = {"lojas": {"mercado sol ltda": "Mercado Sol"}, "dias": {"2026-08-10": [
            {"loja": "MERCADO SOL LTDA.", "total": 50, "fonte": "nota"}, {"loja": "Mercado Sol", "total": 20, "fonte": "item"}, {"loja": "Farmácia Lua", "total": 9, "fonte": "item"}]}}
        self.assertEqual(Y.G.purchases_of_day(spent["dias"]["2026-08-10"], spent["lojas"]), {"mercado sol": ("Mercado Sol", 50), "farmacia lua": ("Farmácia Lua", 9)})
        year = Y.of_home(spent, {}, {}, 2026, "2026-09-01", money=True)
        self.assertEqual((year["feito"]["n"], year["dinheiro"]), (2, ["As compras somaram R$\xa059."]))

    def test_one_reading_of_a_medicine(self):
        """A dose por extenso vale nas duas tabelas, e o nome de outro remédio tira o item da Farmácia Popular."""
        free, prices = self.S.farmacia_popular, self.S.cmed
        self.assertEqual(free.checks("Losartana 50 miligramas")["nome"], free.checks("Losartana 50 mg")["nome"])
        self.assertEqual(prices.of_name("Losartana 50 miligramas")["doses"], prices.of_name("Losartana 50 mg")["doses"])
        self.assertIsNone(free.checks("Losartana 50 mg + omeprazol"))

    def test_the_clock_runs_each_one(self):
        """A tarefa que falha não para as outras, e cada uma roda no tempo dela; a lista do Home Assistant tem uma volta só sua."""
        clock, ran = importlib.import_module("services.clock"), []

        def breaks():
            raise ValueError("torta")
        tasks = (clock.Task("a torta", breaks), clock.Task("a seguinte", lambda: ran.append("seguinte")), clock.Task("a de hora em hora", lambda: ran.append("hora"), 60 * clock.TURN))
        for number in (0, 1, 59, 60):
            clock.turn(tasks, number)
        self.assertEqual(ran, ["seguinte", "hora", "seguinte", "seguinte", "seguinte", "hora"])
        self.assertIn("a torta: torta", self.log)
        self.assertEqual([len(clock.LIST), [t.name for t in clock.TASKS if t in clock.LIST]], [1, []])

    def test_the_sensor_asks_once(self):
        """A conta das ofertas que são itens da lista só é refeita quando a lista, as ofertas ou o dia mudam."""
        S, asked = self.S, []
        real = S.offers.offers_for_item
        self.addCleanup(setattr, S.offers, "offers_for_item", real)
        S.offers.offers_for_item = lambda *a: asked.append(1) or real(*a)
        offer = {"id": "o1", "rede": "merc-sol", "produto": COFFEE, "preco_oferta": 12, "preco_normal": 20, "tipo": "promo"}
        store = {"id": "mercados", "nome": "Mercados", "redes": [{"id": "merc-sol", "nome": "Mercado Sol"}], "lojas": [{"rede": "merc-sol", "distancia_km": 1}], "cupons": [], "ofertas": [offer]}
        S.write_json(S.OFFERS, {"categorias": [store], "lista": []})
        self.config(lista=[{"produto": COFFEE}], categorias=["mercados"])

        def state():
            return S.list_states()["binary_sensor.economia_oferta"]["attributes"]["maior_desconto"]
        self.assertEqual([state() for _ in range(5)], [40] * 5)
        self.assertEqual(len(asked), 1)
        self.config(lista=[{"produto": COFFEE, "compras": ["2026-08-01"]}], categorias=["mercados"])
        self.assertEqual((state(), len(asked)), (40, 1), "marcar a compra não muda quais ofertas são itens da lista")
        S.write_json(S.OFFERS, {"categorias": [dict(store, ofertas=[dict(offer, preco_oferta=10)])], "lista": []})
        self.assertEqual((state(), len(asked)), (50, 1), "o preço novo aparece, e o produto é o mesmo")
        self.config(lista=[{"produto": "Leite"}], categorias=["mercados"])
        self.assertEqual((state(), len(asked)), (None, 2), "a lista mudou")


if __name__ == "__main__":
    unittest.main()

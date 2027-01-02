"""O Abasteci: quanto o carro faz, quanto custa o quilômetro, com o que abastecer nele, o preço pago no posto, se vale a viagem até outro posto, e o
botijão de gás da mesma pesquisa. Cidades, postos, carros e preços inventados."""
import json
import unittest
from datetime import date, timedelta

from page_functions import on_screen
from support import Scenario
from test_anp import HDR, Base as AnpBase
from test_fuel_choice import Saved, at


def tank(day, fuel, liters, paid, km=None, **more):
    return {"id": f"t{day}{fuel[:2]}".replace("-", ""), "dia": day, "combustivel": fuel, "litros": liters, "valor": paid, **({"km": km} if km else {}), **more}


# O carro faz 7,5 km por litro no etanol e 10 na gasolina
TANKS = [tank("2026-10-01", "etanol", 40, 160, 10000), tank("2026-10-10", "etanol", 40, 164, 10300), tank("2026-10-20", "gasolina", 40, 240, 10600),
         tank("2026-10-30", "gasolina", 30, 183, 10900)]


class Consumption(Saved):
    def test_two_tanks_of_each_give_the_number_of_the_car(self):
        R = self.S.refuels
        car, = R.consumption({"abastecimentos": TANKS})
        self.assertEqual(car, {"carro": "", "ultimo": "2026-10-30", "limite": 75, "combustiveis": {"etanol": {"km_l": 7.5, "custo_km": 0.55}, "gasolina": {"km_l": 10.0, "custo_km": 0.61}}})
        self.assertEqual(R.ethanol_limit({"abastecimentos": TANKS, "etanol_ate": 68}), 75, "o que o carro fez vale mais que o número escrito")
        self.assertEqual(R.ethanol_limit({"abastecimentos": TANKS[:3], "etanol_ate": 68}), 68, "com um tanque só de gasolina, ainda não")

    def test_only_full_tanks_of_one_fuel_count(self):
        R = self.S.refuels
        made = lambda *xs: (R.consumption({"abastecimentos": list(xs)}) or [{}])[0].get("combustiveis")  # noqa: E731
        first = tank("2026-10-01", "gasolina", 30, 180, 1000)
        self.assertEqual(made(first, tank("2026-10-05", "gasolina", 10, 60, 1200, parcial=True), tank("2026-10-09", "gasolina", 20, 120, 1300))["gasolina"]["km_l"], 10.0, "o pouco de antes entra na conta")
        self.assertEqual(made(first, tank("2026-10-05", "etanol", 10, 40, 1200, parcial=True), tank("2026-10-09", "gasolina", 20, 120, 1300)), {}, "com os dois misturados, não")
        self.assertEqual(made(first, tank("2026-10-09", "gasolina", 30, 180)), {}, "sem os quilômetros, não")
        self.assertEqual(made(first, tank("2026-10-09", "gasolina", 30, 180, 99999)), {}, "um número errado do painel não vira consumo")
        self.assertEqual(made(first, tank("2026-10-09", "gasolina aditivada", 30, 190, 1300))["gasolina"]["km_l"], 10.0, "a aditivada é gasolina")

    def test_each_car_has_its_own_number(self):
        R = self.S.refuels
        cfg = {"carros": ["Gol", "Fusca"], "abastecimentos": [*TANKS, tank("2026-11-02", "gasolina", 30, 180, 500, carro="Fusca"), tank("2026-11-12", "gasolina", 30, 180, 740, carro="fusca")]}
        self.assertEqual([(c["carro"], c["limite"]) for c in R.consumption(cfg)], [("Fusca", None), ("Gol", 75)], "o de sem nome é do primeiro; o último abastecido vem antes")
        self.assertEqual(R.km_per_liter(cfg, "gasolina"), 8.0)

    def test_what_is_not_a_refuel_is_left_out(self):
        bad = [None, {}, tank("2026-13-01", "gasolina", 1, 6), tank("2026-10-01", "querosene", 10, 60), tank("2026-10-01", "gasolina", 0, 60), tank("2026-10-01", "gasolina", 10, 1000),
               tank("2026-10-01", "gás de cozinha", 13, 110)]
        self.assertEqual(self.S.refuels.read_refuels({"abastecimentos": bad}), [])

    def test_the_paid_price_is_the_one_of_the_station(self):
        S, today = self.S, self.S.today_br()
        before = (date.fromisoformat(today) - timedelta(days=4)).isoformat()
        self.save([at(before, "Posto Da Ana", "Rua Das Flores 10", "gasolina", 6.00), at(before, "Posto Longe", "Rua Distante 1", "gasolina", 5.00)],
                  [{"nome": "Posto da Ana", "rua": "Rua das Flores", "numero": "10", "km": 0.5}])
        self.cfg(5, abastecimentos=[tank(today, "gasolina", 40, 228, posto="Posto Da Ana", rua="Rua Das Flores 10"), tank(today, "gasolina", 10, 59, posto="Posto do Beto", carro="x"),
                                    tank(today, "gasolina", 10, 50, posto="Posto Longe", rua="Rua Distante 1", carro="y")])
        p = S.fuel_state()["produtos"][0]
        self.assertEqual([(x["posto"], x["preco"], x["data"], x.get("pago")) for x in p["postos"]], [("Posto Da Ana", 5.7, today, True), ("Posto do Beto", 5.9, today, True)],
                         "o da pesquisa muda, o que ela não tem entra, e o que ficou longe continua fora")
        self.assertEqual((p["media"], p["data"]), (5.8, before))
        self.cfg(5, abastecimentos=[tank("2026-01-10", "gasolina", 40, 200, posto="Posto Da Ana", rua="Rua Das Flores 10")])
        self.assertEqual(S.fuel_state()["produtos"][0]["postos"][0]["preco"], 6.0, "a coleta mais nova vale mais que o pago de antes")


class Trip(Saved):
    def test_ten_cents_nine_km_away_do_not_pay(self):
        S, today = self.S, self.S.today_br()
        self.save([at(today, f"Posto {n}", f"Rua {n} {i}", "gasolina", price) for i, (n, price) in enumerate((("Perto", 6.00), ("Longe", 5.90), ("Barato", 5.20)), 1)],
                  [{"nome": n, "rua": f"Rua {n}", "numero": str(i), "km": km} for i, (n, km) in enumerate((("Perto", 0.5), ("Longe", 9.5), ("Barato", 4.5)), 1)], 10)
        found = S.fuel_choice.screen_state()["postos"]
        self.assertEqual([(s["nome"], s["compensa"]) for s in found], [("Posto Barato", True), ("Posto Perto", True), ("Posto Longe", False)], "o que não se paga desce para o fim")
        self.assertEqual(found[2]["ida"], "Em 40 litros, economiza R$ 4 e gasta uns R$ 11 a mais para ir e voltar, a 10 km por litro. Não compensa.")
        self.assertEqual(found[0]["ida"], "Em 40 litros, economiza R$ 32 e gasta uns R$ 4 a mais para ir e voltar, a 10 km por litro.")
        self.assertNotIn("ida", found[1])
        self.assertIn(f"Até o Posto Longe: {found[2]['ida']}", S._tool_fuel({}, S.load_config(), {}).split("\n"))
        self.cfg(10, abastecimentos=[tank("2026-10-01", "gasolina", 30, 180, 1000), tank("2026-10-10", "gasolina", 30, 180, 1600)])
        self.assertIn("a 20 km por litro", S.fuel_choice.screen_state()["postos"][-1]["ida"], "o consumo do carro da casa")

    def test_each_station_once_with_the_fuel_to_buy_first(self):
        S, today = self.S, self.S.today_br()
        self.save([at(today, "Posto Da Ana", "Rua Das Flores 10", "gasolina", 5.99), at(today, "Posto Da Ana", "Rua Das Flores 10", "etanol", 4.19),
                   at(today, "Posto Do Beto", "Avenida Do Sol S/n", "gasolina", 6.19)])
        e = S.fuel_choice.screen_state()
        self.assertEqual([(s["nome"], s["endereco"], [p["nome"] for p in s["precos"]]) for s in e["postos"]],
                         [("Posto da Ana", "Rua das Flores, 10", ["Etanol", "Gasolina"]), ("Posto do Beto", "Avenida do Sol, S/n", ["Gasolina"])])
        self.assertEqual((e["resposta"]["abasteca"], e["resposta"]["medido"]), ("etanol", False))


class Tools(Saved):
    def test_note_correct_and_delete(self):
        S, today = self.S, self.S.today_br()
        self.save([at(today, "Posto Da Ana", "Rua Das Flores 10", "etanol", 4.19)])
        t = S.use_tool("abasteci", {"combustivel": "álcool", "litros": 40, "valor": 167.6, "km": 45230, "posto": "posto da ana"}, "Claude")
        self.assertEqual(t, f"Anotado: {S.br_date(today)}: 40 l de etanol por R$ 167,60 (R$ 4,19 o litro), no Posto da Ana, com 45.230 km.")
        kept, = S.load_config()["abastecimentos"]
        self.assertEqual((kept["posto"], kept["rua"]), ("Posto Da Ana", "Rua Das Flores 10"), "o da pesquisa, para o preço valer nele")
        S.use_tool("abasteci", {"id": kept["id"], "valor": 160, "encheu": False}, "Claude")
        fixed, = S.load_config()["abastecimentos"]
        self.assertEqual((fixed["valor"], fixed["km"], fixed["parcial"], fixed["dia"]), (160, 45230, True, today))
        self.assertIn(f"(id {kept['id']})", S.use_tool("abastecimentos", {}, "Claude"))
        for bad in ({}, {"combustivel": "etanol", "litros": 40}, {"combustivel": "etanol", "litros": 40, "valor": 4}, {"combustivel": "etanol", "litros": 40, "valor": 160, "dia": "2999-01-01"}, {"id": "nada"}):
            with self.assertRaises(S.ToolError):
                S.use_tool("abasteci", bad, "Claude")
        S.use_tool("apagar_abastecimento", {"id": kept["id"]}, "Claude")
        self.assertEqual(S.load_config()["abastecimentos"], [])

    def test_with_two_cars_it_asks_which(self):
        S = self.S
        S.use_tool("mudar_opcoes", {"carros": ["Gol", "Fusca"]}, "Claude")
        with self.assertRaisesRegex(S.ToolError, "Gol ou Fusca"):
            S.use_tool("abasteci", {"combustivel": "etanol", "litros": 40, "valor": 160}, "Claude")
        self.assertIn(", Fusca", S.use_tool("abasteci", {"combustivel": "etanol", "litros": 40, "valor": 160, "carro": "fusca"}, "Claude"))
        self.assertEqual(json.loads(S.use_tool("opcoes", {}, "Claude"))["carros"], ["Gol", "Fusca"])


class KitchenGas(AnpBase):
    def setUp(self):
        super().setUp()
        sold = lambda shop, price, city="EXEMPLÓPOLIS": f"S;ES;{city};{shop}; 00.000.000/0001-00;RUA DO GAS;7;;CENTRO;01000-000;GLP;23/11/2026;{price};;R$ / 13 kg;BRANCA"  # noqa: E731
        self.anp.files["/ultimas-4-semanas-glp.csv"] = "\n".join([HDR, sold("GAS DA ANA", "112,50"), sold("GAS DO BETO", "105"), sold("GAS DE LONGE", "90", "CANOAS")]).encode()

    def test_the_cylinder_comes_from_the_same_survey(self):
        S = self.S
        e = S.fuel_state(fetch=True, wait=True)
        self.assertEqual((e["gas"]["media"], e["gas"]["n"], [x["posto"] for x in e["gas"]["postos"]]), (108.75, 2, ["Gas Do Beto", "Gas Da Ana"]))
        self.assertNotIn("gas de cozinha", [p["produto"] for p in e["produtos"]], "não é um posto")
        for said in ("gás", "gás de cozinha", "botijão"):
            t = S.use_tool("combustivel", {"produto": said}, "Claude")
            self.assertTrue(t.startswith("Gás de cozinha, o botijão de 13 kg buscado na revenda: média R$ 108,75 em 2 revendas de Exemplópolis (coleta de 23/11)."), t)
        self.assertNotIn("Gás", S.use_tool("combustivel", {"produto": "gnv"}, "Claude"))
        today = S.today_br()
        S.write_config(dict(S.load_config(), reposicao=[{"id": "gas1", "nome": "Botijão de gás", "cada": 60, "unidade": "dia", "desde": (date.fromisoformat(today) - timedelta(days=48)).isoformat()}]))
        self.assertIn("Pela Reposição, faltam 12 dias para trocar.", S.use_tool("combustivel", {"produto": "gás"}, "Claude"))

    def test_without_its_file_the_stations_stay(self):
        S = self.S
        S.fuel_state(fetch=True, wait=True)
        del self.anp.files["/ultimas-4-semanas-glp.csv"]
        S.fuel_fetch("Exemplópolis", "ES")
        e = S.fuel_state()
        self.assertEqual((e["erro"], len(e["produtos"]), e["gas"]["n"]), ("", 3, 2), "e o botijão fica com a última leitura")

    def test_who_updated_reads_it_without_waiting(self):
        S = self.S
        S.fuel_state(fetch=True, wait=True)
        kept = S.read_json(S.FUEL)
        S.write_json(S.FUEL, {k: v for k, v in kept.items() if k != "gas"})
        n = len(self.anp.requests)
        S.fuel_state(fetch=True, wait=True)
        self.assertGreater(len(self.anp.requests), n)


class Kept(Scenario):
    """A página não perde os abastecimentos ao salvar, e o Exportar leva."""

    def test_the_page_keeps_them(self):
        entry = tank("2026-10-01", "etanol", 40.5, 160, 10000, posto="Posto Da Ana", rua="Rua Das Flores 10", carro="Gol", parcial=True)
        out = on_screen({"cfg": {"abastecimentos": [entry, {"id": "ruim"}], "carros": ["Gol", " ", "gol", "Fusca"]}, "run": "[state.abastecimentos, state.carros]"})[0]
        self.assertEqual(out, [[entry], ["Gol", "Fusca"]])

    def test_the_gas_name_is_the_same_on_both_sides(self):
        names = ["Gás", "Botijão de gás", "Gás de cozinha", "Água com gás", "Gás P13", "Gasolina", "Bujão"]
        self.assertEqual(on_screen({"cfg": {}, "run": f"{json.dumps(names)}.map(isKitchenGas)"})[0], [bool(self.S.kitchen_gas.NAMES.search(self.S.norm(n))) for n in names])

    def test_import_brings_them_once(self):
        run = "(matters({lista: [], abastecimentos: %s, carros: ['gol', 'Fusca']}), [state.abastecimentos.length, state.carros])" % json.dumps(TANKS)
        self.assertEqual(on_screen({"cfg": {"abastecimentos": TANKS[:1], "carros": ["Gol"]}, "run": run})[0], [4, ["Gol", "Fusca"]])

    def test_export_takes_them(self):
        self.config(abastecimentos=TANKS, carros=["Gol"])
        d = json.loads(self.S.export_data("json")[0])
        self.assertEqual((len(d["abastecimentos"]), d["carros"]), (4, ["Gol"]))


if __name__ == "__main__":
    unittest.main()

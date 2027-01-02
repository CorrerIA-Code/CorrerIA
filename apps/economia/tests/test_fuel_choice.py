"""Com o que abastecer: uma conta só, com os mesmos postos, na tela, na IA, nos Gráficos, no Relatório e no sensor; e o que a pesquisa da ANP que não
veio, a cidade que mudou e a casa que mudou de lugar dizem. A ANP e o mapa são de mentira; cidades, postos, ruas e preços inventados."""
import unittest
import unittest.mock

from test_fuel_radius import KM, LAT, LON, Base


def at(day, station, street, product, price, **more):
    return {"posto": station, "bairro": "Centro", "rua": street, "bandeira": "", "produto": product, "data": day, "preco": price, **more}


class Saved(Base):
    """Com a pesquisa e o mapa já guardados, sem rede."""

    def save(self, rows, stations=(), radius=5, **more):
        S = self.S
        S.write_json(S.FUEL, {"cidade": "Exemplópolis", "uf": "EX", "buscado_em": S.now(), "linhas": rows, **more})
        if stations:
            S.write_json(S.MAP_GAS_STATIONS, {"em": S.now(), "raio_km": radius, "cidade": "Exemplópolis", "casa": [LAT, LON], "postos": list(stations), "cidades": []})
        S.numbers.comb_month_record("Exemplópolis", "EX", rows)
        self.cfg(radius)

    def near_and_far(self, day):
        """Perto de casa o etanol custa 71% da gasolina; na cidade toda, 68%."""
        self.save([at(day, "Posto Da Ana", "Rua Das Flores 10", "gasolina", 6.00), at(day, "Posto Da Ana", "Rua Das Flores 10", "etanol", 4.26),
                   at(day, "Posto Longe", "Rua Distante 1", "gasolina", 6.00), at(day, "Posto Longe", "Rua Distante 1", "etanol", 3.90)],
                  [{"nome": "Posto da Ana", "rua": "Rua das Flores", "numero": "10", "km": 0.5}])


class OneAnswer(Saved):
    def test_everyone_says_the_same_fuel_and_where_the_average_is_from(self):
        S, today = self.S, self.S.today_br()
        self.near_and_far(today)
        pick = S.fuel_choice.saved_answer()
        self.assertEqual((pick["abasteca"], pick["pct"], pick["limite"], pick["onde"]), ("gasolina", 71.0, 70, "nos postos a até 5 km de casa"))
        self.assertTrue(S._tool_fuel({}, S.load_config(), {}).endswith("Na média, o etanol custa 71% da gasolina. No carro desta casa, compensa até 70%: abasteça com gasolina."))
        gas = S.gas_state()
        self.assertEqual((gas["state"], gas["attributes"]["etanol"], gas["attributes"]["abasteca_com"], gas["attributes"]["media"]),
                         (6.0, 4.26, "gasolina", "nos postos a até 5 km de casa"))
        d = S.charts_data()
        self.assertEqual(S.fuel_chart.phrase(d["combustivel"]),
                         "A gasolina está R$\u00a06,00 nos postos a até 5 km de casa. O etanol custa 71% da gasolina: abasteça com gasolina")
        self.cfg(5, etanol_ate=71)
        self.assertEqual([S.fuel_choice.saved_answer()["abasteca"], S.gas_state()["attributes"]["abasteca_com"], S.charts_data()["combustivel"]["abasteca"]], ["etanol"] * 3)

    def test_the_share_on_the_screen_is_the_one_that_decides(self):
        E = self.S.ethanol
        self.assertEqual([E.fuel_to_buy(E.ethanol_share(e, 10), 70) for e in (7.0, 7.01, 7.04)], ["etanol", "gasolina", "gasolina"], "70,4% não é «até 70%»")
        self.assertEqual([E.share_txt(x) for x in (69.9, 70.0)], ["69,9%", "70%"])

    def test_who_took_ethanol_out_of_the_options_is_not_told_to_use_it(self):
        self.near_and_far(self.S.today_br())
        self.cfg(5, combustiveis=["gasolina", "diesel"])
        self.assertIsNone(self.S.fuel_choice.saved_answer()["abasteca"])

    def test_an_old_price_says_its_month(self):
        """Quem buscou uma vez em agosto via em janeiro o preço de agosto como o de hoje."""
        S = self.S
        self.save([at("2026-08-20", "Posto Da Ana", "Rua Das Flores 10", "gasolina", 5.80), at("2026-08-20", "Posto Da Ana", "Rua Das Flores 10", "etanol", 3.90)])
        with unittest.mock.patch.object(S.fuel, "STALE_DAYS", 15):
            d = S.charts_data(today="2027-01-10")
            self.assertEqual(S.fuel_chart.phrase(d["combustivel"]), "Em agosto, a gasolina estava R$\u00a05,80 nos postos de Exemplópolis", "sem mandar abastecer com o preço de outro tempo")
            self.assertEqual(next(x for x in d["resumo"] if x[0] == "Gasolina")[4], "em agosto")
            item = next(x for x in S.charts.indicators(d)["itens"] if x["id"] == "gasolina")
            self.assertEqual((item["titulo"], item["valor"], item["detalhe"][:9]), ("Gasolina em agosto", 5.8, "Em agosto"))
            gas = S.gas_state(today="2027-01-10")
            self.assertEqual((gas["state"], gas["attributes"]["etanol"], gas["attributes"]["abasteca_com"]), ("unknown", None, None))
            self.assertNotIn("abasteça", S._tool_fuel({}, S.load_config(), {}))


class WhatTheScreenSays(Saved):
    def test_a_station_without_a_street_number_is_found(self):
        S = self.S
        for end in ("S/N", "SN", "Km 3", "Km 3,5", "S/N Km 12", ""):
            self.assertEqual(S.street_key(f"Avenida Brasil {end}"), ("brasil", ""), end)
        self.assertEqual([S.street_key(x) for x in ("Rodovia BR-101 Km 3", "Rod. Br 101", "Rodovia Sc 401 1200", "Rua Km 5")], [("br 101", ""), ("br 101", ""), ("sc 401", "1200"), ("", "")])
        row = at("2026-11-23", "Posto Qualquer", "Avenida Brasil S/N", "gasolina", 5.0)
        self.assertEqual(S.map_gas_station(row, [{"nome": "Outro", "rua": "Av. Brasil", "numero": "", "km": 0.4}])["km"], 0.4)

    def test_every_station_goes_to_the_screen(self):
        rows = [at(self.S.today_br(), f"Posto {n}", f"Rua Um {n}", "gasolina", 5 + n / 10) for n in range(1, 9)]
        self.save(rows)
        self.assertEqual(len(self.S.fuel_state()["produtos"][0]["postos"]), 8)
        self.assertEqual(self.S._tool_fuel({"produto": "gasolina"}, self.S.load_config(), {}).count("\n- "), 5, "a IA continua com os cinco mais baratos")

    def test_a_city_out_of_the_survey_is_said_after_a_restart(self):
        self.save([])
        self.assertEqual(self.S.fuel_state(fetch=True)["erro"], "A ANP não tem postos pesquisados em Exemplópolis nas últimas semanas.")
        self.assertEqual(self.f.requests, [], "em dia: nada é baixado")

    def test_a_silent_anp_is_said_with_the_kept_prices(self):
        S = self.S
        self.near_and_far(S.today_br())
        with unittest.mock.patch.object(S.fuel, "_files", side_effect=OSError("fora do ar")):
            S.fuel_fetch("Exemplópolis", "EX")
        e = S.fuel_state()
        self.assertEqual((e["erro"], len(e["produtos"])), ("Não consegui abrir os preços da ANP agora.", 2))
        self.assertIn("Não consegui abrir os preços da ANP agora. Os preços são os da última leitura.", S._tool_fuel({}, S.load_config(), {}).split("\n"))

    def test_the_reason_of_the_old_city_stays_with_it(self):
        S = self.S
        with unittest.mock.patch.object(S.fuel, "_files", side_effect=OSError("fora do ar")):
            S.fuel_fetch("Exemplópolis", "EX")
        self.assertEqual(S.fuel_state()["erro"], "Não consegui abrir os preços da ANP agora.")
        S.write_json(S.FLYERS, {"_cep": {"cep": "01000000", "cidade": "Vila Exemplo", "uf": "EX"}})
        S.write_config(dict(S.load_config(), cep="01000-000", comb_cada=7))
        self.assertEqual((S.fuel_state()["cidade"], S.fuel_state()["erro"]), ("Vila Exemplo", ""))
        with unittest.mock.patch.object(S.fuel, "_comb_start", return_value=True) as start:
            self.assertTrue(S.fuel_right_away(), "a falha da cidade de antes não segura a busca da nova")
            start.assert_called_once()


class Moved(Base):
    def test_moving_inside_the_city_reads_the_map_again(self):
        S = self.S
        self.cfg(5)
        e = S.fuel_state(fetch=True, wait=True)
        self.assertEqual(dict(self.gas_stations(e))["Posto Da Ana Ltda"], 0.5)
        with unittest.mock.patch.object(S.fuel.map_mod, "TEST_HOME", f"{LAT - 3 * KM},{LON}"):
            self.assertEqual(S.fuel_state()["raio_km"], 0, "os quilômetros da casa de antes não aparecem")
            e = S.fuel_state(fetch=True, wait=True)
            self.assertEqual((dict(self.gas_stations(e))["Auto Posto Beto Ltda"], len(self.f.queries)), (0.0, 2))
        with unittest.mock.patch.object(S.fuel.map_mod, "TEST_HOME", f"{LAT - 3.05 * KM},{LON}"):
            S.fuel_state(fetch=True, wait=True)
            self.assertEqual(len(self.f.queries), 2, "uns metros não pedem outro mapa")

    def test_a_map_from_before_is_read_again_only_when_asked(self):
        S = self.S
        self.cfg(5)
        S.fuel_state(fetch=True, wait=True)
        m = S.read_json(S.MAP_GAS_STATIONS)
        S.write_json(S.MAP_GAS_STATIONS, {k: v for k, v in m.items() if k != "casa"})
        self.assertEqual(S.fuel_state()["raio_km"], 5)
        S.fuel_state(fetch=True, wait=True)
        self.assertEqual((len(self.f.queries), "casa" in S.read_json(S.MAP_GAS_STATIONS)), (2, True))


if __name__ == "__main__":
    unittest.main()

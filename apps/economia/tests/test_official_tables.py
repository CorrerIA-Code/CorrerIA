"""As tabelas de Dados › Tabelas (services/official_tables.py): o que confere cada uma, a nova que chega pela internet e vale na hora, e o Atualizar agora. O
servidor das tabelas é de mentira."""
import copy
from datetime import date, timedelta
import unittest
import unittest.mock as mock

from support import Cenario
from fake_tables import FakeTables, bundled
from test_api_routes import Rotas


def rates(states, day="2026-01-01", rate="17"):
    return [{"uf": s, "desde": day, "icms": rate} for s in sorted(states)]


class Check(Cenario):
    def refuses(self, check, good, changes):
        check(good)
        for change in changes:
            data = copy.deepcopy(good)
            new = change(data)
            with self.subTest(change=str(new)[:80]), self.assertRaises(ValueError):
                check(data if new is None else new)

    def test_o_icms_dos_remedios(self):
        S = self.S

        def first(**new):
            return lambda d: d["geral"][0].update(new)
        self.refuses(S.check_medicine_icms, {"geral": [*rates(S.STATES), *rates(["SP"], "2027-01-01", "20.5")], "generico": rates(["SP"], rate="12")}, [
            lambda d: [], lambda d: {"geral": d["geral"]}, lambda d: d["geral"].pop(0), first(desde="2999-01-01"), first(desde="ontem"), first(uf="XX"), first(uf=["AC"]),
            first(icms=17), first(icms="17%"), first(icms="35.5"), first(icms="40"), first(icms="-1"), first(icms="17.0"), first(icms="nan"), first(icms="1e1"), first(icms=None),
            lambda d: d["geral"].append(dict(d["geral"][0])), lambda d: d["geral"].append("AC"), lambda d: d["geral"].extend(rates(S.STATES) * 20), lambda d: d["generico"][0].update(icms="x")])

    def test_the_limit_of_the_barcode_bases(self):
        T = self.S.official_tables
        self.assertEqual((T.barcode_limit(), self.S.FACTS.per_minute), (bundled("service-limits")["data"]["open_facts"]["por_minuto"], T.barcode_limit() // 3))
        good = bundled("service-addresses")["data"]
        self.refuses(T.check_address_table, good, [lambda d: d.update(open_food_facts=None), lambda d: d.update(open_food_facts="https://openfoodfacts.exemplo.org/api/v3.6")])

    def test_the_servers_of_the_map(self):
        good = bundled("service-addresses")["data"]
        self.refuses(self.S.official_tables.check_address_table, good, [lambda d: d.update(overpass_spare=None), lambda d: d.update(anp_prices=None), lambda d: d.update(overpass="https://mapa.exemplo.org/api/interpreter"),
                                                                       lambda d: d.update(overpass="http://overpass.private.coffee/api/interpreter"), lambda d: d.update(overpass="https://private.coffee.exemplo.org/api")])
        self.S.official_tables.check_address_table({**good, "overpass": good["overpass_spare"], "overpass_spare": good["overpass"]})  # a ordem pode mudar na tabela

    def test_a_lista_da_farmacia_popular(self):
        S = self.S

        def first(**new):
            return lambda d: d["remedios"][0].update(new)
        good = copy.deepcopy(S.TABLES.data("popular-pharmacy"))
        self.refuses(S.check_popular_pharmacy, good, [
            lambda d: None if d.clear() else d, lambda d: d.update(mes="2026-13"), lambda d: d.update(atualizada="16/10/2026"), lambda d: d["remedios"].__delitem__(slice(24, None)),
            lambda d: d.update(remedios="x"), lambda d: d["remedios"].append(3), first(nome="50 mg"), first(nome="<b>Losartana 50 mg"), first(nome=" Losartana 50 mg"), first(nome=None), first(nome="x" * 200),
            first(para=""), first(codigos=[]), first(codigos="7891317425869"), first(codigos=["7891317425860"]), first(codigos=[7891317425869]), first(codigos=["78913174"]),
            lambda d: d["remedios"][0]["codigos"].append(d["remedios"][1]["codigos"][0]), lambda d: d["remedios"][0].update(nome=d["remedios"][1]["nome"], para=d["remedios"][1]["para"]),
            lambda d: d.update(remedios=d["remedios"] * 20)])

    def test_de_cada_estado_vale_a_que_ja_comecou(self):
        S = self.S
        data = {"geral": [*rates(S.STATES), *rates(["SP"], "2027-01-01", "20.5")], "generico": rates(["SP"], rate="12")}
        with mock.patch.object(S.TABLES, "data", lambda name: data):
            self.assertEqual([S.medicine_icms("SP", d) for d in ("2025-12-31", "2026-12-31", "2027-01-01")], [("", ""), ("17", "12"), ("20.5", "12")])
            self.assertEqual((S.medicine_icms("ES", "2027-01-01"), S.medicine_icms("", "2027-01-01")), (("17", ""), ("", "")))


class Refresh(Rotas):
    def setUp(self):
        super().setUp()
        self.site = FakeTables()
        self.site.__enter__()
        self.addCleanup(self.site.__exit__)
        patch = mock.patch.object(self.S.TABLES, "base", self.site.url)
        patch.start()
        self.addCleanup(patch.stop)

    def test_o_atualizar_agora(self):
        S, day = self.S, self.S.hoje_br()
        shown = self.pede("GET", "/api/estado")[1]["tabelas"]
        self.assertIn({"redes": ["pague menos"], "nome": "Cliente Ouro"}, self.pede("GET", "/api/estado")[1]["nomes_dos_clubes"])
        self.assertEqual([t["nome"] for t in shown], ["ICMS dos remédios por estado", "Lista da Farmácia Popular", "Alimentos das alergias", "Limites do Google", "Lojas da internet", "Sites de folhetos", "Limites do TomTom"])
        self.assertTrue(all(t["fonte"].startswith("https://www.gov.br/") for t in shown[:3]))
        self.assertEqual(self.pede("POST", "/api/tabelas", {}), (200, {"changed": [], "failed": len(S.TABLES.valid), "tables": shown}), "sem internet, fica a que estava")
        self.assertTrue(S.confere("Losartana 50 mg"))
        for name in S.TABLES.valid:
            self.site.tables[name] = bundled(name)
        self.assertEqual(self.pede("POST", "/api/tabelas", {})[1], {"changed": [], "failed": 0, "tables": shown})
        # os limites relidos com os mesmos números só mudam o dia; com outro número, valem na hora
        google = self.site.tables["google-limits"]
        google["updated"] = day
        for row in google["data"]["servicos"].values():
            row["lido"] = day
        done = self.pede("POST", "/api/tabelas", {})[1]
        self.assertEqual((done["changed"], done["tables"][3]["conferida"]), ([], day))
        google["updated"] = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
        google["data"]["servicos"]["lojas_texto"]["gratis"] = 500
        self.assertEqual((self.pede("POST", "/api/tabelas", {})[1]["changed"], S.google_quota.state("lojas")["limite"]), (["Limites do Google"], 450))
        google["updated"] = (date.fromisoformat(day) + timedelta(days=2)).isoformat()
        google["data"]["servicos"]["tomtom_rotas"]["gratis"] = 2500
        self.assertEqual((self.pede("POST", "/api/tabelas", {})[1]["changed"], S.google_quota.state("tomtom_rotas")["limite"]), (["Limites do TomTom"], 2250))
        # a lista nova, sem a losartana e com o mês novo, vale na hora, sem reiniciar
        new = self.site.tables["popular-pharmacy"]
        new["updated"] = day
        new["data"].update(mes="2026-12", remedios=[r for r in new["data"]["remedios"] if not r["nome"].startswith("Losartana")])
        new["data"]["remedios"][0]["nome"] = "Remédio de exemplo 7 mg"
        done = self.pede("POST", "/api/tabelas", {})[1]
        self.assertEqual((done["changed"], done["failed"], done["tables"][1]["conferida"]), (["Lista da Farmácia Popular"], 0, day))
        self.assertEqual((S.confere("Losartana 50 mg"), S.mes_da_lista(), S.confere("Remédio de exemplo 7 mg")["codigo"]), (None, "dezembro de 2026", False))
        self.assertEqual(self.pede("GET", "/api/estado")[1]["farmacia_popular"]["lista"], "dezembro de 2026")

    def test_o_laco_segue_depois_de_um_erro(self):
        S, waits = self.S, []

        def sleep(seconds):
            waits.append(seconds)
            if len(waits) == 3:
                raise SystemExit
        with mock.patch.object(S.TABLES, "refresh", side_effect=RuntimeError("x")) as refresh, mock.patch.object(S.live_tables.time, "sleep", sleep), self.assertRaises(SystemExit):
            S.loop()
        self.assertEqual((waits, refresh.call_count), ([S.FIRST_CHECK, S.CHECK_EVERY, S.CHECK_EVERY], 2))


if __name__ == "__main__":
    unittest.main()

"""As tabelas de Dados › Tabelas (services/official_tables.py): o que confere cada uma, a nova que chega pela internet e vale na hora, e o Atualizar agora. O
servidor das tabelas é de mentira."""
import contextlib
import copy
import json
import os
import tempfile
from datetime import date, timedelta
import unittest
import unittest.mock as mock
from urllib.parse import urlsplit

from support import Scenario
from fake_tables import FakeTables, bundled
from test_api_routes import RouteList


def rates(states, day="2026-01-01", rate="17"):
    return [{"uf": s, "desde": day, "icms": rate} for s in sorted(states)]


class Check(Scenario):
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

    def test_the_address_of_the_postal_code(self):
        good = bundled("service-addresses")["data"]
        self.refuses(self.S.official_tables.check_address_table, good, [lambda d: d.update(viacep="https://viacep.com.br.exemplo.org/ws"), lambda d: d.update(brasilapi="http://brasilapi.com.br/api")])

    def test_the_versions_of_the_services(self):
        """Cada pedido leva a versão de agora, sem reiniciar."""
        from ai import embeddings
        from integrations import postal_code, tomtom
        from stores import sites
        from shared import api_versions, key_domains
        S, opened = self.S, []

        def opens(req, timeout=0):
            opened.append(req.full_url)
            raise OSError("sem rede")
        now = dict(google_places="v3", google_routes="v4", gemini="v2beta", tomtom_search="3", tomtom_routing="2", tomtom_orbis_geocode="7", tomtom_orbis_routing="8", brave_search="v2", brasilapi_postal_code="v3")
        with mock.patch.dict(api_versions._now, now), mock.patch.object(key_domains, "_opener", lambda _service: mock.Mock(open=opens)), mock.patch.dict(os.environ, SENTIDO_GEMINI=""):
            for call in (lambda: S.google_post("https://places.googleapis.com/{v}/places:searchText", {}, "k", "places.id"), lambda: S._routes_post("https://routes.googleapis.com/directions/{v}:computeRoutes", {}, "k", "x"),
                         lambda: embeddings.via_gemini(["leite"], "k", "gemini-embedding-001")):
                with self.assertRaises(Exception):
                    call()
            with mock.patch.object(sites, "BRAVE", "https://api.search.brave.com/res/{v}/web/search"), self.assertRaises(Exception):
                sites.brave_search("mercado", "k")
            with mock.patch.object(postal_code, "BRASILAPI", ""), mock.patch.object(postal_code.web, "_data_opener", mock.Mock(open=opens)):
                postal_code.cep_address("01001000")
        self.assertEqual([url.split("/")[3:5] for url in opened], [["v3", "places:searchText"], ["directions", "v4:computeRoutes"], ["v2beta", "models"], ["res", "v2"], ["api", "cep"]])
        self.assertTrue(opened[-1].endswith("/cep/v3/01001000"))
        def refuses(_service, request, new=False):
            opened.append(request.headers["Tomtom-api-version"] if new else urlsplit(request.full_url).path.split("/")[-4:-1] if "geocode" in request.full_url else request.full_url.split("/calculateRoute")[0][-1])
            raise S.SearchError("fora do ar")
        S.write_secrets({"tomtom": {"key": "chave-inventada"}})
        tomtom.forget_refusal()
        self.addCleanup(tomtom.forget_refusal)
        with mock.patch.dict(api_versions._now, now), mock.patch.object(tomtom, "_send", refuses):
            for call in (lambda: tomtom.find_place("Rua das Flores", (-23.5, -46.6)), lambda: tomtom.drive([(-23.5, -46.6), (-23.6, -46.7)])):
                with self.assertRaises(S.SearchError):
                    call()
        self.assertEqual(opened[-4:], ["7", ["search", "3", "geocode"], "8", "2"], "a nova e, sem ela, a de antes, cada uma na versão da tabela")

    def test_the_servers_of_the_map(self):
        good = bundled("service-addresses")["data"]
        self.refuses(self.S.official_tables.check_address_table, good, [lambda d: d.update(overpass_spare=None), lambda d: d.update(anp_prices=None), lambda d: d.update(overpass="https://mapa.exemplo.org/api/interpreter"),
                                                                       lambda d: d.update(overpass="http://overpass.private.coffee/api/interpreter"), lambda d: d.update(overpass="https://private.coffee.exemplo.org/api")])
        self.S.official_tables.check_address_table({**good, "overpass": good["overpass_spare"], "overpass_spare": good["overpass"]})  # a ordem pode mudar na tabela
        # o overpass-api.de pede para um aplicativo não usar: a tabela guardada que cita ele não vale, e a casa fica com a que veio com o módulo
        german = {**good, "overpass": "https://overpass-api.de/api/interpreter"}
        self.refuses(self.S.official_tables.check_address_table, good, [lambda d: d.update(german)])
        with tempfile.TemporaryDirectory() as saved:
            with open(os.path.join(saved, "service-addresses.json"), "w", encoding="utf-8") as f:
                json.dump({**bundled("service-addresses"), "updated": (date.today() + timedelta(days=1)).isoformat(), "data": german}, f)
            now = self.S.official_tables.TABLES
            self.assertEqual(type(now)(now.valid, now.bundled, saved).data("service-addresses"), good)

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


class Refresh(RouteList):
    def setUp(self):
        super().setUp()
        self.site = FakeTables()
        self.site.__enter__()
        self.addCleanup(self.site.__exit__)
        patch = mock.patch.object(self.S.TABLES, "base", self.site.url)
        patch.start()
        self.addCleanup(patch.stop)

    def test_o_atualizar_agora(self):
        S = self.S
        # o dia seguinte ao da tabela que veio: a do mesmo dia não é mais nova, e não entra
        day = max(S.today_br(), *((date.fromisoformat(bundled(name)["updated"]) + timedelta(days=1)).isoformat() for name in ("google-limits", "popular-pharmacy")))
        self.addCleanup(setattr, S.TABLES, "clock", S.TABLES.clock)
        S.TABLES.clock = lambda real=S.TABLES.clock: real() + 5 * 86400  # as datas de daqui a uns dias não são do futuro
        shown = self.asks("GET", "/api/estado")[1]["tabelas"]
        self.assertIn({"redes": ["pague menos"], "nome": "Cliente Ouro"}, self.asks("GET", "/api/estado")[1]["nomes_dos_clubes"])
        self.assertEqual([t["nome"] for t in shown], ["ICMS dos remédios por estado", "Lista da Farmácia Popular", "Alimentos das alergias", "Limites do Google", "Lojas da internet", "Sites de folhetos", "Clubes das lojas", "Códigos de erro das lojas", "Limites do TomTom"])
        self.assertTrue(all(t["fonte"].startswith("https://www.gov.br/") for t in shown[:3]))
        self.assertEqual(self.asks("POST", "/api/tabelas", {}), (200, {"changed": [], "failed": len(S.TABLES.valid), "de": len(S.TABLES.valid), "tables": shown}), "sem internet, fica a que estava")
        self.assertTrue(S.checks("Losartana 50 mg"))
        for name in S.TABLES.valid:
            self.site.tables[name] = bundled(name)
        self.assertEqual(self.asks("POST", "/api/tabelas", {})[1], {"changed": [], "failed": 0, "de": len(S.TABLES.valid), "tables": shown})
        # os limites relidos com os mesmos números só mudam o dia; com outro número, valem na hora
        google = self.site.tables["google-limits"]
        google["updated"] = day
        for row in google["data"]["servicos"].values():
            row["lido"] = day
        done = self.asks("POST", "/api/tabelas", {})[1]
        self.assertEqual((done["changed"], done["tables"][3]["conferida"]), ([], day))
        google["updated"] = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
        google["data"]["servicos"]["lojas_texto"]["gratis"] = 500
        self.assertEqual((self.asks("POST", "/api/tabelas", {})[1]["changed"], S.google_quota.state("lojas")["limite"]), (["Limites do Google"], 450))
        google["updated"] = (date.fromisoformat(day) + timedelta(days=2)).isoformat()
        google["data"]["servicos"]["tomtom_rotas"]["gratis"] = 2500
        self.assertEqual((self.asks("POST", "/api/tabelas", {})[1]["changed"], S.google_quota.state("tomtom_rotas")["limite"]), (["Limites do TomTom"], 2250))
        # a lista nova, sem a losartana e com o mês novo, vale na hora, sem reiniciar
        new = self.site.tables["popular-pharmacy"]
        new["updated"] = day
        new["data"].update(mes="2026-12", remedios=[r for r in new["data"]["remedios"] if not r["nome"].startswith("Losartana")])
        new["data"]["remedios"][0]["nome"] = "Remédio de exemplo 7 mg"
        done = self.asks("POST", "/api/tabelas", {})[1]
        self.assertEqual((done["changed"], done["failed"], done["tables"][1]["conferida"]), (["Lista da Farmácia Popular"], 0, day))
        self.assertEqual((S.checks("Losartana 50 mg"), S.list_month(), S.checks("Remédio de exemplo 7 mg")["codigo"]), (None, "dezembro de 2026", False))
        self.assertEqual(self.asks("GET", "/api/estado")[1]["farmacia_popular"]["lista"], "dezembro de 2026")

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

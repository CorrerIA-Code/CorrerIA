"""Os postos de combustível nos cantos: a pesquisa que parou, o posto no limite da distância e o que aparece enquanto busca. Cidades, postos e preços
inventados."""
import importlib
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from support import CEP, clean, server

NOW = datetime(2026, 6, 20, 15, tzinfo=timezone.utc)


class Stopped(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW


def row(**more):
    return {"posto": "POSTO DA ANA LTDA", "rua": "RUA DAS FLORES 10", "produto": "gasolina", "data": "2026-06-18", "preco": 5.99, **more}


class Fuel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.F = importlib.import_module("services.fuel")

    def setUp(self):
        self.swap("datetime", Stopped)
        self.swap("COMB", {"rodando": False, "erro": "", "erro_mapa": "", "falhou": None, "de": ("Exemplópolis", "EX")})
        self.swap("fuel_city", lambda cfg=None: ("Exemplópolis", "EX"))
        self.S.write_config({"cep": CEP, "raio_km": 2, "comb_cada": "7"})
        for file in (self.F.FUEL, self.F.MAP_GAS_STATIONS):
            self.S.write_json(file, {})

    def swap(self, name, new):
        p = mock.patch.object(self.F, name, new)
        p.start()
        self.addCleanup(p.stop)

    def kept(self, **more):
        self.S.write_json(self.F.FUEL, {"cidade": "Exemplópolis", "uf": "EX", "outras": [], "buscado_em": "2026-06-20T10:00:00+00:00", "linhas": [row()], **more})

    def test_the_research_that_stopped(self):
        """Até 15 dias é o atraso de sempre; no 16º, a tela diz de quando são os preços."""
        self.assertEqual(self.F._stale([row(data="2026-06-05"), row(data="2026-05-01")]), "")
        self.assertTrue(self.F._stale([row(data="2026-06-04")]).startswith("Os preços são de 04/06/2026:"))

    def test_while_it_is_looking(self):
        """Com a busca andando, a tela ainda não pede para tocar em Atualizar."""
        self.kept()
        self.assertIn("Toque em Atualizar", self.F.fuel_state()["aviso"])
        self.F.COMB["rodando"] = True
        state = self.F.fuel_state()
        self.assertEqual((state["aviso"], state["buscando"], state["buscado_em"]), ("", True, "2026-06-20T10:00:00+00:00"))

    def test_the_map_alone_when_the_prices_are_there(self):
        self.kept(outras=["Vizinhópolis"])
        asked = []
        self.swap("fetch_map_gas_stations", lambda radius, city: {"cidades": ["Vizinhópolis"]})
        self.swap("_files", lambda: asked.append(1) or [])
        self.F.fuel_fetch("Exemplópolis", "EX", 2, map_only=True)
        self.assertEqual(asked, [])

    def test_the_error_of_before(self):
        """Só com o mapa a buscar, o erro dos preços continua valendo; com tudo de novo, sai."""
        self.swap("fuel_fetch", lambda *a: self.F.COMB.update(rodando=False))
        for only, error in ((True, "Não consegui abrir."), (False, "")):
            self.F.COMB["erro"] = "Não consegui abrir."
            self.F._comb_start("Exemplópolis", "EX", 2, map_only=only).join()
            self.assertEqual(self.F.COMB["erro"], error)

    def test_alone_when_the_house_moved(self):
        began = []
        self.swap("_comb_start", lambda *a: began.append(a) or True)
        self.kept()
        self.assertFalse(self.F.fuel_right_away())
        self.kept(cidade="Outrópolis")
        self.assertTrue(self.F.fuel_right_away(), "o guardado é da cidade de antes")
        self.assertEqual(began, [("Exemplópolis", "EX", 2)])

    def test_the_street_and_the_number(self):
        for said, got in (("Flores 10", ("flores", "10")), ("Rua das Flores 10a", ("flores", "10a")), ("10", ("10", "")), ("R. das Flores", ("flores", ""))):
            self.assertEqual(self.F.street_key(said), got)

    def test_right_on_the_edge(self):
        for km, count in ((2, 1), (2.1, 0)):
            self.assertEqual(len(self.F.gas_stations_in_radius([row()], [{"nome": "Posto da Ana", "km": km}], 2)), count)

    def test_what_the_map_answers(self):
        found = [{"lat": -10.0, "lon": -50.0, "tags": {"name": "Posto da Ana", "brand": "Sol"}}, {"lat": -10.0, "lon": -50.0, "tags": {"brand": "Sol"}}, {"lat": -10.0, "tags": {"name": "Sem lugar"}}, {"lon": -50.0, "tags": {"name": "Sem lugar"}}]
        with mock.patch.object(self.F.overpass, "ask", lambda q: found):
            self.assertEqual([(p["nome"], p["km"]) for p in self.F.osm_gas_stations(-10.0, -50.0, 2000)], [("Posto da Ana", 0), ("Sol", 0)])

    def test_the_hours_after_it_failed(self):
        began = []
        self.swap("_comb_start", lambda *a: began.append(a) or True)
        for hours, yes in ((5.9, False), (6.1, True)):
            self.F.COMB["falhou"] = NOW - timedelta(hours=hours)
            self.assertEqual(self.F.fuel_right_away(), yes)


if __name__ == "__main__":
    unittest.main()

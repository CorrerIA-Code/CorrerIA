"""O CEP nos cantos: de onde vem a cidade, o que se guarda e por quanto tempo. CEP e cidade inventados."""
import importlib
import json
import unittest
from datetime import datetime, timezone
from unittest import mock

from support import clean, server

CEP = "99999000"


class PostalCode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.P = importlib.import_module("integrations.postal_code")

    def setUp(self):
        self.S.write_json(self.P.CEPS, {})
        self.asked = []
        self.site = {"localidade": "Aurora", "uf": "EX"}
        self.swap(self.P.settings, "TEST_FLYERS", False)
        self.swap(self.P.web, "http_json", lambda url, **k: self.asked.append(url) or self.site)

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_the_city_already_known(self):
        """A da última leitura, só se é deste CEP e veio inteira."""
        for known, answer, asked in (({"cep": CEP, "cidade": "Exemplópolis", "uf": "EX"}, "Exemplópolis", 0), ({"cep": CEP, "cidade": "Exemplópolis"}, "Aurora", 1), ({"cep": "88888000", "cidade": "Exemplópolis", "uf": "EX"}, "Aurora", 1)):
            self.S.write_json(self.P.CEPS, {})
            self.asked.clear()
            self.assertEqual(self.P.cep_city("99999-000", {"_cep": known}), (answer, "EX"))
            self.assertEqual(len(self.asked), asked)

    def test_the_address_without_the_state(self):
        self.P._store_cep(CEP, {"cidade": "Exemplópolis"})
        self.assertEqual(self.P.cep_city(CEP, {}), ("Aurora", "EX"))

    def test_what_the_second_site_said_is_kept(self):
        self.site = {"localidade": "Aurora", "uf": "EX", "logradouro": "Rua das Flores"}
        self.P.cep_city(CEP, {})
        self.assertEqual(self.P.cep_address(CEP, network=False), {"cep": "99999-000", "rua": "Rua das Flores", "bairro": "", "cidade": "Aurora", "uf": "EX"})

    def test_the_city_of_the_last_flyers(self):
        self.S.write_json(self.S.FLYERS, {"_cep": {"cep": CEP, "cidade": "Exemplópolis", "uf": "EX"}})
        self.assertEqual((self.P.home_city({"cep": "99999-000"}), self.asked), ("Exemplópolis", []))

    def test_a_place_outside_the_country(self):
        """O ponto do mapa só entra inteiro dentro do Brasil: de 35 sul a 6 norte, de 75 a 28 oeste."""
        for lat, lon, kept in ((6, -50, True), (6.5, -50, False), (-35, -75, True), (-30, -20, False), (-40, -50, False)):
            self.S.write_json(self.P.CEPS, {})
            said = {"city": "Aurora", "state": "EX", "location": {"coordinates": {"latitude": lat, "longitude": lon}}}
            self.swap(self.P.web, "_data_opener", mock.MagicMock())
            self.swap(self.P.web, "_read_it", lambda r, most, said=said: json.dumps(said).encode())
            self.assertEqual("lat" in self.P.cep_address(CEP), kept, (lat, lon))

    def test_half_an_answer_is_not_kept(self):
        self.site = {"localidade": "Aurora"}
        self.assertEqual(self.P.cep_city(CEP, {})[0], "Aurora")
        self.assertIsNone(self.P.cep_address(CEP, network=False))

    def test_one_more_does_not_erase_the_others(self):
        self.P._store_cep("88888000", {"cidade": "Exemplópolis", "uf": "EX"})
        self.P._store_cep(CEP, {"cidade": "Aurora", "uf": "EX"})
        self.assertEqual(self.P.cep_address("88888-000", network=False), {"cidade": "Exemplópolis", "uf": "EX"})

    def test_until_the_last_second(self):
        """Vale 180 dias redondos; um segundo depois, já não."""
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026, 6, 30, 12, 0, 0, tzinfo=timezone.utc)
        self.swap(self.P, "datetime", Clock)
        for when, known in (("2026-01-01T12:00:00+00:00", True), ("2026-01-01T11:59:59+00:00", False)):
            self.S.write_json(self.P.CEPS, {CEP: {"cidade": "Aurora", "uf": "EX", "em": when}})
            self.assertEqual(self.P.cep_address(CEP, network=False) is not None, known)


if __name__ == "__main__":
    unittest.main()

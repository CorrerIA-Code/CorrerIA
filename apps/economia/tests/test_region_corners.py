"""Os mercados da região que entregam, nos cantos: o CEP da pergunta, o que já foi lido, a loja que a busca já trouxe. Lojas inventadas."""
import importlib
import unittest
from unittest import mock

from support import CEP, clean, server

FRESH = "2099-01-01T00:00:00+00:00"


def shop(name, km, **more):
    return {"nome": name, "distancia_km": km, "endereco": None, "site": None, "lat": 1.0, "lon": 2.0, **more}


class Region(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.G = importlib.import_module("stores.region")

    def setUp(self):
        self.S.write_json(self.G.REGION_FILE, {})
        self.S.write_json(self.S.FLYERS, {"cidade": "guardada"})
        self.swap(self.G, "region_enabled", lambda cfg: True)
        self.swap(self.G, "delivery_km", lambda cfg: 15)
        self.swap(self.G.map_mod, "home", lambda cfg: (-10.0, -50.0))
        self.swap(self.G.map_mod, "google_key", lambda: "")
        self.found, self.looked, self.cities = [], [], []
        self.swap(self.G.map_mod, "osm_stores", lambda lat, lon, radius, cats, kinds: self.looked.append(radius) or [dict(l) for l in self.found])
        self.swap(self.G.postal_code, "cep_city", lambda cep, kept: self.cities.append(kept) or ("Exemplópolis", "EX"))
        self.swap(self.G.stores_direct, "network_site", lambda name, city: self.cities.append(city))

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_does_it_deliver(self):
        asked = []
        self.swap(self.G.stores_direct, "testa_site", lambda o, cep: {"permite": True, "vtex": True})
        for answer, yes, said in (([{"sellers": [1]}], True, "✓ Entrega no CEP 01001-000."), ([{"sellers": []}], False, "✗ Não entrega no CEP 01001-000."), ([], False, "✗ Não entrega no CEP 01001-000.")):
            self.swap(self.G.web, "http_json", lambda url, timeout, answer=answer: asked.append(url) or answer)
            got = self.G.testa_entrega("https://sol.example", "01001-000")
            self.assertEqual((got["atende"], got["passos"][1]), (yes, said))
        self.assertTrue(asked[0].endswith("&postalCode=01001000"))
        self.assertIn("CEP 123.", self.G.testa_entrega("https://sol.example", "123")["passos"][1])

    def names(self, **cfg):
        return [l["nome"] for l in self.G.region_groceries({"cep": CEP, "raio_km": 5, **cfg})]

    def test_between_the_two_distances(self):
        """Mais longe que as lojas de perto, até os 15 km da entrega; o nome em maiúsculas é escrito como gente."""
        self.found = [shop("Mercado Perto", 5), shop("MERCADO SOL", 5.1), shop("iMercado Lua", 15), shop("Mercado Longe", 15.1)]
        self.assertEqual(self.names(), ["Mercado Sol", "iMercado Lua"])
        self.assertEqual(self.looked, [15000, 15000])
        self.assertEqual(self.cities, [{"cidade": "guardada"}, "Exemplópolis", "Exemplópolis"])
        self.assertIn("mercados da região até 15 km: Mercado Sol (sem resposta), iMercado Lua (sem resposta)", self.log)

    def test_read_again_when_the_house_moves(self):
        self.found = [shop("Mercado Sol", 6)]
        for cfg, times in (({}, 2), ({}, 2), ({"cep": "01002-000"}, 4), ({"cep": "01002-000", "raio_km": 2}, 6)):
            self.assertEqual(self.names(**cfg), ["Mercado Sol"])
            self.assertEqual(len(self.looked), times, cfg)

    def test_the_rest_of_the_sites(self):
        """O que faltou perguntar só continua enquanto a leitura é desta casa."""
        self.S.write_json(self.G.REGION_FILE, {"chave": "outra casa", "em": FRESH, "faltam": 3, "lojas": [shop("Mercado Velho", 6)]})
        self.found = [shop("Mercado Sol", 6)]
        self.assertEqual(self.names(), ["Mercado Sol"])

    def put(self, online, *region):
        self.S.write_json(self.G.REGION_FILE, {"km": 15, "lojas": ["estragada", {"site": "sem nome"}, *region]})
        self.G.apply_region(online, {})
        return online[0]

    def test_the_store_the_search_already_had(self):
        """Ela ganha a distância e a entrega, e fica com o endereço e o site dela."""
        mine = {"rede": "onli-sol", "endereco": "Rua A", "site": "https://meu.example", "fontes": ["Site"]}
        region = [shop("Mercado Sol", 6, endereco="Rua B", site="https://mapa.example", entrega={"atende": True}), shop("Mercado Lua", 7, endereco="Rua C", site="https://lua.example"), shop("Mercado Mar", 8)]
        cat = self.put([{"id": "online", "redes": [{"id": "onli-sol", "nome": "Mercado Sol"}, "estragada"], "lojas": [mine]}], *region)
        self.assertEqual([r["nome"] for r in cat["redes"] if isinstance(r, dict)], ["Mercado Sol", "Mercado Lua", "Mercado Mar"])
        sol, lua, mar = cat["lojas"]
        self.assertEqual((sol["endereco"], sol["site"], sol["distancia_km"], sol["entrega"]), ("Rua A", "https://meu.example", 6, {"atende": True}))
        self.assertEqual((lua["endereco"], lua["site"], lua["fontes"]), ("Rua C", "https://lua.example", ["Mapa"]))
        self.assertNotIn("site", mar)


if __name__ == "__main__":
    unittest.main()

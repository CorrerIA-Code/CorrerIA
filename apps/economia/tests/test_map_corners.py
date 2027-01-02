"""As lojas do mapa nos cantos: a que está bem na distância, a filial mais perto, o quadrado que se pergunta ao Google e o site que vale um mês. Lojas e
lugares inventados."""
import importlib
import io
import json
import unittest
import urllib.error
from unittest import mock

from support import clean, server


def place(name="Mercado Sol", lat=0.0, **more):
    return {"id": "p1", "displayName": {"text": name}, "location": {"latitude": lat, "longitude": 0.0}, "types": ["supermarket"], "primaryType": "supermarket", **more}


def shop(name, km, source="OpenStreetMap", **more):
    return {"nome": name, "categoria": "mercados", "endereco": f"Rua {km}", "distancia_km": km, "fonte": source, "lat": km / 100, "lon": 0.0, "site": None, "social": None, **more}


class Map(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.M = importlib.import_module("stores.map")

    def setUp(self):
        for name in ("check", "count"):
            self.swap(self.M.google_quota, name, lambda kind: None)
        self.swap(self.M.names, "km_between", lambda a, b, lat, lon: lat)  # a latitude do lugar é a distância
        self.log.clear()

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def answers(self, body, code=200):
        def opened(service, req, timeout):
            if code != 200:
                raise urllib.error.HTTPError("https://mapa.example", code, "Bad", {}, io.BytesIO(body))
            return io.BytesIO(body)
        self.swap(self.M.key_domains, "open_with_key", opened)

    def test_right_on_the_distance(self):
        found = [{"lat": km, "lon": 1.0, "tags": {"name": f"Mercado {n}", "shop": "supermarket"}} for n, km in (("Sol", 2.0), ("Lua", 2.001), ("Mar", 0.5))]
        self.swap(self.M.overpass, "ask", lambda q: found)
        self.assertEqual([x["nome"] for x in self.M.osm_stores(0, 0, 2000, ["mercados"])], ["Mercado Sol", "Mercado Mar"])
        self.assertTrue(self.M._place_row(place(lat=2.0), "mercados", 0, 0, 2000))
        self.assertIsNone(self.M._place_row(place(lat=2.001), "mercados", 0, 0, 2000))

    def test_what_google_answers(self):
        places = [place(shortFormattedAddress="Rua A, 1", formattedAddress="Rua A, 1, Exemplópolis"), place("Mercado Lua", 1.0, formattedAddress="Rua B, 2"), {"location": {"latitude": 1.0, "longitude": 0.0}}, {"displayName": {"text": "Sem lugar"}}]
        self.answers(json.dumps({"places": places}).encode())
        want = [("Mercado Sol", "Rua A, 1"), ("Mercado Lua", "Rua B, 2")]
        self.assertEqual([(x["nome"], x["endereco"]) for x in self.M.google_stores(0, 0, 2000, ["mercados"], "x")], want)
        self.assertEqual([(x["nome"], x["endereco"]) for x in (self.M._place_row(p, "mercados", 0, 0, 2000) for p in places) if x], want)

    def test_why_google_refused(self):
        """O motivo vai para o Registro; sem ele, fica só o número do erro."""
        for body, tail in ((b'{"error": {"message": "Chave vencida"}}', "400: Chave vencida)"), (b"", "(400:)"), (b"<html>", "(400:)")):
            self.answers(body, 400)
            with self.assertRaisesRegex(self.S.SearchError, "^O Google recusou o pedido"):
                self.M.google_post("https://mapa.example", {}, "x", "places.id")
            self.assertTrue(self.log[-1].endswith(tail), self.log[-1])

    def test_a_farm_shop_is_a_pet_shop(self):
        """A agropecuária vende ração sem o Google dizer «pet_store»; isso não faz dela um mercado."""
        farm = place("Agropecuária Sol", types=["store"], primaryType="store")
        self.assertEqual(self.M._place_row(farm, "petshops", 0, 0, 2000)["categoria"], "petshops")
        self.assertIsNone(self.M._place_row(farm, "mercados", 0, 0, 2000))

    def test_the_square_around_the_house(self):
        """A 60 graus do Equador, um grau de longitude tem metade dos 111 km."""
        asked = []
        self.swap(self.M, "google_post", lambda url, body, key, fields: asked.append(body) or {})
        self.M.google_scan(60.0, 10.0, 111_000, ["mercados"], "x")
        box = asked[0]["locationRestriction"]["rectangle"]
        for corner, lat, lon in (("low", 59.0, 8.0), ("high", 61.0, 12.0)):
            self.assertAlmostEqual(box[corner]["latitude"], lat, 9)
            self.assertAlmostEqual(box[corner]["longitude"], lon, 9)

    def test_the_site_of_the_store_here(self):
        self.answers(json.dumps({"places": [place(lat=.41, websiteUri="https://longe.example"), place(lat=.4, websiteUri="https://sol.example")]}).encode())
        self.assertEqual(self.M.google_site("Mercado Sol", 0, 0, "x")["site"], "https://sol.example")

    def test_the_sites_already_asked(self):
        """O site perguntado há menos de um mês não se pergunta de novo; o da loja que sumiu sai do guardado depois dele."""
        self.swap(self.M, "google_site", lambda name, *a: {"site": f"https://{name.split()[1].lower()}.example", "place_id": "novo"})
        sun, moon, known = shop("Mercado Sol", 1), shop("Mercado Lua", 2, place_id="antigo"), {"em": "2026-06-10", "site": "https://guardado.example"}
        key = self.M.names.store_key("Mercado Sol") + "@0.010,0.000"
        sites = {key: known, "foi@1,1": {"em": "2026-05-01"}, "ficou@1,1": {"em": "2026-06-01"}}
        self.assertEqual(self.M._ask_sites([sun, moon], sites, "2026-05-21", "x"), 0)
        self.assertEqual((sun["site"], moon["site"], moon["place_id"]), ("https://guardado.example", "https://lua.example", "antigo"))
        self.assertNotIn("em", sun)
        self.assertIn("ficou@1,1", sites)
        self.assertNotIn("foi@1,1", sites)

    def near(self, *stores, **cfg):
        asked = []
        self.swap(self.M, "home", lambda cfg=None: (0.0, 0.0))
        self.swap(self.M, "google_key", lambda: "x")
        self.swap(self.M, "osm_stores", lambda lat, lon, radius, cats: asked.append(radius) or [s for s in stores if s["fonte"] != "Google"])
        self.swap(self.M, "google_stores", lambda *a: [s for s in stores if s["fonte"] == "Google"])
        self.swap(self.M, "google_scan", lambda *a: [])
        self.swap(self.M, "_ask_sites", lambda *a: 0)
        got = self.M.map_stores(cfg, ["mercados"], force=True)["mercados"]
        return asked[0], [(s["endereco"], s["site"]) for s in got]

    def test_the_nearest_branch(self):
        """Muda para a filial mais perto só com mais de 50 m de diferença, e o site que já se tinha fica."""
        google = {"source": "Google", "site": "https://sol.example"}
        self.assertEqual(self.near(shop("Mercado Sol", 1, **google), shop("Mercado Sol", .9, site="https://outro.example"), raio_km=5), (5000, [("Rua 0.9", "https://sol.example")]))
        for km in (.97, 1.02):
            self.assertEqual(self.near(shop("Mercado Sol", 1, **google), shop("Mercado Sol", km)), (2000, [("Rua 1", "https://sol.example")]))
        self.assertEqual(self.near(shop("Mercado Sol", 1, source="Google"), shop("Mercado Sol", 1, site="https://outro.example"))[1], [("Rua 1", "https://outro.example")])


if __name__ == "__main__":
    unittest.main()

"""As lojas que a busca trouxe com o que o mapa sabe delas: a mesma loja duas vezes, o nome errado no mapa, a que se procura no Google e o que se diz dos
mercados da região. Lojas inventadas."""
import importlib
import unittest
from unittest import mock

from support import clean, server


def spot(name, km=1, source="OpenStreetMap", **more):
    return {"nome": name, "distancia_km": km, "fonte": source, "endereco": None, **more}


class Find(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.F = importlib.import_module("stores.find")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def put(self, stores, on_map, cat="mercados"):
        """`stores`: {rede: (nome, a loja)}; devolve os nomes das redes e as lojas que ficaram."""
        c = {"id": cat, "redes": [{"id": r, "nome": n, "curto": n} for r, (n, _) in stores.items()], "lojas": [{"rede": r, **l} for r, (_, l) in stores.items()]}
        self.F.apply_map([c], {cat: on_map}, {})
        return {r["id"]: r["nome"] for r in c["redes"]}, {l["rede"]: l for l in c["lojas"]}

    def test_how_many_are_told(self):
        most = self.F.MAP_IN_PROMPT
        rows = [spot(f"Loja {i}") for i in range(most + 1)]
        self.assertIn("(são estas que existem perto da casa,", self.F.map_txt({"_mapa": {"mercados": rows[:most]}}, "mercados"))
        self.assertIn(f"(as {most} mais perto, de {most + 1},", self.F.map_txt({"_mapa": {"mercados": rows}}, "mercados"))

    def test_the_same_store_twice(self):
        """Fica a que a busca achou, mesmo mais longe, com o site que só a do mapa tinha."""
        twice = {"merc-sol": ("Mercado Sol", {"fontes": ["Site"], "distancia_km": 2}), "merc-sol-centro": ("Mercado Sol - Exemplópolis", {"fontes": ["Mapa"], "distancia_km": 1, "site": "https://sol.example"})}
        self.swap(self.F.names, "same_store", lambda a, b: a.split(" - ")[0] == b.split(" - ")[0])
        _, stores = self.put(twice, [spot("Mercado Lua", 3)])
        self.assertEqual(sorted(stores), ["merc-mercado-lua", "merc-sol"])
        self.assertEqual(stores["merc-sol"]["site"], "https://sol.example")
        twice["merc-sol"][1]["site"] = "https://certo.example"
        self.assertEqual(self.put(twice, [spot("Mercado Lua", 3)])[1]["merc-sol"]["site"], "https://certo.example")
        twice["merc-sol-centro"][1]["fontes"] = ["Site"]
        self.assertEqual(len(self.put(twice, [spot("Mercado Lua", 3)])[1]), 3, "as duas vistas no site ficam")

    def test_a_mistake_in_the_name(self):
        """No mesmo lugar com o nome quase igual é a mesma loja: o nome do Google corrige o nosso; o do mapa aberto, não."""
        at = {"lat": -10.0, "lon": -50.0}
        for source, name in (("OpenStreetMap", "Impeatriz"), ("Google", "Imperatriz")):
            names, stores = self.put({"merc-i": ("Impeatriz", {"fontes": ["Site"], **at})}, [spot("Imperatriz", 1.5, source, **at)])
            self.assertEqual((names, stores["merc-i"]["distancia_km"]), ({"merc-i": name}, 1.5))

    def test_a_pet_shop_among_the_pharmacies(self):
        """A que só veio do mapa sai da categoria errada; a que a busca achou ali fica."""
        rows = {"farm-a": ("Pet Shop Sol", {"fontes": ["Mapa"]}), "farm-b": ("Pet Shop Lua", {"fontes": ["Site"]}), "farm-c": ("FARMÁCIA DO BETO", {"fontes": ["Mapa"]})}
        names, stores = self.put(rows, [], "farmacias")
        self.assertEqual(sorted(stores), ["farm-b", "farm-c"])
        self.assertEqual(names["farm-c"], "Farmácia do Beto")

    def test_the_groceries_around(self):
        self.swap(self.F.region, "region_enabled", lambda cfg: True)
        self.swap(self.F.region, "delivery_km", lambda cfg: 15)
        self.swap(self.F.map_mod, "home", lambda cfg: (0, 0))
        self.swap(self.F.map_mod, "answered", lambda file, start: True)
        self.swap(self.F.merge, "blend_result", lambda *a: None)
        for answers, said in (([True, True, False, None], "4 mercados até 15 km: 2 entregam no seu CEP, 1 não, 1 sem resposta (confirme em Online)."), ([True], "1 mercado até 15 km: 1 entrega no seu CEP."), ([True, False], "2 mercados até 15 km: 1 entrega no seu CEP, 1 não.")):
            self.swap(self.F.region, "region_groceries", lambda cfg, force, answers=answers: [{"entrega": {"atende": a}} if a is not None else {} for a in answers])
            self.assertEqual(self.F.refresh_region({})["msg"], said)

    def test_where_it_is(self):
        """Até 20 km; o que o Google já disse neste mês vale sem perguntar de novo, e o Registro conta."""
        self.swap(self.F.map_mod, "google_key", lambda: "x")
        self.swap(self.F.map_mod, "home", lambda cfg: (0, 0))
        self.swap(self.F.postal_code, "home_city", lambda cfg: "Exemplópolis")
        self.swap(self.F.names, "km_between", lambda a, b, lat, lon: lat)
        asked = []
        self.swap(self.F.map_mod, "google_post", lambda url, body, *a: asked.append(body["textQuery"]) or {"places": [{"displayName": {"text": "Mercado Sol"}, "location": {"latitude": self.km, "longitude": 1}}]})
        for self.km, found in ((20.5, 0), (20, 1)):
            self.S.write_json(self.F.PLACES, {})
            self.S.write_json(self.S.OFFERS, {"categorias": [{"id": "mercados", "redes": [{"id": "m", "nome": "Mercado Sol"}], "lojas": [{"rede": "m"}]}]})
            self.assertEqual(self.F.locate_unlocated({}), found)
        self.assertEqual(asked, ["Mercado Sol Exemplópolis"] * 2)
        self.S.write_json(self.S.OFFERS, {"categorias": [{"id": "mercados", "redes": [{"id": "m", "nome": "Mercado Sol"}], "lojas": [{"rede": "m"}]}]})
        self.assertEqual((self.F.locate_unlocated({}), len(asked)), (1, 2))
        self.assertEqual(self.log[-1], "lojas sem localização: 1 achada(s) no Google, 0 consulta(s)")


if __name__ == "__main__":
    unittest.main()

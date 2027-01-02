"""O caminho de carro pelo Google, nos cantos: por um mês vale o que ele disse, a resposta torta, o lugar de nome curto e os quilômetros. Lojas e lugares
inventados, hoje 20/06/2026."""
import importlib
import unittest
from unittest import mock

from support import clean, server

TODAY, HOME = "2026-06-20", (-10.0, -50.0)


class Drive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.G = importlib.import_module("integrations.google_routes")

    def setUp(self):
        self.swap(self.G.dates, "today_br", lambda: TODAY)
        self.swap(self.G.map_mod, "google_key", lambda: "x")
        self.swap(self.G.map_mod, "home", lambda cfg=None: HOME)
        self.S.write_json(self.G.ROUTES_FILE, {})

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def answers(self, body):
        self.asked = []
        self.swap(self.G, "_routes_post", lambda url, sent, key, fields: self.asked.append(sent) or body)

    def test_for_thirty_days(self):
        for day, fresh in (("2026-05-22", True), ("2026-05-21", False), ("torto", False)):
            self.assertEqual(self.G._fresh_routes({"em": day}), fresh, day)

    def test_the_distance_of_each_store(self):
        """Quem está longe de verdade: 600 km em 10 horas. O que o Google responde torto não derruba as outras."""
        self.swap(self.G, "_stores_with_place", lambda cfg, of: {"a": (-11.0, -50.0), "b": (-12.0, -50.0)})
        good = {"distanceMeters": 600_000, "duration": "36000s", "condition": "ROUTE_EXISTS"}
        self.answers(["torto", {"destinationIndex": "1"}, {"destinationIndex": 9}, good])
        self.assertEqual(self.G.store_routes({}, {}), {"a": {"km": 600.0, "min": 600}})

    def test_the_best_order(self):
        """Com uma parada só, não há ordem a pedir."""
        stop, drive = (-11.0, -50.0), {"order": None, "meters": 600_000, "seconds": 36_000}
        given = []
        self.swap(self.G.tomtom, "key", lambda: "x")
        self.swap(self.G.tomtom, "drive", lambda points, leave_at=None, best_order=False: given.append(best_order) or drive)
        self.answers({"routes": [{"distanceMeters": 600_000, "duration": "36000s"}]})
        for count, best in ((1, False), (2, True)):
            self.assertEqual(self.G._roteiro_tomtom(HOME, [stop] * count), {"ordem": list(range(count)), "m": 600_000, "s": 36_000})
            self.assertEqual(self.G._roteiro_google(HOME, [stop] * count), {"ordem": list(range(count)), "m": 600_000, "s": 36_000})
            self.assertEqual((given.pop(), self.asked.pop()["optimizeWaypointOrder"]), (best, best))
        self.assertEqual(self.G._roteiro_pronto(["a", "b"], {"ordem": [1, 0], "m": 600_000, "s": 36_000}), {"ordem": ["b", "a"], "km": 600.0, "min": 600})

    def test_no_way_by_car(self):
        for answer in ({}, {"routes": [{}]}, {"routes": ["torto"]}, {"routes": []}, [5], None):
            self.answers(answer)
            self.assertIsNone(self.G._roteiro_google(HOME, [HOME]), answer)
        for order in ([5, "x", 1], [0, 0], []):
            self.assertEqual(self.G._na_ordem(["a", "b"], order), ["a", "b"], "a ordem torta não perde loja nenhuma")

    def test_a_place_of_three_letters(self):
        place = {"nome": "Spa", "endereco": "Rua A", "lat": 1.0, "lon": 2.0}
        self.swap(self.G, "_lugar_google", lambda local, near: dict(place))
        self.assertEqual(self.G.location_place("Spa", HOME)["nome"], "Spa")
        self.assertEqual(self.G._do_lugar({"local": "Spa"}, HOME, lambda local, c: place)["lugar"], "Spa")
        for asks in (lambda: self.G.location_place("Sp", HOME), lambda: self.G._do_lugar({"local": "Sp"}, HOME, None)):
            with self.assertRaisesRegex(ValueError, "^Mande o local"):
                asks()

    def test_a_place_with_half_the_position(self):
        for loc, ok in (({"latitude": 1, "longitude": 2}, True), ({"latitude": 1}, False), ({"longitude": 2}, False)):
            self.swap(self.G.map_mod, "google_post", lambda url, body, key, fields, loc=loc: {"places": [{"displayName": {"text": "Spa"}, "location": loc}]})
            if ok:
                self.assertEqual(self.G._lugar_google("Spa", HOME), {"nome": "Spa", "endereco": None, "lat": 1.0, "lon": 2.0})
            else:
                with self.assertRaisesRegex(ValueError, "^O Google não achou este lugar"):
                    self.G._lugar_google("Spa", HOME)

    def test_when_to_leave(self):
        """Dez horas de caminho, com e sem o trânsito, pelos dois serviços."""
        place = lambda *a: {"nome": "Spa", "endereco": "Rua A", "lat": 1.0, "lon": 2.0}  # noqa: E731
        self.swap(self.G, "location_place", place)
        self.swap(self.G.tomtom, "find_place", place)
        self.swap(self.G.tomtom, "drive", lambda points, leave_at=None, best_order=False: {"meters": 600_000, "seconds": 36_060, "seconds_free": 36_000})
        self.answers({"routes": [{"distanceMeters": 600_000, "duration": "36060s", "staticDuration": "36000s"}]})
        for how in (self.G._sair_pelo_tomtom, self.G._sair_pelo_google):
            got = how({"local": "Spa"}, HOME)
            self.assertEqual((got["minutos"], got["sem_transito"], got["km"]), (601, 600, 600.0))

    def test_trying_the_key(self):
        store, good = {"lat": 1.0, "lon": 2.0}, {"condition": "ROUTE_EXISTS", "distanceMeters": 600_000, "duration": "36000s"}
        for where, answer, said in ((store, [good], " De carro até ela, pelo Routes: 600 km, 10 h."), ({"lon": 2.0}, [good], ""), ({"lat": 1.0}, [good], ""), (store, [], ""), (store, {"error": 5}, ""), (store, ["torto"], "")):
            self.answers(answer)
            self.assertEqual(self.G._test_routes(HOME, where, "x"), said, answer)


if __name__ == "__main__":
    unittest.main()

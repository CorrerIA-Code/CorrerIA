"""O TomTom nos cantos: a chave que fica, a recusa de um lado só, o endereço que não é o pedido e a resposta torta. Lugares inventados."""
import importlib
import unittest
from unittest import mock

from support import clean, server


class TomTom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.T = importlib.import_module("integrations.tomtom")

    def setUp(self):
        self.T.forget_refusal()
        self.T._OLD_UNTIL.clear()

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_the_key_that_stays(self):
        """A nova entra sem os espaços de quem colou; nada apaga; salvar sem mexer nela fica com a de antes."""
        for sent, kept in (({"key": " nova \n chave "}, {"tomtom": {"key": "novachave"}}), (None, {}), ({}, {}), ({"key": ""}, {"tomtom": {"key": "antes"}}), ({"key": None}, {"tomtom": {"key": "antes"}})):
            secrets = {"tomtom": {"key": "antes"}}
            self.T.keep_key(secrets, sent)
            self.assertEqual(secrets, kept, sent)

    def test_why_neither_answered(self):
        """A de antes caiu: é isso que se diz, e não que a chave foi recusada."""
        self.swap(self.T.google_quota, "check", lambda service: None)
        refused, fell = mock.Mock(side_effect=self.T._Refused("recusada")), mock.Mock(side_effect=self.S.SearchError("caiu"))
        for new, old, said in ((refused, fell, "caiu"), (fell, refused, "caiu"), (refused, refused, "recusada")):
            self.setUp()
            with self.assertRaisesRegex(self.S.SearchError, f"^{said}$"):
                self.T._either(self.T.PLACE, new, old)

    def test_the_address_asked_for(self):
        """A cidade de três letras escrita tem de ser a achada; a sigla do estado não conta; da rua, pelo menos metade das palavras."""
        street = "Rua das Flores"
        for asked, address, yes in ((street + ", 10, Itu", {"street": street, "municipality": "Itu"}, True), (street + ", 10, Itu", {"street": street, "municipality": "Exemplópolis"}, False), (street + ", 10, XY", {"street": street, "municipality": "Exemplópolis"}, True),
                                    ("Rua Flores, 10", {"street": "Rua Flores Campo Verde"}, False)):
            self.assertEqual(self.T._is_the_one(asked, address), yes, (asked, address))

    def test_the_place_of_before(self):
        good = {"position": {"lat": 1, "lon": 2}, "address": {"streetName": "Rua das Flores", "streetNumber": "10", "freeformAddress": "Rua das Flores 10, Exemplópolis"}, "matchConfidence": {"score": self.T.MIN_CONFIDENCE}}
        answer = {"results": [good]}
        self.swap(self.T, "_ask_old", lambda *a: answer)
        want = {"nome": "Rua das Flores 10", "endereco": "Rua das Flores 10, Exemplópolis", "lat": 1.0, "lon": 2.0}
        self.assertEqual(self.T._place_old("x", (0, 0)), want)
        for change in ({"matchConfidence": {"score": self.T.MIN_CONFIDENCE - .01}}, {"position": {"lat": 1}}, {"position": {"lon": 2}}):
            answer["results"] = [{**good, **change}]
            with self.assertRaises(self.T.NotFound):
                self.T._place_old("x", (0, 0))
        answer["results"] = [{**good, "address": {"freeformAddress": "Exemplópolis"}}]
        self.assertEqual(self.T._place_old("x", (0, 0))["nome"], "Exemplópolis")

    def test_the_order_with_a_hole(self):
        stops = ["torto", {"providedIndex": 9}, {"providedIndex": 1, "optimizedIndex": 0}, {"providedIndex": 0, "optimizedIndex": 1}]
        self.swap(self.T, "_ask_old", lambda *a: {"routes": [{"summary": {"travelTimeInSeconds": 600, "lengthInMeters": 5000}}], "optimizedWaypoints": stops})
        self.assertEqual(self.T._drive_old([(0, 0), (1, 1)], None, True), {"meters": 5000, "seconds": 600, "seconds_free": 600, "order": [1, 0]})

    def test_trying_the_key(self):
        """Um caminho de uns 2 km a partir da casa; sem rua ali, a chave vale do mesmo jeito."""
        drove = []
        self.swap(self.T, "key", lambda: "")
        self.swap(self.T, "drive", lambda points: drove.append(points))
        self.assertEqual(self.T.test_key((-10.0, -50.0)), {"ok": False, "msg": "Falta a chave do TomTom."})
        self.assertEqual(drove, [])
        self.swap(self.T, "key", lambda: "x")
        self.assertTrue(self.T.test_key((-10.0, -50.0))["ok"])
        (home, there), = drove
        self.assertEqual((home, round(there[0], 6), there[1]), ((-10.0, -50.0), -9.98, -50.0))
        for error, ok in ((self.T.NotFound("x"), True), (self.S.SearchError("caiu"), False)):
            self.swap(self.T, "drive", mock.Mock(side_effect=error))
            self.assertEqual(self.T.test_key((-10.0, -50.0))["ok"], ok)


if __name__ == "__main__":
    unittest.main()

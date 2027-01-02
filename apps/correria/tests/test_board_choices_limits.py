"""As escolhas dos quadros (board/settings.py) e as chegadas (services/arrival_rules.py) no limite: quantas listas cabem, o desenho de cada uma, mover para um lugar que não há, os dias e a bateria. Tudo inventado."""
import unittest
import unittest.mock as mock
from datetime import datetime, timedelta, timezone

from tests.base import import_server

import_server()
from board import catalog  # noqa: E402
from board import settings as B  # noqa: E402
from services import arrival_rules as A  # noqa: E402

NOW = datetime(2026, 12, 21, 18, 0, tzinfo=timezone(timedelta(hours=-3)))  # uma segunda-feira


def own(n, sensors=1):
    return {"id": f"q{n}", "nome": f"Lista {n}", "bloco": "esq_baixo", "ligada": True, "sensores": [{"id": f"sensor.s{i}"} for i in range(sensors)]}


class TheLists(unittest.TestCase):
    def setUp(self):
        self.ready = len(B.clear({})["listas"])

    def limit(self, **k):
        for name, value in k.items():
            p = mock.patch.object(catalog, name, value)
            p.start()
            self.addCleanup(p.stop)

    def refused(self, f, *a):
        with self.assertRaises(ValueError) as e:
            f(*a)
        return str(e.exception)

    def test_how_many_fit(self):
        """Até o máximo de listas e de sensores, inteiros; com um a mais, a frase diz quantos."""
        self.limit(MAX_LIST_COUNT=self.ready + 2, MAX_READY=3)
        q = lambda n, s=1: {**B.clear({}), "listas": [*B.clear({})["listas"], *(own(i, s) for i in range(n))]}  # noqa: E731
        self.assertEqual(len(B.check(q(2, 3))["listas"]), self.ready + 2)
        self.assertEqual(self.refused(B.check, q(3)), f"Até {self.ready + 2} listas.")
        self.assertEqual(self.refused(B.check, q(1, 4)), "Até 3 sensores numa lista.")
        energy = q(0)
        row = next(x for x in energy["listas"] if x["id"] == "energia")
        row["sensores"] = own(0, 3)["sensores"]
        B.check(energy)
        row["sensores"] = own(0, 4)["sensores"]
        self.assertEqual(self.refused(B.check, energy), "Até 3 sensores numa lista.")
        states = [{"entity_id": f"sensor.s{i}", "state": "1", "attributes": {"friendly_name": f"s{i}"}} for i in range(4)]
        ids = [s["entity_id"] for s in states]
        changed, text = B.do_change(q(0), {"lista": "Minha", "sensores": ids[:3]}, states)
        self.assertIn("com 3 sensores", text)
        self.assertEqual(self.refused(B.do_change, q(0), {"lista": "Minha", "sensores": ids}, states), "De 1 a 3 sensores.")
        self.assertEqual(self.refused(B.do_change, q(2), {"lista": "Clima da casa"}, []), f"Já há {self.ready + 2} listas.")
        self.assertIn("«Clima da casa» adicionado", B.do_change(q(1), {"lista": "Clima da casa"}, [])[1])

    def test_to_a_place_that_is_gone(self):
        """Mover para perto de um quadro que outra pessoa apagou não muda nada, e não dá erro."""
        q = {**B.clear({}), "listas": [*B.clear({})["listas"], own(1)]}
        order = lambda m: [x["id"] for x in B.apply(q, m)["listas"]]  # noqa: E731
        before = order({})
        for m in ({"mover": "q1", "para": "sumiu"}, {"mover": "sumiu", "para": "q1"}, {"mover": "q1", "para": "q1"}):
            self.assertEqual(order(m), before)
        self.assertEqual(order({"mover": "q1", "para": before[0]}), ["q1", *before[:-1]])

    def style(self, name, **k):
        q = B.clear({})
        return B.do_change({**q, "listas": [*q["listas"], own(1)]}, {"lista": name, **k}, [])[1]

    def test_the_drawing(self):
        """O desenho próprio só no quadro pronto; linhas e cartões, também na lista da pessoa, de uma a três colunas."""
        plain, drawn = "Lista 1", next(x["nome"] for x in B.clear({})["listas"] if x["id"] == "comodos")
        self.assertIn("não tem um desenho próprio", self.refused(lambda: self.style(plain, estilo="proprio")))
        self.assertTrue(self.style(plain, estilo="linhas", colunas=1).rstrip(".").endswith("em linhas, 1 coluna"))
        self.assertIn("em cartões, 2 colunas", self.style(plain, estilo="cartoes", colunas=2))
        self.assertIn("em cartões", self.style(drawn, estilo="cartoes"))
        self.assertIn("no desenho próprio", self.style(drawn, estilo="proprio"))
        for columns in (4, 0, True):
            self.assertEqual(self.refused(lambda c=columns: self.style(plain, colunas=c)), "colunas: 1, 2 ou 3.")


class TheArrivals(unittest.TestCase):
    def test_the_days(self):
        """De 0 (segunda) a 6; três seguidos viram «de … a …», e dois, «… e …»."""
        good = {"pessoa": "person.ana", "lugar": "zone.home", "ate": "18:00", "dias": [0], "para": ["person.beto"]}
        self.assertEqual(A.single({**good, "dias": [6, 0, 7, 6, True]})["dias"], [0, 6])
        self.assertRaises(ValueError, A.single, {**good, "dias": [7]})
        for ds, text in (([0, 1, 2], "de {0} a {2}"), ([0, 1], "{0} e {1}"), ([0, 2, 4], "{0}, {2} e {4}"), ([3], "{3}"), (list(range(7)), "todos os dias")):
            self.assertEqual(A.days(ds), text.format(*A.DAYS), ds)

    def test_the_battery(self):
        """A bateria no limite que a casa escolheu já é fraca."""
        with mock.patch.object(A.number_options, "chosen", lambda name: 20):
            for battery, told in ((20, True), (21, False), (None, False)):
                self.assertEqual("A bateria estava em 20%." in A.was_delayed("Ana", "Casa", {"ate": "18:00"}, "", {"noticia": NOW, "bateria": battery}, NOW)[1], told)

    def test_who_left_the_house(self):
        """A pessoa ou o lugar que saiu do Home Assistant não avisa nem enche o registro de erros."""
        logs, sent = [], []
        x = {"id": "c1", "pessoa": "person.ana", "lugar": "zone.home", "ate": "18:00", "dias": [0], "para": ["person.beto"], "descansa": False}
        person = {"nome": "Ana", "onde": "not_home", "desde": NOW.timestamp(), "celulares": []}
        for people, places in (({}, {"zone.home": {"nome": "Casa"}}), ({"person.ana": person}, {})):
            with mock.patch.object(A, "folks", lambda model, g={"pessoas": people, "lugares": places}: g):
                a = A.Arrivals("x", lambda: [x], lambda f: {}, lambda f, t: None, lambda: [], lambda: [], lambda *k: sent.append(k) or True, lambda *k: None, lambda *k: logs.append(k))
                self.assertEqual(a.back(NOW + timedelta(minutes=5)), 0)
        self.assertEqual((logs, sent), ([], []))


if __name__ == "__main__":
    unittest.main()

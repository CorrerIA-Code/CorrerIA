"""Os tipos de popularidade do IGDB: o número pelo nome, uma vez por dia, a resposta guardada e o tipo que muda ou some. O IGDB é de mentira."""
import json
import os
import tempfile
import unittest
import unittest.mock as mock
from datetime import datetime, timedelta

from tests import support
from tests.support import S
from tests.test_igdb import G, client

from integrations.igdb_popularity import PopularityTypes, read_types
from services import search

NOW = datetime(2027, 1, 5, 9)
TYPES = support.POPULARITY_TYPES


class TestTypes(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path, self.logs, self.when, self.asked = os.path.join(folder.name, "tipos.json"), [], NOW, 0

    def types(self):
        return PopularityTypes(self.path, lambda *a: self.logs.append(" ".join(map(str, a))), lambda: self.when)

    def ask(self, rows=TYPES):
        def answer():
            self.asked += 1
            if isinstance(rows, Exception):
                raise rows
            return rows
        return answer

    def test_the_number_comes_from_the_name(self):
        self.assertEqual(read_types(TYPES), {"visits": 1, "want to play": 2, "playing": 3, "24hr peak players": 5})
        self.assertEqual(read_types([{"id": 9, "name": "Visits", "popularity_source": 1}, {"id": 40, "name": " IGDB  Visits ", "external_popularity_source": 121}, {"id": 41, "name": "Visits", "popularity_source": 121}]),
                         {"visits": 40}, "o do próprio IGDB")
        self.assertEqual(read_types([{"id": "1", "name": "Visits"}, {"id": True, "name": "Playing"}, {"id": 3}, {}]), {})

    def test_once_a_day_and_kept_after_a_restart(self):
        t = self.types()
        self.assertEqual([t.number(n, self.ask()) for n in ("visits", "playing", "played")], [1, 3, None])
        self.assertEqual((self.asked, self.types().number("visits", self.ask()), self.asked), (1, 1, 1), "a resposta do dia vale depois de reiniciar")
        self.when = NOW + timedelta(days=1)
        self.assertEqual(self.types().number("visits", self.ask([{"id": 77, "name": "Visits"}])), 77, "o número novo")
        self.when = NOW - timedelta(days=3)
        self.types().number("visits", self.ask())
        self.assertEqual(self.asked, 3, "o relógio que voltou no tempo não segura a leitura")

    def test_without_an_answer_the_last_one_is_used(self):
        with self.assertRaises(G.IgdbError):
            self.types().number("visits", self.ask(G.IgdbError("fora")))
        self.types().number("visits", self.ask())
        self.when = NOW + timedelta(days=9)
        self.assertEqual(self.types().number("playing", self.ask(G.IgdbError("fora"))), 3)
        self.assertIn("valem os de antes", self.logs[-1])

    def test_a_broken_file_or_a_full_disk(self):
        for broken in ("{", "[]", '{"em": "ontem", "tipos": {}}', '{"em": "2027-01-05T08:00:00", "tipos": 3}', '{"em": "2027-01-05T08:00:00", "tipos": {"visits": "1"}}'):
            with open(self.path, "w", encoding="utf-8") as f:
                f.write(broken)
            self.assertEqual(self.types().number("visits", self.ask()), 1, broken)
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["tipos"]["playing"], 3)
        with mock.patch("integrations.igdb_popularity.safe_files.write", side_effect=OSError("cheio")):
            self.assertEqual(self.types().number("visits", self.ask(), again=True), 1)
        self.assertIn("não guardei", self.logs[-1])


class TestLists(unittest.TestCase):
    def setUp(self):
        support.clear()

    def test_a_new_number_is_found_at_once(self):
        c = client()
        self.assertEqual(len(c.item_list("alta")[0]), 3)
        moved = [{"id": 31, "popularity_source": 121, "name": "Visits"}]
        with mock.patch.object(support, "POPULAR", {31: [701]}), mock.patch.object(support, "POPULARITY_TYPES", moved):
            self.assertEqual([r["nome"] for r in c.item_list("alta")[0]], ["Torre do Relógio"], "veio vazia: lê os tipos de novo na hora")
            self.assertEqual(c.item_list("alta", 2), ([], False), "a segunda página vazia é só o fim")

    def test_the_list_that_ended_says_so(self):
        with mock.patch.object(support, "POPULARITY_TYPES", TYPES[1:2]):
            with self.assertRaisesRegex(G.ListGone, r"^O IGDB não tem mais a lista Em alta\.$"):
                client().item_list("alta")
            with self.assertRaisesRegex(G.ListGone, "Mais jogados"):
                client().item_list("populares")

    def test_the_collections_go_on_without_it(self):
        with mock.patch.object(search.catalogs, "igdb_client", client), mock.patch.object(support, "POPULARITY_TYPES", TYPES[1:2]), mock.patch.object(S.settings, "log") as log:
            self.assertTrue(search.list_game_collections(1)[0])
        self.assertIn("não tem mais a lista Em alta", str(log.call_args))


if __name__ == "__main__":
    unittest.main()

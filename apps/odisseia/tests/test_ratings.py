"""As notas do IMDb, do Rotten Tomatoes e do Metacritic, pela OMDb: a chave, o que fica guardado, o limite do dia e a ferramenta da IA. A OMDb é de
mentira, com a forma das respostas dela, e os títulos são inventados."""
import json
import os
import unittest
import unittest.mock as mock

from tests import support
from tests.support import S, ask_for
from tests.fakes import FakeServer, closed_port

from integrations import omdb  # noqa: E402
from services import ratings  # noqa: E402

KEY = "a1b2c3d4"


def answer(imdb="8.1", rotten="87%", metacritic="74", votes="12,345"):
    rates = [("Internet Movie Database", f"{imdb}/10"), ("Rotten Tomatoes", rotten), ("Metacritic", f"{metacritic}/100")]
    return {"Title": "Rio Lua", "Ratings": [{"Source": s, "Value": v} for s, v in rates if "N/A" not in v], "Metascore": metacritic, "imdbRating": imdb, "imdbVotes": votes, "imdbID": "tt0000101", "Response": "True"}


class FakeOmdb(FakeServer):
    def __init__(self):
        self.reply = (200, answer())
        super().__init__({"/": lambda h, body: self.reply})

    @property
    def asked(self):
        return [path for _, path, _, _ in self.requests]


def movie(i=1, tmdb=101, **more):
    return dict({"id": f"t0000f{i:03d}", "tipo": "filme", "tmdb": tmdb, "nome": "Rio Lua", "original": "Moon River & Co", "situacao": "quero", "quem": []}, **more)


class Base(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)  # 2026-11-24, 10:00
        self.api = FakeOmdb()
        self.addCleanup(self.api.close)
        self.put(S, "OMDB_API", self.api.url)
        self.put(support.TMDB, "imdb", {"101": "tt0000101", "202": "tt0000202"})
        S.store_key(support.KEY)
        self.titles(movie())

    def put(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)

    def titles(self, *titles):
        d = S.read()
        d["titulos"] = list(titles)
        S.save_titles(d)
        return S.read()["titulos"]

    def at(self, now):
        self.put(S, "now_iso", lambda: now)

    def read(self):
        return ratings.read(S.read()["titulos"][0])


class Client(unittest.TestCase):
    def test_what_each_one_says(self):
        self.assertEqual(omdb.ratings(answer()), {"imdb": 8.1, "rotten": 87, "metacritic": 74, "imdb_votes": 12345})
        self.assertEqual(omdb.ratings(answer("N/A", "N/A", "N/A", "N/A")), {}, "sem nota nenhuma")
        self.assertEqual(omdb.ratings({"Ratings": [None, {"Source": "Metacritic", "Value": "74/100"}, {"Source": "Rotten Tomatoes", "Value": "870%"}], "imdbRating": "99"}), {"metacritic": 74.0}, "um número fora da escala não vale")


class Key(Base):
    def test_only_a_key_that_works_is_saved(self):
        self.assertEqual(ratings.card(), {"chave": False, "fim": "", "erro": ""})
        for key, reply, says in (("curta", None, "não parece da OMDb"), (KEY, (401, {"Response": "False", "Error": "Invalid API key!"}), "não aceitou a chave"), (KEY, (503, "x"), "não respondeu")):
            self.api.reply = reply
            with self.subTest(says=says), self.assertRaisesRegex(ValueError, says):
                ratings.save_key({"chave": key})
        self.assertFalse(ratings.card()["chave"])
        self.api.reply = (200, answer())
        card = ratings.save_key({"chave": f" {KEY}\n"})
        self.assertEqual((card["chave"], card["fim"], card["cota"]), (True, "••••c3d4", {"usadas": 1, "limite": 1000, "restam": 999, "padrao": 1000, "gratis": 1000}))
        self.assertNotIn(KEY, json.dumps(S.options_state()), "a chave inteira nunca volta para a tela")
        if os.name != "nt":
            self.assertEqual(os.stat(S.SECRETS_PATH).st_mode & 0o777, 0o600)
        self.assertEqual(ratings.save_key({"chave": ""}), {"chave": False, "fim": "", "erro": ""})
        self.assertEqual(S.secrets().get("tmdb"), support.KEY, "as outras chaves ficam")

    def test_the_limit_the_person_writes(self):
        self.api.reply = (200, answer())
        ratings.save_key({"chave": KEY})
        card = ratings.save_key({"limite": 100000})
        self.assertEqual((card["chave"], card["cota"]["limite"], card["cota"]["proprio"], card["cota"]["padrao"]), (True, 100000, 100000, 1000), "quem paga tem mais, e a chave fica")
        for wrong in (0, "10", True, 10**8):
            with self.subTest(wrong), self.assertRaisesRegex(ValueError, "O limite vai de 1"):
                ratings.save_key({"limite": wrong})
        self.assertEqual(ratings.save_key({"limite": None})["cota"]["limite"], 1000)
        ratings.save_key({"limite": 1})
        self.assertEqual((self.read(), len(self.api.asked)), ({"notas": [], "erro": omdb.LIMIT}, 1), "no limite, a OMDb não é perguntada")
        ratings.save_key({"chave": ""})
        self.assertNotIn("omdb_limite", S.secrets())

    def test_only_who_administers(self):
        self.put(S, "refuse_data", lambda path, user: (403, "Só quem administra.") if path in S.ADMIN_ONLY else None)
        self.assertEqual(ask_for(support.Server.do_upload(), "POST", "/api/omdb", {"chave": KEY})[0], 403)


class Ratings(Base):
    def setUp(self):
        super().setUp()
        ratings.save_key({"chave": KEY})
        self.api.requests.clear()

    def test_the_three_with_the_links(self):
        r = self.read()
        self.assertEqual([(x["fonte"], x["valor"], x["detalhe"]) for x in r["notas"]], [("IMDb", "8,1 de 10", "12.345 votos"), ("Rotten Tomatoes", "87%", ""), ("Metacritic", "74 de 100", "")])
        self.assertEqual([x["link"] for x in r["notas"]], ["https://www.imdb.com/title/tt0000101/", "https://www.rottentomatoes.com/search?search=Moon%20River%20%26%20Co", "https://www.metacritic.com/search/Moon%20River%20%26%20Co/"])
        self.assertEqual(self.api.asked, [f"/?apikey={KEY}&i=tt0000101"], "só o código do IMDb sai")

    def test_kept_for_a_week(self):
        self.read()
        self.at("2026-12-01T09:00:00")
        self.assertEqual((self.read()["notas"][0]["valor"], len(self.api.asked)), ("8,1 de 10", 1))
        self.at("2026-12-01T11:00:00")
        self.api.reply = (200, answer("8.3"))
        self.assertEqual((self.read()["notas"][0]["valor"], len(self.api.asked)), ("8,3 de 10", 2))
        self.assertEqual(sum(p[0].endswith("external_ids") for p in support.TMDB.requests[-3:]), 1, "o código do IMDb não se pergunta de novo")

    def test_silent_keeps_the_ones_of_before(self):
        self.read()
        self.at("2026-12-05T10:00:00")
        self.api.reply = (500, "x")
        r = self.read()
        self.assertEqual((r["notas"][0]["valor"], r["erro"]), ("8,1 de 10", omdb.SILENT))
        self.read()
        self.assertEqual(len(self.api.asked), 2, "espera antes de tentar de novo")
        self.at("2026-12-05T10:16:00")
        self.api.reply = (200, answer("7.0"))
        self.assertEqual(self.read(), dict(self.read(), erro=""))
        self.put(S, "OMDB_API", f"http://127.0.0.1:{closed_port()}")
        self.at("2026-12-20T10:00:00")
        self.assertEqual((self.read()["erro"], ratings.card()["erro"]), (omdb.SILENT, omdb.SILENT))

    def test_the_daily_limit(self):
        self.api.reply = (401, {"Response": "False", "Error": "Request limit reached!"})
        self.assertEqual(self.read(), {"notas": [], "erro": omdb.LIMIT})
        self.at("2026-11-24T23:50:00")
        self.read()
        self.assertEqual(len(self.api.asked), 1, "só no outro dia")
        self.at("2026-11-25T00:05:00")
        self.api.reply = (200, answer())
        self.assertEqual((len(self.read()["notas"]), ratings.quota()["usadas"]), (3, 1))
        ratings.stores._write_json(ratings.CACHE, {"titles": {}, "day": "2026-11-25", "used": 1000})
        self.assertEqual((self.read(), len(self.api.asked)), ({"notas": [], "erro": omdb.LIMIT}, 2), "a conta daqui também para")

    def test_unknown_and_without_code(self):
        self.api.reply = (200, {"Response": "False", "Error": "Incorrect IMDb ID."})
        self.assertEqual(self.read(), {"notas": [], "erro": ""})
        self.titles(movie(2, 999))
        self.assertEqual((self.read(), len(self.api.asked)), ({"notas": [], "erro": ""}, 1), "sem o código do IMDb, a OMDb nem é perguntada")
        self.titles(movie(3, tipo="livro", tmdb=None, isbn="9788500000000"))
        self.assertIsNone(self.read())

    def test_routes_and_tools(self):
        base = support.Server.do_upload()
        self.assertEqual(ask_for(base, "GET", "/api/ratings?id=t0000f001")[1]["notas"][1]["valor"], "87%")
        self.assertEqual(ask_for(base, "GET", "/api/ratings?id=x")[0], 400)
        text = S.use_tool({"nome": "ver", "argumentos": {"titulo": "Rio Lua"}})["texto"]
        self.assertIn("Notas do público e da crítica: IMDb 8,1 de 10 (12.345 votos); Rotten Tomatoes 87%; Metacritic 74 de 100.", text)
        self.assertIn({"nome": "OMDb", "periodo": "dia", "usadas": 2, "limite": 1000, "restam": 998, "padrao": 1000, "gratis": 1000, "real": False}, json.loads(S.use_tool({"nome": "cotas"})["texto"])["apis"])
        ratings.save_key({"chave": ""})
        self.assertNotIn("Notas do público e da crítica", S.use_tool({"nome": "ver", "argumentos": {"titulo": "Rio Lua"}})["texto"], "desligada, some")
        self.assertEqual(ask_for(base, "GET", "/api/ratings?id=t0000f001")[1], {"notas": [], "erro": ""})


if __name__ == "__main__":
    unittest.main()

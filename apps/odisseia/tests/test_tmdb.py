"""tmdb.py com o TMDB de mentira: a chave nas duas formas, a busca, os detalhes em português, onde assistir no Brasil e as capas."""
import unittest
import unittest.mock as mock

from tests import support
from integrations import tmdb as T


def client(key=support.KEY):
    return T.TMDB(key, f"http://127.0.0.1:{support.TMDB.port}/3", f"http://127.0.0.1:{support.TMDB.port}/t/p")


class TestTMDB(unittest.TestCase):
    def test_chave_nas_duas_formas(self):
        self.assertTrue(client().testar())
        self.assertEqual(support.TMDB.requests[-1][1]["api_key"], support.KEY)
        self.assertTrue(client(support.TOKEN).testar())
        self.assertEqual(support.TMDB.requests[-1][2], "Bearer " + support.TOKEN, "o token de leitura vai no cabeçalho")
        self.assertNotIn("api_key", support.TMDB.requests[-1][1])
        with self.assertRaisesRegex(T.TmdbError, "não aceitou a chave"):
            client("b" * 32).testar()
        with self.assertRaisesRegex(T.TmdbError, "Falta a chave"):
            client("").fetch("mar")

    def test_buscar(self):
        rs = client().fetch("mar")
        self.assertEqual([(r["tipo"], r["nome"]) for r in rs], [("serie", "Mar de Estrelas")])
        self.assertEqual(support.TMDB.requests[-1][1]["language"], "pt-BR")
        self.assertEqual([r["tipo"] for r in client().fetch("ana")], [], "pessoas ficam de fora")
        self.assertEqual([r["nome"] for r in client().fetch("a", "filme")], [])
        self.assertEqual([r["nome"] for r in client().fetch("farol", "filme")], ["Farol Distante"])
        self.assertEqual([p[0] for p in support.TMDB.requests[-2:]], ["/3/search/movie", "/3/search/collection"])
        self.assertEqual([r["tipo"] for r in client().fetch("casa", "serie")], ["serie"])

    def test_detalhes(self):
        f = client().details("filme", 101)
        self.assertEqual((f["nome"], f["original"], f["ano"], f["duracao"], f["capa"]), ("A Grande Viagem", "The Long Trip", 2019, 132, "/viagem.jpg"))
        self.assertEqual(f["onde"], {"assinatura": ["Cine Lumen"], "gratis": [], "alugar": ["Loja Pipoca"], "comprar": [],
                                     "link": "https://www.themoviedb.org/movie/101/watch?locale=BR"}, "só o Brasil")
        s = client().details("serie", 202)
        self.assertEqual((s["temporadas"], s["fim"]), ([{"n": 1, "episodios": 3}, {"n": 2, "episodios": 4}], False))
        self.assertEqual(s["proximo"], {"data": "2026-11-27", "temp": 2, "ep": 3, "nome": "O Farol"})
        c = client().details("serie", 204)
        self.assertEqual((c["fim"], c["proximo"], c["capa"]), (True, None, ""))
        with self.assertRaisesRegex(T.TmdbError, "não achou"):
            client().details("filme", 999)
        with self.assertRaisesRegex(T.TmdbError, "número"):
            client().details("filme", "x")
        self.assertIsNone(T._ep({"season_number": "x"}))

    def test_erros_e_capas(self):
        self.assertTrue(client().image("/viagem.jpg").startswith(b"\xff\xd8\xff"))
        self.assertIsNone(client().image("/nao-existe.jpg"))
        self.assertIsNone(client().image("../x.jpg"))
        self.assertIsNone(client().image("/viagem.jpg", "original"))
        outside = T.TMDB(support.KEY, "http://127.0.0.1:9/3", "http://127.0.0.1:9", timeout=2)
        with self.assertRaisesRegex(T.TmdbError, "internet"):
            outside.testar()
        self.assertIsNone(outside.image("/viagem.jpg"))


class TestTMDBEdges(unittest.TestCase):
    def test_respostas_estranhas(self):
        with self.assertRaisesRegex(T.TmdbError, "não aceitou a chave"):
            client(support.REFUSED_KEY).testar()
        with self.assertRaisesRegex(T.TmdbError, "pediu um tempo"):
            client().details("filme", 429)
        with self.assertRaisesRegex(T.TmdbError, r"erro \(500\)"):
            client().details("filme", 500)
        self.assertEqual([(r["nome"], r["capa"]) for r in client().fetch("estranho")], [("Estranho", "")], "o que não é título sai; a capa estranha também")
        self.assertIsNone(client().image("/texto.jpg"), "só JPG e PNG")
        self.assertEqual(T.where({"watch/providers": {"results": {"BR": "x"}}})["assinatura"], [])
        self.assertIsNone(T.details({"runtime": "x"}, "filme")["duracao"])
        s = T.details({"seasons": [{"season_number": "x"}, None, {"season_number": 1, "episode_count": 0}], "next_episode_to_air": {"air_date": "logo", "season_number": 1, "episode_number": 1}}, "serie")
        self.assertEqual((s["temporadas"], s["proximo"]), ([], None))


class TestCollections(unittest.TestCase):
    def test_colecoes(self):
        rs = client().fetch("grande viagem")
        self.assertEqual([(r["tipo"], r["nome"]) for r in rs][:2], [("colecao", "Coleção A Grande Viagem"), ("filme", "A Grande Viagem")], "a coleção vem na frente")
        self.assertEqual([r["tipo"] for r in client().fetch("grande viagem", "serie")], [], "numa série, sem coleções")
        self.assertEqual([r["nome"] for r in client().fetch("grande", "colecao")], ["Coleção A Grande Viagem"])
        c = client().collection(301)
        self.assertEqual([(f["nome"], f["data"]) for f in c["itens"]], [("A Grande Viagem", "2019-05-10"), ("A Grande Viagem 2", "2022-07-01"), ("A Grande Viagem 3", "2027-06-01")])
        self.assertEqual((c["nome"], c["capa"]), ("Coleção A Grande Viagem", "/viagem.jpg"))
        self.assertEqual(client().details("filme", 101)["colecao"], {"id": 301, "nome": "Coleção A Grande Viagem", "capa": "/viagem.jpg"})
        self.assertIsNone(client().details("filme", 103)["colecao"])
        with self.assertRaisesRegex(T.TmdbError, "número"):
            client().collection("x")
        with self.assertRaisesRegex(T.TmdbError, "não achou"):
            client().collection(999)
        outside = T.TMDB(support.KEY, f"http://127.0.0.1:{support.TMDB.port}/3", "")
        with mock.patch.object(outside, "collections", side_effect=T.TmdbError("x")):
            self.assertEqual([r["tipo"] for r in outside.fetch("grande viagem")], ["filme", "filme", "filme"], "sem as coleções, os filmes")

"""As fontes dos títulos (o TMDB, o IGDB, a Open Library e o Google Books) quando a resposta vem torta ou no limite: um resultado sem número, a minissérie de um episódio, o nome de duas
letras, a coleção com um que ainda não tem data, o ISBN que acaba em zero. As respostas são daqui mesmo, e os títulos, inventados."""
import io
import json
import re
import unittest
import urllib.error
from unittest import mock

from tests import support  # noqa: F401 (a pasta do app no caminho, e nada fora dela)
from integrations import book_search as B, igdb as G, tmdb as T

NOW = 1_795_500_000  # um instante qualquer de novembro de 2026


NOWHERE = "http://127.0.0.1:9/fora"  # nenhum pedido sai daqui, nem quando o programa erra


def igdb(client="c", secret="s"):
    return G.IGDB(client, secret, NOWHERE, NOWHERE, NOWHERE)


def answering(source, *answers):
    """A fonte responde estas, na ordem. Devolve os pedidos: [(o caminho, o resto)]"""
    left, asked = list(answers), []

    def ask_for(full_path, rest=None, *_):
        asked.append((full_path, rest))
        r = left.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    source._ask_for = ask_for
    return asked


def refused(code):
    return urllib.error.HTTPError("http://x", code, "", {}, io.BytesIO(b"{}"))


class Tmdb(unittest.TestCase):
    def setUp(self):
        self.t = T.TMDB("k" * 32, NOWHERE, NOWHERE)

    def test_o_nome_de_duas_letras(self):
        asked = answering(self.t, {"results": [{"id": 1, "media_type": "movie", "title": "Só"}]})
        self.assertEqual([x["nome"] for x in self.t.fetch("Só")], ["Só"])
        self.assertEqual(len(asked), 1, "uma letra a mais, e as coleções também")
        answering(self.t, {"results": []}, {"results": [{"id": 9, "name": "Rio, a coleção"}]})
        self.assertEqual([(x["tipo"], x["nome"]) for x in self.t.fetch("Rio")], [("colecao", "Rio, a coleção")])
        answering(self.t)
        self.assertEqual(self.t.fetch("R"), [])

    def test_o_dia_da_estreia_na_busca(self):
        answering(self.t, {"results": [{"id": 1, "media_type": "movie", "title": "A Grande Viagem", "release_date": "2019-05-10"}, {"id": 2, "media_type": "tv", "name": "Mar", "first_air_date": "2023-02-01"},
                                       {"id": 3, "media_type": "movie", "title": "Sem dia", "release_date": None}]}, {"results": []})
        self.assertEqual([(x["data"], x["ano"]) for x in self.t.fetch("mar")], [("2019-05-10", 2019), ("2023-02-01", 2023), ("", None)])

    def test_um_resultado_torto_fica_de_fora(self):
        rows = [None, {"title": "Sem número", "media_type": "movie"}, {"id": 5, "media_type": "person", "name": "Ana Atriz"}, {"id": 1, "media_type": "movie", "title": "Certo", "vote_count": 7}]
        answering(self.t, {"results": rows})
        self.assertEqual([(x["nome"], x["votos"]) for x in self.t.search_for("certo")], [("Certo", 7)])
        answering(self.t, {"results": rows, "total_pages": 1})
        self.assertEqual([x["nome"] for x in self.t.item_list("alta")[0]], ["Certo"])
        answering(self.t, {"episodes": [{"episode_number": 1, "name": "A Partida"}, {"name": "Sem número"}, None]}, {"episodes": None})
        self.assertEqual((self.t.season(2, 1), self.t.season(2, 2)), ([(1, "A Partida")], []))

    def test_as_listas_prontas(self):
        asked = answering(self.t, {"results": []}, {"results": []})
        self.t.item_list("populares")
        self.assertEqual([("region" in q, p) for p, q in asked], [(True, "/movie/popular"), (False, "/tv/popular")], "os filmes são os do país da casa")
        for name in ("colecoes", "outra"):
            with self.assertRaisesRegex(T.TmdbError, "Lista desconhecida"):
                self.t.item_list(name)

    def test_a_colecao_na_ordem_em_que_saiu(self):
        answering(self.t, {"id": 3, "name": "Saga", "parts": [{"id": 3, "title": "Terceiro"}, {"id": 2, "title": "Segundo", "release_date": "2022-07-01"}, {"id": 1, "title": "Primeiro", "release_date": "2019-05-10"}]})
        self.assertEqual([x["nome"] for x in self.t.collection(3)["itens"]], ["Primeiro", "Segundo", "Terceiro"], "o que ainda não tem data, no fim")

    def test_a_serie_que_comeca_e_a_de_um_episodio(self):
        first = {"season_number": 1, "episode_number": 1, "air_date": "2026-12-01", "name": "A Partida"}
        d = T.details({"id": 2, "name": "Mar", "seasons": [{"season_number": 0, "episode_count": 3}, {"season_number": 1, "episode_count": 1}, {"season_number": 2, "episode_count": 0}],
                       "next_episode_to_air": first, "last_episode_to_air": dict(first, air_date="2026-11-01")}, "serie")
        self.assertEqual((d["temporadas"], d["proximo"]["ep"], d["ultimo"]["data"]), ([{"n": 1, "episodios": 1}], 1, "2026-11-01"))
        special = T.details({"id": 2, "name": "Mar", "next_episode_to_air": dict(first, season_number=0), "last_episode_to_air": dict(first, episode_number=0)}, "serie")
        self.assertEqual((special["proximo"], special["ultimo"]), (None, None))

    def test_onde_assistir(self):
        one = lambda n: {"provider_name": n}  # noqa: E731
        where = lambda **br: T.where({"watch/providers": {"results": {"BR": br}}})  # noqa: E731
        self.assertEqual(where(free=[one("Canal Sol"), one(""), None], ads=[one("Canal Sol"), one("Canal Mar")])["gratis"], ["Canal Sol", "Canal Mar"], "um só de cada")
        self.assertEqual([where(link=x)["link"] for x in ("https://www.themoviedb.org/movie/1/watch", "http://outro", "texto", None, 5)], ["https://www.themoviedb.org/movie/1/watch", "", "", "", ""])

    def test_o_trailer_em_portugues_vem_antes(self):
        v = lambda key, lang, **x: dict({"site": "YouTube", "type": "Trailer", "key": key, "iso_639_1": lang, "official": True, "published_at": "2026-01-01"}, **x)  # noqa: E731
        self.assertEqual(T.trailer({"videos": {"results": [v("emingles01", "en"), v("portugues1", "pt", published_at="2025-01-01"), v("chamada001", "pt", type="Teaser")]}}), "portugues1")

    def test_os_generos(self):
        for kind, x in (("filme", {"id": 1, "title": "Rio"}), ("serie", {"id": 1, "name": "Rio"})):
            self.assertEqual(T.details(dict(x, genres=[{"id": 1, "name": "Drama"}, {"id": 2}, "torto"]), kind)["generos"], ["Drama"])
        self.assertEqual(G.details({"id": 1, "name": "Rio", "genres": [{"name": "Puzzle"}, {"id": 2}, 7]})["generos"], ["Puzzle"])


class Covers(unittest.TestCase):
    def test_uma_capa_com_outro_endereco_nao_e_pedida(self):
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("pediu")):
            self.assertEqual([T.TMDB("k", NOWHERE, NOWHERE).image(x) for x in ("/../../x.jpg", "https://outro/x.jpg", "", None)], [None] * 4)
            self.assertEqual([igdb().image(x) for x in ("../x", "co1/torre", "", None)], [None] * 4)


class Igdb(unittest.TestCase):
    def setUp(self):
        self.g = igdb()
        G._TOKENS.clear()
        self.addCleanup(G._TOKENS.clear)

    def test_sem_os_dois_codigos(self):
        for g in (igdb("c", ""), igdb("", "s")):
            with self.assertRaisesRegex(G.IgdbError, "Falta a conta do IGDB"):
                g._ask_for("games", "")

    def test_o_acesso_vale_o_que_a_twitch_diz(self):
        answers, clock = [{"access_token": "a1", "expires_in": 5_000_000}, {"access_token": "a2"}, {"access_token": "a3", "expires_in": "x"}, {"access_token": ""}], [NOW]
        with mock.patch.object(G.key_domains, "open_with_key", side_effect=lambda *a, **k: io.BytesIO(json.dumps(answers.pop(0)).encode())), mock.patch.object(G.time, "time", lambda: clock[0]):
            got = []
            for hours in (0, 24 * 50, 10 * 24, 1):  # dura 57 dias; sem dizer, uma hora
                clock[0] += hours * 3600
                got.append(self.g._token())
            self.assertEqual(got, ["a1", "a1", "a2", "a3"])
            clock[0] += 7200
            with self.assertRaisesRegex(G.IgdbError, "A Twitch não mandou o acesso"):
                self.g._token()

    def game(self, n, name, day=None, **x):
        return dict({"id": n, "name": name, "first_release_date": day}, **x)

    def test_o_nome_curto_e_o_apelido(self):
        asked = answering(self.g, [self.game(1, "Go")])
        self.assertEqual([x["nome"] for x in self.g.fetch("go")], ["Go"])
        self.assertEqual(len(asked), 1, "com o nome achado, não pergunta pelo apelido")
        found = [self.game(1, "Torre"), self.game(2, "Torre 2")]
        answering(self.g, found, [self.game(2, "Torre 2"), self.game(3, "Torre, o pacote", game_type={"type": "Bundle"}), self.game(4, "Torre para Sempre")], [{"id": 50, "name": "Saga"}, {"id": 51}], [])
        self.assertEqual([x["nome"] for x in self.g.fetch("tps")], ["Saga", "Torre para Sempre", "Torre", "Torre 2"], "o apelido de três letras vem na frente, sem repetir e sem o pacote")
        asked = answering(self.g, [self.game(1, "Rio")], [])
        self.g.fetch("rio")
        self.assertEqual([p for p, _ in asked], ["games", "collections"])

    def test_os_lancamentos_sao_os_dos_ultimos_90_dias(self):
        asked = answering(self.g, [self.game(k, f"Jogo {k}") for k in range(20)], [self.game(1, "Um")], [self.game(k, f"Jogo {k}") for k in range(20)])
        with mock.patch.object(G.time, "time", lambda: NOW):
            pages = [self.g.item_list("estreias", p) for p in (1, 2, 10)]
        self.assertEqual([int(x) for x in re.findall(r"first_release_date [<>]= (\d+)", asked[0][1])], [NOW - 7_776_000, NOW])
        self.assertEqual([more for _, more in pages], [True, False, False], "a página cheia pode ter outra; a última, não")

    def test_a_ultima_pagina_da_lista(self):
        self.g._most_popular = lambda *a: [{"game_id": k} for k in range(1, 31)]
        self.g.by_ids = lambda ids: [self.game(k, f"Jogo {k}") for k in ids]
        self.assertEqual([self.g.item_list("alta", p)[1] for p in (1, 9, 10)], [True, True, False])

    def test_a_colecao_na_ordem_em_que_saiu(self):
        answering(self.g, [{"id": 5, "name": "Saga"}], [self.game(3, "Terceiro"), self.game(2, "Segundo", 1_700_000_000), self.game(1, "Primeiro", 1_600_000_000)])
        self.assertEqual([x["nome"] for x in self.g.collection(5)["itens"]], ["Primeiro", "Segundo", "Terceiro"])


class Books(unittest.TestCase):
    def doc(self, n, title, **x):
        return dict({"key": f"/works/OL{n}W", "title": title}, **x)

    def test_o_isbn_que_acaba_em_zero(self):
        self.assertEqual(B.isbn13("978-65-00-00904-0"), "9786500009040")  # 9+21+8+18+5+27+12 = 100
        self.assertEqual(B.isbn13("978-65-00-00904-1"), "")

    def test_a_edicao_em_portugues(self):
        eds = {"docs": [{"title": "El Faro", "language": ["spa"]}, None, {"title": "O Farol", "language": ["por"]}]}
        self.assertEqual([B.do_doc(self.doc(1, "The Lighthouse", editions=e))["nome"] for e in (eds, {"docs": eds["docs"][:2]}, None)], ["O Farol", "The Lighthouse", "The Lighthouse"])
        self.assertEqual(B.do_doc(self.doc(1, "Farol", isbn=["6500000013", "9786500000016"]))["isbn"], "9786500000016", "o de 13 números, o do código de barras")

    def test_a_obra_certa_entre_as_que_vieram(self):
        b = B.Books(NOWHERE, NOWHERE)
        answering(b, {"docs": [self.doc(2, "Outra"), self.doc(1, "A certa")]}, {})
        self.assertEqual(b.details(1)["nome"], "A certa")
        for empty in ({"docs": None}, {}, []):
            answering(b, empty, empty)
            self.assertEqual(b.fetch("farol"), [])
            with self.assertRaisesRegex(B.BooksError, "não tem esse livro"):
                b.details(1)

    def test_um_pedido_por_segundo(self):
        b, slept = B.Books(NOWHERE, NOWHERE, interval=1.0), []
        with mock.patch.object(B.time, "time", lambda: NOW), mock.patch.object(B.time, "sleep", slept.append), mock.patch("urllib.request.urlopen", side_effect=lambda *a, **k: io.BytesIO(b"{}")), \
                mock.patch.object(B, "_FINAL_ONE", [NOW - 5.0]):
            b.fetch("farol")
            self.assertEqual(slept, [], "o último foi há 5 segundos")
            B._FINAL_ONE[0] = NOW - 0.25
            b.fetch("farol")
            self.assertEqual(slept, [0.75])

    def test_o_isbn_do_google(self):
        volume = lambda *ids: B.do_volume({"id": "gbRioLua01", "volumeInfo": {"title": "Rio Lua", "industryIdentifiers": [{"type": t, "identifier": i} for t, i in ids]}})["isbn"]  # noqa: E731
        self.assertEqual([volume(("ISBN_13", "9786500000047")), volume(("ISBN_10", "6500000048")), volume()], ["9786500000047", "9786500000047", ""])

    def test_o_erro_que_nao_e_da_chave(self):
        for key, code, words in (("chave", 500, "respondeu com erro"), ("", 403, "respondeu com erro"), ("chave", 403, "recusou a chave")):
            with mock.patch.object(B.key_domains, "open_with_key", side_effect=refused(code)), self.assertRaisesRegex(B.BooksError, words):
                B.GoogleBooks(key, NOWHERE, NOWHERE).fetch("farol")


if __name__ == "__main__":
    unittest.main()

"""O igdb.py contra o IGDB de mentira (jogos inventados): o acesso pela Twitch, a busca, as listas, as coleções, os
detalhes, as capas e os erros, sempre em português."""
import re
import time
import unittest
import unittest.mock as mock

from tests import support
from tests.support import S

G = S.G


def client(cid=support.IGDB_ID, sec=support.IGDB_SECRET, **kw):
    return G.IGDB(cid, sec, S.IGDB_API, S.IGDB_TOKEN, S.IGDB_IMG, **kw)


class TestIGDB(unittest.TestCase):
    def setUp(self):
        support.clear()

    def test_acesso_pela_twitch(self):
        c = client()
        self.assertTrue(c.testar())
        n = support.TMDB.n_token
        c.fetch("torre")
        self.assertEqual(support.TMDB.n_token, n, "o acesso fica guardado (um para o app todo)")
        support.TMDB.tokens.clear()  # o acesso venceu: um novo, uma vez
        self.assertTrue(c.fetch("ilha"))
        self.assertEqual(support.TMDB.n_token, n + 1)
        with self.assertRaisesRegex(G.IgdbError, "não aceitou o Client ID"):
            client(sec="errado0000000").testar()
        with self.assertRaisesRegex(G.IgdbError, "Falta a conta do IGDB"):
            client("", "").fetch("torre")

    def test_acesso_que_vence_de_novo(self):
        c = client()
        c.testar()
        with mock.patch.object(G.IGDB, "_token", return_value="velho"):
            with self.assertRaisesRegex(G.IgdbError, "não aceitou o acesso"):
                c.fetch("torre")

    def test_respostas_estranhas_da_twitch(self):
        c = client()
        for body, error in ((b'{"x": 1}', "não mandou o acesso"), (b"[]", "não mandou o acesso")):
            with mock.patch("shared.key_domains.open_with_key") as u:
                u.return_value.__enter__.return_value.read.return_value = body
                with self.assertRaisesRegex(G.IgdbError, error):
                    c._token(new_item=True)
        with mock.patch("shared.key_domains.open_with_key") as u:
            u.return_value.__enter__.return_value.read.return_value = b'{"access_token": "abc", "expires_in": "nada"}'
            self.assertEqual(c._token(new_item=True), "abc")
        self.assertLess(G._TOKENS[(c.client, c.secret, c.token_url)][1], time.time() + 3700, "sem a validade, uma hora")
        import urllib.error
        with mock.patch("shared.key_domains.open_with_key", side_effect=urllib.error.HTTPError("u", 500, "x", {}, None)):
            with self.assertRaisesRegex(G.IgdbError, r"Twitch respondeu com erro \(500\)"):
                c._token(new_item=True)
        with mock.patch("shared.key_domains.open_with_key", side_effect=OSError("sem rede")):
            with self.assertRaisesRegex(G.IgdbError, "falar com a Twitch"):
                c._token(new_item=True)

    def test_erros_do_igdb(self):
        c = client()
        c.testar()
        for st, error in ((429, "pediu um tempo"), (500, r"erro \(500\)")):
            support.TMDB.igdb_failure = st
            with self.assertRaisesRegex(G.IgdbError, error):
                c.fetch("torre")
        support.TMDB.igdb_failure = 0
        with mock.patch("shared.key_domains.open_with_key", side_effect=OSError("sem rede")):
            with self.assertRaisesRegex(G.IgdbError, "falar com o IGDB"):
                c._ask_for("games", "fields name;")
        with mock.patch("shared.key_domains.open_with_key") as u:
            u.return_value.__enter__.return_value.read.return_value = b'{"nao": "lista"}'
            with self.assertRaisesRegex(G.IgdbError, "não respondeu direito"):  # Antes, virava «nada com esse nome»
                c._ask_for("games", "fields name;")

    def test_busca(self):
        c = client()
        rs = c.fetch("torre")
        self.assertEqual([(r["tipo"], r["nome"]) for r in rs], [("colecao_jogos", "Saga da Torre"), ("jogo", "Torre do Relógio"), ("jogo", "Torre do Relógio 2"),
                                                                 ("jogo", "Torre do Relógio 3"), ("jogo", "Torre do Relógio Remasterizado")],
                         "a coleção na frente; sem DLC, pacote nem edição")
        self.assertEqual(rs[0]["capa"], "co1torre", "a capa da coleção é a do jogo em que ela apareceu")
        self.assertEqual(rs[1]["colecao"], {"id": 501, "nome": "Saga da Torre", "capa": "co1torre"})
        self.assertEqual((rs[1]["ano"], rs[1]["data"]), (2021, "2021-06-15"))
        self.assertEqual(c.fetch("x"), [], "pelo menos duas letras")
        self.assertEqual([r["nome"] for r in c.fetch('ilha "dos')], [], "as aspas saem da consulta")
        self.assertEqual([r["nome"] for r in c.fetch("ilha")], ["Ilha dos Ventos"])

    def test_busca_pelo_nome_inteiro_apelido_e_link(self):
        # O search deixa fora dos 40 o jogo de nome pedido
        c = client()
        self.assertEqual(c.fetch("Torre do Relógio: Para Sempre")[0]["nome"], "Torre do Relógio: Para Sempre", "o nome inteiro na frente, mesmo um mod")
        self.assertEqual(c.fetch("tdr para sempre")[0]["igdb"], 712, "pelo apelido")
        self.assertEqual([r["igdb"] for r in c.fetch("https://www.igdb.com/games/torre-do-relogio-para-sempre")], [712], "pelo link da página")
        self.assertEqual(c.fetch("igdb.com/games/nao-existe"), [])
        self.assertNotIn(712, [r.get("igdb") for r in c.fetch("torre")], "na busca solta, o mod fica de fora")
        requests = len(support.TMDB.requests)
        self.assertEqual(c.fetch("Torre do Relógio")[0]["nome"], "Torre do Relógio", "o nome igual já veio: sem a segunda busca")
        self.assertFalse(any("alternative_names" in p[1] for p in support.TMDB.requests[requests:]))

    def test_listas(self):
        c = client()
        rs, more = c.item_list("alta")
        self.assertEqual([r["nome"] for r in rs], ["Ilha dos Ventos", "Torre do Relógio", "Torre do Relógio 2"], "na ordem da popularidade, sem a trilha (DLC)")
        self.assertFalse(more)
        self.assertEqual([r["nome"] for r in c.item_list("populares", "x")[0]], ["Torre do Relógio"])
        self.assertEqual([r["nome"] for r in c.item_list("avaliados", 2)[0]], [], "a página 2 está vazia")
        self.assertEqual([r["nome"] for r in c.item_list("avaliados")[0]], ["Ilha dos Ventos", "Torre do Relógio"])
        self.assertEqual([r["nome"] for r in c.item_list("estreias")[0]], ["Ilha dos Ventos"])
        for name in ("colecoes", "nada"):
            with self.assertRaisesRegex(G.IgdbError, "Lista desconhecida"):
                c.item_list(name)

    def test_lista_pela_popularidade_nao_perde_jogos(self):
        """A revisão: a página pede 30 à popularidade (alguns saem: DLC, edições) e a seguinte começa no 31º; cortar a
        página em 20 perdia até 10 jogos no Mostrar mais."""
        n = G.PER_PAGE + 10

        def ask_for(route, query):
            if route == "popularity_types":
                return support.POPULARITY_TYPES
            if route == "popularity_primitives":
                ini = int(re.search(r"offset (\d+)", query)[1])
                return [{"game_id": 1000 + i} for i in range(ini, ini + n)]
            ids = [int(x) for x in re.search(r"where id = \(([\d,]+)\)", query)[1].split(",")]
            return [{"id": i, "name": f"Jogo Inventado {i}", "game_type": 0} for i in ids]
        c = client()
        with mock.patch.object(c, "_ask_for", side_effect=ask_for):
            p1, more = c.item_list("alta", 1)
            p2, _ = c.item_list("alta", 2)
        self.assertTrue(more)
        self.assertEqual([j["igdb"] for j in p1 + p2], list(range(1000, 1000 + 2 * n)), "nenhum jogo fica entre uma página e a outra")

    def test_colecao_detalhes_e_capas(self):
        c = client()
        col = c.collection("501")
        self.assertEqual(col["nome"], "Saga da Torre")
        self.assertEqual([(j["nome"], j["data"]) for j in col["itens"]], [("Torre do Relógio", "2021-06-15"), ("Torre do Relógio 2", "2024-03-01"), ("Torre do Relógio 3", "2027-03-01")],
                         "só os jogos de verdade (sem a remasterização nem o pacote), na ordem em que saíram")
        with self.assertRaisesRegex(G.IgdbError, "não tem o número"):
            c.collection("x")
        with self.assertRaisesRegex(G.IgdbError, "não achou essa coleção"):
            c.collection(999)
        d = c.details(701)
        self.assertEqual((d["plataformas"], d["generos"], d["link"]), (["PC", "PlayStation 5"], ["Puzzle", "Adventure"], "https://www.igdb.com/games/torre-do-relogio"))
        self.assertEqual(c.details(705)["plataformas"], ["Nintendo Switch", "Navegador"])
        self.assertEqual(c.details(705)["link"], "", "um endereço que não é do IGDB fica de fora")
        with self.assertRaisesRegex(G.IgdbError, "não tem o número"):
            c.details("x")
        with self.assertRaisesRegex(G.IgdbError, "não achou esse jogo"):
            c.details(999)
        self.assertEqual(sorted(c.several([701, 702, 999])), [701, 702])
        self.assertEqual(c.by_ids([]), [])
        self.assertTrue(c.image("co1torre"))
        for capa, size in (("co4torre", "t_cover_big"), ("nada", "t_cover_big"), ("../x", "t_cover_big"), ("co1torre", "t_1080p"), ("", "t_cover_big")):
            self.assertIsNone(c.image(capa, size), capa)

    def test_formatos(self):
        self.assertEqual([G.kind(x) for x in ({"game_type": {"id": 8}}, {"game_type": {"id": 13, "type": "Pack / Addon"}}, {"game_type": 1}, {"category": 10}, {"game_type": 99}, {})], ["remake", "pack", "dlc", "expanded", "", "main"])
        new = {"id": 1, "name": "Jogo", "game_type": {"id": 15, "type": "Demake"}}
        self.assertTrue(G.valid(new, G.NOT_IN_COLLECTION), "um tipo novo do IGDB aparece sem versão nova")
        self.assertFalse(G.valid({**new, "game_type": {"id": 1, "type": "DLC"}}, G.NOT_BY_NAME))
        self.assertEqual(G.kind({"category": 2}), "expansion")
        self.assertEqual(G.kind({"game_type": True}), "main")
        self.assertEqual(G._data({"first_release_date": "x"}), "")
        self.assertFalse(G.valid({"id": 1, "name": " "}, set()))
        self.assertEqual(G.platforms({"platforms": ["x", {"name": "Mac"}, {"name": ""}]}), ["Mac"])
        self.assertEqual(G.summary({"id": 3, "name": "Sem nada", "cover": {"image_id": "ruim!"}, "collections": [{"id": 1}]})["capa"], "")


if __name__ == "__main__":
    unittest.main()

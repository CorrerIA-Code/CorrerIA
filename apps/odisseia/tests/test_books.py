"""Os livros. O book_search.py contra a Open Library de mentira (livros, autores e ISBN inventados), o tipo livro nas regras, no servidor (a busca pelo
nome, pelo autor e pelo ISBN, adicionar, a capa, atualizar, o laço) e nas ferramentas."""
import os
import unittest
from datetime import datetime
import unittest.mock as mock

from tests import support
from tests.support import S, ask_for

L, R = S.L, S.R


def client(**kw):
    return L.Books(S.OL_API, S.OL_IMG, interval=0, **kw)


class TestOpenLibrary(unittest.TestCase):
    def setUp(self):
        support.clear()

    def test_isbn_e_numero(self):
        self.assertEqual(L.isbn_of("978-65-00000-01-6"), "9786500000016")
        self.assertEqual(L.isbn_of("650000001x"), "650000001X")
        self.assertEqual((L.isbn_of("farol"), L.isbn_of("12345"), L.isbn_of(None)), ("", "", ""))
        self.assertEqual((L.number("/works/OL901W"), L.number("/authors/OL1A"), L.number(None)), (901, 0, 0))

    def test_buscar_pelo_nome_pelo_autor_e_pelo_isbn(self):
        c = client()
        r = c.fetch("farol das")
        self.assertEqual([(x["ol"], x["nome"], x["autores"], x["ano"], x["capa"], x["paginas"], x["isbn"]) for x in r],
                         [(901, "O Farol das Marés", ["Ana Autora"], 2001, "5001", 320, "9786500000016")])
        self.assertEqual({x["ol"] for x in c.fetch("ana autora")}, {901, 902})
        self.assertEqual([x["ol"] for x in c.fetch("978-65-00000-02-3")], [902], "o número do código de barras")
        request = next(p for p in reversed(support.TMDB.requests) if p[0] == "/ol/search.json")
        self.assertEqual(request[1]["q"], "isbn:9786500000023")
        self.assertIn("OdisseIA", support.TMDB.ua_ol, "o app se identifica, como a Open Library pede")
        self.assertNotIn("@", support.TMDB.ua_ol, "sem e-mail de ninguém")
        self.assertEqual(c.fetch("  "), [])
        self.assertEqual(c.fetch("estranho"), [], "o que não é uma obra fica de fora")

    def test_o_nome_da_edicao_em_portugues(self):
        r = client().fetch("glass")[0]
        self.assertEqual((r["nome"], r["original"]), ("O Farol de Vidro", "The Glass Lighthouse"))
        without = L.do_doc({"key": "/works/OL5W", "title": "Só o nome", "first_publish_year": "x", "cover_i": True, "isbn": "x", "editions": {"docs": "x"}})
        self.assertEqual((without["nome"], without["original"], without["ano"], without["capa"], without["isbn"], without["autores"]), ("Só o nome", "", None, "", "", []))
        self.assertIsNone(L.do_doc({"key": "/works/OL5W", "title": " "}))
        self.assertIsNone(L.do_doc("x"))

    def test_detalhes_com_a_sinopse(self):
        c = client()
        d = c.details(901)
        self.assertEqual((d["nome"], d["sinopse"], d["link"]), ("O Farol das Marés", "Uma faroleira e o mar que não devolve nada.", "https://openlibrary.org/works/OL901W"))
        self.assertEqual(c.details(902)["sinopse"], "Um mistério numa torre.")
        self.assertEqual(c.details(903)["sinopse"], "")
        for n in (0, True, "901"):
            with self.assertRaisesRegex(L.BooksError, "não veio da Open Library"):
                c.details(n)
        with self.assertRaisesRegex(L.BooksError, "não tem esse livro"):
            c.details(999)
        # a página da obra que falha não derruba o resto
        with mock.patch.dict(support.BOOK_SYNOPSES, clear=True):
            self.assertEqual(c.details(901)["sinopse"], "")

    def test_erros_em_portugues(self):
        c = client()
        for code_id, txt in ((429, "esperar um pouco"), (403, "esperar um pouco"), (500, "respondeu com erro \\(500\\)"), (404, "não tem esse livro")):
            support.TMDB.ol_failure = code_id
            with self.assertRaisesRegex(L.BooksError, txt):
                c.fetch("farol")
        support.TMDB.ol_failure = 0
        with self.assertRaisesRegex(L.BooksError, "Sem resposta"):
            L.Books("http://127.0.0.1:9", S.OL_IMG, timeout=1, interval=0).fetch("farol")

    def test_capas(self):
        c = client()
        self.assertTrue(c.image("5001").startswith(b"\xff\xd8"))
        self.assertIsNone(c.image("5999"))
        self.assertIsNone(c.image("../x"))
        self.assertIsNone(c.image("5001", "w185"))
        self.assertIsNone(L.Books(S.OL_API, "http://127.0.0.1:9", timeout=1).image("5001"))

    def test_um_pedido_de_cada_vez_com_intervalo(self):
        c = L.Books(S.OL_API, S.OL_IMG, interval=0.2)
        with mock.patch.object(L.time, "sleep") as sleeps:
            c.fetch("farol")
            c.fetch("torre")
        self.assertTrue(sleeps.called, "o segundo pedido espera o intervalo")
        self.assertLessEqual(sleeps.call_args[0][0], 0.2)


class TestBooksAtHome(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()

    def enable(self):
        st, r = ask_for(self.base, "POST", "/api/ajustes", {"tipos": {"livro": True}})
        self.assertEqual((st, r["ajustes"]["tipos"]["livro"]), (200, True))

    def test_comeca_desligado(self):
        self.assertEqual(S.read()["ajustes"]["tipos"], {"filme": True, "serie": True, "jogo": True, "livro": False})
        self.assertEqual(R.clear_data({"ajustes": {"tipos": {"filme": False, "serie": False, "jogo": False}}})["ajustes"]["tipos"],
                         {"filme": True, "serie": True, "jogo": True, "livro": False}, "nenhum ligado: os de sempre")
        st, r = ask_for(self.base, "POST", "/api/titulo", {"acao": "adicionar", "tipo": "livro", "ol": 901})
        self.assertEqual(st, 400)
        self.assertIn("desligados", r["erro"])

    def test_buscar_adicionar_e_ver(self):
        self.enable()
        st, r = ask_for(self.base, "GET", "/api/busca?q=farol%20das&tipo=livro")
        self.assertEqual((st, [(x["tipo"], x["ol"], x["ja"]) for x in r["resultados"]]), (200, [("livro", 901, None)]))
        # o ISBN, com os outros tipos ligados e sem conta nenhuma: só a Open Library responde
        st, r = ask_for(self.base, "GET", "/api/busca?q=9786500000016&tipo=")
        self.assertEqual((st, [x["ol"] for x in r["resultados"]]), (200, [901]))
        st, cap = ask_for(self.base, "GET", "/api/img/ol_M/5001.jpg")
        self.assertEqual((st, cap[:2]), (200, b"\xff\xd8"))
        self.assertEqual(ask_for(self.base, "GET", "/api/img/ol_M/5999.jpg")[0], 404)
        st, r = ask_for(self.base, "POST", "/api/titulo", {"acao": "adicionar", "tipo": "livro", "ol": 901, "situacao": "quero"})
        t = r["titulo"]
        self.assertEqual((st, r["novo"], t["tipo"], t["ol"], t["nome"], t["autores"], t["paginas"], t["isbn"], t["capa_ol"], t["ano"]),
                         (200, True, "livro", 901, "O Farol das Marés", ["Ana Autora"], 320, "9786500000016", "5001", 2001))
        self.assertEqual(t["sinopse"], "Uma faroleira e o mar que não devolve nada.")
        self.assertTrue(os.path.exists(S.cover_path(t["capa"])), "a capa fica guardada")
        for k in ("onde", "tmdb_em", "capa_tmdb"):
            self.assertNotIn(k, t)
        self.assertIsNone(t["tmdb"])
        st, r = ask_for(self.base, "POST", "/api/titulo", {"acao": "adicionar", "tipo": "livro", "ol": 901})
        self.assertEqual((r["novo"], r["titulo"]["id"]), (False, t["id"]), "o mesmo livro não entra duas vezes")
        self.assertEqual(ask_for(self.base, "GET", "/api/busca?q=farol%20das&tipo=livro")[1]["resultados"][0]["ja"], t["id"])
        self.assertEqual(ask_for(self.base, "POST", "/api/titulo", {"acao": "adicionar", "tipo": "livro", "ol": "901"})[0], 400)
        # Lido, a categoria dos livros e o que o arquivo guarda
        st, _c = ask_for(self.base, "POST", "/api/categorias", {"acao": "nova", "tipo": "livro", "nome": "Para ler nas férias"})
        self.assertEqual(st, 200)
        cat = S.read()["categorias"]["livro"][0]
        st, r = ask_for(self.base, "POST", "/api/titulo", {"acao": "mudar", "id": t["id"], "campos": {"situacao": "visto", "categoria": cat["id"]}})
        self.assertEqual((st, r["titulo"]["situacao"], r["titulo"]["categoria"]), (200, "visto", cat["id"]))
        self.assertEqual(R.status_name("livro", "visto"), "Lido")
        self.assertEqual(R.status_name("livro", "quero"), "Quero ler")
        cleaned = R.clean_title(dict(S.read()["titulos"][0], isbn="x", capa_ol="../x", link="http://x", paginas="muitas"))
        self.assertEqual((cleaned["isbn"], cleaned["capa_ol"], cleaned["link"], cleaned["paginas"]), ("", "", "", None))

    def test_livro_sem_capa_e_atualizar(self):
        self.enable()
        t = ask_for(self.base, "POST", "/api/titulo", {"acao": "adicionar", "tipo": "livro", "ol": 902, "situacao": "visto"})[1]["titulo"]
        self.assertEqual((t["capa"], t["autores"], t["situacao"]), ("", ["Beto Escritor", "Ana Autora"], "visto"))
        S.DETAILS.clear()
        with mock.patch.dict(support.BOOKS[902], {"cover_i": 5003, "number_of_pages_median": 180}):
            st, r = ask_for(self.base, "POST", "/api/titulo", {"acao": "atualizar", "id": t["id"]})
        self.assertEqual((st, r["titulo"]["capa_ol"], r["titulo"]["paginas"], bool(r["titulo"]["capa"])), (200, "5003", 180, True))
        self.assertEqual(r["titulo"]["ol_em"], support.TODAY)
        # Sem o número da Open Library, o ISBN acha o livro de novo; sem nenhum dos dois, nada a atualizar
        d = S.read()
        d["titulos"][0]["ol"] = None
        S.save_titles(d)
        S.DETAILS.clear()
        st, r = ask_for(self.base, "POST", "/api/titulo", {"acao": "atualizar", "id": t["id"]})
        self.assertEqual((st, r["titulo"]["ol"]), (200, 902))
        d = S.read()
        d["titulos"][0].update(ol=None, isbn="")
        S.save_titles(d)
        st, r = ask_for(self.base, "POST", "/api/titulo", {"acao": "atualizar", "id": t["id"]})
        self.assertEqual((st, r["erro"]), (400, "Esse título não veio de uma fonte de livros."))

    def test_o_laco_olha_os_livros_de_mes_em_mes(self):
        now = datetime(2026, 11, 24, 10)
        t = {"tipo": "livro", "ol": 901, "situacao": "quero", "ol_em": "2026-11-10T10:00:00"}
        self.assertFalse(S.needs_refresh(t, now))
        self.assertTrue(S.needs_refresh(dict(t, ol_em="2026-10-20T10:00:00"), now))
        self.assertFalse(S.needs_refresh(dict(t, ol=None), now))
        self.enable()
        ask_for(self.base, "POST", "/api/titulo", {"acao": "adicionar", "tipo": "livro", "ol": 901})
        d = S.read()
        d["titulos"][0]["ol_em"] = "2026-01-01T00:00:00"
        S.save_titles(d)
        S.DETAILS.clear()
        with mock.patch.object(S.time, "sleep"):
            S.one_lap(now)
        self.assertEqual(S.read()["titulos"][0]["ol_em"], support.TODAY)
        # a Open Library pedindo para esperar para o laço ali
        d = S.read()
        d["titulos"][0]["ol_em"] = "2026-01-01T00:00:00"
        S.save_titles(d)
        support.TMDB.ol_failure = 429
        with mock.patch.object(S.time, "sleep"), mock.patch.object(S, "log") as log:
            S.one_lap(now)
        self.assertIn("esperar", str(log.call_args[0][2]))

    def test_sem_listas_prontas(self):
        self.enable()
        st, r = ask_for(self.base, "GET", "/api/lista?nome=alta&tipo=livro")
        self.assertEqual((st, r), (200, {"resultados": [], "mais": False}))
        self.assertEqual(S.sources("livro"), (False, False, True))
        self.assertEqual(S.sources("livro", books=False), (False, False, False))
        self.assertEqual(S.sources(""), (False, False, True), "sem as contas, sobram os livros")
        ask_for(self.base, "POST", "/api/ajustes", {"tipos": {"livro": False}})
        self.assertEqual(S.sources(""), (True, False, False), "sem nenhuma fonte, a dos filmes diz o que falta")

    def test_a_open_library_fora_do_ar(self):
        self.enable()
        support.TMDB.ol_failure = 500
        st, r = ask_for(self.base, "GET", "/api/busca?q=farol&tipo=livro")
        self.assertEqual(st, 502 if st == 502 else 400)
        self.assertIn("Open Library", r["erro"])

    def test_ferramentas(self):
        self.enable()
        use = lambda name, a=None: S.use_tool({"nome": name, "argumentos": a or {}, "pessoa": {"nome": "ana"}})["texto"]  # noqa: E731
        r = use("adicionar", {"nome": "Farol das Marés", "tipo": "livro"})
        self.assertIn("O Farol das Marés", r)
        self.assertIn("Quero ler", r.replace("quero ler", "Quero ler"))
        r = use("adicionar", {"nome": "9786500000023", "tipo": "livro", "situacao": "visto"})
        self.assertIn("A Torre de Vidro", r)
        view = use("ver", {"titulo": "torre de vidro"})
        self.assertIn("Autores: Beto Escritor, Ana Autora.", view)
        self.assertIn("ISBN: 9786500000023.", view)
        self.assertNotIn("Onde assistir", view)
        view = use("ver", {"titulo": "farol das"})
        self.assertIn("Autor: Ana Autora.", view)
        self.assertIn("Páginas: 320.", view)
        item_list = use("buscar", {"tipo": "livro"})
        self.assertIn("· livro · quero ler · Ana Autora", item_list)
        self.assertIn("· livro · lido", item_list)
        self.assertIn("livros: 1 quero ler, 1 lido", use("resumo"))
        self.assertIn("O Farol das Marés", use("sugerir", {"tipo": "livro"}))
        self.assertNotIn("nenhuma assinatura", use("sugerir", {"tipo": "livro"}))
        self.assertIn("Lido", use("marcar", {"titulo": "farol das", "situacao": "visto"}).replace("lido", "Lido"))
        self.assertIn("Categoria criada nos livros", use("categoria", {"acao": "nova", "tipo": "livro", "nome": "Clássicos"}))
        self.assertIn("nada agora", use("lista_pronta", {"lista": "alta", "tipo": "livro"}))
        names = {f["nome"]: f for f in S.tool_list.TOOLS}
        self.assertIn("livro", names["adicionar"]["entrada"]["properties"]["tipo"]["enum"])
        self.assertIn("Google Books", S.tool_list.INSTRUCTIONS)


if __name__ == "__main__":
    unittest.main()

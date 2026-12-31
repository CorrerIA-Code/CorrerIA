"""A busca dos livros pelo Google Books (em português na frente, a chave opcional), o ISBN pela BrasilAPI, o Lendo (a página), as páginas lidas por
mês e as ferramentas. Tudo contra o Google Books e a BrasilAPI de mentira do support.py (livros e ISBN inventados)."""
import io
import json
import os
import unittest
import urllib.error
from pathlib import Path
from datetime import date, datetime
import unittest.mock as mock

from tests import support
from tests.support import S, ask_for
from integrations import catalogs
from shared import api_versions

L, R, F = S.L, S.R, S.tool_list


def gb(key=""):
    return L.GoogleBooks(key, S.GB_API, S.GB_IMG)


def http_error(code):
    return urllib.error.HTTPError("http://x", code, "erro", {}, io.BytesIO(b"{}"))


class TestSources(unittest.TestCase):
    def setUp(self):
        support.clear()

    def test_isbn13(self):
        self.assertEqual(L.isbn13("978-65-00000-07-8"), "9786500000078")
        self.assertEqual(L.isbn13("6500000048"), "9786500000047", "o de 10 vira o de 13")
        self.assertEqual(L.isbn13("9786500000079"), "", "o dígito do fim não confere")
        self.assertEqual(L.isbn13("6500000049"), "")
        self.assertEqual(L.isbn13("65000X0048"), "")
        self.assertEqual(L.isbn13("Rio Lua"), "")

    def test_buscar_portugues_na_frente(self):
        rs = gb().fetch("lua")
        self.assertEqual([r["gb"] for r in rs], ["gbRioLua01", "gbSunCity01"], "o em português primeiro; poucos, os outros depois")
        r = rs[0]
        self.assertEqual((r["nome"], r["autores"], r["paginas"], r["editora"], r["isbn"], r["ano"], r["generos"], r["capa"], r["idioma"]),
                         ("Rio Lua", ["Ana Autora"], 240, "Editora Sol", "9786500000047", 2019, ["Fiction"], "gb-gbRioLua01", "pt"))
        self.assertEqual(r["sinopse"], "Uma travessia de canoa sob a lua & as estrelas.")
        self.assertTrue(r["link"].startswith("https://books.google.com/books/about/"))
        self.assertEqual((rs[1]["capa"], rs[1]["link"]), ("gb-gbSunCity01", "https://books.google.com/books?id=gbSunCity01"))
        requests = [p for p in support.TMDB.requests if p[0] == "/gb/books/v1/volumes"]
        self.assertEqual((requests[-2][1].get("langRestrict"), requests[-1][1].get("langRestrict"), requests[-1][1]["country"]), ("pt", None, "BR"))
        self.assertEqual(gb().fetch("  "), [])
        self.assertEqual([(r["nome"], r["capa"], r["editora"]) for r in gb().fetch("cidade")], [("Cidade Sol", "", "")])

    def test_o_segundo_pedido_que_falha_nao_perde_os_do_primeiro(self):
        ask = L.GoogleBooks._ask_for

        def only_portuguese(books, full_path, params):
            if "langRestrict" not in params:
                raise L.BooksLimit("O limite do Google Books acabou por hoje.")
            return ask(books, full_path, params)
        with mock.patch.object(L.GoogleBooks, "_ask_for", only_portuguese):
            self.assertEqual([r["gb"] for r in gb().fetch("lua")], ["gbRioLua01"])
            with self.assertRaises(L.BooksLimit):
                gb().fetch("sun city")  # nada em português: a falha é a resposta

    def test_buscar_pelo_isbn_um_pedido(self):
        n = len(support.TMDB.requests)
        self.assertEqual([r["gb"] for r in gb().fetch("978-65-00000-05-4")], ["gbCidadeSol"])
        self.assertEqual([p[1]["q"] for p in support.TMDB.requests[n:]], ["isbn:9786500000054"])

    def test_detalhes(self):
        self.assertEqual(gb().details("gbRioLua01")["nome"], "Rio Lua")
        for vid, msg in (("x y", "não veio do Google Books"), ("gbNaoTem01", "não tem esse livro")):
            with self.assertRaises(L.BooksError) as e:
                gb().details(vid)
            self.assertIn(msg, str(e.exception))
        with mock.patch.dict(support.GB_VOLUMES, {"gbSemNome1": {"id": "gbSemNome1", "volumeInfo": {"title": " "}}}):
            with self.assertRaises(L.BooksError):
                gb().details("gbSemNome1")

    def test_erros_e_chave(self):
        support.TMDB.gb_failure = 429
        with self.assertRaises(L.BooksError) as e:
            gb().fetch("lua")
        self.assertIn("sem a chave, ele é dividido com todo mundo", str(e.exception))
        self.assertEqual(gb(support.GB_KEY).fetch("lua")[0]["gb"], "gbRioLua01", "com a chave da casa, a cota é dela")
        support.TMDB.gb_failure = 503
        with self.assertRaises(L.BooksError) as e:
            gb().fetch("lua")
        self.assertIn("(503)", str(e.exception))
        support.TMDB.gb_failure = 0
        with self.assertRaises(L.BooksError) as e:
            gb("AIzaUmaChaveQueNaoVale000000000").testar()
        self.assertIn("recusou a chave", str(e.exception))
        gb(support.GB_KEY).testar()
        with mock.patch("shared.key_domains.open_with_key", side_effect=http_error(429)), self.assertRaises(L.BooksError) as e:
            gb(support.GB_KEY).fetch("lua")
        self.assertEqual(str(e.exception), "O limite do Google Books acabou por hoje.")
        with self.assertRaises(L.BooksError) as e:
            L.GoogleBooks("", "http://127.0.0.1:1").fetch("lua")
        self.assertIn("Sem resposta do Google Books", str(e.exception))

    def test_capas(self):
        self.assertEqual(gb().image("gbRioLua01")[:2], b"\xff\xd8")
        self.assertIsNone(gb().image("gbCidadeSol"), "a imagem de «sem capa» do Google (PNG) fica de fora")
        self.assertIsNone(gb().image("../x"))
        self.assertEqual(gb().isbn_image("9786500000078")[:2], b"\xff\xd8")
        self.assertIsNone(gb().isbn_image("123"))
        ol = L.Books(S.OL_API, S.OL_IMG, interval=0)
        self.assertEqual(ol.image("isbn-9786500000047")[:2], b"\xff\xd8")
        self.assertIsNone(ol.image("isbn-9786500000078"))
        self.assertIsNone(ol.image("gb-gbRioLua01"))

    def test_the_address_and_the_version_of_now(self):
        """A versão do Google Books vem da api-versions; o endereço da BrasilAPI, da service-addresses."""
        opened = []

        def opens(req, timeout=0):
            opened.append(req.full_url.split("?")[0])
            raise OSError("sem rede")
        with mock.patch.dict(api_versions._now, google_books="v2"), mock.patch.object(S, "BRASILAPI", ""), mock.patch.object(catalogs.tables, "address", {"brasilapi": "https://nova.brasilapi.com.br/api"}.get), \
                mock.patch("urllib.request.urlopen", opens), mock.patch("shared.key_domains._opener", lambda _service: mock.Mock(open=opens)):
            with self.assertRaises(L.BooksError):
                L.GoogleBooks("k").testar()
            with self.assertRaises(L.BooksError):
                L.BrasilAPI(S.BRASILAPI or catalogs.tables.address("brasilapi")).isbn("9788545702870")
        self.assertEqual([url.rpartition("/")[0] for url in opened], ["https://www.googleapis.com/books/v2", "https://nova.brasilapi.com.br/api/isbn/v1"])

    def test_brasilapi(self):
        b = L.BrasilAPI(S.BRASILAPI)
        r = b.isbn("9786500000078")
        self.assertEqual((r["nome"], r["autores"], r["paginas"], r["ano"], r["generos"], r["editora"], r["capa"], r["isbn"]),
                         ("Jogo Coral", ["Ana Autora"], 128, 2022, ["Literatura"], "Editora Mar", "isbn-9786500000078", "9786500000078"))
        self.assertIsNone(b.isbn("9786500000092"))
        with mock.patch.dict(support.BRASILAPI_BOOKS, {"9786500000092": {"title": ""}}):
            self.assertIsNone(b.isbn("9786500000092"))
        support.TMDB.brasilapi_failure = 500
        with self.assertRaises(L.BooksError) as e:
            b.isbn("9786500000078")
        self.assertIn("BrasilAPI respondeu com erro (500)", str(e.exception))
        with self.assertRaises(L.BooksError) as e:
            L.BrasilAPI("http://127.0.0.1:1").isbn("9786500000078")
        self.assertIn("Sem resposta da BrasilAPI", str(e.exception))


class TestBooksBR(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        st, _r = ask_for(self.base, "POST", "/api/ajustes", {"tipos": {"livro": True}})
        self.assertEqual(st, 200)

    def search(self, q):
        st, r = ask_for(self.base, "GET", "/api/busca?tipo=livro&q=" + q)
        return st, r.get("resultados") if st == 200 else r["erro"]

    def add(self, **ref):
        return ask_for(self.base, "POST", "/api/titulo", dict({"acao": "adicionar", "tipo": "livro"}, **ref))

    def do_change(self, tid, fields):
        return ask_for(self.base, "POST", "/api/titulo", {"acao": "mudar", "id": tid, "campos": fields})

    def test_pelo_nome_google_e_a_open_library_de_reserva(self):
        st, rs = self.search("lua")
        self.assertEqual((st, [r.get("gb") for r in rs]), (200, ["gbRioLua01", "gbSunCity01"]))
        support.TMDB.gb_failure = 429
        st, rs = self.search("farol")
        self.assertEqual((st, [r.get("ol") for r in rs]), (200, [901, 903]), "sem o Google Books, a Open Library")
        self.assertIn("limite do Google Books", ask_for(self.base, "GET", "/api/estado")[1]["gb"]["erro"])
        n = len(support.TMDB.requests)
        self.assertEqual([r.get("ol") for r in self.search("torre")[1]], [902])
        self.assertEqual([p[0] for p in support.TMDB.requests[n:]], ["/ol/search.json"], "a cota acabou: meia hora sem pedir ao Google")

    def test_pelo_isbn(self):
        st, rs = self.search("978-65-00000-07-8")
        self.assertEqual((st, [(r["nome"], r["capa"], r["isbn"]) for r in rs]), (200, [("Jogo Coral", "isbn-9786500000078", "9786500000078")]))
        self.assertEqual(ask_for(self.base, "GET", "/api/img/ol_M/isbn-9786500000078.jpg")[0], 200, "a capa do ISBN, do Google")
        self.assertEqual([r["gb"] for r in self.search("9786500000054")[1]], ["gbCidadeSol"], "a BrasilAPI não conhece: o Google Books")
        self.assertEqual([r["ol"] for r in self.search("6500000013")[1]], [901], "nem o Google: a Open Library")
        self.assertEqual(self.search("9786500000092"), (502, "Nenhuma fonte conhece esse ISBN: procure pelo nome."))
        self.assertEqual(self.search("9786500000010"), (502, "Esse número não é um ISBN: confira os dígitos."))
        with mock.patch.dict(support.BRASILAPI_BOOKS, {"9786500000085": {"title": "Lua Sem Capa", "authors": ["Beto Escritor"]}}):
            self.assertEqual(self.search("9786500000085")[1][0]["capa"], "", "nenhuma fonte tem a capa: sem")
        support.TMDB.brasilapi_failure = 500
        self.assertEqual(self.search("9786500000054")[1][0]["gb"], "gbCidadeSol", "a BrasilAPI fora do ar: o Google Books")
        self.assertIn("BrasilAPI", self.search("9786500000092")[1])

    def test_adicionar_do_google_e_pelo_isbn_um_so(self):
        st, r = self.add(gb="gbRioLua01")
        t = r["titulo"]
        self.assertEqual((st, t["gb"], t["isbn"], t["editora"], t["capa_ol"], bool(t["capa"]), t["pagina"], t["paginas_mes"]),
                         (200, "gbRioLua01", "9786500000047", "Editora Sol", "gb-gbRioLua01", True, 0, {}))
        st, r = self.add(isbn="9786500000047")
        self.assertEqual((st, r["novo"], r["titulo"]["id"]), (200, False, t["id"]), "o mesmo livro pelo código de barras")
        self.assertEqual(self.search("lua")[1][0]["ja"], t["id"])
        st, r = self.add(isbn="9786500000078")
        self.assertEqual((st, r["titulo"]["nome"], r["titulo"]["gb"], bool(r["titulo"]["capa"])), (200, "Jogo Coral", "", True))
        self.assertEqual(self.add(gb="x")[0], 400)
        self.assertEqual(self.add(isbn="9786500000079"), (502, {"erro": "Esse número não é um ISBN: confira os dígitos."}))
        self.assertEqual(ask_for(self.base, "POST", "/api/titulo", {"acao": "adicionar", "tipo": "filme", "tmdb": "101"})[0], 400)
        # depois da busca, sem resposta do Google (a cota): vale o que a busca trouxe
        self.search("cidade")
        support.TMDB.gb_failure = 429
        S.DETAILS.clear()
        st, r = self.add(gb="gbCidadeSol")
        self.assertEqual((st, r["titulo"]["nome"]), (200, "Cidade Sol"))
        self.assertEqual(self.add(gb="gbNaoTem01")[0], 502, "sem busca antes, o erro do Google")
        support.TMDB.gb_failure = 0
        S.DETAILS.clear()
        st, r = ask_for(self.base, "POST", "/api/titulo", {"acao": "atualizar", "id": t["id"]})
        self.assertEqual((st, r["titulo"]["gb"]), (200, "gbRioLua01"))

    def test_chave_do_google_books(self):
        e = ask_for(self.base, "GET", "/api/estado")[1]
        self.assertEqual(e["gb"], {"chave": False, "fim": "", "erro": ""})
        self.assertEqual(ask_for(self.base, "POST", "/api/googlebooks", {"chave": "curta"})[0], 400)
        st, r = ask_for(self.base, "POST", "/api/googlebooks", {"chave": "AIzaUmaChaveQueNaoVale000000000"})
        self.assertEqual((st, "recusou" in r["erro"]), (502, True))
        st, r = ask_for(self.base, "POST", "/api/googlebooks", {"chave": " " + support.GB_KEY + " "})
        self.assertEqual((st, r["gb"]), (200, {"chave": True, "fim": "••••0001", "erro": "", "cota": {"usadas": 0, "limite": 1000, "restam": 1000, "padrao": 1000, "gratis": 1000}}))
        with open(S.SECRETS_PATH, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["google_books"], support.GB_KEY)
        if os.name != "nt":
            self.assertEqual(os.stat(S.SECRETS_PATH).st_mode & 0o777, 0o600)
        self.assertNotIn(support.GB_KEY, json.dumps(ask_for(self.base, "GET", "/api/estado")[1]), "a chave nunca vai para a tela")
        support.TMDB.gb_failure = 429
        self.assertEqual(self.search("lua")[1][0]["gb"], "gbRioLua01", "com a chave, a cota sem chave não importa")
        st, r = ask_for(self.base, "POST", "/api/googlebooks", {"chave": ""})
        self.assertEqual((st, r["gb"]["chave"]), (200, False))
        self.assertNotIn("google_books", json.loads(Path(S.SECRETS_PATH).read_text(encoding="utf-8")))

    def test_the_limit_of_the_day_and_the_tables_card(self):
        self.addCleanup(ask_for, self.base, "POST", "/api/googlebooks", {"chave": ""})
        self.addCleanup(ask_for, self.base, "POST", "/api/googlebooks", {"limite": None})
        ask_for(self.base, "POST", "/api/googlebooks", {"chave": support.GB_KEY})
        st, r = ask_for(self.base, "POST", "/api/googlebooks", {"limite": 1})
        self.assertEqual((st, r["gb"]["cota"]["limite"], r["gb"]["cota"]["proprio"], r["gb"]["chave"]), (200, 1, 1, True))
        self.assertEqual(self.search("lua")[1][0]["gb"], "gbRioLua01")
        asked = sum(p[0].startswith("/gb/") for p in support.TMDB.requests)
        self.search("lua%20do%20rio")
        self.assertEqual(sum(p[0].startswith("/gb/") for p in support.TMDB.requests), asked, "no limite, o Google não é perguntado")
        with self.assertRaisesRegex(S.L.BooksError, "Amanhã voltam"):
            S.gb_did(lambda: self.fail("não pergunta"))
        for wrong in (0, "10", True, 10**8):
            self.assertEqual(ask_for(self.base, "POST", "/api/googlebooks", {"limite": wrong})[0], 400)
        self.assertEqual(ask_for(self.base, "POST", "/api/googlebooks", {"limite": None})[1]["gb"]["cota"]["limite"], 1000)
        self.assertEqual(ask_for(self.base, "GET", "/api/dados")[1]["tables"][-2:-1],
                         [{"nome": "Limites do Google", "conferida": "", "fonte": "https://console.cloud.google.com/apis/api/books.googleapis.com/quotas"}])
        st, r = ask_for(self.base, "POST", "/api/tables/refresh", {})
        self.assertEqual((st, r["changed"], r["failed"]), (200, [], len(S.tables.TABLES.valid)), "sem internet, ficam as que vieram com o módulo")

    def test_lendo_e_as_paginas_lidas(self):
        t = self.add(gb="gbRioLua01")[1]["titulo"]
        st, r = self.do_change(t["id"], {"pagina": 60})
        self.assertEqual((st, r["titulo"]["pagina"], r["titulo"]["paginas_mes"]), (200, 60, {"2026-11": 60}))
        self.assertTrue(R.is_reading(r["titulo"]))
        self.assertEqual(self.do_change(t["id"], {"pagina": 241})[1]["erro"], "Esse livro tem 240 páginas. Se a sua edição tem mais, mude o total.")
        self.assertEqual(self.do_change(t["id"], {"pagina": "60"})[1]["erro"], "A página é um número.")
        self.assertEqual(self.do_change(t["id"], {"pagina": 50})[1]["titulo"]["paginas_mes"], {"2026-11": 50}, "voltar a página desconta")
        st, r = self.do_change(t["id"], {"situacao": "visto"})
        self.assertEqual((r["titulo"]["pagina"], r["titulo"]["paginas_mes"], r["titulo"]["situacao"]), (0, {"2026-11": 240}, "visto"))
        st, r = self.do_change(t["id"], {"pagina": 10})
        self.assertEqual((r["titulo"]["situacao"], r["titulo"]["pagina"]), ("quero", 10), "a página de um Lido: lendo de novo")
        st, r = self.do_change(t["id"], {"pagina": 0})
        self.assertFalse(R.is_reading(r["titulo"]))
        with self.assertRaises(R.RuleError) as e:
            R.do_change({"tipo": "filme", "situacao": "quero"}, {"pagina": 3}, None)
        self.assertEqual(str(e.exception), "Página só num livro.")

    def test_lido_sem_guardar_o_concluido_sai(self):
        t = self.add(gb="gbRioLua01")[1]["titulo"]
        self.do_change(t["id"], {"pagina": 30})
        ask_for(self.base, "POST", "/api/ajustes", {"historico": False})
        st, r = self.do_change(t["id"], {"situacao": "visto"})
        self.assertEqual((st, [x["id"] for x in r["concluidos"]]), (200, [t["id"]]))
        self.assertEqual(ask_for(self.base, "GET", "/api/estado")[1]["titulos"], [])

    def test_limpar_titulo(self):
        t = R.clean_title({"id": "t0000abcd", "tipo": "livro", "nome": "Rio Lua", "situacao": "quero", "gb": "gbRioLua01", "capa_ol": "isbn-9786500000047",
                             "pagina": 30, "paginas_mes": {"2026-11": 30, "ontem": 5, "2026-10": 0, "2026-09": "x"}, "editora": " Editora  Sol "})
        self.assertEqual((t["gb"], t["capa_ol"], t["pagina"], t["paginas_mes"], t["editora"]), ("gbRioLua01", "isbn-9786500000047", 30, {"2026-11": 30}, "Editora Sol"))
        t = R.clean_title({"id": "t0000abcd", "tipo": "livro", "nome": "Rio Lua", "situacao": "visto", "gb": "../x", "capa_ol": "http://x", "pagina": 30})
        self.assertEqual((t["gb"], t["capa_ol"], t["pagina"], t["paginas_mes"]), ("", "", 0, {}))
        self.assertEqual(R.page_txt({"pagina": 12}), "página 12")
        self.assertIsNone(R.ref_book(0))
        self.assertIsNone(R.ref_book("ol:12"))
        self.assertIsNone(R.of_source({"titulos": []}, "livro", None))

    def test_ferramentas(self):
        use = lambda name, a=None: S.use_tool({"nome": name, "argumentos": a or {}, "pessoa": {"nome": "ana"}})["texto"]  # noqa: E731
        self.assertEqual(use("lendo"), "Nenhum livro em leitura agora.")
        r = use("buscar_livro", {"nome": "lua"})
        self.assertIn("Rio Lua (2019) · Ana Autora · 240 páginas · Editora Sol · ISBN 9786500000047", r)
        self.assertIn("adicionar com tipo livro", r)
        self.assertIn("Adicionado", use("adicionar", {"nome": "9786500000078", "tipo": "livro"}))
        self.assertIn("Jogo Coral", use("buscar_livro", {"nome": "9786500000078"}))
        self.assertIn("já na lista", use("buscar_livro", {"nome": "9786500000078"}))
        self.assertIn("1 em Quero ler", use("lendo"))
        r = use("marcar", {"titulo": "jogo coral", "pagina": 32})
        self.assertIn("lendo · Ana Autora · página 32 de 128", r)
        self.assertIn("página 32 de 128 (25%)", use("lendo"))
        self.assertIn("Lendo: página 32 de 128.", use("ver", {"titulo": "jogo coral"}))
        self.assertIn("Editora: Editora Mar.", use("ver", {"titulo": "jogo coral"}))
        self.assertIn("Livros que a casa está lendo:", use("resumo"))
        self.assertIn("lendo, página 32 de 128", use("sugerir"))
        self.assertIn({"texto": "Jogo Coral", "detalhe": "lendo: página 32 de 128", "tipo": "livro"}, json.loads(use("agora"))["linhas"])
        self.assertIn("Páginas lidas por mês: ", use("graficos", {"tipo": "livro"}))
        with self.assertRaises(F.ToolError) as e:
            use("adicionar", {"nome": "Nada Disso Existe", "tipo": "livro"})
        self.assertIn("Google Books nem na BrasilAPI", str(e.exception))
        with self.assertRaises(F.ToolError):
            use("buscar_livro", {"nome": "9786500000092"})
        ask_for(self.base, "POST", "/api/ajustes", {"tipos": {"livro": False, "filme": True}})
        with self.assertRaises(F.ToolError):
            use("buscar_livro", {"nome": "lua"})
        self.assertEqual(F.books_text([]), "Nenhum livro com esse nome ou ISBN.")

    def test_graficos_contam_os_livros(self):
        t = self.add(gb="gbRioLua01")[1]["titulo"]
        self.do_change(t["id"], {"pagina": 120})
        r = S.report.data(S.read(), "tudo", "livro", [], date(2026, 11, 24), True, datetime(2026, 11, 24, 10))
        n = {x["k"]: x for x in r["numeros"]}
        self.assertEqual((n["andamento"]["nome"], n["andamento"]["valor"], n["andamento"]["sub"], n["quero"]["sub"]), ("Lendo", 1, "120 páginas lidas", "1 em andamento"))
        g = {x["k"]: x for x in r["graficos"]}
        self.assertEqual((g["paginas"]["total"], g["paginas"]["colunas"][-1]["n"]), (120, 120))
        self.assertEqual((r["itens"][0]["titulos"][0]["situacao"], r["itens"][0]["titulos"][0]["ep"]), ("Lendo", "p. 120/240"))
        ask_for(self.base, "POST", "/api/ajustes", {"tipos": {"serie": True}})
        r = S.report.data(S.read(), "tudo", "", [], date(2026, 11, 24), False, datetime(2026, 11, 24, 10))
        self.assertEqual({x["k"]: x for x in r["numeros"]}["andamento"]["valor"], 1, "sem tipo, o Em andamento conta o livro")
        r = S.report.data(S.read(), "tudo", "serie", [], date(2026, 11, 24), False, datetime(2026, 11, 24, 10))
        self.assertNotIn("paginas", [x["k"] for x in r["graficos"]])

    def test_o_laco_para_na_cota(self):
        self.add(gb="gbRioLua01")
        self.add(gb="gbSunCity01")
        d = S.read()
        for t in d["titulos"]:
            t["ol_em"] = "2026-01-01T00:00:00"
        S.save_titles(d)
        S.DETAILS.clear()
        S.SEEN_BOOKS.clear()
        support.TMDB.gb_failure = 429
        with mock.patch.object(S, "refresh_titles", wraps=S.refresh_titles) as at:
            S.one_lap(datetime(2026, 11, 24, 10))
        self.assertEqual(at.call_count, 1, "a cota acabou: o laço para nos livros")


if __name__ == "__main__":
    unittest.main()

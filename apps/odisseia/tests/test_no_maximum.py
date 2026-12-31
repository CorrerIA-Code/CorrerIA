"""Nada que a casa pôs, leu ou importou some por passar de um número: os títulos, as categorias, as pessoas, as sagas, a conversa, o histórico importado, a biblioteca das
lojas e a do Kindle. O que é limite de fora (o sensor do Home Assistant, o pedido do Xbox) é dito. Tudo inventado."""
import copy
import json
import time
import unittest
import unittest.mock as mock

from tests import support
from tests.support import ask_for

from ai import conversation as C  # noqa: E402
from ai import requests_odisseia as RQ  # noqa: E402
from data import store, tables  # noqa: E402
from integrations import game_stores as LJ  # noqa: E402
from integrations import gamerpower as G  # noqa: E402
from integrations import kindle as K  # noqa: E402
from integrations import sensors  # noqa: E402
from integrations import streaming_services as ST  # noqa: E402
from services import ratings, stores, title_rules as R, watch_history as W  # noqa: E402
from shared.live_tables import bundled  # noqa: E402


def title(i, **more):
    return {"id": f"t{i:08x}", "tipo": "filme", "tmdb": i + 1, "nome": f"Filme Inventado {i}", "situacao": "quero", "quem": [], "criado": "2026-01-01T00:00:00", "atualizado": "2026-01-01T00:00:00", **more}


class NoMaximum(unittest.TestCase):
    def setUp(self):
        support.clear()

    def test_uma_casa_grande_guarda_tudo(self):
        people = [f"person.p{i}" for i in range(30)]
        d = {"rev": 3, "titulos": [title(i, quem=people, notas="n" * 3_900, sinopse="s" * 3_900) for i in range(5_000)],
             "categorias": {"filme": [{"id": f"c{i:06x}", "nome": f"Categoria {i}", "cor": "azul"} for i in range(120)]},
             "ajustes": {"sai_para": people, "sagas_fora": [{"tipo": "filme", "id": i + 1, "nome": f"Saga {i}"} for i in range(500)], "servicos": {f"Serviço {i}": True for i in range(150)}}}
        start = time.time()
        clean = R.clear_data(d)
        self.assertLess(time.time() - start, 8, "abrir uma casa grande não pode demorar")
        t = clean["titulos"][-1]
        self.assertEqual((len(clean["titulos"]), len(t["quem"]), len(t["notas"]), len(t["sinopse"]), len(clean["categorias"]["filme"])), (5_000, 30, 3_900, 3_900, 120))
        a = clean["ajustes"]
        self.assertEqual((len(a["sai_para"]), len(a["sagas_fora"]), len(a["servicos"])), (30, 500, 150))
        series = R.clean_title({**title(1), "tipo": "serie", "temporadas": [{"n": n, "episodios": 5} for n in range(1, 91)], "cada": {p: {"temp": 1, "ep": 1} for p in people}})
        self.assertEqual((len(series["temporadas"]), len(series["cada"])), (90, 30))
        book = {"paginas_mes": {f"{y}-{m:02d}": 10 for y in range(2015, 2026) for m in range(1, 13)}}
        R.read_pages(book, 5, "2026-01")
        self.assertEqual(len(book["paginas_mes"]), 133, "as páginas de cada mês ficam todas")
        again = R.clean_title({**title(2), "tipo": "livro", **book})
        self.assertEqual(len(again["paginas_mes"]), 133, "também depois de gravar e abrir de novo")

    def test_a_conversa_inteira_fica_e_a_tela_abre_aos_poucos(self):
        base = support.Server.do_upload()
        store.DATABASE.write("conversa", {"mensagens": [{"papel": "eu", "texto": f"m{i}", "em": "2026-01-01T00:00:00"} for i in range(250)], "pendente": None})
        self.addCleanup(store.DATABASE.write, "conversa", {})
        got, upto, pages = [], "", []
        while upto != "?ate=0":
            r = ask_for(base, "GET", "/api/conversa" + upto)[1]
            got = [m["texto"] for m in r["mensagens"]] + got
            pages.append(len(r["mensagens"]))
            upto = f"?ate={r['antes']}"
        self.assertEqual((got, pages), ([f"m{i}" for i in range(250)], [60, 60, 60, 60, 10]))
        C.write_conversation(C.read_conversation())
        self.assertEqual(len(C.read_conversation()["mensagens"]), 250, "gravar de novo não corta")

    def test_a_mensagem_comprida_e_lida_ate_o_fim(self):
        names = [f"Filme Inventado {i}" for i in range(75)]
        with mock.patch.object(RQ, "needs_ai", lambda: None), mock.patch.object(RQ, "simulated", lambda *_: True), \
                mock.patch.object(C.search, "fetch", lambda name, kind: [{"tipo": "filme", "tmdb": int(name.split()[-1]) + 1, "nome": name}]), \
                mock.patch.object(C.tools, "best", lambda rs, *_: rs[0]):
            rest, found, asks = "\n".join(names), [], 0
            while rest:
                r = C.read_titles({"texto": rest})
                found += [x["nome"] for x in r["resultados"]]
                rest, asks = r.get("resto"), asks + 1
        self.assertEqual((found, asks), (names, 3), "30 linhas por pedido, e nenhum nome fica para trás")
        self.assertEqual(C.text_part("palavra " * 1_000)[0] + " " + C.text_part("palavra " * 1_000)[1], ("palavra " * 1_000).strip(), "uma linha enorme também")
        self.assertEqual(C.text_part("a" * 9_000), ("a" * 4_000, "a" * 5_000))
        with mock.patch.object(RQ, "needs_ai", lambda: None), self.assertRaisesRegex(ValueError, "até 4000 letras, e a sua tem 4001"):
            C.talk({"texto": "a" * 4_001}, "")

    def test_o_historico_importado_vem_inteiro(self):
        rows = W._loose("\n".join(f"Filme Inventado {i}, 01/02/2024" for i in range(70_000)))
        self.assertEqual(len(rows), 70_000)
        search = W.Search([{"serie": False, "nome": f"F{i}"} for i in range(4_000)], "outro", [], ["filme"], {}, None, None, None)
        self.assertEqual(len(search.items), 4_000)

    def test_a_nota_de_quem_saiu_da_lista_so_vai_embora_depois_de_um_ano(self):
        now = ratings._now()
        old, new = (now - ratings.FORGET * 2).isoformat(), now.isoformat()
        with mock.patch.object(stores, "_write_json") as write:
            ratings._save({"titles": {**{f"filme:{i}": {"at": new} for i in range(4_000)}, "filme:velho": {"at": old}}})
        self.assertEqual(len(write.call_args[0][1]["titles"]), 4_000)

    def test_o_sensor_leva_a_lista_inteira_e_diz_o_que_nao_coube(self):
        for how_many, all_of_them in ((300, True), (3_000, False)):
            d = store.read()
            d = {**d, "titulos": [R.clean_title(title(i)) for i in range(how_many)]}
            at = sensors.sensor_states(d)["sensor.odisseia_quero_ver"]["attributes"]
            with self.subTest(how_many):
                self.assertEqual(len(at["titulos"]) + at.get("mais", 0), how_many)
                self.assertEqual("mais" not in at, all_of_them)
                self.assertLessEqual(len(json.dumps(at, ensure_ascii=False, separators=(",", ":")).encode()), tables.limit("home_assistant", "atributos_bytes"))


class Libraries(unittest.TestCase):
    """As bibliotecas compridas: até a última página, e o que é pedido um por um segue na volta seguinte."""

    def test_o_xbox_pede_o_que_a_tabela_diz_e_as_horas_de_todos(self):
        asked, titles = [], [{"titleId": str(i), "name": f"Jogo {i}", "type": "Game", "titleHistory": {"lastTimePlayed": f"2026-01-01T{i // 60:02d}:{i % 60:02d}:00Z"}} for i in range(250)]

        def ask(shop, method, url, hdr, body=None, session_at=None):
            asked.append(url if method == "GET" else [int(s["titleid"]) for s in body["stats"]])
            return {"titles": titles} if method == "GET" else {"statlistscollection": [{"stats": [{"titleid": s["titleid"], "value": 60} for s in body["stats"]]}]}
        with mock.patch.object(LJ, "ask_for", ask), mock.patch.object(LJ, "xbox_xsts", lambda a: ("u", "x", "1", "Ana")):
            cache, waiting = {}, []
            for _ in range(4):
                games, _, _, cache = LJ._xbox_read({}, cache, "a")
                waiting.append(cache["faltam"])
        self.assertIn("maxItems=1000", asked[0])
        self.assertEqual((waiting, [len(x) for x in asked if isinstance(x, list)], sum(1 for g in games if g["min"])), ([150, 50, 0, 0], [100, 100, 50], 250), "sem ninguém novo, nada é pedido de novo")
        self.assertEqual(cache["so"], 0)
        limited = copy.deepcopy(bundled("service-limits"))
        limited["xbox"]["jogos_por_pedido"] = 250
        with mock.patch.object(LJ, "ask_for", ask), mock.patch.object(LJ, "xbox_xsts", lambda a: ("u", "x", "1", "Ana")), mock.patch.object(tables.TABLES, "data", lambda name: limited):
            self.assertEqual(LJ._xbox_read({}, cache, "a")[3]["so"], 250, "o Xbox deu tudo o que dá: a tela diz")

    def test_a_epic_vai_ate_a_ultima_pagina(self):
        def ask(shop, method, url, hdr, *a, **k):
            if "/items?" in url and "library" in url:
                n = int(url.split("cursor=")[1]) if "cursor=" in url else 0
                return {"records": [{"catalogItemId": f"c{n}-{i}", "namespace": "n", "appName": "a"} for i in range(100)], "responseMetadata": {"nextCursor": str(n + 1) if n < 59 else None}}
            if "/playtime/" in url:
                return []
            cid = url.split("id=")[1].split("&")[0]
            return {cid: {"title": f"Jogo {cid}", "categories": []}}
        with mock.patch.object(LJ, "ask_for", ask):
            games, _, _, cache = LJ._epic_read({"conta_id": "1", "acesso": "a"}, {})
            self.assertEqual((len(games), cache["faltam"]), (LJ.TITLES_PER_TIME, 6_000 - LJ.TITLES_PER_TIME), "6.000 jogos: antes, parava em 4.000")
            games, _, _, cache = LJ._epic_read({"conta_id": "1", "acesso": "a"}, {"titulos": {f"c{n}-{i}": "Jogo" for n in range(60) for i in range(100)}})
            self.assertEqual((len(games), cache["faltam"]), (6_000, 0))

    def test_o_kindle_acha_um_livro_no_fim_da_biblioteca(self):
        library = [{"asin": f"B0{i:08d}", "title": f"Livro Inventado {i}", "authors": ["Souza, Clara"], "percentageRead": 0} for i in range(170)]
        asked, positions = [], []

        def site(s, path, token=""):
            if "/kindle-library/" in path:
                n = int(path.split("paginationToken=")[1]) if "paginationToken=" in path else 0
                asked.append(n)
                return 200, json.dumps({"itemsList": library[n:n + 50], **({"paginationToken": str(n + 50)} if n + 50 < len(library) else {})})
            return 200, '<script>var deviceToken = {"deviceName":"x","deviceSessionToken":"t"};</script>'

        def position(s, asin, token, sizes):
            positions.append(asin)
            return {"pct": 40.0, "em": "2026-01-01T00:00:00+00:00"}
        wanted = {library[3]["asin"], library[165]["asin"]}
        with mock.patch.object(K, "_site", site), mock.patch.object(K, "_position", position), mock.patch.object(K, "_with_cookies", lambda s, now: s):
            s = {"cookies_em": 0}
            for now, pages, places in ((1e6, [0, 50, 100, 150], 2), (1e6 + 3600, [0], 1), (1e6 + 90_000, [0, 50, 100, 150], 1)):
                asked.clear(), positions.clear()
                books, s = K.read(s, lambda b: b["asin"] in wanted, now=now)
                with self.subTest(now=now):
                    self.assertEqual({b["asin"]: b["pct"] for b in books if b["asin"] in wanted}, dict.fromkeys(wanted, 40.0), "os dois, em toda leitura")
                    self.assertEqual((asked, len(positions)), (pages, places))


class TableChecks(unittest.TestCase):
    def test_uma_loja_nova_dos_jogos_gratis_entra_pela_tabela(self):
        data = copy.deepcopy(bundled(G.TABLE))
        self.addCleanup(G.use_table, bundled(G.TABLE))
        self.assertEqual(G.chosen_stores(["steam", "Loja da Lua"]), ["steam", "Loja da Lua"], "fora da tabela, com o nome que veio")
        data["lojas"].insert(1, {"id": "lua", "nome": "Loja da Lua", "busca": "loja da lua"})
        G.check_table(data)
        G.use_table(data)
        self.assertEqual((G.chosen_stores(["steam", "Loja da Lua"]), G.store_name("lua")), (["steam", "lua"], "Loja da Lua"), "quem já tinha marcado continua com ela")
        for wrong in (lambda d: d.pop("nao_lojas"), lambda d: d["lojas"].append({"id": "steam", "nome": "Outra", "busca": "outra"}), lambda d: d["lojas"].append({"id": "x y", "nome": "Outra", "busca": "outra"}),
                      lambda d: d["lojas"].append({"id": "outra", "nome": "<b>", "busca": "outra"}), lambda d: d["lojas"].append({"id": "outra", "nome": "Outra", "busca": "steam"}), lambda d: d.update(lojas=[])):
            bad = copy.deepcopy(data)
            wrong(bad)
            with self.subTest(str(bad)[-90:]), self.assertRaises(ValueError):
                G.check_table(bad)

    def test_de_onde_o_importar_le(self):
        data = copy.deepcopy(bundled(ST.TABLE))
        self.addCleanup(ST.use_table, bundled(ST.TABLE))
        self.assertEqual([h["id"] for h in ST.histories()] + ["outro"], list(W.SOURCES))
        data["historicos"][3].update(nome="HBO", site="https://assista.hbomax.com/minha-lista")
        data["historicos"].append({"id": "novo", "nome": "Serviço Novo", "de": "do", "site": "https://novo.exemplo.com/"})
        ST.check_table(data)
        ST.use_table(data)
        self.assertEqual([(h["nome"], h["site"]) for h in ST.histories()][3:], [("HBO", "https://assista.hbomax.com/minha-lista"), ("Globoplay", "https://globoplay.globo.com/"), ("Apple TV", "https://tv.apple.com/")], "o que este módulo não sabe ler fica de fora")
        for wrong in (lambda h: h[2].update(site="https://disneyplus.com.exemplo.net/"), lambda h: h[2].update(site="http://www.disneyplus.com/"), lambda h: h.pop(0), lambda h: h[0].update(de="de"), lambda h: h[0].update(nome="<i>")):
            bad = copy.deepcopy(bundled(ST.TABLE))
            wrong(bad["historicos"])
            with self.subTest(str(bad["historicos"])[:120]), self.assertRaises(ValueError):
                ST.check_table(bad)
        del data["historicos"]
        ST.check_table(data)
        ST.use_table(data)
        self.assertEqual(len(ST.histories()), 6, "a tabela de antes não tem: vale a que veio com o módulo")

    def test_quantos_pedir_por_pagina_vem_da_tabela(self):
        from integrations import igdb
        smaller = copy.deepcopy(bundled("service-limits"))
        smaller["por_pagina"].update(igdb=40, playstation_jogos=20, playstation_compras=10)
        games, asked = {i: {"id": i, "name": f"Jogo {i}"} for i in range(1, 101)}, []

        def igdb_answers(_self, route, query):
            asked.append(query)
            if "offset" in query:
                size, at = int(query.split("limit ")[1].split(";")[0]), int(query.split("offset ")[1].split(";")[0])
                return list(games.values())[at:at + size]
            if route == "collections":
                return [{"id": 9, "name": "Rio Lua"}]
            return [games[int(i)] for i in query.split("(")[1].split(")")[0].split(",")]
        source = igdb.IGDB.__new__(igdb.IGDB)
        igdb.use_limits(smaller)
        self.addCleanup(igdb.use_limits, bundled("service-limits"))
        with mock.patch.object(tables.TABLES, "data", lambda name: smaller), mock.patch.object(igdb.IGDB, "_ask_for", igdb_answers), mock.patch.object(igdb, "valid", lambda *a: True), \
                mock.patch.object(igdb, "summary", lambda x: {"data": "", "capa": "", "nome": x["name"]}):
            self.assertEqual([x["id"] for x in source.by_ids(range(1, 101))], list(range(1, 101)))
            self.assertEqual(len(asked), 3, "de 40 em 40")
            self.assertEqual(len(source.collection(9)["itens"]), 100, "a coleção inteira")

            def psn(access, url, *a, **k):
                asked.append(url)
                at = int(url.split("offset=")[1])
                return {"titles": [{"n": i} for i in range(at, min(50, at + 20))], "totalItemCount": 50}
            with mock.patch.object(LJ, "_psn_request", psn):
                self.assertEqual(len(LJ._psn_pages("a", "x?", "titles")), 50)
            self.assertIn("limit=20&offset=40", asked[-1])
        for change in (lambda d: d.pop("por_pagina"), lambda d: d["por_pagina"].update(igdb=0), lambda d: d["por_pagina"].update(playstation_jogos="100"), lambda d: d["por_pagina"].pop("ea")):
            data = copy.deepcopy(bundled("service-limits"))
            change(data)
            with self.subTest(data.get("por_pagina")), self.assertRaises(ValueError):
                tables.check_limits(data)

    def test_os_limites_do_xbox(self):
        for change in (lambda d: d.pop("xbox"), lambda d: d["xbox"].update(jogos_por_pedido=0), lambda d: d["xbox"].update(horas_por_pedido="100"), lambda d: d["xbox"].update(jogos_por_pedido=True)):
            data = copy.deepcopy(bundled("service-limits"))
            tables.check_limits(data)
            change(data)
            with self.subTest(data.get("xbox")), self.assertRaises(ValueError):
                tables.check_limits(data)


if __name__ == "__main__":
    unittest.main()

"""OdisseIA: o arquivo da Netflix, o do Prime Video (o da Amazon e o do exportador da comunidade) e uma lista qualquer viram títulos; a procura no
TMDB de mentira; o que entra, o que só ganha o dia e o Desfazer. Tudo inventado (Ana e Beto); o hoje é 24/11/2026."""
import base64
import datetime
import io
import json
import os
import threading
import time
import unittest
import zipfile
import unittest.mock as mock

from tests import support, test_leaving_soon as SAEM
from tests.support import S

from services import watch_history as AS
from reports import report_odisseia as report
from integrations import tmdb as T

TODAY, ANA, BETO = support.TODAY[:10], "person.ana", "person.beto"
DAY = datetime.date.fromisoformat(TODAY)
tit = SAEM.tit
EXPORTER = ('"Date Watched","Type","Title","Episode Title","Global Title Identifier","Episode Global Title Identifier","Path","Episode Path","Image URL"\n'
              '"2025-09-28 02:00:24.173","Series","Mar de Estrelas - Season 1","Episode 1: ""A PARTIDA""","amzn1.dv.gti.1","amzn1.dv.gti.2","/detail/1","/detail/2","https://x/y.jpg"\n'
              '"1758024000000","Movie","A Grande Viagem","","amzn1.dv.gti.3","","/detail/3","","https://x/z.jpg"\n')


def read(text, order=None):
    return AS.read(text if isinstance(text, bytes) else text.encode("utf-8"), order, DAY)


def short(text, order=None):
    """[(nome, série?, dia, {temporada: [episódios]})]"""
    return [(t["nome"], t["serie"], t["dia"], {n: list(e) for n, e in t["temps"].items()}) for t in read(text, order)["itens"]]


def zipper(**file_list):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for name, datum in file_list.items():
            z.writestr(name.replace("__", "/").replace("_", "."), datum)
    return b.getvalue()


class Files(unittest.TestCase):
    def test_netflix(self):
        en = '﻿Title,Date\n"Mar de Estrelas: Temporada 2: O Farol","25/12/2024"\n"Mar de Estrelas: Temporada 1: A Partida","03/02/2024"\nA Grande Viagem,01/02/2023\n"Rio Lua: Volume 2",01/02/2023\n"Vale Cinza: Minissérie: Episódio 3",01/01/2023\n'
        self.assertEqual(short(en), [
            ("Mar de Estrelas", True, "2024-12-25", {2: ["ofarol"], 1: ["apartida"]}), ("A Grande Viagem", None, "2023-02-01", {}),
            ("Rio Lua: Volume 2", None, "2023-02-01", {}), ("Vale Cinza", True, "2023-01-01", {1: [3]})], "o Volume 2 de um filme não é temporada")
        pt = "Título;Data\r\nTorre: Torre 2: Capítulo dois;25/03/24\r\nTorre: Torre 2: Capítulo um;11/03/24\r\nTorre: Torre: O começo;01/03/24\r\n"
        self.assertEqual(short(pt), [("Torre", True, "2024-03-25", {2: [2, 1], 1: ["ocomeco"]})], "a série que não diz a palavra temporada")
        self.assertEqual([x[2] for x in short(en.encode("utf-16"))], [x[2] for x in short(en)])
        self.assertEqual(short("Título;Data\nRio Lúa;13/02/2024\n".encode("cp1252"))[0][0], "Rio Lúa")

    def test_a_ordem_do_dia_e_do_mes(self):
        day = lambda t, o=None: read("Title,Date\n" + t, o)  # noqa: E731
        self.assertEqual([t["dia"] for t in day("Rio Lua,3/12/24\nTorre,12/31/23\n")["itens"]], ["2024-03-12", "2023-12-31"], "um 31 decide o arquivo inteiro")
        self.assertEqual([t["dia"] for t in day("Rio Lua,03/12/2026\nTorre,02/05/2023\n")["itens"]], ["2026-03-12", "2023-02-05"], "ninguém viu nada em dezembro que vem")
        r = day("Torre,05/05/23\nRio Lua,3/4/24\n")
        self.assertEqual(r, {"pergunta": {"texto": "3/4/24", "nome": "Rio Lua", "dma": "2024-04-03", "mda": "2024-03-04"}})
        self.assertEqual(day("Rio Lua,3/4/24\n", "dma")["itens"][0]["dia"], "2024-04-03")
        self.assertEqual(day("Rio Lua,3/4/24\n", "mda")["itens"][0]["dia"], "2024-03-04")
        self.assertEqual([t["dia"] for t in day("Torre,05/05/23\n")["itens"]], ["2023-05-05"], "5/5 dá no mesmo: não pergunta")
        self.assertEqual([t["dia"] for t in day("Torre,31/02/2024\nRio Lua,45/45/2024\nMar,01/01/1901\n")["itens"]], [None] * 3, "o dia que não existe fica sem data")

    def test_prime_do_exportador(self):
        self.assertEqual(short(EXPORTER), [("Mar de Estrelas", True, "2025-09-28", {1: [1]}), ("A Grande Viagem", False, "2025-09-16", {})])
        js = json.dumps([{"dateWatched": 1759024824173, "type": "Series", "title": "Mar de Estrelas - Temporada 2", "episodeTitle": "Episódio 4: Terra à Vista", "id": "a", "path": "/x"},
                         {"dateWatched": "2025-09-16 10:00:00.000", "type": "Movie", "title": "A Grande Viagem", "episodeTitle": "", "id": "b", "path": "/y"}])
        self.assertEqual([(x[0], x[1], x[3]) for x in short(js)], [("Mar de Estrelas", True, {2: [4]}), ("A Grande Viagem", False, {})])
        swapped = '"Quando","Que","Coisa","Pedaço"\n"2025-09-28 12:00:24.173","Series","Mar de Estrelas - Season 1","Episode 1: A"\n"2025-09-28 13:00:24.173","Series","Mar de Estrelas - Season 1","Episode 2: B"\n"2025-09-27 12:00:24.173","Movie","Rio Lua",""\n'
        self.assertEqual([(x[0], x[2], x[3]) for x in short(swapped)], [("Mar de Estrelas", "2025-09-28", {1: [1, 2]}), ("Rio Lua", "2025-09-27", {})], "as colunas com outros nomes, pelo que há dentro")

    def test_prime_da_amazon(self):
        inside = "Title,Playback Start Datetime (UTC),Seconds Viewed\nMar de Estrelas - Season 1,2025-05-02T15:10:00Z,1200\nRio Lua (Legendado),2025-05-03 15:10:00,1200\n"
        z = zipper(**{"Digital_PrimeVideo_ViewingHistory__Digital_PrimeVideo_ViewingHistory_csv": inside, "Outra_csv": "Title,Date\nNada disso,01/01/2020\n", "leia_txt": "oi"})
        self.assertEqual(short(z), [("Rio Lua", None, "2025-05-03", {}), ("Mar de Estrelas", True, "2025-05-02", {1: []})])
        self.assertEqual(short(zipper(historia_json=json.dumps({"dados": {"itens": [{"title": "Rio Lua", "date": "2024-05-03"}]}}))), [("Rio Lua", None, "2024-05-03", {})])

    def test_zip_ruim_nao_abre(self):
        for datum, sentence in ((b"PK\x03\x04quebrado", "danificado"), (zipper(foto_jpg="x"), "Não achei títulos"), (b"\x00\x01\x02foto", "Não achei títulos"), (b"<!DOCTYPE html><p>oi", "Não achei títulos"), (b"", "Não achei títulos")):
            with self.assertRaisesRegex(ValueError, sentence):
                read(datum)
        with mock.patch.object(AS, "MAX_FILE", 1000), self.assertRaisesRegex(ValueError, "grande demais"):
            read(zipper(bomba_csv="Title,Date\n" + "0" * 5000))
        with mock.patch.object(AS, "MAX_OPEN", 1500), self.assertRaisesRegex(ValueError, "grande demais"):
            read(zipper(a_csv="Title\n" + "a" * 900, b_csv="Title\n" + "b" * 900))
        z = bytearray(zipper(a_csv="Title\nRio Lua\n"))
        for brand, where in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):  # a senha
            z[z.index(brand) + where] |= 1
        with self.assertRaisesRegex(ValueError, "computador"):
            read(bytes(z))

    def test_uma_lista_colada(self):
        self.assertEqual(short("Rio Lua - 12/03/2024\n13/03/2024 Vale Cinza T1E5\nMar Alto\nO Rei, a Lua e o Sol\nBreaking Mar 2x03\n25 de dezembro de 2023 - Torre\nmarch 5, 2023: Farol\n", "dma"), [
            ("Vale Cinza", True, "2024-03-13", {1: [5]}), ("Rio Lua", None, "2024-03-12", {}), ("Torre", None, "2023-12-25", {}), ("Farol", None, "2023-03-05", {}),
            ("Mar Alto", None, None, {}), ("O Rei, a Lua e o Sol", None, None, {}), ("Breaking Mar", True, None, {2: [3]})])
        page = "25 de dezembro de 2025\nVale Cinza - Temporada 2\nEpisódios assistidos\nEpisódio 8: O Fim\nEpisódio 7: Quase\nExcluir episódios do histórico de exibição\nDecember 24, 2025\nRio Lua\nDelete movie from watch history\n"
        self.assertEqual(short(page), [("Vale Cinza", True, "2025-12-25", {2: [8, 7]}), ("Rio Lua", None, "2025-12-24", {})], "a página do Prime Video, copiada")
        self.assertEqual([x[0] for x in short("Título\nRio Lua\nTorre\n")], ["Rio Lua", "Torre"])
        self.assertEqual([(x[0], x[1], x[3]) for x in short("Open Season 2\nVale Cinza temporada 2\nTorre - Season 3\n")], [("Open Season 2", None, {}), ("Vale Cinza", True, {2: []}), ("Torre", True, {3: []})], "o filme com Season no nome")
        self.assertEqual(short('"O Rei, a Lua",12/03/2024\nTorre,13/03/2024\n')[1][0], "O Rei, a Lua")
        a = read("Duna Azul (2021)\nDuna Azul (1984)\n")["itens"]
        self.assertEqual([(t["nome"], t["ano"]) for t in a], [("Duna Azul", 2021), ("Duna Azul", 1984)], "o ano separa os dois filmes de mesmo nome")

    def test_planilhas_de_outros_lugares(self):
        self.assertEqual(short("tv_show_name,episode_season_number,episode_number,created_at\nVale Cinza,1,4,2024-05-02 10:00:00\n"), [("Vale Cinza", True, "2024-05-02", {1: [4]})])
        self.assertEqual([(t["nome"], t["ano"], t["dia"]) for t in read("Date,Name,Year,URI\n2024-05-02,Rio Lua,2021,https://x\n")["itens"]], [("Rio Lua", 2021, "2024-05-02")])
        self.assertEqual(short("Série,Título,Temporada,Data\nVale Cinza,O Farol,Temporada dois,02/05/2024\n", "dma"), [("Vale Cinza", True, "2024-05-02", {2: ["ofarol"]})])
        with self.assertRaisesRegex(ValueError, "um perfil só"):
            read("Profile Name,Title,Date\nAna,Rio Lua,02/05/2024\nBeto,Torre,02/05/2024\n")

    def test_um_arquivo_enorme_e_rapido(self):
        g = "Title,Date\n" + "".join(f'"Série {i % 300}: Temporada {i % 5 + 1}: Episódio {i % 23}","{i % 28 + 1:02d}/{i % 12 + 1:02d}/2023"\n' for i in range(20000))
        before = time.process_time()
        self.assertEqual(len(read(g)["itens"]), 300)
        self.assertLess(time.process_time() - before, 20)


def found(n, name, year=2020, vote_list=10, kind="filme", original=""):
    return {"tmdb": n, "tipo": kind, "nome": name, "original": original or name, "ano": year, "capa": "", "votos": vote_list}


class Choose(unittest.TestCase):
    def test_so_o_nome_igual_e_certo(self):
        t = {"nome": "Rio Lua", "serie": None, "dia": "2022-01-01", "ano": None, "temps": {}}
        one, two, new_item = found(1, "Rio Lua"), found(2, "Rio Lua", 2001, 9), found(3, "Rio Lua", 2025)
        self.assertEqual(AS.choose(t, [one, new_item]), (one, [one]), "o de 2025 não existia quando a casa viu")
        self.assertEqual(AS.choose(t, [one, two]), (None, [one, two]))
        famous = found(4, "Lua", 2010, 5000, original="Rio Lua")
        self.assertEqual(AS.choose(t, [one, famous]), (famous, [famous, one]), "um muito mais conhecido, pelo nome original")
        self.assertEqual(AS.choose(t, [found(5, "Rio Lua 2")])[0], None)
        self.assertEqual(AS.choose(t, [one], first=False), (None, [one]), "a segunda tentativa é sempre para conferir")
        self.assertEqual(AS.choose(dict(t, ano=2001), [one, two]), (two, [two]))
        series = found(6, "Rio Lua", kind="serie")
        self.assertEqual(AS.choose(t, [series, one])[0], None)
        self.assertEqual(AS.choose(t, [series, one], prev_movie=True)[0], one, "na Netflix, sem a temporada é um filme")

    def test_onde_parou(self):
        det = {"temporadas": [{"n": 1, "episodios": 3}, {"n": 2, "episodios": 4}], "ultimo": {"temp": 2, "ep": 2}}
        p = lambda temps, names=None: AS.where_stopped({"temps": temps}, det, names)  # noqa: E731
        e = lambda *ks: {k: (f"Episódio {k}" if isinstance(k, int) else k, None) for k in ks}  # noqa: E731
        self.assertEqual(p({}), (2, 2, True), "o nome da série e mais nada: a série inteira")
        self.assertEqual(p({1: e(1, 2, 3), 2: e(1, 2)}), (2, 2, True))
        self.assertEqual(p({1: e(2)}), (1, 2, False))
        self.assertEqual(p({1: e("apartida", "osinal")}, {"osinal": 3}), (1, 3, False), "pelo nome do episódio")
        self.assertEqual(p({1: e("a", "b")}), (1, 2, False), "sem achar o nome, pela conta")
        self.assertEqual(p({5: e("a"), 1: e("b", "c", "d")}), (2, 1, False), "a temporada que o TMDB não tem: pela conta dos episódios")
        self.assertEqual(AS.where_stopped({"temps": {}}, {"temporadas": []}), (0, 0, True))
        self.assertEqual(AS.season_to_read({"temps": {1: e("a")}}, det), 1)
        self.assertIsNone(AS.season_to_read({"temps": {1: e(1)}}, det), "o número já veio no nome")


class Base(SAEM.Base):
    def setUp(self):
        super().setUp()
        S.SEARCH["p"] = None
        S.forget_import()
        self.addCleanup(S.SEARCH.update, p=None)
        self.addCleanup(S.forget_import)

    def action(self, action, **fields):
        return self.ask_for("POST", "/api/assistidos", dict(fields, acao=action))

    def wait(self, *states):
        for _ in range(400):
            r = self.ask_for("GET", "/api/assistidos")[1]
            if (r["procura"] or {}).get("estado") in states:
                return r
            time.sleep(.025)
        self.fail(f"não chegou em {states}: {r}")
        return None

    def read(self, text, source="netflix", **fields):
        st, r = self.action("ler", fonte=source, arquivo=base64.b64encode(text if isinstance(text, bytes) else text.encode()).decode(), **fields)
        self.assertEqual(st, 200, r)
        return self.wait("pronto", "parado")["procura"]

    def write(self, choices=None, **fields):
        r = self.action("gravar", id=S.SEARCH["p"].id, escolhas=choices or {}, **fields)
        self.assertEqual(r[0], 200, r)
        r = self.wait(None, "pronto", "parado")
        for t in threading.enumerate():  # as capas
            if t.name.endswith("(write_search)"):
                t.join(20)
        return r

    def group(self, g, src=0):
        return self.ask_for("GET", f"/api/assistidos?grupo={g}&de={src}")[1]

    def name(self, n):
        return next(t for t in S.read()["titulos"] if t["nome"] == n)


HISTORY = ('Title,Date\n"Mar de Estrelas: Temporada 1: À Deriva",21/11/2026\n"Mar de Estrelas: Temporada 1: A Partida",20/11/2026\nA Grande Viagem,25/12/2024\nThe Long Trip 2,24/12/2024\n'
             '"Casa no Morro: Temporada 1: Episódio 2",13/01/2024\n"Casa no Morro: Temporada 1: Episódio 1",12/01/2024\nFarol,11/01/2024\nTítulo que Ninguém Conhece,10/01/2024\n')


class Import(Base):
    def test_do_arquivo_a_lista_e_o_desfazer(self):
        self.home()
        p = self.read(HISTORY)
        self.assertEqual({k: p[k] for k in ("estado", "total", "feitos", "certo", "duvida", "nada", "iguais")}, {"estado": "pronto", "total": 6, "feitos": 6, "certo": 4, "duvida": 1, "nada": 1, "iguais": 0})
        correct = {x["nome"]: x for x in self.group("certo")["itens"]}
        self.assertEqual([(correct["Mar de Estrelas"][k]) for k in ("parou", "muda", "eps", "dia")], [[1, 2, False], "novo", 2, "2026-11-21"], "o número do episódio, pelo nome")
        self.assertEqual(correct["Casa no Morro"]["parou"], [1, 2, True])
        self.assertEqual(correct["The Long Trip 2"]["ops"][0]["nome"], "A Grande Viagem 2", "pelo nome original")
        doubt = self.group("duvida")["itens"][0]
        self.assertEqual((doubt["nome"], [o["nome"] for o in doubt["ops"]]), ("Farol", ["Farol Distante"]))
        self.assertEqual([x["nome"] for x in self.group("nada")["itens"]], ["Título que Ninguém Conhece"])
        self.assertEqual(S.read()["titulos"], [], "nada entra antes de a pessoa conferir")

        r = self.write({str(doubt["k"]): 0, str(correct["The Long Trip 2"]["k"]): -1})
        self.assertIsNone(r["procura"])
        self.assertEqual({k: r["ultima"][k] for k in ("em", "fonte", "novos", "mudados")}, {"em": support.TODAY, "fonte": "netflix", "novos": 4, "mudados": 0})
        v = self.name("A Grande Viagem")
        self.assertEqual((v["situacao"], v["visto_em"], v["criado"][:10], v["idade"]), ("visto", "2024-12-25", "2024-12-25", "12"))
        m = self.name("Mar de Estrelas")
        self.assertEqual((m["situacao"], m["temp"], m["ep"], m["criado"][:10], m["atualizado"][:10]), ("quero", 1, 2, "2026-11-20", "2026-11-21"), "pela metade: Continuar vendo")
        c = self.name("Casa no Morro")
        self.assertEqual((c["situacao"], c["visto_em"], c["temp"], c["ep"]), ("visto", "2024-01-13", 1, 2))
        self.assertEqual(self.name("Farol Distante")["visto_em"], "2024-01-11")
        self.assertTrue(os.path.exists(S.cover_path(v["capa"])), "a capa chegou")
        self.assertFalse(S.needs_refresh(m, S.datetime.fromisoformat(support.TODAY)), "os detalhes são de agora: o laço não pede tudo outra vez")
        days = S.progress_read()["dias"]
        self.assertEqual({d: v for d, v in days.items() if d >= "2026"}, {"2026-11-21": {"ep": {m["id"]: 1}}, "2026-11-20": {"ep": {m["id"]: 1}}}, "cada episódio no dia dele, e nada em hoje")
        self.assertEqual(days["2024-01-13"], {"ep": {c["id"]: 1}}, "os de anos atrás também ficam")
        self.assertEqual(S.versions()[0]["motivo"], "antes de importar o que já vi")

        st, d = self.action("desfazer", id=r["ultima"]["id"])
        self.assertEqual((st, d["sairam"], d["ultima"], S.read()["titulos"]), (200, 4, None, []))
        self.assertEqual({k: v for k, v in S.progress_read()["dias"].items() if v.get("ep")}, {})
        self.assertEqual(self.action("desfazer", id=r["ultima"]["id"])[0], 400, "uma vez só")

    def test_o_que_ja_esta_na_lista(self):
        note = {"notas": "A Carla indicou", "categoria": ""}
        self.home(tit(1, "filme", "A Grande Viagem", tmdb=101, situacao="visto", visto_em=None, **note),
                  tit(2, "filme", "A Grande Viagem 2", tmdb=105, situacao="quero", criado="2026-10-01T10:00:00", **note),
                  tit(3, "filme", "Farol Distante", tmdb=103, situacao="visto", visto_em="2023-01-01"),
                  tit(4, "serie", "Mar de Estrelas", tmdb=202, situacao="quero", temp=1, ep=1, temporadas=[{"n": 1, "episodios": 3}, {"n": 2, "episodios": 4}], ultimo={"temp": 2, "ep": 2, "data": "2026-11-20"}))
        p = self.read(HISTORY + "Farol Distante,02/02/2024\n")
        self.assertEqual((p["iguais"], p["certo"]), (2, 3), "o visto com o dia e o que voltou para o Quero ver depois ficam como estão")
        self.assertEqual({x["nome"]: x["muda"] for x in self.group("certo")["itens"]}, {"A Grande Viagem": "dia", "Mar de Estrelas": "ep", "Casa no Morro": "novo"})
        r = self.write()["ultima"]
        self.assertEqual((r["novos"], r["mudados"]), (1, 2))
        v = self.name("A Grande Viagem")
        self.assertEqual((v["visto_em"], v["notas"]), ("2024-12-25", "A Carla indicou"))
        self.assertEqual(self.name("A Grande Viagem 2")["situacao"], "quero")
        m = self.name("Mar de Estrelas")
        self.assertEqual((m["temp"], m["ep"]), (1, 2))
        self.assertEqual(S.progress_read()["dias"]["2026-11-21"]["ep"], {m["id"]: 1}, "só o episódio que ainda não estava marcado")
        self.assertNotIn("2026-11-20", S.progress_read()["dias"])
        # a casa mexe na série depois: o Desfazer deixa como ela deixou
        self.ask_for("POST", "/api/titulo", {"acao": "mudar", "id": m["id"], "campos": {"temp": 1, "ep": 3}})
        d = self.action("desfazer", id=r["id"])[1]
        self.assertEqual((d["sairam"], d["voltaram"], d["ficaram"]), (1, 1, 1))
        self.assertIsNone(self.name("A Grande Viagem")["visto_em"])
        self.assertEqual(self.name("Mar de Estrelas")["ep"], 3)

    def test_o_desfazer_traz_de_volta_o_dia_de_terminar(self):
        self.home(tit(1, "serie", "Casa no Morro", tmdb=204, situacao="quero", terminar="2026-12-20", temporadas=[{"n": 1, "episodios": 2}], ultimo={"temp": 1, "ep": 2, "data": "2020-01-01"}))
        self.read(HISTORY)
        r = self.write()["ultima"]
        self.assertEqual((self.name("Casa no Morro")["situacao"], self.name("Casa no Morro")["terminar"]), ("visto", ""))
        self.assertEqual(self.action("desfazer", id=r["id"])[1]["voltaram"], 1)
        self.assertEqual((self.name("Casa no Morro")["situacao"], self.name("Casa no Morro")["terminar"]), ("quero", "2026-12-20"))

    def test_o_que_foi_escrito_a_mao_nao_repete(self):
        self.home(tit(1, "filme", "A grande viagem", situacao="quero", criado="2024-01-01T10:00:00", notas="Do Beto"), tit(2, "serie", "Casa no Morro", situacao="quero"))
        p = self.read(HISTORY)
        self.assertEqual({x["nome"]: x["muda"] for x in self.group("certo")["itens"]}["A Grande Viagem"], "visto")
        self.write()
        self.assertEqual((p["certo"], len(S.read()["titulos"])), (4, 4), "os dois da casa e mais dois")
        v, c = self.name("A grande viagem"), self.name("Casa no Morro")
        self.assertEqual((v["situacao"], v["visto_em"], v["notas"], c["situacao"], c["visto_em"]), ("visto", "2024-12-25", "Do Beto", "visto", "2024-01-13"))

    def test_de_quem_e(self):
        d = self.home(tit(1, "filme", "A Grande Viagem", tmdb=101, situacao="visto", visto_em="2023-01-01", quem=[BETO]),
                      tit(2, "filme", "Farol Distante", tmdb=103, situacao="quero", quem=[BETO]),
                      tit(3, "serie", "Mar de Estrelas", tmdb=202, situacao="quero", quem=[ANA, BETO], cada={ANA: {"temp": 0, "ep": 0}, BETO: {"temp": 1, "ep": 3}}, temp=1, ep=3,
                          temporadas=[{"n": 1, "episodios": 3}, {"n": 2, "episodios": 4}], ultimo={"temp": 2, "ep": 2, "data": "2026-11-20"}))
        del d
        self.ask_for("POST", "/api/ajustes", {"quem": True})
        self.assertEqual(self.action("ler", fonte="netflix", texto="Rio", quem=["person.x"])[0], 400)
        p = self.read(HISTORY + "Farol Distante,02/02/2024\n", quem=[ANA, ANA])
        self.assertEqual(p["quem"], [ANA])
        self.assertEqual({x["nome"]: x["muda"] for x in self.group("certo")["itens"]}, {"A Grande Viagem": "quem", "The Long Trip 2": "novo", "Mar de Estrelas": "ep", "Casa no Morro": "novo"})
        self.write()
        v = self.name("A Grande Viagem")
        self.assertEqual((sorted(v["quem"]), v["visto_em"]), ([ANA, BETO], "2023-01-01"), "a Ana entra em Quem; o dia do Beto fica")
        self.assertEqual((self.name("Farol Distante")["situacao"], self.name("Farol Distante")["quem"]), ("quero", [BETO]), "o que o Beto quer ver continua dele")
        m = self.name("Mar de Estrelas")
        self.assertEqual((m["cada"][ANA], m["cada"][BETO], m["ep"]), ({"temp": 1, "ep": 2}, {"temp": 1, "ep": 3}, 3), "só o episódio da Ana andou")
        self.assertEqual(self.name("Casa no Morro")["quem"], [ANA])
        # o perfil dos dois: o que o Beto queria ver já foi visto pelos dois
        self.read(HISTORY + "Farol Distante,24/11/2026\n", quem=[ANA, BETO])
        self.write({str(x["k"]): 0 for x in self.group("certo")["itens"] if x["nome"] == "Farol Distante"}, certos=False)
        f = self.name("Farol Distante")
        self.assertEqual((f["situacao"], f["visto_em"], sorted(f["quem"]), self.name("Casa no Morro")["quem"]), ("visto", TODAY, [ANA, BETO], [ANA]), "com todos desmarcados, só o que a pessoa marcou")

    def test_uma_lista_sem_dias(self):
        self.home(tit(1, "filme", "Farol Distante", tmdb=103, situacao="quero"))
        self.assertEqual(self.action("ler", fonte="outro", texto="A Grande Viagem\nCasa no Morro\nFarol Distante\n")[0], 200)
        self.wait("pronto")
        self.write()
        for n in ("A Grande Viagem", "Casa no Morro", "Farol Distante"):
            self.assertEqual((self.name(n)["situacao"], self.name(n)["visto_em"]), ("visto", None), n)
        self.assertEqual(S.progress_read()["dias"], {})
        self.assertNotIn("entraram", report.queue(S.read()["titulos"], ["2026-11"]), "sem o dia, não conta como a fila que cresceu este mês")

    def test_a_pergunta_da_data(self):
        self.home()
        st, r = self.action("ler", fonte="netflix", texto="Title,Date\nA Grande Viagem,03/04/2024\n")
        self.assertEqual((st, r["pergunta"]["texto"]), (200, "03/04/2024"))
        self.assertIsNone(S.SEARCH["p"])
        self.action("ler", fonte="netflix", texto="Title,Date\nA Grande Viagem,03/04/2024\n", ordem="dma")
        self.wait("pronto")
        self.assertEqual(self.group("certo")["itens"][0]["dia"], "2024-04-03")

    def test_o_que_nao_da(self):
        self.home()
        for fields, sentence in (({"fonte": "outra"}, "de onde vem"), ({"arquivo": "###"}, "ler o arquivo"), ({"arquivo": ""}, "Não achei títulos")):
            st, r = self.action("ler", **dict({"fonte": "netflix"}, **fields))
            self.assertEqual(st, 400)
            self.assertIn(sentence, r["erro"])
        with mock.patch.object(AS, "MAX_FILE", 3):
            self.assertIn("grande demais", self.action("ler", fonte="netflix", texto="Rio Lua")[1]["erro"])
        self.assertIn("não está mais aberta", self.action("parar", id="x")[1]["erro"])
        self.assertEqual(self.ask_for("GET", "/api/assistidos?grupo=certo")[0], 404)
        self.read("Title,Date\nA Grande Viagem,25/04/2024\n")
        i = S.SEARCH["p"].id
        self.assertIn("Marque pelo menos um", self.action("gravar", id=i, escolhas={"0": -1})[1]["erro"])
        self.assertIn("Ação", self.action("dançar", id=i)[1]["erro"])
        self.assertEqual(self.ask_for("GET", "/api/assistidos?grupo=certo&de=x")[0], 404)
        self.assertIsNone(self.action("cancelar", id=i)[1]["procura"])
        S.store_key("")
        self.assertIn("chave do TMDB", self.action("ler", fonte="netflix", texto="Rio Lua")[1]["erro"])
        self.ask_for("POST", "/api/ajustes", {"historico": False})
        self.assertIn("Guardar o que foi concluído", self.action("ler", fonte="netflix", texto="Rio Lua")[1]["erro"])

    def test_o_tipo_desligado(self):
        self.home()
        self.ask_for("POST", "/api/ajustes", {"tipos": {"serie": False}})
        p = self.read(HISTORY)
        self.assertEqual((p["fora"], p["total"]), (2, 4), "as séries ficam de fora, e a tela diz quantas")
        self.action("cancelar", id=p["id"])
        self.assertIn("só há séries", self.action("ler", fonte="netflix", texto='Title,Date\n"Torre: Temporada 1: Um",25/04/2024\n')[1]["erro"])

    def test_o_disco_que_nao_grava_nao_deixa_pela_metade(self):
        self.home()
        self.read(HISTORY)
        with mock.patch.object(S, "store_version", side_effect=RuntimeError("disco")):
            self.assertIn("Não consegui guardar", self.write()["procura"]["erro"])
        self.assertEqual(S.read()["titulos"], [])

    def test_o_que_sumiu_do_tmdb_ou_entrou_no_meio(self):
        self.home()
        self.read("Title,Date\nA Grande Viagem,25/12/2024\n")
        S.DETAILS.clear()
        with mock.patch.object(T.TMDB, "details", side_effect=T.NotFound("sumiu")):
            self.assertIn("saíram do TMDB", self.write()["procura"]["erro"])
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "visto"}, ANA)  # outra pessoa pôs enquanto a janela estava aberta
        self.assertIn("já estão na lista", self.write()["procura"]["erro"])
        self.assertEqual(len(S.read()["titulos"]), 1)

    def test_parar_continuar_e_o_erro(self):
        self.home()
        release, asked = threading.Event(), []

        def search_for(_self, name, kind=""):
            asked.append(name)
            if len(asked) > 3:
                release.wait(20)
            return [dict(found(len(asked), name), data="")]
        with mock.patch.object(T.TMDB, "search_for", search_for):
            self.action("ler", fonte="outro", texto="\n".join(f"Filme número {i}" for i in range(40)))
            i = S.SEARCH["p"].id
            self.assertIn("Já há um histórico", self.action("ler", fonte="outro", texto="Outro")[1]["erro"])
            self.assertIn("Espere", self.action("gravar", id=i, escolhas={"0": 0})[1]["erro"]) if S.SEARCH["p"].summary()["feitos"] else None
            for _ in range(200):
                if S.SEARCH["p"].summary()["feitos"] >= 3:
                    break
                time.sleep(.02)
            self.assertEqual(self.action("parar", id=i)[1]["procura"]["estado"], "parado")
            release.set()
            time.sleep(.2)
            self.assertLessEqual(len(asked), 6, "três por vez, e depois do Parar mais nenhum")
            self.action("continuar", id=i)
            self.assertEqual(self.wait("pronto")["procura"]["feitos"], 40)
            self.assertEqual(len(set(asked)), 40)
            self.assertEqual(len(asked), 40, "cada título uma vez só")
        with mock.patch.object(T.TMDB, "search_for", side_effect=T.TmdbError("Não consegui falar com o TMDB agora.")):
            self.assertEqual({k: v for k, v in self.read("Rio Lua\nTorre", "outro").items() if k in ("estado", "erro", "feitos")}, {"estado": "parado", "erro": "Não consegui falar com o TMDB agora.", "feitos": 0})
        with mock.patch.object(T.TMDB, "search_for", side_effect=KeyError("torto")):
            self.assertEqual(self.read("Rio Lua\nTorre", "outro")["nada"], 2, "um erro inesperado num título não para os outros")

    def test_o_tmdb_pede_um_tempo(self):
        occasion = []

        def search_for(_self, name, kind=""):
            occasion.append(1)
            if len(occasion) < 3:
                raise T.RateLimited("espere")
            return []
        with mock.patch.object(AS.Search, "WAITING", 0), mock.patch.object(T.TMDB, "search_for", search_for):
            self.assertEqual(self.read("Rio Lua", "outro")["estado"], "pronto")
            occasion[:] = [-9]
        with mock.patch.object(AS.Search, "WAITING", 0), mock.patch.object(T.TMDB, "search_for", side_effect=T.RateLimited("O TMDB pediu um tempo")):
            self.assertIn("pediu um tempo", self.read("Rio Lua", "outro")["erro"])

    def test_tres_mil_e_duzentos_titulos(self):
        self.home(*[tit(i + 1, "filme", f"Da casa {i}", tmdb=900000 + i) for i in range(500)])
        det = {"tipo": "filme", "sinopse": "x" * 300, "generos": ["Drama"], "onde": {}, "capa": "", "duracao": 100}
        with mock.patch.object(T.TMDB, "search_for", lambda _s, name, kind="": [dict(found(int(name.split()[-1]) + 1, name), data="")]), \
                mock.patch.object(S, "details", lambda kind, n: dict(det, tmdb=n, nome=f"Filme {n - 1}", original="", ano=2020, data="2020-01-01")):
            before = time.process_time()
            p = self.read("\n".join(f"Filme {i}" for i in range(3200)), "outro")
            self.assertEqual((p["total"], p["certo"]), (3200, 3200), "o arquivo inteiro")
            pg = self.group("certo", 3140)
            self.assertEqual((len(pg["itens"]), pg["total"]), (60, 3200), "a tela recebe de 60 em 60")
            xs = self.group("certo")["itens"]
            r = self.write({str(k): -1 for k in range(500)})
            self.assertEqual((len(xs), r["ultima"]["novos"], len(S.read()["titulos"])), (60, 2700, 3200))
            self.assertLess(time.process_time() - before, 90)
        self.assertEqual(len({t["id"] for t in S.read()["titulos"]}), 3200)

    def test_o_comecar_do_zero_e_o_importar_esquecem(self):
        self.home()
        self.read(HISTORY)
        self.write()
        self.assertIsNotNone(S.imported())
        z = S.build_zip()
        S.reset()
        self.assertIsNone(S.imported())
        self.read(HISTORY)
        self.write()
        S.replace_all(*S.read_package(z), "antes de importar")
        self.assertIsNone(S.imported())
        with open(S.IMPORTED_FILE, "w", encoding="utf-8") as f:
            f.write("[1]")
        self.assertIsNone(S.imported(), "um arquivo torto é como não ter")

    def test_a_procura_esquecida_some(self):
        self.home()
        self.read(HISTORY)
        S.SEARCH["p"].has_touched -= S.SEARCH_VALID + 1
        self.assertIsNone(S.watched_screen()["procura"])


if __name__ == "__main__":
    unittest.main()

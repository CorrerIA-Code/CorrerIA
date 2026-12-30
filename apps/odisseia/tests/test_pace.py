"""OdisseIA: o trailer que vem com os detalhes, o ritmo de cada título, o dia para terminar e as ferramentas do CorrerIA. A casa é inventada."""
import unittest
from datetime import date
import unittest.mock as mock

from tests import support
from tests.support import S

from ai import tools_odisseia as F  # noqa: E402  (o apoio põe a pasta do app no caminho)
from integrations import igdb
from services import title_rules as R
from services import pace as RT
from integrations import tmdb

TODAY = date(2026, 11, 24)


def book(**more):
    return R.clean_title(dict({"id": "t0000c001", "tipo": "livro", "nome": "O Farol Azul", "pagina": 100, "paginas": 320, "autores": ["Lia Prado"]}, **more))


def series(**more):
    return R.clean_title(dict({"id": "t0000a001", "tipo": "serie", "nome": "Mar Alto", "tmdb": 202, "temporadas": [{"n": 1, "episodios": 10}], "temp": 1, "ep": 2,
                                 "ultimo": {"data": "2026-11-01", "temp": 1, "ep": 8, "nome": ""}}, **more))


def log(**days):
    return {"versao": 1, "dias": {k.replace("_", "-")[1:]: v for k, v in days.items()}}


class Pace(unittest.TestCase):
    def test_o_primeiro_dia_e_so_o_ponto_de_partida(self):
        p = log(d2026_11_14={"pg": {"a": 120}}, d2026_11_18={"pg": {"a": 40}}, d2026_11_24={"pg": {"a": 10}, "ep": {"s": 2}})
        self.assertEqual(RT.measure(p, TODAY), {"a": 5.0}, "50 páginas em 10 dias; a série só tem o primeiro dia")

    def test_so_o_ultimo_mes_e_com_tres_dias(self):
        p = log(d2026_09_01={"pg": {"a": 200}}, d2026_11_04={"pg": {"a": 30}}, d2026_11_14={"pg": {"a": 40}}, d2026_11_22={"pg": {"b": 9}}, d2026_11_23={"pg": {"b": 9}}, d2026_12_01={"pg": {"a": 99}})
        self.assertEqual(RT.measure(p, TODAY), {"a": 2.0}, "o livro b começou anteontem")
        for crooked in ({}, {"dias": {}}, {"dias": {"2026-11-20": None}}, {"dias": {"2026-11-20": {}}}):
            self.assertEqual(RT.measure(crooked, TODAY), {})

    def test_quanto_falta(self):
        self.assertEqual([RT.missing(t) for t in (book(), book(paginas=None), book(pagina=0), series(), series(temp=0, ep=0), series(cada={"person.ana": {"temp": 1, "ep": 2}}),
                                                R.clean_title({"id": "t0000f001", "tipo": "filme", "nome": "Rio Lua"}))], [220, 0, 0, 6, 0, 0, 0])

    def test_as_frases(self):
        day = "2026-11-24"
        self.assertEqual(RT.sentences(book(terminar="2026-12-05"), {"t0000c001": 25}, day), ["no ritmo da casa, acaba em 9 dias", "para terminar até 05/12/2026, 19 páginas por dia"])
        self.assertEqual(RT.sentences(series(), {"t0000a001": 6}, day), ["no ritmo da casa, fica em dia em 1 dia"])
        self.assertEqual(RT.sentences(series(fim=True, terminar="2026-11-29"), {"t0000a001": 1.5}, day), ["no ritmo da casa, acaba em 4 dias", "para terminar até 29/11/2026, 1 episódio por dia"])
        self.assertEqual(RT.sentences(book(terminar="2026-11-01"), {"t0000c001": .1}, day), [], "mais de um ano e o dia que passou")
        self.assertEqual(RT.sentences(book(pagina=320), {"t0000c001": 9}, day), [])
        self.assertEqual(RT.sentences(book(), None, day), [])


class TheDay(unittest.TestCase):
    def test_marca_tira_e_sai_ao_concluir(self):
        t = book()
        self.assertEqual(t["terminar"], "")
        R.do_change(t, {"terminar": "2026-12-05"}, None, support.TODAY)
        self.assertEqual(R.clean_title(t)["terminar"], "2026-12-05")
        R.do_change(t, {"situacao": "visto"}, None, support.TODAY)
        self.assertEqual(t["terminar"], "")
        with self.assertRaisesRegex(R.RuleError, "já foi concluído"):
            R.do_change(t, {"terminar": "2026-12-05"}, None, support.TODAY)
        s = series()
        R.do_change(s, {"terminar": "2026-11-24"}, None, support.TODAY)
        R.do_change(s, {"terminar": ""}, None, support.TODAY)
        self.assertEqual(s["terminar"], "")

    def test_o_que_nao_vale(self):
        for t, v, sentence in ((book(), "2026-11-23", "de hoje em diante"), (book(), "amanhã", "é uma data"), (book(), "2026-02-31", "é uma data"), (book(), 7, "é uma data"),
                            (R.clean_title({"id": "t0000f001", "tipo": "filme", "nome": "Rio Lua"}), "2026-12-05", "só num livro")):
            with self.assertRaisesRegex(R.RuleError, sentence):
                R.do_change(t, {"terminar": v}, None, support.TODAY)


class Trailer(unittest.TestCase):
    def test_o_do_tmdb(self):
        v = [dict({"site": "YouTube", "type": "Trailer", "key": "abcdefgh123"}, **x) for x in ({"key": "velho000001", "published_at": "2019-01-01"}, {"key": "novo0000001", "published_at": "2020-01-01"})]
        self.assertEqual(tmdb.trailer({"videos": {"results": v}}), "novo0000001", "os dois iguais: o mais novo")
        self.assertEqual(tmdb.trailer({"videos": {"results": [dict(v[0], type="Teaser", iso_639_1="pt"), dict(v[1], iso_639_1="en")]}}), "novo0000001", "o trailer antes da chamada")
        for crooked in ({}, {"videos": None}, {"videos": {"results": [None, {"site": "YouTube", "type": "Trailer", "key": "<b>"}, {"site": "YouTube", "type": "Clip", "key": "abcdefgh123"}]}}):
            self.assertEqual(tmdb.trailer(crooked), "")

    def test_o_do_igdb(self):
        self.assertEqual(igdb.trailer({"videos": [{"name": "Gameplay", "video_id": "jogando0001"}, {"name": "Launch Trailer", "video_id": "jogotrailer"}]}), "jogotrailer")
        self.assertEqual(igdb.trailer({"videos": [{"name": None, "video_id": "jogando0001"}]}), "jogando0001")
        self.assertEqual(igdb.trailer({"videos": [3, {"name": "Trailer", "video_id": "x y"}]}), "")

    def test_o_que_o_app_guarda(self):
        base = {"id": "t0000f001", "tipo": "filme", "nome": "Rio Lua"}
        self.assertEqual([R.clean_title(dict(base, trailer=v))["trailer"] for v in ("abcdefgh123", "", None, "a b", 5, ["x"])], ["abcdefgh123", "", None, None, None, None])
        self.assertNotIn("trailer", book(trailer="abcdefgh123"))
        t = R.clean_title(dict(base, trailer="abcdefgh123"))
        R.apply_details(t, {"nome": "Rio Lua"}, support.TODAY)
        self.assertEqual(t["trailer"], "abcdefgh123", "a resposta sem os vídeos não apaga")
        R.apply_details(t, {"trailer": ""}, support.TODAY)
        self.assertEqual(t["trailer"], "")

    def test_quem_ja_estava_ganha_na_volta(self):
        movie = lambda **k: R.clean_title(dict({"id": "t0000f001", "tipo": "filme", "nome": "Rio Lua", "tmdb": 101, "tmdb_em": "2026-11-20T10:00:00"}, **k))  # noqa: E731
        with mock.patch.object(S, "now_iso", return_value=support.TODAY):
            self.assertEqual([S.missing_trailer(t) for t in (movie(), movie(trailer=""), movie(tmdb_em=support.TODAY), movie(tmdb=None), book(ol=5))], [True, False, False, False, False])


class InServer(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        with S.LOCK:
            d = S.read()
            d["titulos"] = [R.clean_title(t) for t in (book(), series(onde={"assinatura": ["Netflix"]}), {"id": "t0000f002", "tipo": "filme", "nome": "Vale Cinza", "trailer": "abcdefgh123", "onde": {"assinatura": ["Netflix", "MUBI"]}})]
            d["ajustes"]["tipos"]["livro"] = True
            d["ajustes"]["servicos"] = {"Netflix": True, "Disney+": True}
            S.save_titles(d)
        S.DATABASE.write("andamento", log(d2026_11_14={"pg": {"t0000c001": 60}}, d2026_11_20={"pg": {"t0000c001": 40}, "ep": {"t0000a001": 1}}))

    def uses(self, name, **a):
        return S.use_tool({"nome": name, "argumentos": a})["texto"]

    def test_as_ferramentas(self):
        self.uses("marcar", titulo="O Farol Azul", terminar_ate="2026-12-13")
        self.assertIn("No ritmo da casa, acaba em 55 dias.\nPara terminar até 13/12/2026, 11 páginas por dia.", self.uses("ver", titulo="O Farol Azul"))
        self.assertIn("no ritmo da casa, acaba em 55 dias · para terminar até 13/12/2026, 11 páginas por dia", self.uses("lendo"))
        self.assertIn("Trailer: https://www.youtube.com/watch?v=abcdefgh123", self.uses("ver", titulo="Vale Cinza"))
        with self.assertRaisesRegex(F.ToolError, "só num livro"):
            self.uses("marcar", titulo="Vale Cinza", terminar_ate="2026-12-13")

    def test_os_streamings_da_casa_tambem_sem_nada(self):
        x = self.uses("buscar", por_servico=True)
        self.assertIn("- Netflix (a casa assina): 2 títulos (Mar Alto, Vale Cinza)", x)
        self.assertIn("- MUBI: 1 título (Vale Cinza)", x)
        self.assertIn("- Disney+ (a casa assina): nada da lista", x)

    def test_o_estado_e_a_pagina_marcada(self):
        self.assertEqual(S.options_state()["ritmo"], {"t0000c001": 4.0})
        r = S.change_title({"acao": "mudar", "id": "t0000c001", "campos": {"pagina": 160}})
        self.assertEqual(r["ritmo"], {"t0000c001": 10.0}, "a tela já mostra o ritmo novo")
        self.assertNotIn("ritmo", S.change_title({"acao": "mudar", "id": "t0000c001", "campos": {"notas": "Bom"}}))


if __name__ == "__main__":
    unittest.main()

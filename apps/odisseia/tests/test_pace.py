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

HOJE = date(2026, 11, 24)


def livro(**mais):
    return R.limpar_titulo(dict({"id": "t0000c001", "tipo": "livro", "nome": "O Farol Azul", "pagina": 100, "paginas": 320, "autores": ["Lia Prado"]}, **mais))


def serie(**mais):
    return R.limpar_titulo(dict({"id": "t0000a001", "tipo": "serie", "nome": "Mar Alto", "tmdb": 202, "temporadas": [{"n": 1, "episodios": 10}], "temp": 1, "ep": 2,
                                 "ultimo": {"data": "2026-11-01", "temp": 1, "ep": 8, "nome": ""}}, **mais))


def log(**dias):
    return {"versao": 1, "dias": {k.replace("_", "-")[1:]: v for k, v in dias.items()}}


class Ritmo(unittest.TestCase):
    def test_o_primeiro_dia_e_so_o_ponto_de_partida(self):
        p = log(d2026_11_14={"pg": {"a": 120}}, d2026_11_18={"pg": {"a": 40}}, d2026_11_24={"pg": {"a": 10}, "ep": {"s": 2}})
        self.assertEqual(RT.medir(p, HOJE), {"a": 5.0}, "50 páginas em 10 dias; a série só tem o primeiro dia")

    def test_so_o_ultimo_mes_e_com_tres_dias(self):
        p = log(d2026_09_01={"pg": {"a": 200}}, d2026_11_04={"pg": {"a": 30}}, d2026_11_14={"pg": {"a": 40}}, d2026_11_22={"pg": {"b": 9}}, d2026_11_23={"pg": {"b": 9}}, d2026_12_01={"pg": {"a": 99}})
        self.assertEqual(RT.medir(p, HOJE), {"a": 2.0}, "o livro b começou anteontem")
        for torto in ({}, {"dias": {}}, {"dias": {"2026-11-20": None}}, {"dias": {"2026-11-20": {}}}):
            self.assertEqual(RT.medir(torto, HOJE), {})

    def test_quanto_falta(self):
        self.assertEqual([RT.falta(t) for t in (livro(), livro(paginas=None), livro(pagina=0), serie(), serie(temp=0, ep=0), serie(cada={"person.ana": {"temp": 1, "ep": 2}}),
                                                R.limpar_titulo({"id": "t0000f001", "tipo": "filme", "nome": "Rio Lua"}))], [220, 0, 0, 6, 0, 0, 0])

    def test_as_frases(self):
        dia = "2026-11-24"
        self.assertEqual(RT.frases(livro(terminar="2026-12-05"), {"t0000c001": 25}, dia), ["no ritmo da casa, acaba em 9 dias", "para terminar até 05/12/2026, 19 páginas por dia"])
        self.assertEqual(RT.frases(serie(), {"t0000a001": 6}, dia), ["no ritmo da casa, fica em dia em 1 dia"])
        self.assertEqual(RT.frases(serie(fim=True, terminar="2026-11-29"), {"t0000a001": 1.5}, dia), ["no ritmo da casa, acaba em 4 dias", "para terminar até 29/11/2026, 1 episódio por dia"])
        self.assertEqual(RT.frases(livro(terminar="2026-11-01"), {"t0000c001": .1}, dia), [], "mais de um ano e o dia que passou")
        self.assertEqual(RT.frases(livro(pagina=320), {"t0000c001": 9}, dia), [])
        self.assertEqual(RT.frases(livro(), None, dia), [])


class ODia(unittest.TestCase):
    def test_marca_tira_e_sai_ao_concluir(self):
        t = livro()
        self.assertEqual(t["terminar"], "")
        R.mudar(t, {"terminar": "2026-12-05"}, None, support.HOJE)
        self.assertEqual(R.limpar_titulo(t)["terminar"], "2026-12-05")
        R.mudar(t, {"situacao": "visto"}, None, support.HOJE)
        self.assertEqual(t["terminar"], "")
        with self.assertRaisesRegex(R.ErroRegra, "já foi concluído"):
            R.mudar(t, {"terminar": "2026-12-05"}, None, support.HOJE)
        s = serie()
        R.mudar(s, {"terminar": "2026-11-24"}, None, support.HOJE)
        R.mudar(s, {"terminar": ""}, None, support.HOJE)
        self.assertEqual(s["terminar"], "")

    def test_o_que_nao_vale(self):
        for t, v, frase in ((livro(), "2026-11-23", "de hoje em diante"), (livro(), "amanhã", "é uma data"), (livro(), "2026-02-31", "é uma data"), (livro(), 7, "é uma data"),
                            (R.limpar_titulo({"id": "t0000f001", "tipo": "filme", "nome": "Rio Lua"}), "2026-12-05", "só num livro")):
            with self.assertRaisesRegex(R.ErroRegra, frase):
                R.mudar(t, {"terminar": v}, None, support.HOJE)


class Trailer(unittest.TestCase):
    def test_o_do_tmdb(self):
        v = [dict({"site": "YouTube", "type": "Trailer", "key": "abcdefgh123"}, **x) for x in ({"key": "velho000001", "published_at": "2019-01-01"}, {"key": "novo0000001", "published_at": "2020-01-01"})]
        self.assertEqual(tmdb.trailer({"videos": {"results": v}}), "novo0000001", "os dois iguais: o mais novo")
        self.assertEqual(tmdb.trailer({"videos": {"results": [dict(v[0], type="Teaser", iso_639_1="pt"), dict(v[1], iso_639_1="en")]}}), "novo0000001", "o trailer antes da chamada")
        for torto in ({}, {"videos": None}, {"videos": {"results": [None, {"site": "YouTube", "type": "Trailer", "key": "<b>"}, {"site": "YouTube", "type": "Clip", "key": "abcdefgh123"}]}}):
            self.assertEqual(tmdb.trailer(torto), "")

    def test_o_do_igdb(self):
        self.assertEqual(igdb.trailer({"videos": [{"name": "Gameplay", "video_id": "jogando0001"}, {"name": "Launch Trailer", "video_id": "jogotrailer"}]}), "jogotrailer")
        self.assertEqual(igdb.trailer({"videos": [{"name": None, "video_id": "jogando0001"}]}), "jogando0001")
        self.assertEqual(igdb.trailer({"videos": [3, {"name": "Trailer", "video_id": "x y"}]}), "")

    def test_o_que_o_app_guarda(self):
        base = {"id": "t0000f001", "tipo": "filme", "nome": "Rio Lua"}
        self.assertEqual([R.limpar_titulo(dict(base, trailer=v))["trailer"] for v in ("abcdefgh123", "", None, "a b", 5, ["x"])], ["abcdefgh123", "", None, None, None, None])
        self.assertNotIn("trailer", livro(trailer="abcdefgh123"))
        t = R.limpar_titulo(dict(base, trailer="abcdefgh123"))
        R.aplicar_detalhes(t, {"nome": "Rio Lua"}, support.HOJE)
        self.assertEqual(t["trailer"], "abcdefgh123", "a resposta sem os vídeos não apaga")
        R.aplicar_detalhes(t, {"trailer": ""}, support.HOJE)
        self.assertEqual(t["trailer"], "")

    def test_quem_ja_estava_ganha_na_volta(self):
        filme = lambda **k: R.limpar_titulo(dict({"id": "t0000f001", "tipo": "filme", "nome": "Rio Lua", "tmdb": 101, "tmdb_em": "2026-11-20T10:00:00"}, **k))  # noqa: E731
        with mock.patch.object(S, "agora_iso", return_value=support.HOJE):
            self.assertEqual([S.falta_trailer(t) for t in (filme(), filme(trailer=""), filme(tmdb_em=support.HOJE), filme(tmdb=None), livro(ol=5))], [True, False, False, False, False])


class NoServidor(unittest.TestCase):
    def setUp(self):
        support.limpar()
        support.fixar_hoje(self)
        with S.TRAVA:
            d = S.ler()
            d["titulos"] = [R.limpar_titulo(t) for t in (livro(), serie(onde={"assinatura": ["Netflix"]}), {"id": "t0000f002", "tipo": "filme", "nome": "Vale Cinza", "trailer": "abcdefgh123", "onde": {"assinatura": ["Netflix", "MUBI"]}})]
            d["ajustes"]["tipos"]["livro"] = True
            d["ajustes"]["servicos"] = {"Netflix": True, "Disney+": True}
            S.salvar_titulos(d)
        S.BANCO.gravar("andamento", log(d2026_11_14={"pg": {"t0000c001": 60}}, d2026_11_20={"pg": {"t0000c001": 40}, "ep": {"t0000a001": 1}}))

    def usa(self, nome, **a):
        return S.usar_ferramenta({"nome": nome, "argumentos": a})["texto"]

    def test_as_ferramentas(self):
        self.usa("marcar", titulo="O Farol Azul", terminar_ate="2026-12-13")
        self.assertIn("No ritmo da casa, acaba em 55 dias.\nPara terminar até 13/12/2026, 11 páginas por dia.", self.usa("ver", titulo="O Farol Azul"))
        self.assertIn("no ritmo da casa, acaba em 55 dias · para terminar até 13/12/2026, 11 páginas por dia", self.usa("lendo"))
        self.assertIn("Trailer: https://www.youtube.com/watch?v=abcdefgh123", self.usa("ver", titulo="Vale Cinza"))
        with self.assertRaisesRegex(F.ErroFerramenta, "só num livro"):
            self.usa("marcar", titulo="Vale Cinza", terminar_ate="2026-12-13")

    def test_os_streamings_da_casa_tambem_sem_nada(self):
        x = self.usa("buscar", por_servico=True)
        self.assertIn("- Netflix (a casa assina): 2 títulos (Mar Alto, Vale Cinza)", x)
        self.assertIn("- MUBI: 1 título (Vale Cinza)", x)
        self.assertIn("- Disney+ (a casa assina): nada da lista", x)

    def test_o_estado_e_a_pagina_marcada(self):
        self.assertEqual(S.estado()["ritmo"], {"t0000c001": 4.0})
        r = S.mudar_titulo({"acao": "mudar", "id": "t0000c001", "campos": {"pagina": 160}})
        self.assertEqual(r["ritmo"], {"t0000c001": 10.0}, "a tela já mostra o ritmo novo")
        self.assertNotIn("ritmo", S.mudar_titulo({"acao": "mudar", "id": "t0000c001", "campos": {"notas": "Bom"}}))


if __name__ == "__main__":
    unittest.main()

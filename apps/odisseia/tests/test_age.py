"""OdisseIA: a idade indicada no Brasil, da mesma resposta dos detalhes do TMDB (sem pedido a mais), a volta que a traz para o que já estava na lista
e as ferramentas do CorrerIA. O TMDB é de mentira e a casa, inventada."""
import unittest
from datetime import datetime
import unittest.mock as mock

from tests import support, test_leaving_soon as SAEM
from tests.support import S
from tests.test_tmdb import client

from ai import tools_odisseia as F
from data import tables
from integrations import tmdb as T
from services import age_rating

R = S.R
tit = SAEM.tit


def br(*notes_list, field="certification"):
    return {"results": [{"iso_3166_1": "BR", "release_dates": [{field: n} for n in notes_list]}]}


class FromTMDB(unittest.TestCase):
    def test_no_mesmo_pedido(self):
        n = len(support.TMDB.requests)
        self.assertEqual(client().details("filme", 101)["idade"], "12", "o cinema disse 10 e o streaming, 12: vale a maior; a dos Estados Unidos, não")
        self.assertEqual(client().details("serie", 202)["idade"], "14", "A14, a que a emissora deu")
        self.assertEqual([client().details("filme", 103)["idade"], client().details("serie", 204)["idade"]], ["", ""])
        ps = support.TMDB.requests[n:]
        self.assertEqual([p[1]["append_to_response"] for p in ps], ["watch/providers,videos,release_dates", "watch/providers,videos,content_ratings"] * 2, "um pedido por título")

    def test_como_o_brasil_escreve(self):
        for v, i in (("L", "L"), ("Livre", "L"), ("AL", "L"), ("6", "6"), ("A10", "10"), ("12 anos", "12"), (" 14 ", "14"), ("a16", "16"), ("18", "18"), ("PG-13", ""), ("8", "8"), ("A21", "21"), ("22", ""), ("0", ""), ("", ""), (None, ""), (12, "12")):
            self.assertEqual(age_rating.read(v), i, v)
        self.assertEqual(T.age({"release_dates": br("L", "", "6", "x")}, "filme"), "6")
        for crooked in ({}, {"release_dates": []}, {"release_dates": {"results": "x"}}, {"release_dates": {"results": ["x", {"iso_3166_1": "BR", "release_dates": ["y"]}, {"iso_3166_1": "BR"}]}}):
            self.assertEqual(T.age(crooked, "filme"), "")
        for crooked in ({}, {"content_ratings": {"results": [None, {"iso_3166_1": "BR"}]}}):
            self.assertEqual(T.age(crooked, "serie"), "")


class NewBand(SAEM.Base):
    """Uma faixa que o Ministério da Justiça criar: aparece pelo título ou pela tabela, na ordem da idade."""

    def test_a_band_that_came_in_a_title(self):
        self.home(tit(1, "filme", "Rio Lua", idade="8"), tit(2, "filme", "Torre", idade="16"))
        self.assertEqual(S.options_state()["idades"], ["L", "6", "8", "10", "12", "14", "16", "18"])
        self.assertEqual([R.fits_age({"idade": "8"}, until) for until in ("6", "8", "10")], [False, True, True])

    def test_the_table(self):
        check = tables.TABLES.valid[age_rating.TABLE]
        check(tables.TABLES.data(age_rating.TABLE))
        check({"faixas": ["L", "8", "13", "21"]})
        for bad in ({}, [], {"faixas": []}, {"faixas": ["6", "10", "L"]}, {"faixas": ["L", "12", "10"]}, {"faixas": ["L", "10", "10"]}, {"faixas": ["L", 10, 12]}, {"faixas": ["L", "10", "99"]}):
            with self.assertRaises(ValueError):
                check(bad)


class InList(SAEM.Base):
    def test_o_campo(self):
        read = lambda **k: R.clean_title(tit(1, "filme", "Rio Lua", **k))["idade"]  # noqa: E731
        self.assertEqual([read(), read(idade=""), read(idade="12"), read(idade="8"), read(idade="PG"), read(idade=12)], [None, "", "12", "8", None, None])
        self.assertNotIn("idade", R.clean_title(tit(1, "jogo", "Ilha Azul", idade="12")))
        t = R.clean_title(tit(1, "filme", "Rio Lua", idade="12"))
        R.apply_details(t, {"idade": ""}, support.TODAY)
        self.assertEqual(t["idade"], "", "a fonte tirou")
        R.apply_details(t, {"nome": "Rio Lua"}, support.TODAY)
        self.assertEqual(t["idade"], "")
        self.assertEqual([R.age_txt(i) for i in ("L", "16", "", None)], ["Livre", "16 anos", "", ""])
        self.assertEqual([R.fits_age({"idade": i}, "12") for i in ("L", "6", "10", "12", "14", "18", "", None)], [True] * 4 + [False] * 4)

    def test_quem_ja_estava_ganha_na_volta(self):
        recent = datetime.now().isoformat(timespec="seconds")
        self.home(tit(1, "filme", "Farol Distante", tmdb=103, tmdb_em=recent, capa_tmdb=""), tit(2, "filme", "A Grande Viagem", tmdb=101, tmdb_em=recent, idade="10"), tit(3, "filme", "Escrito à mão", tmdb=None),
                  tit(4, "serie", "Mar de Estrelas", tmdb=202, situacao="visto", tmdb_em="2026-01-01T00:00:00"), tit(5, "jogo", "Ilha Azul"))
        self.assertEqual([S.missing_age(t) for t in S.read()["titulos"]], [True, False, False, True, False])
        done = []
        with mock.patch.object(S, "tmdb_key", return_value=support.KEY), mock.patch.object(S, "refresh_titles", side_effect=done.append), mock.patch.object(S.time, "sleep"), \
                mock.patch.object(S, "no_cover_on_disk", return_value=False):
            S.one_lap()
            self.assertEqual(done, ["t0000d004", "t0000d001"], "primeiro o que já ia ser atualizado; o que tem a idade, não")
            self.home(*[tit(i, "filme", f"Filme {i}", tmdb=1000 + i, tmdb_em=recent) for i in range(80)])
            done.clear()
            S.one_lap()
            self.assertEqual(len(done), 30, "até 30 por volta, como sempre")


class Tools(SAEM.Base):
    def uses(self, name, **a):
        return S.use_tool({"nome": name, "argumentos": a})["texto"]

    def test_ate_a_idade(self):
        self.home(tit(1, "filme", "Rio Lua", idade="10"), tit(2, "filme", "Torre", idade="16"), tit(3, "serie", "Mar Alto", idade=""), tit(4, "jogo", "Ilha Azul"), tit(5, "filme", "Vale Cinza"), tit(6, "filme", "Sol", idade="L"))
        txt = self.uses("sugerir", idade_ate="12", quantos=10)
        self.assertEqual([n for n in ("Rio Lua", "Torre", "Mar Alto", "Ilha Azul", "Vale Cinza", "Sol") if n in txt], ["Rio Lua", "Sol"], "sem a idade (e o jogo, que não tem), fica de fora")
        self.assertIn("Rio Lua · filme · 10 anos", txt)
        txt = self.uses("buscar", idade_ate="16")
        self.assertTrue(txt.startswith("3 títulos:"), txt)
        self.assertIn("Torre · filme · quero ver · 16 anos", txt)
        self.assertIn("1 títulos:", self.uses("buscar", idade_ate="L"))
        self.assertIn("Idade indicada no Brasil: 10 anos.", self.uses("ver", titulo="Rio Lua"))
        self.assertIn("Idade indicada no Brasil: livre.", self.uses("ver", titulo="Sol"))
        self.assertIn("Idade indicada no Brasil: sem.", self.uses("ver", titulo="Mar Alto"))
        self.assertNotIn("Idade", self.uses("ver", titulo="Vale Cinza") + self.uses("ver", titulo="Ilha Azul"))
        self.assertIn("2 títulos:", self.uses("buscar", idade_ate="13"), "não é uma faixa, e a conta é a mesma")
        with self.assertRaises((F.ToolError, ValueError)):
            self.uses("buscar", idade_ate="treze")


if __name__ == "__main__":
    unittest.main()

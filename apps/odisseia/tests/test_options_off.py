"""OdisseIA: com a opção desligada, o servidor também para. Sem os livros, o Kindle não é lido; sem os filmes e as séries, nada de streaming é buscado
nem avisado; sem o Marcar quem vê, as ferramentas não gravam nem dizem as pessoas. O que estava guardado fica e volta com ela. Tudo inventado (Ana e
Beto); o hoje é 24/11/2026."""
import unittest
import unittest.mock as mock
from datetime import timedelta

from tests import support, test_each_person as EP, test_leaving as LV, test_streaming_list as SL, test_streaming_services as SV
from tests.support import S

from ai import tools_odisseia as F
from data import tables

R, ANA, BETO = S.R, "person.ana", "person.beto"
KINDS = {"filme": True, "serie": True, "jogo": True, "livro": True}
NOTHING_TO_WATCH = {**KINDS, "filme": False, "serie": False}


def options(**more):
    d = S.read()
    d["ajustes"].update(more)
    with S.LOCK:
        S.save_titles(d)


class Kindle(unittest.TestCase):
    def test_sem_os_livros_nao_e_lido(self):
        support.clear()
        for kinds, reads in (({**KINDS, "livro": False}, 0), (KINDS, 1)):
            options(tipos=kinds)
            with mock.patch.object(S.KINDLE, "back") as back:
                S.kindle_round()
            self.assertEqual(back.call_count, reads, kinds)


class Leaving(LV.Base):
    def test_sem_os_filmes_e_as_series_nada_e_pedido(self):
        self.home(LV.tit(1, "filme", "Rio Lua", 101, ["Netflix"]))
        self.api.pages = [([LV.change(1, "netflix", "2026-11-29")], {"1": {"tmdbId": "movie/101"}})]
        options(tipos=NOTHING_TO_WATCH)
        self.assertEqual((S.exits_return(LV.datetime(2026, 11, 24, 10, 0)), self.api.requests), (0, []))
        options(tipos={**KINDS, "serie": False})
        S.exits_return(LV.datetime(2026, 11, 24, 10, 0))
        self.assertEqual((len(self.api.requests), list(self.le())), (1, ["t0000f001"]), "com um dos dois, volta")


class Entered(SV.Base):
    item_list, enters, msgs = SV.Entered.item_list, SV.Entered.enters, SV.Entered.msgs

    def test_o_que_estava_na_fila_nao_sai_com_o_tipo_desligado(self):
        self.item_list(SV.tit(1, "filme", "Rio Lua"), SV.tit(2, "serie", "Torre"))
        early = SV.DT.fromisoformat(SV.TODAY + "T09:50:00")
        S.entered_back(early)
        self.enters(1, "Netflix")
        self.enters(2, "Netflix")
        S.entered_back(early)
        options(tipos={**KINDS, "filme": False})
        self.assertEqual((S.entered_back(SV.AS_10), self.msgs()), (1, [("OdisseIA · 🍿 Dá para ver agora", "Torre: Netflix")]))
        options(tipos=KINDS)
        self.assertEqual(S.entered_back(SV.AS_10 + timedelta(days=1)), 0, "religado, a primeira leitura só anota")


class StreamingList(SL.Base):
    def test_sem_os_filmes_e_as_series_a_lista_nao_e_pedida(self):
        options(tipos=NOTHING_TO_WATCH)
        tmdb = SL.FakeTmdb()
        self.assertFalse(self.refresh(tmdb))
        self.assertEqual(tmdb.checked, [])
        options(tipos=KINDS)
        self.assertTrue(self.refresh(tmdb))


class Subscriptions(SV.Base):
    def test_sem_os_filmes_e_as_series_o_gerencia_nao_e_lido(self):
        self.g.publish()
        self.g.names = ["Netflix"]
        options(tipos=NOTHING_TO_WATCH)
        self.assertEqual((S.gerencia_return(), self.g.requests), (False, []))
        options(tipos=KINDS)
        self.assertTrue(S.gerencia_return())


class WhoWatches(unittest.TestCase):
    PEOPLE = [{"id": ANA, "nome": "Ana"}, {"id": BETO, "nome": "Beto"}]

    def home(self, on):
        d = R.clear_data({"titulos": [EP.mar()], "ajustes": {"quem": on}})
        return d

    def calls(self, d, name, person=None, det=None, **a):
        return F.call_fn(name, a, d, self.PEOPLE, person=person, det=det, now=support.TODAY)[0]

    def test_as_respostas_nao_dizem_as_pessoas(self):
        for on in (True, False):
            d = self.home(on)
            for text in (self.calls(d, "buscar"), self.calls(d, "marcar_varios", titulos=["Mar Alto"], categoria=""), self.calls(d, "resumo")):
                self.assertEqual("Ana, Beto" in text, on, text)
            self.assertEqual(d["titulos"][0]["quem"], [ANA, BETO], "o que estava marcado fica")

    def test_gravar_a_pessoa_e_recusado(self):
        d = self.home(False)
        for name, args in (("marcar_varios", {"titulos": ["Mar Alto"], "quem": ["Ana"]}), ("marcar", {"titulo": "Mar Alto", "quem": ["Ana"]}), ("buscar", {"pessoa": "Ana"}),
                           ("sugerir", {"quem": ["Ana"]}), ("adicionar", {"nome": "Rio Lua", "quem": ["Ana"]})):
            with self.assertRaisesRegex(F.ToolError, "O Marcar quem vê está desligado", msg=name):
                self.calls(d, name, **args)
        self.assertEqual(d["titulos"][0]["quem"], [ANA, BETO])

    def test_o_adicionado_nao_leva_quem_pediu(self):
        det = {"tipo": "filme", "tmdb": 900, "nome": "Rio Lua", "ano": 2020}
        for on, who in ((False, []), (True, [ANA])):
            d = self.home(on)
            self.calls(d, "adicionar", ANA, det=dict(det), nome="Rio Lua")
            self.assertEqual(next(t for t in d["titulos"] if t["nome"] == "Rio Lua")["quem"], who)

    def test_os_campos_saem_da_lista(self):
        fields = lambda on: {k for f in F.item_list(self.home(on)) for k in f["entrada"]["properties"]}  # noqa: E731
        self.assertEqual(set(F.WHO_FIELDS) & fields(False), set())
        self.assertEqual(set(F.WHO_FIELDS) & fields(True), set(F.WHO_FIELDS))


class Tables(unittest.TestCase):
    """O cartão Tabelas de Configurações › Dados: a linha é do tipo dela; a tabela continua em dia para quando ele voltar."""

    def test_as_linhas_e_o_atualizar_seguem_os_tipos(self):
        everything = {k: True for k in ("filme", "serie", "jogo", "livro")}
        rows = lambda kinds: {row["nome"] for row in tables.for_screen(kinds)}  # noqa: E731
        self.assertEqual(rows(everything), {row["nome"] for row in tables.LIMITS.for_screen()})
        self.assertEqual(rows(everything), set(tables.OF_KINDS), "toda linha do cartão diz de que tipo é")
        self.assertEqual(rows(everything) - rows({**everything, "jogo": False}), {"Entrada nas lojas de jogos", "Lojas dos jogos grátis"})
        done = {"changed": ["Entrada nas lojas de jogos", "Limite da OMDb"], "failed": 0, "tables": tables.LIMITS.for_screen()}
        with mock.patch.object(tables.LIMITS, "refresh_now", return_value=done):
            answer = tables.refresh_now({**everything, "jogo": False})
            self.assertEqual((answer["changed"], "Entrada nas lojas de jogos" in {row["nome"] for row in answer["tables"]}), (["Limite da OMDb"], False))
            self.assertEqual(tables.refresh_now(everything), done)


if __name__ == "__main__":
    unittest.main()

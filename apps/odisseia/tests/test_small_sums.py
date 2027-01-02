"""As contas pequenas: o que a IA trouxe de novo de um jogo, o ano da casa, o ritmo de quem lê, a escolha juntos, as notas que esperam e a planilha. Sem servidor e sem IA; tudo
inventado; hoje é 24/11/2026."""
import io
import re
import unittest
import zipfile
from datetime import date, datetime, timedelta
from unittest import mock

from tests import support  # noqa: F401 (a pasta do app no caminho, e nada fora dela)
from helpers import spreadsheet
from services import choose_together, game_news as NV, history_columns, pace, ratings, title_rules as R, year_odisseia

TODAY, NOW = date(2026, 11, 24), datetime(2026, 11, 24, 10)
ANA, BETO = "person.ana", "person.beto"


def news(title="Temporada nova", **x):
    return dict({"tipo": "temporada", "titulo": title, "data": "2026-11-10", "fonte_url": "https://exemplo.com/a"}, **x)


class GameNews(unittest.TestCase):
    """As Novidades dos jogos: o pedido à IA e a conferência do que ela devolve."""

    def test_o_que_se_diz_do_jogo(self):
        ask = lambda **t: NV.prompt(dict({"nome": "Torre"}, **t), TODAY)  # noqa: E731
        self.assertIn("Onde a casa joga: Switch\n", ask(plataforma="Switch", plataformas=["PC", "Switch"]))
        self.assertIn("Onde a casa joga: PC, Switch\n", ask(plataformas=["PC", "Switch"]))
        self.assertNotIn("Onde a casa joga", ask(plataformas=None))
        self.assertIn("Nome original: The Tower\n", ask(original="The Tower"))
        for original in ("", "Torre", None):
            self.assertNotIn("Nome original", ask(original=original))

    def test_so_com_uma_fonte_de_verdade(self):
        rows = [news("Boa"), news("Sem fonte", fonte_url=""), news("", fonte_url="https://exemplo.com/b"), news("Outra coisa", fonte_url="ftp://exemplo.com/c"), news("Sem site", fonte_url="https://"),
                news("Com espaço", fonte_url="https://exemplo.com/a b")]
        got = NV.clear({"jogo": " Torre do Relógio ", "novidades": rows}, TODAY)
        self.assertEqual((got["jogo"], [n["titulo"] for n in got["novidades"]]), ("Torre do Relógio", ["Boa"]))

    def test_a_data_que_a_fonte_diz(self):
        self.assertEqual([NV.data_ok(v) for v in ("2026-09-05", "2026-09", "2026", "2026-13", "2026-02-30", "setembro", None)], ["2026-09-05", "2026-09", "2026", "", "", "", ""])
        self.assertEqual([NV.end(v) for v in ("2026-09-05", "2026-09", "2026-02", "2026-12", "2026")], [date(2026, 9, 5), date(2026, 9, 30), date(2026, 2, 28), date(2026, 12, 31), date(2026, 12, 31)])
        self.assertEqual([NV._data_txt(v) for v in ("2026-09-05", "2026-01", "2026-12", "2026")], ["5 set. 2026", "jan. 2026", "dez. 2026", "2026"])
        self.assertEqual([n["titulo"] for n in NV.clear({"novidades": [news("Do ano", data="2026"), news("Velha", data="2026-04"), news("Sem data", data="")]}, TODAY)["novidades"]], ["Do ano", "Sem data"])

    def test_a_mesma_novidade_escrita_de_outro_jeito(self):
        a = news("Temporada nova")
        for b, same in ((news("temporada NOVA", fonte_url="https://outro.com", tipo="evento", data=""), True), (news("Chegou a temporada"), True), (news("Outra", fonte_url="https://outro.com"), False),
                        (news("Outra", tipo="evento"), False), (news("Outra", data="2026-11-11"), False)):
            self.assertIs(NV.identical(a, b), same, b)
        got = NV.mark({"novidades": [dict(a, desde="2026-11-01T10:00:00")]}, {"jogo": "Torre", "novidades": [news("Chegou a temporada"), news("Evento", tipo="evento")]}, "2026-11-24T10:00:00")
        self.assertEqual((got["jogo"], got["novas_agora"], [(n["desde"][:10], n.get("nova")) for n in got["novidades"]]), ("Torre", 1, [("2026-11-01", None), ("2026-11-24", True)]))

    def test_os_que_esperam_ha_mais_tempo_primeiro(self):
        stored = {"a": {"at": "2026-11-20T10:00:00"}, "b": {"at": "2026-11-01T10:00:00"}}
        self.assertEqual([t["id"] for t in NV.queue([{"id": "a"}, {"id": "b"}, {"id": "c"}], stored, NOW)], ["c", "b", "a"])

    def test_cinco_cabem_no_aviso(self):
        lines = lambda n: NV.notice([(f"Jogo {k}", [news()]) for k in range(n)], False)["message"].split("\n")  # noqa: E731
        self.assertEqual([(len(lines(n)), lines(n)[-1]) for n in (5, 6)], [(5, "• Jogo 4: Temporada nova"), (6, "e mais 1")])


class Year(unittest.TestCase):
    """O ano da casa, para a página do CorrerIA."""

    def year(self, *ts, people=2, prog=None, **settings):
        d = R.clear_data({"titulos": [dict({"id": f"t{i:08x}", "criado": "2026-01-02T10:00:00", "situacao": "visto", "visto_em": "2026-03-01", "nome": f"T{i}"}, **t) for i, t in enumerate(ts, 1)], "ajustes": dict({"tipos": {"livro": True}}, **settings)})
        return year_odisseia.of_home(d, 2026, [{"id": ANA, "nome": "Ana"}, {"id": BETO, "nome": "Beto"}][:people], prog, TODAY)

    def test_por_pessoa_so_com_duas(self):
        film = {"tipo": "filme", "quem": [ANA]}
        self.assertEqual([self.year(film)["pessoas"], self.year(film, people=1)["pessoas"], self.year(film, quem=False)["pessoas"]], [{"Ana": 1}, {}, {}])

    def test_um_e_muitos(self):
        more = lambda eps, pages, films: self.year(*[{"tipo": "filme", "generos": ["Drama"]}] * films, {"tipo": "livro", "situacao": "quero", "visto_em": None, "paginas_mes": {"2026-02": pages}},  # noqa: E731
                                                   prog={"dias": {"2026-02-01": {"ep": {"t00000009": eps}}}})["mais"]
        self.assertEqual(more(1, 1, 1), ["1 episódio visto.", "1 página lida."], "com um título só, não há o gênero do ano")
        self.assertEqual(more(2, 1200, 2), ["2 episódios vistos.", "1.200 páginas lidas.", "O gênero do ano foi Drama, com 2 títulos."])


class Pace(unittest.TestCase):
    def test_o_ritmo_com_tres_dias(self):
        log = lambda first, n: {"dias": {(TODAY - timedelta(days=first)).isoformat(): {"ep": {"a": 9}}, TODAY.isoformat(): {"ep": {"a": n}}}}  # noqa: E731
        self.assertEqual([pace.measure(log(d, n), TODAY) for d, n in ((3, 1), (2, 6), (4, 2))], [{"a": 0.333}, {}, {"a": 0.5}], "o primeiro dia é o ponto de partida; antes de três dias, não diz")

    def test_o_dia_de_terminar_e_hoje(self):
        t = {"id": "t", "tipo": "livro", "situacao": "quero", "pagina": 290, "paginas": 300}
        self.assertEqual([pace.sentences(dict(t, terminar=day), {}, TODAY.isoformat()) for day in ("2026-11-24", "2026-11-28", "2026-11-23")],
                         [["para terminar até 24/11/2026, 10 páginas por dia"], ["para terminar até 28/11/2026, 2 páginas por dia"], []])


class Together(unittest.TestCase):
    def test_continuar_depois_do_mais_votado(self):
        s, valid = choose_together.TogetherSession(lambda: 0), ["a", "b", "c", "d"]
        s.start(ANA, [BETO], list(valid), [ANA, BETO], valid)
        s.vote(ANA, "a", True, valid)
        s.close(ANA, valid)
        self.assertEqual(s.view(ANA, valid)["achou"], {"id": "a", "todos": False, "sims": 1})
        s.follow(BETO, valid)
        self.assertEqual((s.view(ANA, valid)["ids"], s.view(ANA, valid)["achou"]), (valid, None), "só um quis: ele continua na roda")
        s.follow(BETO, valid)
        s.vote(BETO, "a", True, valid)
        self.assertEqual(s.view(ANA, valid)["achou"], {"id": "a", "todos": True, "sims": 2})
        s.follow(ANA, valid)
        self.assertEqual(s.view(ANA, valid)["ids"], ["b", "c", "d"])


    def test_a_escolha_esquecida_acaba_em_tres_horas(self):
        clock, valid = [0], ["a", "b", "c"]
        s = choose_together.TogetherSession(lambda: clock[0])
        s.start(ANA, [BETO], valid, [ANA, BETO], valid)
        clock[0] = 2 * 3600 + 3540
        s.vote(ANA, "a", True, valid)
        clock[0] += 3 * 3600 - 60
        self.assertIsNotNone(s.view(BETO, valid), "conta do último voto")
        clock[0] += 120
        self.assertIsNone(s.view(BETO, valid))


class Ratings(unittest.TestCase):
    def test_enquanto_espera_a_tela_diz_por_que(self):
        for error in ("As consultas do dia acabaram.", ""):
            with mock.patch.object(ratings, "key", lambda: "k"), mock.patch.object(ratings, "_load", lambda error=error: {"titles": {}, "error": error, "retry_at": "2026-11-25T00:00:00"}), mock.patch.object(ratings, "_now", lambda: NOW), \
                    mock.patch.object(ratings, "_fetch", side_effect=AssertionError("perguntou")):
                self.assertEqual(ratings.read({"tipo": "filme", "tmdb": 1, "nome": "Farol"}), {"notas": [], "erro": error})


class Sheets(unittest.TestCase):
    def test_a_amostra_de_uma_linha_curta(self):
        self.assertEqual(history_columns.sample(history_columns.Unknown(["Um", "Dois", ""], [["a"], ["b", "c", "d"]])), (["Um", "Dois", "Coluna 3"], [["b", "c", "d"], ["a", "", ""]]))

    def test_so_o_cabecalho_em_negrito(self):
        with zipfile.ZipFile(io.BytesIO(spreadsheet.xlsx("Lista", ["Nome", "Dia"], [["Farol", date(2026, 11, 24)], ["Mar", None]], [20, 10]))) as z:
            sheet = z.read("xl/worksheets/sheet1.xml").decode()
        self.assertEqual(re.findall(r'<c r="(\w+)"[^>]*? s="1"', sheet), ["A1", "B1"])
        self.assertEqual(re.findall(r'<c r="(\w+)"', sheet), ["A1", "B1", "A2", "B2", "A3"])


if __name__ == "__main__":
    unittest.main()

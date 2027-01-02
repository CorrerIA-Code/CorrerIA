"""Importar o que já vi, do título achado até a lista: qual dos achados é o certo, em que episódio a casa parou, o que muda no que já estava lá e o que a procura pergunta.
A fonte é de mentira, aqui mesmo; o agora é 24/11/2026."""
import unittest

from tests import support  # noqa: F401 (a pasta do app no caminho, e nada fora dela)
from services import title_rules as R, watch_history as AS

NOW, ANA, BETO = support.TODAY, "person.ana", "person.beto"
TWO = {"temporadas": [{"n": 1, "episodios": 3}, {"n": 2, "episodios": 4}], "ultimo": {"temp": 2, "ep": 4}}


def found(n, name, year=2020, votes=10, kind="filme"):
    return {"tmdb": n, "tipo": kind, "nome": name, "original": name, "ano": year, "capa": "", "votos": votes}


def one(name="Rio Lua", serie=None, day="2022-06-01", year=None, **temps):
    """Um título do arquivo; t1=[1, 2], os episódios da temporada 1 (t0: sem dizer a temporada)."""
    eps = {int(n[1:]): {k: (f"Episódio {k}" if isinstance(k, int) else k, day) for k in ks} for n, ks in temps.items()}
    return {"k": 0, "nome": name, "ano": year, "serie": serie, "dia": day, "dia1": day, "temps": eps}


def listed(kind="serie", **x):
    """O mesmo título já na lista da casa."""
    return R.clean_title(dict({"id": "t00000001", "tipo": kind, "nome": "Rio Lua", "tmdb": 7, "situacao": "quero", "criado": "2022-05-01T10:00:00", "atualizado": "2022-05-01T10:00:00",
                               "temporadas": TWO["temporadas"], "ultimo": dict(TWO["ultimo"], data="2022-03-01")}, **x))


class Choose(unittest.TestCase):
    def test_o_ano(self):
        old, near, far = found(1, "Rio Lua", 2019), found(2, "Rio Lua", 2020), found(3, "Rio Lua", 2021)
        self.assertEqual(AS.choose(one(year=2019), [far])[1], [], "dois anos de diferença é outro filme")
        self.assertEqual(AS.choose(one(year=2019), [near])[0], near, "um ano, o mesmo, que saiu depois aqui")
        self.assertEqual(AS.choose(one(day="2021-03-01"), [far])[0], far, "visto no ano em que saiu")
        self.assertEqual(AS.choose(one(day="2020-03-01"), [far, old])[0], old, "o de 2021 ainda não existia")


class Stopped(unittest.TestCase):
    """Em que episódio a casa parou."""

    def test_so_o_que_ja_saiu(self):
        self.assertEqual(AS.gone({"temporadas": [*TWO["temporadas"], {"n": 3, "episodios": 6}], "ultimo": {"temp": 2, "ep": 1}}), {1: 3, 2: 1}, "a temporada 3, anunciada, não conta")
        self.assertEqual(AS.gone({"temporadas": TWO["temporadas"]}), {1: 3, 2: 4}, "sem o último, todas")

    def test_a_serie_de_uma_temporada_so(self):
        det = {"temporadas": [{"n": 1, "episodios": 8}], "ultimo": {"temp": 1, "ep": 8}}
        self.assertEqual(AS.where_stopped(one(t0=[5]), det), (1, 5, False), "o episódio 5, sem dizer a temporada")
        self.assertEqual(AS.season_to_read(one(t0=["ofarol"]), det), 1, "os nomes dos episódios dela")
        self.assertEqual(AS.where_stopped(one(t0=["ofarol"]), det, {"ofarol": 6}), (1, 6, False))
        self.assertIsNone(AS.season_to_read(one(t0=["ofarol"]), TWO), "com duas, ninguém sabe de qual é")

    def test_as_temporadas_repartidas_de_outro_jeito(self):
        self.assertEqual(AS.where_stopped(one(t5=[1, 2, 3]), TWO), (1, 3, False), "três episódios: a primeira inteira, e nenhum da segunda")
        self.assertEqual(AS.where_stopped(one(t5=[1, 2, 3, 4]), TWO), (2, 1, False))


class Changes(unittest.TestCase):
    """O que já está na lista nunca volta para trás."""

    def test_o_episodio(self):
        self.assertEqual([AS.what_changes(listed(temp=2, ep=3), one(), (*x, False), []) for x in ((2, 4), (2, 3), (2, 1), (1, 3))], ["ep", "nada", "nada", "nada"])

    def test_cada_um_no_seu(self):
        t = listed(quem=[ANA, BETO], cada={ANA: {"temp": 2, "ep": 3}, BETO: {"temp": 1, "ep": 1}}, temp=2, ep=3)
        self.assertEqual([AS.overdue(t, (*x, False), [ANA, BETO]) for x in ((2, 4), (2, 3), (1, 1))], [[ANA, BETO], [BETO], []])
        self.assertEqual(AS.overdue(t, (2, 4, False), [ANA, "person.davi"]), [ANA], "o Davi não vê essa série")

    def test_o_filme_visto_no_dia_em_que_entrou(self):
        t = listed("filme", criado="2022-06-01T10:00:00")
        self.assertEqual([AS.what_changes(t, one(day=day), (0, 0, True), []) for day in ("2022-06-01", "2022-05-31", None)], ["visto", "nada", "visto"], "posto depois de visto, a casa quer ver de novo")

    def test_a_ultima_mudanca_do_titulo(self):
        d = {"titulos": [listed()]}
        AS.by(d, [(one(serie=True, t1=[1]), dict(TWO, tipo="serie", tmdb=7, nome="Rio Lua"))], [], NOW)
        t = d["titulos"][0]
        self.assertEqual((t["temp"], t["ep"], t["atualizado"]), (1, 1, "2022-06-01T12:00:00"), "o dia em que viu, e não o de hoje")


class Asking(unittest.TestCase):
    """A procura: o que pergunta à fonte e o que faz com a resposta."""

    def search(self, t, answers, source="outro", kinds=("filme", "serie"), has=None, **fake):
        self.asked = []

        def note(what, answer):
            def call(*args):
                self.asked.append((what, *args))
                return answer(*args)
            return call
        s = AS.Search([t], source, [], list(kinds), has or {}, note("busca", lambda name, kind: [dict(r) for r in answers.get(name, [])]),
                      note("episodios", fake.get("season", lambda n, season: [(1, "A Partida"), (2, "O Farol")])), note("detalhes", fake.get("details", lambda kind, n: dict(TWO, tipo=kind, tmdb=n, nome="Mundos"))))
        s.state = "procurando"
        return s

    def test_na_netflix_sem_a_temporada_e_um_filme(self):
        both = {"Rio Lua": [found(7, "Rio Lua", kind="serie"), found(8, "Rio Lua")]}
        r = self.search(one(), both, "netflix")
        r._one(r.items[0])
        self.assertEqual((r.items[0]["r"]["g"], r.items[0]["r"]["ops"][0]["tmdb"]), ("certo", 8))
        r = self.search(one(), both, "prime")
        r._one(r.items[0])
        self.assertEqual(r.items[0]["r"]["g"], "duvida", "nos outros, quem sabe é a pessoa")

    def test_um_episodio_achado_pelo_comeco_do_nome(self):
        s = self.search(one("Mundos: O Farol"), {"Mundos": [found(9, "Mundos", kind="serie"), found(10, "Mundos")]},
                        details=lambda kind, n: {"tipo": kind, "tmdb": n, "nome": "Mundos", "temporadas": [{"n": 1, "episodios": 4}], "ultimo": {"temp": 1, "ep": 4}})
        t = s.items[0]
        s._one(t)
        series, movie = t["r"]["ops"]
        self.assertEqual((t["r"]["g"], series["solto"], movie["solto"]), ("duvida", True, False))
        x, det = s.prepare(t, series, {})
        self.assertEqual(AS.where_stopped(x, det, t["nomes"]), (1, 2, False), "um episódio dela, e não a série inteira")
        s = self.search(one("Mundos"), {"Mundos": [found(9, "Mundos", kind="serie")]})
        s._one(s.items[0])
        self.assertFalse(s.items[0]["r"]["ops"][0]["solto"], "a série, pelo nome dela")

    def test_a_duvida_resolvida_le_o_nome_dos_episodios(self):
        t = one("Mundos", True, t1=["ofarol"])
        s = self.search(t, {})
        x, det = s.prepare(t, found(9, "Mundos", kind="serie"), {})
        self.assertEqual(AS.where_stopped(x, det, t["nomes"]), (1, 2, False), "O Farol é o segundo")
        self.assertIn(("episodios", 9, 1), self.asked)

    def test_o_que_ja_esta_na_lista_nao_pergunta_de_novo(self):
        t = one()
        for kind, x in (("filme", found(7, "Rio Lua")), ("serie", found(7, "Rio Lua", kind="serie"))):
            has = AS.index({"titulos": [listed(kind)]})
            s = self.search(t, {}, has=has)
            self.assertIs(s.prepare(t, x, has)[1]["so_o_nome"], True)
            self.assertEqual(self.asked, [])
        _, det = s.prepare(t, found(8, "Mar Alto"), AS.index({"titulos": [listed("filme")]}))
        self.assertEqual(self.asked, [("detalhes", "filme", 8)])

    def test_os_de_um_tipo_desligado(self):
        outside = lambda kinds: AS.Search([one(serie=True), one(serie=False), one()], "outro", [], kinds, {}, None, None, None).summary()  # noqa: E731
        self.assertEqual([(outside(k)["fora"], outside(k)["total"]) for k in (["filme", "serie"], ["filme"], ["serie"])], [(0, 3), (1, 2), (1, 2)])


if __name__ == "__main__":
    unittest.main()

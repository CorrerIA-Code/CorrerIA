"""OdisseIA: quanto tempo leva o jogo, do IGDB: o pedido, os títulos que já estavam na lista, as horas jogadas das lojas e a ferramenta ver. O IGDB é
de mentira e a casa, inventada."""
import unittest
from datetime import datetime
import unittest.mock as mock

from tests import support, test_leaving_soon as SAEM
from tests.support import S

from integrations import igdb as G

R = S.R
tit = SAEM.tit
TOWER = {"h": 720, "n": 1200, "c": 2400}


def client():
    return G.IGDB(support.IGDB_ID, support.IGDB_SECRET, S.IGDB_API, S.IGDB_TOKEN, S.IGDB_IMG)


class FromIGDB(SAEM.Base):
    def test_com_os_detalhes(self):
        self.assertEqual(client().details(701)["tempo"], TOWER, "de segundos para minutos")
        self.assertEqual({n: d["tempo"] for n, d in client().several([701, 702, 705]).items()}, {701: TOWER, 702: {"c": 1500}, 705: {}})
        self.assertEqual(client().durations([]), {})

    def test_sem_ele_os_detalhes_vem_do_mesmo_jeito(self):
        support.TMDB.weather_failure = True
        self.addCleanup(setattr, support.TMDB, "weather_failure", False)
        d = client().details(701)
        self.assertEqual((d["nome"], "tempo" in d), ("Torre do Relógio", False))

    def test_a_resposta_torta(self):
        with mock.patch.object(G.IGDB, "_ask_for", return_value=[{"game_id": "x"}, {"game_id": 1, "hastily": 59, "normally": True, "completely": "9"}, {"game_id": 2, "hastily": 5400}]):
            self.assertEqual(client().durations([1, 2]), {1: {}, 2: {"h": 90}})


class InList(SAEM.Base):
    def test_o_campo(self):
        read = lambda **k: R.clean_title(tit(1, "jogo", "Ilha Azul", **k))["tempo"]  # noqa: E731
        self.assertEqual([read(), read(tempo="x"), read(tempo={}), read(tempo={"h": 90, "c": 0, "z": 5})], [None, None, {}, {"h": 90}])
        self.assertNotIn("tempo", R.clean_title(tit(1, "filme", "Rio Lua", tempo={"h": 90})))
        t = R.clean_title(tit(1, "jogo", "Ilha Azul", tempo={"h": 90}))
        R.apply_details(t, {"nome": "Ilha Azul"}, support.TODAY)
        self.assertEqual(t["tempo"], {"h": 90}, "o IGDB não respondeu: fica o de antes")
        R.apply_details(t, {"tempo": {}}, support.TODAY)
        self.assertEqual(t["tempo"], {})
        self.assertEqual([R.play_time({"tempo": v}) for v in (None, {}, {"c": 9}, {"n": 5, "c": 9}, {"h": 2, "n": 5})], [0, 0, 9, 5, 2])
        self.assertEqual([R.hours_txt(m) for m in (40, 60, 95, 720)], ["40 min", "1 hora", "2 horas", "12 horas"])

    def test_quem_ja_estava_ganha_na_volta(self):
        now = datetime.now()
        today, before = now.isoformat(timespec="seconds"), now.replace(year=now.year - 1).isoformat(timespec="seconds")
        ts = [dict(R.clean_title(tit(i, "jogo", n, igdb=700 + i, igdb_em=at, **k))) for i, n, at, k in ((1, "Torre", before, {}), (2, "Torre 2", today, {}), (3, "Torre 3", before, {"tempo": {}}))]
        ts += [R.clean_title(tit(4, "filme", "Rio Lua", tmdb=103)), R.clean_title(tit(5, "jogo", "Escrito à mão"))]
        self.assertEqual([S.time_left(t, now) for t in ts], [True, False, False, False, False], "o que não respondeu hoje, só amanhã")
        with mock.patch.object(S, "needs_refresh", return_value=False), mock.patch.object(S, "igdb_account", return_value=("x", "y")), mock.patch.object(S.R, "visible", return_value=ts), \
                mock.patch.object(S, "missing_age", return_value=False), mock.patch.object(S, "missing_trailer", return_value=False), mock.patch.object(S, "refresh_titles") as at, mock.patch.object(S.time, "sleep"):
            S.one_lap(now)
        self.assertEqual([c.args[0] for c in at.call_args_list], [ts[0]["id"]])

    def uses(self, name, **a):
        return S.use_tool({"nome": name, "argumentos": a})["texto"]

    def test_a_ferramenta_ver(self):
        self.home(tit(1, "jogo", "Torre", tempo=TOWER), tit(2, "jogo", "Ilha", tempo={"h": 40}), tit(3, "jogo", "Vale", tempo={}))
        view = lambda n: self.uses("ver", titulo=n)  # noqa: E731
        self.assertIn("Tempo para terminar: cerca de 12 horas só com a história, cerca de 20 horas com extras, cerca de 40 horas com tudo.", view("Torre"))
        self.assertIn("Tempo para terminar: cerca de 40 min só com a história.", view("Ilha"))
        self.assertNotIn("Tempo para", view("Vale"))


class Played(SAEM.Base):
    def test_as_horas_das_lojas_ligadas(self):
        self.home(tit(1, "jogo", "Torre"), tit(2, "jogo", "Ilha"), tit(3, "jogo", "Vale"))
        d = S.read()
        self.assertEqual(S.library_played(d), {}, "nenhuma loja ligada")
        with S.LOCK:
            d = S.read()
            d["ajustes"].update(loja_steam=True, loja_gog=True)
            S.save_titles(d)
        d = S.read()
        self.assertEqual(S.library_played(d), {}, "nada lido ainda")
        game = lambda n, m: {"id": "x:" + n, "nome": n, "min": m, "ult": "", "conq": None}  # noqa: E731
        S.DATABASE.write("biblioteca", dict(S.library_read(), lojas={"steam": {"jogos": [game("Torre", 300), game("Outro", 50), game("Vale", 0)]}, "gog": {"jogos": [game("Torre", 60)]}, "epic": {"jogos": [game("Ilha", 90)]}}))
        self.addCleanup(S.DATABASE.delete, "biblioteca")
        ids = {t["nome"]: t["id"] for t in d["titulos"]}
        self.assertEqual(S.library_played(d), {ids["Torre"]: 360}, "as duas somadas; a Epic está desligada, e zero não conta")
        self.assertEqual(S.options_state()["jogado"], {ids["Torre"]: 360})
        with mock.patch.object(S, "library_read", side_effect=AssertionError("leu de novo")):
            S.library_played(d)


if __name__ == "__main__":
    unittest.main()

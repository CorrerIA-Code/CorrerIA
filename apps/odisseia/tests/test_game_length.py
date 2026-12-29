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
TORRE = {"h": 720, "n": 1200, "c": 2400}


def cliente():
    return G.IGDB(support.IGDB_ID, support.IGDB_SEGREDO, S.IGDB_API, S.IGDB_TOKEN, S.IGDB_IMG)


class DoIGDB(SAEM.Base):
    def test_com_os_detalhes(self):
        self.assertEqual(cliente().detalhes(701)["tempo"], TORRE, "de segundos para minutos")
        self.assertEqual({n: d["tempo"] for n, d in cliente().varios([701, 702, 705]).items()}, {701: TORRE, 702: {"c": 1500}, 705: {}})
        self.assertEqual(cliente().tempos([]), {})

    def test_sem_ele_os_detalhes_vem_do_mesmo_jeito(self):
        support.TMDB.falha_tempo = True
        self.addCleanup(setattr, support.TMDB, "falha_tempo", False)
        d = cliente().detalhes(701)
        self.assertEqual((d["nome"], "tempo" in d), ("Torre do Relógio", False))

    def test_a_resposta_torta(self):
        with mock.patch.object(G.IGDB, "_pedir", return_value=[{"game_id": "x"}, {"game_id": 1, "hastily": 59, "normally": True, "completely": "9"}, {"game_id": 2, "hastily": 5400}]):
            self.assertEqual(cliente().tempos([1, 2]), {1: {}, 2: {"h": 90}})


class NaLista(SAEM.Base):
    def test_o_campo(self):
        ler = lambda **k: R.limpar_titulo(tit(1, "jogo", "Ilha Azul", **k))["tempo"]  # noqa: E731
        self.assertEqual([ler(), ler(tempo="x"), ler(tempo={}), ler(tempo={"h": 90, "c": 0, "z": 5})], [None, None, {}, {"h": 90}])
        self.assertNotIn("tempo", R.limpar_titulo(tit(1, "filme", "Rio Lua", tempo={"h": 90})))
        t = R.limpar_titulo(tit(1, "jogo", "Ilha Azul", tempo={"h": 90}))
        R.aplicar_detalhes(t, {"nome": "Ilha Azul"}, support.HOJE)
        self.assertEqual(t["tempo"], {"h": 90}, "o IGDB não respondeu: fica o de antes")
        R.aplicar_detalhes(t, {"tempo": {}}, support.HOJE)
        self.assertEqual(t["tempo"], {})
        self.assertEqual([R.tempo_jogo({"tempo": v}) for v in (None, {}, {"c": 9}, {"n": 5, "c": 9}, {"h": 2, "n": 5})], [0, 0, 9, 5, 2])
        self.assertEqual([R.horas_txt(m) for m in (40, 60, 95, 720)], ["40 min", "1 hora", "2 horas", "12 horas"])

    def test_quem_ja_estava_ganha_na_volta(self):
        agora = datetime.now()
        hoje, antes = agora.isoformat(timespec="seconds"), agora.replace(year=agora.year - 1).isoformat(timespec="seconds")
        ts = [dict(R.limpar_titulo(tit(i, "jogo", n, igdb=700 + i, igdb_em=em, **k))) for i, n, em, k in ((1, "Torre", antes, {}), (2, "Torre 2", hoje, {}), (3, "Torre 3", antes, {"tempo": {}}))]
        ts += [R.limpar_titulo(tit(4, "filme", "Rio Lua", tmdb=103)), R.limpar_titulo(tit(5, "jogo", "Escrito à mão"))]
        self.assertEqual([S.falta_tempo(t, agora) for t in ts], [True, False, False, False, False], "o que não respondeu hoje, só amanhã")
        with mock.patch.object(S, "precisa_atualizar", return_value=False), mock.patch.object(S, "conta_igdb", return_value=("x", "y")), mock.patch.object(S.R, "visiveis", return_value=ts), \
                mock.patch.object(S, "falta_idade", return_value=False), mock.patch.object(S, "falta_trailer", return_value=False), mock.patch.object(S, "atualizar") as at, mock.patch.object(S.time, "sleep"):
            S.uma_volta(agora)
        self.assertEqual([c.args[0] for c in at.call_args_list], [ts[0]["id"]])

    def usa(self, nome, **a):
        return S.usar_ferramenta({"nome": nome, "argumentos": a})["texto"]

    def test_a_ferramenta_ver(self):
        self.casa(tit(1, "jogo", "Torre", tempo=TORRE), tit(2, "jogo", "Ilha", tempo={"h": 40}), tit(3, "jogo", "Vale", tempo={}))
        ver = lambda n: self.usa("ver", titulo=n)  # noqa: E731
        self.assertIn("Tempo para terminar: cerca de 12 horas só com a história, cerca de 20 horas com extras, cerca de 40 horas com tudo.", ver("Torre"))
        self.assertIn("Tempo para terminar: cerca de 40 min só com a história.", ver("Ilha"))
        self.assertNotIn("Tempo para", ver("Vale"))


class Jogado(SAEM.Base):
    def test_as_horas_das_lojas_ligadas(self):
        self.casa(tit(1, "jogo", "Torre"), tit(2, "jogo", "Ilha"), tit(3, "jogo", "Vale"))
        d = S.ler()
        self.assertEqual(S.bib_jogado(d), {}, "nenhuma loja ligada")
        with S.TRAVA:
            d = S.ler()
            d["ajustes"].update(loja_steam=True, loja_gog=True)
            S.salvar_titulos(d)
        d = S.ler()
        self.assertEqual(S.bib_jogado(d), {}, "nada lido ainda")
        jogo = lambda n, m: {"id": "x:" + n, "nome": n, "min": m, "ult": "", "conq": None}  # noqa: E731
        S.BANCO.gravar("biblioteca", dict(S.bib_ler(), lojas={"steam": {"jogos": [jogo("Torre", 300), jogo("Outro", 50), jogo("Vale", 0)]}, "gog": {"jogos": [jogo("Torre", 60)]}, "epic": {"jogos": [jogo("Ilha", 90)]}}))
        self.addCleanup(S.BANCO.apagar, "biblioteca")
        ids = {t["nome"]: t["id"] for t in d["titulos"]}
        self.assertEqual(S.bib_jogado(d), {ids["Torre"]: 360}, "as duas somadas; a Epic está desligada, e zero não conta")
        self.assertEqual(S.estado()["jogado"], {ids["Torre"]: 360})
        with mock.patch.object(S, "bib_ler", side_effect=AssertionError("leu de novo")):
            S.bib_jogado(d)


if __name__ == "__main__":
    unittest.main()

"""A planilha de histórico que ninguém reconheceu: o que se mostra dela, o que a IA vê e sugere, e a escolha da pessoa. Tudo inventado."""
import datetime
import json
import unittest
import unittest.mock as mock

from tests import support, test_leaving_soon as SAEM
from tests.support import S

from services import history_columns as H
from services import watch_history as AS
from services import watched

DAY = datetime.date.fromisoformat(support.HOJE[:10])
UNKNOWN = "Zeta;Beta;Gama\n1;300;41\n2;301;42\n3;302;43\n"
JSON = json.dumps({"itens": [{"zeta": "Rio Lua", "gama": "2024-05-02", "k": True}, {"zeta": "Torre", "gama": "2024-05-03"}]})


def read(text, choice=None):
    return AS.ler(text.encode("utf-8"), None, DAY, choice)


class TestUnknown(unittest.TestCase):
    def test_the_columns_by_their_meaning(self):
        for header in ("Título,Data", "title,watched_at", "Media Title,Played At", "Nome do programa,Visualizado em", "Obra,Assistido em", "Content Name,Date Watched", "Programme,Viewed On", "Título,Quando"):
            found = read(f"{header}\nRio Lua,2024-05-02\n")["itens"]
            self.assertEqual([(t["nome"], t["dia"]) for t in found], [("Rio Lua", "2024-05-02")], header)
        with self.assertRaisesRegex(ValueError, "um perfil só"):
            read("User,Title,Date\nAna,Rio Lua,2024-05-02\nBeto,Torre,2024-05-02\n")

    def test_what_nobody_knows_is_asked(self):
        with self.assertRaises(H.Unknown) as e:
            read(UNKNOWN)
        self.assertEqual((e.exception.names, e.exception.rows[0]), (["Zeta", "Beta", "Gama"], ["1", "300", "41"]))
        with self.assertRaises(H.Unknown) as e:
            read("1;300;41\n2;301;42\n3;302;43\n")
        self.assertEqual(H.sample(e.exception)[0], ["Coluna 1", "Coluna 2", "Coluna 3"], "sem os nomes na primeira linha")
        with self.assertRaises(H.Unknown) as e:
            read(JSON)
        self.assertEqual((e.exception.names, len(e.exception.rows)), (["zeta", "gama"], 2))

    def test_the_choice_reads_the_file(self):
        self.assertEqual([(t["nome"], t["dia"]) for t in read(JSON, {"nome": 0, "data": 1})["itens"]], [("Torre", "2024-05-03"), ("Rio Lua", "2024-05-02")])
        t = AS._da_escolha(H.Unknown(["Zeta", "Beta", "Gama"], [["Rio Lua", "1", "4"], ["Rio Lua", "1", "5"]]), {"nome": 0, "temp": 1, "ep": 2})
        self.assertEqual([(x["nome"], x["temp"], x["nep"]) for x in t], [("Rio Lua", "1", "4"), ("Rio Lua", "1", "5")], "uma coluna só de números é o número do episódio")
        for bad in ({}, {"data": 1}, {"nome": 9}, {"nome": "0"}, {"nome": True}, [], "x"):
            with self.assertRaises(ValueError):
                read(JSON, bad)

    def test_a_pasted_list_is_not_a_sheet(self):
        self.assertEqual([t["nome"] for t in read("O Rei, a Lua\nO Mar, a Torre\n")["itens"]], ["O Rei, a Lua", "O Mar, a Torre"])


class TestAi(unittest.TestCase):
    def test_what_leaves_the_house(self):
        rows = [["Rio Lua", "ana@exemplo.com", "10.0.0.7", "(11) 98765-0001", "1758024000000", "x" * 300]] * 90
        names, sent = H.sample(H.Unknown(["a", "b", "c", "d", "e", "f"], rows))
        self.assertEqual((len(sent), sent[0][:5], len(sent[0][5])), (H.MAX_ROWS, ["Rio Lua", "•••", "•••", "•••", "1758024000000"], H.MAX_CELL), "o dia em milissegundos não é telefone")
        asked = []
        self.assertEqual(H.suggest(names, sent, lambda text: asked.append(text) or {"titulo": 0, "dia": 4, "episodio": None, "perfil": 99, "temporada": 0}), {"nome": 0, "data": 4}, "fora da planilha ou repetida, não vale")
        self.assertNotIn("exemplo.com", asked[0])
        for useless in ({}, None, [], {"titulo": None}, {"titulo": "a"}, {"dia": 1}):
            self.assertEqual(H.suggest(names, sent, lambda text, useless=useless: useless), {})


class TestServer(SAEM.Base):
    def setUp(self):
        super().setUp()
        S.guardar_chave(support.CHAVE)
        S.PROCURA["p"] = None
        self.addCleanup(S.PROCURA.update, p=None)
        self.casa()

    def ask(self, **more):
        return self.pedir("POST", "/api/assistidos", {"acao": "ler", "fonte": "outro", "texto": UNKNOWN, **more})

    def test_with_and_without_the_ai(self):
        with mock.patch.object(watched.requests, "ia_chamar", return_value='{"titulo": 1, "dia": null}') as ai:
            self.pedir("POST", "/api/ajustes", {"ia": True})
            st, r = self.ask()
            self.assertEqual((st, r["colunas"]["ia"], r["colunas"]["escolha"], ai.call_args[0][0]), (200, True, {"nome": 1}, "historico"))
            ai.side_effect = watched.IA.ErroIA("fora")
            self.assertEqual(self.ask()[1]["colunas"]["escolha"], {}, "sem a resposta dela, a pessoa escolhe")
            ai.reset_mock()
            self.pedir("POST", "/api/ajustes", {"ia": False})
            r = self.ask()[1]["colunas"]
            self.assertEqual((r["nomes"], r["ia"], ai.called), (["Zeta", "Beta", "Gama"], False, False))
        self.assertIsNone(S.PROCURA["p"], "nada começa antes de a pessoa conferir")
        self.assertEqual(self.ask(colunas={"data": 1})[0], 400)


if __name__ == "__main__":
    unittest.main()

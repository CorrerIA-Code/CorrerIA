"""Os assuntos acompanhados pela Conversa e a tabela dos erros, no limite: quem recebe, o que é desta pergunta, o que já era de antes, e a tabela do tamanho exato. Casa inventada (Ana, Beto)."""
import copy
import json
import unittest
import unittest.mock as mock

from tests.base import import_server
import_server()
from ai import topic_tools as T  # noqa: E402
from services import service_errors as E  # noqa: E402


class TheTopics(unittest.TestCase):
    def setUp(self):
        self.done = []
        self.topics = mock.Mock(find=lambda i: {"id": i, "assunto": "Aurora boreal", "recebe": ["person.ana"], "sites": []}, due=lambda: [])
        for name in ("edit", "add", "taste", "pause"):
            getattr(self.topics, name).side_effect = lambda *a, name=name: self.done.append((name, *a)) or {"id": "t1", "assunto": "Aurora boreal", "nome": "Aurora", "sites": [], "recebe": ["person.ana"]}
        for where, name, new in ((T.context, "TOPICS", self.topics), (T.home_assistant, "ha_people", lambda: [{"id": "person.ana", "nome": "Ana"}, {"id": "person.beto", "nome": "Beto"}]), (T.rules, "every_says", lambda t: "todo dia")):
            p = mock.patch.object(where, name, new)
            p.start()
            self.addCleanup(p.stop)

    def test_who_gets_the_notice(self):
        """Quem pediu, quando ninguém foi dito; um nome de fora volta com os da casa."""
        T.follow({"assunto": "Aurora"}, {"id": "person.ana"})
        T.follow({"assunto": "Aurora"}, None)
        T.follow({"assunto": "Aurora", "quem_recebe": ["Beto"]}, {"id": "person.ana"})
        self.assertEqual([d[1]["recebe"] for d in self.done], [["person.ana"], [], ["person.beto"]])
        with self.assertRaisesRegex(ValueError, "As pessoas: Ana, Beto"):
            T._receivers(["Davi"])
        with mock.patch.object(T.home_assistant, "ha_people", lambda: []), self.assertRaisesRegex(ValueError, "As pessoas: nenhuma"):
            T._receivers(["Davi"])

    def test_the_subject_of_the_sites(self):
        """O site é procurado pelo assunto desta pergunta ou, sem ele, pelo do assunto que já existe."""
        asked = []
        with mock.patch.object(T.topic_follow, "find_site", lambda name, subject: asked.append(subject) or {"nome": name, "endereco": "exemplo.com"}):
            T._fields({"assunto": "Aurora austral", "sites": ["x"]}, {"assunto": "Aurora boreal"})
            T._fields({"sites": ["x"]}, {"assunto": "Aurora boreal"})
            T._fields({"sites": ["x"]}, None)
        self.assertEqual(asked, ["Aurora austral", "Aurora boreal", ""])

    def test_what_is_told(self):
        """A lista diz só o que a última busca trouxe e quantas são de antes; pedindo um assunto, só ele, com todas."""
        topic = lambda i: {"id": i, "assunto": i, "interessa": "", "sites": [], "quando": "", "frase": "", "resto": "", "buscado": "", "pausado": False, "proxima": "", "novidades": ["n1", "n2", "n3"], "trouxe": 1}  # noqa: E731
        with mock.patch.object(T.topic_follow, "on_screen", lambda: {"itens": [topic("a"), topic("b")], "falta": ""}):
            both, one = (json.loads(T.followed(args, None))["assuntos"] for args in ({}, {"id": "b"}))
        self.assertEqual([(t["id"], t["novidades"], t["outras_de_antes"]) for t in both], [("a", ["n1"], 2), ("b", ["n1"], 2)])
        self.assertEqual([(t["id"], t["novidades"], t["outras_de_antes"]) for t in one], [("b", ["n1", "n2", "n3"], 0)])

    def test_the_taste_and_the_pause(self):
        for do in ("gostei", "nao_interessa", "pausar", "voltar"):
            T.care({"id": "t1", "fazer": do}, None)
        self.assertEqual(self.done, [("taste", "t1", "gostei"), ("taste", "t1", "dispenso"), ("pause", "t1", True), ("pause", "t1", False)])


class TheTable(unittest.TestCase):
    def test_the_exact_size(self):
        """De 1 a 200 códigos, a frase de 15 a 240 letras, de 1 a 60 motivos em cada grupo do Google."""
        phrase = "x" * 20
        good = {"pacotevicio": {"sem_saldo": phrase}, "whatsapp": {"1": phrase}, "microsoft": {"AADSTS1234": phrase}, "google": {g: [f"{g}Um"] for g in E.GROUPS}}

        def is_valid(**changes):
            try:
                E.check_table({**copy.deepcopy(good), **changes})
                return True
            except ValueError:
                return False
        codes = lambda n: {str(k): phrase for k in range(n)}  # noqa: E731
        self.assertEqual([is_valid(whatsapp=codes(n)) for n in (0, 1, 200, 201)], [False, True, True, False])
        self.assertEqual([is_valid(whatsapp={"1": "x" * n}) for n in (14, 15, 240, 241)], [False, True, True, False])
        reasons = lambda n: {**good["google"], "cheio": ["Motivo" + "abcdefghij"[k // 10] + "abcdefghij"[k % 10] for k in range(n)]}  # noqa: E731
        self.assertEqual([is_valid(google=reasons(n)) for n in (0, 1, 60, 61)], [False, True, True, False])

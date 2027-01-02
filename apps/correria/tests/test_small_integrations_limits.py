"""As integrações pequenas, no limite: os nomes de quem acompanha uma chegada, o comando que fala com a internet, a resposta grande do rastreio, o modelo de início e o texto do Telegram. Casa inventada (Ana, Beto, Davi)."""
import copy
import io
import json
import os
import subprocess
import sys
import unittest
import unittest.mock as mock

from tests.base import import_server
S = import_server()
from ai import memory, starting_models  # noqa: E402
from helpers import telegram_text as TG  # noqa: E402
from integrations import coding_permissions, mcp_extras, pacotevicio as P  # noqa: E402
from services import arrivals as A, coding  # noqa: E402

HOUSE = {"pessoas": {"person.ana": {"nome": "Ana", "celulares": ["x"]}, "person.beto": {"nome": "Beto", "celulares": []}, "person.davi": {"nome": "Davi", "celulares": ["y"]}}, "lugares": {"zone.home": {"nome": "Casa"}, "zone.escola": {"nome": "Escola"}}}


class Base(unittest.TestCase):
    def swap(self, where, name, new):
        p = mock.patch.object(where, name, new)
        p.start()
        self.addCleanup(p.stop)
        return new


class TheArrivals(Base):
    def arrival(self, **more):
        return {"id": "c1", "pessoa": "person.davi", "lugar": "zone.escola", "para": ["person.ana"], "ate": "08:00", "dias": [0, 1], **more}

    def test_who_is_followed_knows(self):
        """Quem recebe, pelo nome; a chegada num lugar que não existe mais, ou que ninguém recebe, não avisa."""
        sent = []
        self.swap(A, "_home_folks", lambda: HOUSE)
        self.swap(A, "_send_arrival", lambda who, x, title, text: sent.append((who, x["id"], text)))
        people = ["person.ana", "person.beto"]
        A._tell_watched_person([self.arrival(), self.arrival(id="c2", para=people), self.arrival(id="c3", lugar="zone.sumiu"), self.arrival(id="c4", para=["person.sumiu"]), self.arrival(id="c5", para=people)])
        self.assertEqual([(who, i) for who, i, _ in sent], [(["person.davi"], "c1-sabe"), (["person.davi"], "c2-sabe"), (["person.davi"], "c5-sabe")])
        self.assertEqual([t.split(" um aviso")[0] for _, _, t in sent[:2]], ["Ana recebe", "Ana e Beto recebem"])

    def test_what_the_house_says(self):
        """Os estados do Home Assistant, e uma lista vazia quando ele não diz nada."""
        for said, states in (([{"entity_id": "person.ana"}, 5], [{"entity_id": "person.ana"}]), (None, [])):
            self.swap(A.home_assistant, "ha_get", lambda path, said=said: said)
            self.assertEqual(A.ARRIVALS.states(), states)

    def test_the_names_on_the_screen(self):
        """O nome do Home Assistant; do lugar que saiu de lá, o do id, para ler. A agenda só com o CronologIA ligado."""
        self.swap(A, "_home_folks", lambda: HOUSE)
        self.swap(A.arrival_rules, "situation", lambda *a: "")
        self.swap(A.config, "load_config", lambda: {"chegada_on": True, "chegadas": [self.arrival(), self.arrival(lugar="zone.casa_da_avo"), self.arrival(lugar=A.arrival_rules.HOME)]})
        for linked, has in (("cronologia", True), ("gerencia", False)):
            self.swap(A.context, "APPS", mock.Mock(item_list=lambda: [{"app": linked}]))
            self.assertIs(A.arrivals_screen()["agenda"], has)
        self.assertEqual([x["onde"] for x in A.arrivals_screen()["lista"]], ["Escola", "Casa da avo", "Em casa"])


class TheHelper(Base):
    def test_a_command_that_talks_to_the_internet(self):
        """O endereço deste computador pode; um de fora no mesmo comando, não, nem o que esconde o endereço numa variável."""
        outward = {"curl http://localhost:3000/x": False, "curl http://localhost:3000 exemplo.com": True, "curl http://localhost:3000 http://servidor/x": True, "curl http://localhost/$CHAVE": True, "curl http://localhost/`id`": True,
                   "curl http://localhost:3000/ $DESTINO": True, "curl https://exemplo.com": True, "curl -s http://127.0.0.1": False, "curl -s": True, "ls exemplo.com": False}
        self.assertEqual({c: coding_permissions.outward(c) for c in outward}, outward)

    def test_what_sends(self):
        self.assertEqual([bool(coding_permissions.SENDS.search(c)) for c in ("git push", "gh pr create", "python deploy.py", "git status", "gh pr list")], [True, True, True, False, False])

    def test_who_asks(self):
        """A tela e a IA mandam o que a pessoa disse; sem dizer o programa, o CorrerIA escolhe."""
        asked = []
        prog = mock.Mock(ask_for=lambda *a: asked.append(a), answer=lambda *a: asked.append(a), per_name=lambda n: "p1", screen=lambda: {"pedidos": [{"programa": "claude", "projeto_nome": "Loja"}]})
        self.swap(coding, "PROG", prog)
        self.swap(coding.apps, "who_asks", lambda: "u-ana")
        who = {"nome": "Ana", "login": "u-ana"}
        for more in ({"programa": "codex"}, {}):
            coding.schedule_post("/api/programar/pedir", {"texto": "x", "projeto": "p1", **more}, {"nome": "Ana"}, "u-ana")
        for more in ({"k": "7-1"}, {}):
            coding.schedule_post("/api/programar/responder", {"id": "7", "sim": True, **more}, {"nome": "Ana"}, "u-ana")
        self.assertEqual(asked, [("x", "p1", "codex", who), ("x", "p1", "auto", who), ("7", True, who, "7-1"), ("7", True, who, "")])
        asked.clear()
        for person in ({"nome": "Ana"}, {"nome": None}, None):
            coding.tool_schedule({"pedido": "x", "projeto": "Loja"}, person)
        self.assertEqual([a[3]["nome"] for a in asked], ["Ana", "", ""])


class TheTables(Base):
    def test_the_card_of_an_extra(self):
        self.assertEqual((mcp_extras.MAX_CARD, P.MAX_BODY), (65536, 1048576))

    def test_the_first_models(self):
        good = {"padrao": dict(starting_models.DEFAULT), "indicados": {"claude": [], "gemini": [], "chatgpt": []}}
        table = copy.deepcopy(starting_models.bundled(starting_models.TABLE))
        starting_models.check_table(table)
        label = lambda text: {**table, "gemini": {**table["gemini"], "etiquetas": {"gemini-x": text}}}  # noqa: E731
        starting_models.check_table(label("N"))
        for bad in ({**table, "indicados": []}, {**table, "padrao": []}, [], label(""), label("x" * 41), {**good, "padrao": None}):
            with self.assertRaises(ValueError):
                starting_models.check_table(bad)

    def test_the_first_memory(self):
        """Pelo número que a lista mostra: o 1 é a primeira."""
        kept = [{"id": "a", "texto": "Gosto de chá"}, {"id": "b", "texto": "Moro no segundo andar"}]
        gone = []
        self.swap(memory, "memories", lambda: list(kept))
        self.swap(memory, "forget_memory", gone.append)
        memory.forget_sentence("1")
        memory.forget_sentence("2")
        self.assertEqual(gone, ["a", "b"])
        for n in ("0", "3"):
            with self.assertRaisesRegex(ValueError, "Não achei"):
                memory.forget_sentence(n)

    def test_the_file_of_the_memories(self):
        says = [subprocess.run([sys.executable, "-B", "-c", "from ai import memory; print(memory.MEMORY_FILE)"], cwd=os.path.dirname(os.path.abspath(S.__file__)), env={**{k: v for k, v in os.environ.items() if k != "MEMORIA_IA_ARQ"}, **more},
                               capture_output=True, text=True, check=True).stdout.strip() for more in ({}, {"MEMORIA_IA_ARQ": "/x/outra.json"})]
        self.assertEqual((says[0].replace(os.sep, "/").split("/")[-2:], says[1]), (["familia", "memoria_ia.json"], "/x/outra.json"))


class TheParcelService(Base):
    def response(self, body, **headers):
        r = io.BytesIO(body)
        r.headers = {k.replace("_", "-"): v for k, v in headers.items()}
        return r

    def test_the_biggest_answer(self):
        body = json.dumps({"a": "x"}).encode()
        with mock.patch.object(P, "MAX_BODY", len(body)):
            self.assertEqual(P._read(self.response(body)), {"a": "x"})
            with self.assertRaisesRegex(ValueError, "grande ou lenta"):
                P._read(self.response(body + b" "))

    def test_an_error_without_a_code(self):
        """Uma página de erro no lugar do JSON: 404 é o código que não existe, 500 ou um desvio é o serviço fora do ar, e o resto é o pedido."""
        says = {}
        for status in (302, 399, 400, 404, 418, 499, 500):
            e = self.response(b"<html>")
            e.code = status
            says[status] = P._failure(e).code
        self.assertEqual(says, {302: "service_unavailable", 399: "service_unavailable", 400: "invalid_request", 404: "tracking_not_found", 418: "invalid_request", 499: "invalid_request", 500: "service_unavailable"})


class TheTelegram(Base):
    def test_one_mark_inside_another(self):
        """O itálico dentro do negrito começa onde ele está no texto todo."""
        plain, spans = TG._parse("Leve *pão e _leite_ hoje*")
        self.assertEqual(plain, "Leve pão e leite hoje")
        self.assertEqual({plain[a:b] for a, b, _ in spans}, {"pão e leite hoje", "leite"})

    def test_how_telegram_counts(self):
        """Um emoji vale dois; o último de um só (o U+FFFF) ainda vale um."""
        self.assertEqual([TG.units(t) for t in ("abc", "a🎬", "a\uffff")], [3, 3, 2])
        self.assertEqual([TG._fits("🎬🎬🎬", 0, n) for n in (1, 2, 3, 4)], [0, 1, 1, 2])
        self.assertEqual(TG._fits("\uffff" * 3, 0, 2), 2)

    def test_where_it_breaks(self):
        """Entre palavras, quando o espaço está na segunda metade; senão, onde couber. O trecho marcado continua na outra parte."""
        parts = lambda text, n: [p for p, _ in TG.cut(text, [], n)]  # noqa: E731
        self.assertEqual(parts("abcde fghijkl", 10), ["abcde", "fghijkl"])
        self.assertEqual(parts("abcd fghijklm", 10), ["abcd fghij", "klm"])
        self.assertEqual(TG.cut("abcde fghij", [(0, 5, "bold"), (6, 11, "italic"), (3, 9, "code")], 7), [("abcde", [(0, 5, "bold"), (3, 5, "code")]), ("fghij", [(0, 5, "italic"), (0, 3, "code")])])
        self.assertEqual([spans for _, spans in TG.cut("abcde fghij", [(5, 11, "bold"), (0, 6, "italic")], 7)], [[(0, 5, "italic")], [(0, 5, "bold")]], "a marca que só encosta na parte não vai com ela")
        self.assertEqual(TG.entities("a🎬b", [(0, 2, "bold"), (2, 3, "code"), (1, 1, "italic")]), [{"type": "bold", "offset": 0, "length": 3}, {"type": "code", "offset": 3, "length": 1}])

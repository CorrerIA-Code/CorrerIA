"""A IA da casa (ai/home_ai.py), sem rede: quanto cada pedido demorou, a IA que não aceita a estrutura, os arquivos que não cabem num pedido só e a reserva quando a primeira falha."""
import base64
import contextlib
import io
import json
import unittest
import unittest.mock as mock
import urllib.error

from tests.base import import_server, temp_folder

import_server()
from ai import home_ai as H  # noqa: E402

MB = 1024 * 1024
CONFIG = {"ia_entidade": "ai_task.casa", "claude_modelo": "modelo-pedido", "claude_chave": "chave-inventada"}


class Clock:
    now = 1000.0

    def time(self):
        return self.now


class Base(unittest.TestCase):
    def setUp(self):
        self.clock, self.used, self.logs, self.posted, self.answers, self.cfg = Clock(), [], [], [], [], dict(CONFIG)
        for target, name, value in ((H, "time", self.clock), (H.settings, "TOKEN", "x"), (H.settings, "STATE", {"ia": None}), (H.settings, "log", lambda *a: self.logs.append(" ".join(map(str, a)))),
                                    (H.config, "load_config", lambda: self.cfg), (H, "NO_STRUCTURE", set()), (H.home_assistant, "ha_post", self.post), (H.home_assistant, "ai_name", lambda c, ent=None: self.name),
                                    (H.home_assistant, "count_usage", lambda kind, i, o, seconds, error=None, ia="": self.used.append((kind, seconds, ia))), (H, "MEDIA_ROOT", temp_folder(self)),
                                    (H.providers, "record_direct", lambda kind, model, usage, seconds, error: self.used.append((kind, seconds, model)))):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.name = "Claude da casa"

    def post(self, path, body, timeout):
        self.posted.append(body)
        self.clock.now += 3
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return {"service_response": {"data": a}}

    def took(self, seconds, f):
        def run(*a, **k):
            self.clock.now += seconds
            r = f(*a, **k) if callable(f) else f
            if isinstance(r, Exception):
                raise r
            return r
        return run

    @staticmethod
    def refuses(message, code=400):
        return urllib.error.HTTPError("http://casa", code, "x", {}, io.BytesIO(json.dumps({"message": message}).encode()))


class TheHome(Base):
    def test_how_long_it_took(self):
        """Os segundos do pedido e o nome da IA, no que deu certo e no que não deu."""
        for answer in ({"resposta": "oi"}, OSError("fora do ar")):
            self.answers = [answer]
            with contextlib.suppress(H.ia.AiError):
                H.call_ai("oi")
            self.assertEqual(self.used.pop(), ("conversa", 3, "Claude da casa"))

    def test_the_one_that_refuses_the_structure(self):
        """A que recusou a estrutura segue sem ela; a outra IA da casa continua com ela."""
        self.answers = [self.refuses("INVALID_ARGUMENT: schema"), {"resposta": "oi"}, {"resposta": "oi"}, {"resposta": "oi"}]
        self.assertEqual([H._call_ai("oi"), H._call_ai("oi")], [{"resposta": "oi"}] * 2)
        self.assertEqual(self.logs, ["IA: Claude da casa não aceitou a resposta estruturada (INVALID_ARGUMENT: schema); sigo sem ela."])
        self.cfg["ia_entidade"] = "ai_task.outra"
        H._call_ai("oi")
        self.assertEqual(["structure" in b for b in self.posted], [True, False, False, True])

    def test_an_empty_answer(self):
        """Uma resposta vazia, ou que não é texto nem campos, é pedida de novo sem a estrutura; sem nome, o registro diz «a padrão»."""
        self.name, self.cfg["ia_entidade"] = "", ""
        for empty in ({}, "", [1]):
            H.NO_STRUCTURE.clear()
            self.answers = [empty, "oi"]
            self.assertEqual(H._call_ai("oi"), "oi")
            self.assertEqual(self.logs.pop(), "IA: a padrão não devolveu a resposta estruturada; sigo sem ela.")
        H.NO_STRUCTURE.clear()
        self.answers = [self.refuses("", 400), "oi"]
        H._call_ai("oi")
        self.assertIn("estruturada (400)", self.logs.pop())


class TheResearch(Base):
    def test_by_a_key_of_the_house(self):
        """O modelo que respondeu de verdade e os segundos, também no erro."""
        error = H.provider_apis.ProviderError(500, "fora do ar")
        for answer, usage, model in (({"texto": "oi", "uso": {}}, None, "modelo-pedido"), ({"texto": "oi", "uso": {}, "modelo": "o-que-respondeu"}, None, "o-que-respondeu"), (error, {}, "modelo-pedido"),
                                     (error, {"modelo": "o-que-respondeu"}, "o-que-respondeu")):
            error.usage = usage or {}
            with mock.patch.object(H.provider_apis, "do_research", self.took(3, answer)), contextlib.suppress(H.ia.AiError):
                self.assertEqual(H.research_directly(self.cfg, "claude", "dólar"), "oi")
            self.assertEqual(self.used.pop(), ("pesquisa:claude", 3, model))

    def test_by_the_home(self):
        for name, answer, said in (("Claude da casa", "achei", None), ("Claude da casa", OSError("x"), "IA (Claude da casa): a pesquisa"), ("", OSError("x"), "IA (a padrão): a pesquisa")):
            self.name, self.answers = name, [answer]
            with mock.patch.object(H.context, "TAVILY", mock.Mock(search=lambda q: "")), mock.patch.object(H.answer, "ai_of", lambda c, what: ("ha", "ai_task.casa")), contextlib.suppress(H.ia.AiError):
                self.assertEqual(H.research_internet("dólar"), "achei")
            self.assertEqual(self.used.pop(), ("pesquisa", 3, name))
            self.assertTrue(said is None or self.logs.pop().startswith(said))


def photo(size=30, **k):
    return {"nome": "nota.jpg", "tipo": "image/jpeg", "b64": base64.b64encode(b"x" * size).decode(), **k}


class TheFiles(Base):
    def test_what_fits_in_one_request(self):
        """O do tamanho certo cabe; o maior diz quantos MB tem e quantos cabem."""
        self.assertEqual([len(g) for g in H._batches([photo(30), photo(30), photo(60), photo(3)], 60)], [2, 1, 1])
        with self.assertRaises(H.ia.AiError) as e:
            H._batches([photo(3 * MB)], 2 * MB)
        self.assertEqual(str(e.exception), "O arquivo nota.jpg tem 3 MB, e a IA lê até 2 MB de uma vez. Mande um menor ou divida o PDF.")

    def test_the_answers_together(self):
        """Cada resposta diz de quais arquivos é; as coisas que não são um arquivo não contam."""
        with mock.patch.object(H.ai_files, "attachments_fit", lambda prov: 60), mock.patch.object(H, "_read_group", lambda c, group, *a: f"{len(group)} lidos"):
            self.assertEqual(H.read_ai_file([photo(), photo(), 5, {"nome": "vazio"}, photo(60)], "?", ("ha", "")), "Arquivos 1 a 2 de 3:\n2 lidos\n\nArquivo 3 de 3:\n1 lidos")
            self.assertEqual(H.read_ai_file(photo(), "?", ("ha", "")), "1 lidos")
            self.assertRaises(H.ia.AiError, H.read_ai_file, [5], "?", ("ha", ""))

    def test_by_the_home(self):
        for name, answer, said in (("Claude da casa", "uma nota", None), ("Claude da casa", OSError("x"), "IA (Claude da casa): a leitura"), ("", OSError("x"), "IA (a padrão): a leitura")):
            self.name, self.answers = name, [answer]
            with contextlib.suppress(H.ia.AiError):
                self.assertEqual(H.read_ai_file(photo(), "?", ("ha", "ai_task.casa")), "uma nota")
            self.assertEqual(self.used.pop(), ("arquivo", 3, name))
            self.assertTrue(said is None or self.logs.pop().startswith(said))

    def test_by_a_key_and_the_reserve(self):
        """A chave que falha passa para a IA da casa escolhida, e a resposta diz quem leu."""
        with mock.patch.object(H.provider_apis, "generate", self.took(3, ("uma nota", {}, "o-que-respondeu"))):
            self.assertEqual(H.read_ai_file(photo(), "?", ("claude", "")), "uma nota")
        self.assertEqual(self.used.pop(), ("arquivo:claude", 3, "o-que-respondeu"))
        self.answers = ["da casa"]
        error = H.provider_apis.ProviderError(500, "fora do ar")
        error.usage = {"modelo": "o-que-caiu"}
        with mock.patch.object(H.provider_apis, "generate", self.took(3, error)), mock.patch.object(H.openrouter, "fallback", lambda c, e: "ha"), mock.patch.object(H.answer, "fallback_note", lambda other: f"por {other}"):
            self.assertEqual(H.read_ai_file(photo(), "?", ("claude", "")), "da casa\n\n(por ha)")
        self.assertEqual((self.posted[-1]["entity_id"], self.used[0]), ("ai_task.casa", ("arquivo:claude", 3, "o-que-caiu")))


if __name__ == "__main__":
    unittest.main()

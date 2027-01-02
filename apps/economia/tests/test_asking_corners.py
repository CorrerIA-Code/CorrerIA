"""O pedido à IA e a resposta dela, nos cantos: o JSON com sobra, para quem vai o arquivo, o que fica no Uso da IA e por que não respondeu."""
import importlib
import io
import json
import unittest
import urllib.error
from unittest import mock

from support import clean, server

GOOD = {"ofertas": [{"produto": "Café"}]}


class Asking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.R = importlib.import_module("ai.requests_economia")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_the_json_with_something_around(self):
        for text in (json.dumps(GOOD), "{\"ofertas\": [{\"produto\": \"Café\"},],}", json.dumps(GOOD) + ". Pronto", "Achei: " + json.dumps(GOOD), "```json\n" + json.dumps(GOOD) + "\n```", json.dumps(json.dumps(GOOD)), json.dumps(json.dumps(json.dumps(GOOD)))):
            self.assertEqual(self.R.extracts_json(text), GOOD, text)
        for text in ("não achei nada", "} {", "{"):
            with self.assertRaises(self.S.FormatError):
                self.R.extracts_json(text)

    def test_which_one_can_look_on_the_web(self):
        self.swap(self.R.central_ai, "is_central", lambda ent: ent.startswith("central."))
        self.swap(self.R, "ai_hubs", lambda cfg=None: [{"id": "central.a", "pesquisar": True}, {"id": "central.b"}])
        self.assertEqual([self.R.hub_research(e) for e in ("central.a", "central.b", "central.c", "ai_task.x")], [True, False, False, False])

    def old_option(self, stale, conv, researches=False, token="x", api="http://supervisor/core/api"):
        """A tarefa de IA que morava na aba Configuração do Home Assistant."""
        asked = []
        self.swap(self.S, "AI_OPTION", self.S.AI_OPTION)
        self.swap(self.R.settings, "HA_API", api)
        self.swap(self.R.settings, "AI_OPTION", self.S.DATA + "/nao-existe-" + str(len(self.log)) + stale + conv)
        self.swap(self.R.home_assistant, "ha_token", lambda: token)
        self.swap(self.R.central_ai, "is_central", lambda ent: ent.startswith("central."))
        self.swap(self.R, "hub_research", lambda ent, cfg=None: researches)
        self.swap(self.R.urllib.request, "urlopen", lambda req, timeout: asked.append(1) or io.BytesIO(json.dumps({"data": {"options": {"ai_task_entity": stale}}}).encode()))
        self.S.write_config({"ia": {"conversa": conv} if conv else {}})
        self.R.migrate_ai_option()
        ai = self.S.load_config().get("ia") or {}
        return len(asked), ai.get("conversa") or "", ai.get("busca") or ""

    def test_the_option_of_before(self):
        agent = "conversation.gemini"
        self.assertEqual(self.old_option(agent, "central.a", researches=True), (1, "central.a", ""), "a escolhida já pesquisa")
        self.assertEqual(self.old_option(agent, "central.b"), (1, "central.b", agent))
        self.assertEqual(self.old_option("ai_task.x", ""), (1, "ai_task.x", ""))
        self.assertEqual(self.old_option("ai_task.x", "", api="http://casa.example/api")[0], 0, "fora do Supervisor não há o que ler")
        self.assertEqual(self.old_option("ai_task.x", "", token="")[0], 0)

    def asks(self, entity, files):
        used, sent = [], []
        self.swap(self.R.options, "is_ai_enabled", lambda cfg=None: True)
        self.swap(self.R, "chosen_ai", lambda usage: entity)
        self.swap(self.R.central_ai, "is_central", lambda ent: ent.startswith("central."))
        self.swap(self.R, "_attachments_media", lambda files, prefix, done: [f"media-{i}" for i in range(len(files))])
        self.swap(self.R, "_call_ai_task", lambda name, what, attachments, usage, ent, files, expense: sent.append((attachments, files)) or GOOD)
        self.swap(self.R.usage, "records_usage", lambda *a: used.append(a))
        self.R.call_ai_task("Ler", "12345", None, "encarte", files)
        name, ent, asked, out, attached, seconds, result, expense = used[0]
        self.assertTrue(0 <= seconds < 60)
        return sent[0], (asked, attached, result)

    def test_where_the_files_go(self):
        """Com a IA do CorrerIA, o arquivo vai direto; com a do Home Assistant, pela pasta de mídia. Nos dois, conta no Uso da IA."""
        self.assertEqual(self.asks("central.a", [b"1", b"2"]), ((None, [b"1", b"2"]), (5, 2, "ok")))
        self.assertEqual(self.asks("ai_task.x", [b"1", b"2"]), ((["media-0", "media-1"], []), (5, 2, "ok")))

    def refused(self, code, body, token="x"):
        self.swap(self.R.home_assistant, "ha_token", lambda: token)
        self.swap(self.R.central_ai, "is_central", lambda ent: False)
        self.swap(self.R.urllib.request, "urlopen", mock.Mock(side_effect=urllib.error.HTTPError("http://casa.example", code, "x", {}, io.BytesIO(body))))
        with self.assertRaises(self.S.SearchError) as caught:
            self.R._call_ai_task("Ler", "x", None, "busca", "ai_task.x")
        return caught.exception

    def test_why_it_did_not_answer(self):
        for body in (b"Entity ai_task.x", b"Service not found"):
            self.assertIn("não tem nenhuma IA", str(self.refused(400, body)))
        self.assertIsInstance(self.refused(429, b"espere"), self.S.QuotaError)
        self.assertNotIsInstance(self.refused(500, b"caiu"), self.S.QuotaError)
        self.assertEqual(str(self.refused(500, b"", token="")), self.S.NO_HA_ACCESS)


if __name__ == "__main__":
    unittest.main()

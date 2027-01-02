"""O que se guarda e o que se manda, no limite: a conversa na hora em que sai, o tamanho dos anexos, o que foi apagado ontem, os celulares de cada pessoa e a opção que só quem administra muda. Casa inventada."""
import base64
import copy
import threading
import unittest
import unittest.mock as mock
from datetime import datetime, timedelta

from tests.base import import_server, temp_folder
S = import_server()
from ai import ai_files  # noqa: E402
from integrations import notify_correria  # noqa: E402
from services import access, messages, notice_buttons, number_options  # noqa: E402
from services.kept_list import KeptList  # noqa: E402

MB = 1048576


class TheConversation(unittest.TestCase):
    NUMBER = "5531900000000"

    def setUp(self):
        self.kept = {"whatsapp": {}, "ultimo_app": {}}
        self.folder, self.key = messages._place(self.NUMBER)
        self.kept.setdefault(self.folder, {})
        for name, new in (("read_conversations", lambda: copy.deepcopy(self.kept)), ("_write_if_opened", self.write)):
            p = mock.patch.object(messages, name, new)
            p.start()
            self.addCleanup(p.stop)

    def write(self, c):
        self.kept = c

    def test_until_when_it_remembers(self):
        """A mensagem da hora exata do limite ainda conta."""
        now = datetime(2026, 11, 8, 12, 0)
        at = lambda s: (now - timedelta(hours=12, seconds=s)).isoformat(timespec="seconds")  # noqa: E731
        self.kept[self.folder][self.key] = [{"papel": "eu", "texto": t, "em": at(s)} for t, s in (("velha", 1), ("no limite", 0), ("nova", -60))] + [{"papel": "eu", "texto": "sem hora"}]
        with mock.patch.object(messages, "datetime", mock.Mock(now=lambda: now)), mock.patch.object(number_options, "chosen", {"conversa_horas": 12, "conversa_mensagens": 16}.get):
            self.assertEqual([m["texto"] for m in messages.history_log(self.NUMBER)], ["no limite", "nova"])

    def test_how_much_is_kept(self):
        """O dobro do maior número que a casa pode escolher."""
        most = number_options.NUMBERS["conversa_mensagens"].high * 2
        for n in range(most):
            messages.store_conversation(self.NUMBER, f"p{n}", f"r{n}")
        rows = self.kept[self.folder][self.key]
        self.assertEqual((len(rows), rows[-1]["texto"], rows[0]["texto"]), (most, f"r{most - 1}", f"p{most // 2}"))

    def test_to_forget(self):
        """Some a conversa, com ou sem um último módulo anotado; e o último módulo, com ou sem conversa."""
        messages.store_conversation(self.NUMBER, "oi", "olá")
        messages.forget(self.NUMBER)
        self.assertEqual(self.kept[self.folder], {})
        messages.store_conversation(self.NUMBER, "oi", "olá", {"app": "gerencia"})
        self.kept[self.folder].clear()
        messages.forget(self.NUMBER)
        self.assertEqual(self.kept["ultimo_app"], {})

    def test_the_number_in_the_log(self):
        self.assertEqual([messages.mask(n) for n in ("12345678", "123456789", self.NUMBER)], ["12345678", "+1234•••6789", "+5531•••0000"])


class TheFiles(unittest.TestCase):
    def test_how_much_fits(self):
        """Três quartos do pedido de cada IA: 128 MB no Claude, 50 no ChatGPT e no Gemini, 20 nas outras."""
        self.assertEqual([ai_files.attachments_fit(p) for p in ("claude", "chatgpt", "gemini", "casa")], [96 * MB, 39321600, 39321600, 15 * MB])
        self.assertEqual(ai_files.attachments_mb(), 37)

    def test_the_exact_size(self):
        file = lambda n: [{"nome": "nota.pdf", "tipo": "application/pdf", "base64": base64.b64encode(b"x" * n).decode()}]  # noqa: E731
        self.assertEqual(len(ai_files.check_attachments(file(2 * MB), 2 * MB)), 1)
        for n, most in ((2 * MB + 1, 2 * MB), (0, 2 * MB)):
            with self.assertRaisesRegex(ValueError, "até 2 MB ao todo"):
                ai_files.check_attachments(file(n), most)
        with mock.patch.object(ai_files, "attachments_mb", lambda: 1):
            self.assertEqual(len(ai_files.check_attachments(file(MB))), 1)
            with self.assertRaisesRegex(ValueError, "até 1 MB"):
                ai_files.check_attachments(file(MB + 1))


class TheList(unittest.TestCase):
    def test_what_was_erased_yesterday(self):
        """Volta pelo Desfazer por um dia, e a linha torta não leva a lista."""
        class Notes(KeptList):
            LIST, NOT_THERE = "notas", "Não está mais na lista."

            def _clean(self, item):
                return {"id": item["id"], "apagada": item.get("apagada", 0)}
        kept = {"notas": [5, {"id": "a", "apagada": 1000}, {"id": "b"}, {"sem": 1}]}
        time = [1000 + 86399]
        notes = Notes(lambda: kept, kept.update, kept.update, now=lambda: time[0])
        notes.bring_back("a")
        self.assertEqual([x["id"] for x in notes.items()], ["a", "b"])
        kept["notas"][0]["apagada"] = 1000
        time[0] += 1
        with self.assertRaisesRegex(ValueError, "não está mais|Não está mais"):
            notes.bring_back("a")


class ThePhones(unittest.TestCase):
    def test_the_strange_answers(self):
        self.assertEqual(notify_correria.devices([5, "abc", ["device_tracker.x", "Celular", ["mobile_app"]], ["device_tracker.y", None, None], [1, 2, 3], ["device_tracker.z", "TV"]]),
                         {"device_tracker.x": {"nome": "Celular", "app": True}, "device_tracker.y": None})
        people = notify_correria.people_list([5, {"entity_id": "person.ana", "state": "home", "attributes": {"friendly_name": "Ana"}}, {"entity_id": "light.sala"}], {}, None)
        self.assertEqual([p["nome"] for p in people], ["Ana"])

    def test_one_listener(self):
        """Quem ouve o toque nos botões é um só, e volta se caiu."""
        b = notice_buttons.Buttons(temp_folder() + "/botoes.json", listen=None)
        b.is_ready.set()
        ended, runs = threading.Event(), []
        b._loop_run = lambda: (runs.append(1), ended.wait(10))
        b._listening()
        b._listening()
        self.assertEqual(len(runs), 1)
        ended.set()
        b.row.join(10)
        b._listening()
        b.row.join(10)
        self.assertEqual(len(runs), 2)


class WhoManages(unittest.TestCase):
    def test_an_option_of_who_manages(self):
        """Com outro valor, só quem administra; com o de agora, que a tela manda junto, qualquer um."""
        with mock.patch.object(access.config, "load_config", lambda: {"tunel": "", "aprovar": "u-ana", "mcp": True}), mock.patch.object(access.admin_only, "manages", lambda ask, user, dev: user == "u-ana"):
            refused = lambda body, user="u-beto": access.refuse_options(body, user)  # noqa: E731
            self.assertEqual([refused({"aprovar": "u-beto"})[0], refused({"mcp": False})[0], refused({"tunel": "x", "mcp": True})[0]], [403] * 3)
            self.assertEqual([refused({"aprovar": "u-ana", "mcp": True, "tunel": ""}), refused({"outra": 1}), refused({"mcp": False}, "u-ana")], [None] * 3)

    def test_who_programs(self):
        for route in ("/api/programar", "/api/programar/pedir", "/api/programar/baixar"):
            self.assertIn("programa por aqui", access.LOCAL_ADMIN_ONLY[route])

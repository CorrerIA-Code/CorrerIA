"""O Telegram: o texto com o formato, a API de bots, o token que não aparece em lugar nenhum, o código que liga uma pessoa, a escuta e a conversa pelo mesmo
caminho do WhatsApp. O Telegram e o GerencIA são de mentira; pessoas inventadas (Ana e Beto)."""
import contextlib
import io
import json
import os
import re
import stat
import threading
import time
import unittest
import zipfile
import unittest.mock as mock

from tests import test_server as TS
from tests.base import says_who_manages, temp_folder, via_panel, free_port
from tests.fake_telegram import ANA, BETO, STRANGER, TOKEN, FakeTelegram, message, tap
from helpers import messengers, telegram_text
from integrations import telegram, telegram_account
from services import telegram_inbox

S = TS.S
A, B = messengers.telegram_address(ANA["id"]), messengers.telegram_address(BETO["id"])


class TextTest(unittest.TestCase):
    def sent(self, text, limit=4096):
        return [(part, telegram_text.entities(part, spans)) for part, spans in telegram_text.cut(*telegram_text.parse(text), limit)]

    def test_bold_italic_code_and_lists(self):
        self.assertEqual(self.sent("*Total*: R$ 10 _hoje_\n- arroz\n* feijão\n`x*y*`"), [("Total: R$ 10 hoje\n• arroz\n• feijão\nx*y*", [
            {"type": "bold", "offset": 0, "length": 5}, {"type": "italic", "offset": 13, "length": 4}, {"type": "code", "offset": 35, "length": 4}])])

    def test_one_mark_inside_another(self):
        self.assertEqual(self.sent("*o total _de hoje_ é 10*"), [("o total de hoje é 10", [{"type": "bold", "offset": 0, "length": 20}, {"type": "italic", "offset": 8, "length": 7}])])

    def test_what_only_looks_like_a_mark_stays_as_written(self):
        for text in ("2*3*4", "nota_fiscal_dezembro.pdf", "a * b * c", "<b>oi</b> & [x](y) \\ {} #1", "5 * sem fim", "_", "*", "`"):
            self.assertEqual(self.sent(text), [(text, [])], text)

    def test_the_position_counts_an_emoji_as_two(self):
        self.assertEqual(self.sent("😀 *oi* 😀")[0][1], [{"type": "bold", "offset": 3, "length": 2}])

    def test_a_long_text_goes_in_parts_and_loses_nothing(self):
        text = "\n\n".join(["parágrafo com *negrito* " * 20] * 30)
        parts = self.sent(text, 1000)
        self.assertGreater(len(parts), 5)
        self.assertTrue(all(telegram_text.units(p) <= 1000 for p, _ in parts))
        self.assertEqual(" ".join(p for p, _ in parts).split(), text.replace("*", "").split())
        for part, marks in parts:
            self.assertEqual({part[m["offset"]:m["offset"] + m["length"]] for m in marks}, {"negrito"})

    def test_a_mark_cut_in_the_middle_goes_on_in_the_next_part(self):
        self.assertEqual([(len(p), m) for p, m in self.sent("*" + "x" * 25 + "*", 10)], [(n, [{"type": "bold", "offset": 0, "length": n}]) for n in (10, 10, 5)])
        self.assertEqual([telegram_text.units(p) for p, _ in self.sent("😀" * 6, 5)], [4, 4, 4], "um emoji não parte ao meio")
        self.assertEqual(self.sent("  "), [])


class WithTelegram(TS.Base):
    """Uma casa com o Telegram ligado. IN_LINE: cada mensagem é tratada na hora, sem a linha à parte de cada pessoa."""
    IN_LINE = True

    def setUp(self):
        super().setUp()
        self.telegram = FakeTelegram()
        self.addCleanup(self.telegram.close)
        self.account = telegram_account.TelegramAccount(os.path.join(temp_folder(self), "telegram.json"), lambda: self.telegram.url, S.log)
        self.inbox = telegram_inbox.Inbox()
        self.addCleanup(self.stop)
        self.logged = []
        self.swap(S.context, "TELEGRAM", self.account)
        self.swap(telegram_inbox, "INBOX", self.inbox)
        if self.IN_LINE:
            self.swap(self.inbox, "_queue", lambda address, work: work())
        self.swap(S.settings, "log", lambda *a: self.logged.append(" ".join(map(str, a))))
        for memory in (S.PHOTOS, S.ACTIVE_ROUNDS, S.WA_ROUNDS, S.ALBUM, S.SCAM_ASKS, S.SCAM_PHOTO):
            memory.clear()
            self.addCleanup(memory.clear)

    def stop(self):
        self.inbox._turn += 1
        self.inbox._wake.set()

    def swap(self, where, name, value):
        p = mock.patch.object(where, name, value)
        p.start()
        self.addCleanup(p.stop)

    def connect(self, *people):
        """O token salvo e as contas ligadas, sem a escuta: cada teste entrega a mensagem na mão."""
        with mock.patch.object(self.inbox, "listen", lambda *a: None):
            S.save_config({"telegram_on": True})
            self.account.set_token(TOKEN)
        for person, who in people:
            self.assertEqual(self.account.link(self.account.new_code(person), who["id"], who["first_name"]), person)
        self.bot = self.account.bot()
        self.telegram.calls.clear()

    def receive(self, update):
        """Entrega uma novidade; devolve o que o bot respondeu."""
        n = len(self.telegram.sent())
        self.inbox.receive(update, self.bot)
        return [text for _, text in self.telegram.sent()[n:]]

    def say(self, text, sender=ANA, **more):
        return self.receive(message(sender, text=text, **more))

    def nothing_leaked(self, *more):
        """O token não está no registro do app, nas conversas guardadas nem no que a tela recebe."""
        everything = "\n".join([*self.logged, json.dumps(S.read_conversations(), ensure_ascii=False), json.dumps(S.app_state(), ensure_ascii=False), *more])
        for secret in (TOKEN, TOKEN.split(":")[1]):
            self.assertNotIn(secret, everything)


class BotTest(WithTelegram):
    """O cliente da API."""

    def setUp(self):
        super().setUp()
        self.bot = telegram.Bot(TOKEN, self.telegram.url)

    def failure(self, call, *args, **kw):
        with self.assertRaises(telegram.TelegramError) as caught:
            call(*args, **kw)
        for text in (str(caught.exception), caught.exception.technical, repr(caught.exception)):
            self.assertNotIn(TOKEN, text)
            self.assertNotIn("xxxxx", text)
        return caught.exception

    def test_text(self):
        self.bot.send_text(A, "Você gastou **R$ 10**.")
        self.assertEqual(self.telegram.calls, [("sendMessage", {"chat_id": ANA["id"], "text": "Você gastou R$ 10.", "entities": [{"type": "bold", "offset": 12, "length": 5}],
                                                            "link_preview_options": {"is_disabled": True}})])

    def test_a_long_answer_goes_in_parts_with_the_buttons_on_the_last(self):
        self.bot.send_buttons(A, "\n\n".join(["palavra " * 100] * 12), (("sim:1a2b3c4d", "Sim"), ("nao:1a2b3c4d", "Não")))
        sent = [body for _, body in self.telegram.calls]
        self.assertEqual(len(sent), 3)
        self.assertTrue(all(len(body["text"]) <= 4096 for body in sent))
        self.assertEqual(["reply_markup" in body for body in sent], [False, False, True])
        self.assertEqual(self.telegram.buttons(), [[("sim:1a2b3c4d", "Sim"), ("nao:1a2b3c4d", "Não")]])

    def test_the_limit_is_the_one_telegram_says(self):
        """O tamanho máximo mudou no Telegram: a mensagem parte de novo, sem uma versão nova do módulo."""
        self.telegram.fail["sendMessage"] = lambda body: (400, {"ok": False, "error_code": 400, "description": "Bad Request: message is too long"}) if len(body["text"]) > 1500 else None
        text = "\n\n".join(["palavra " * 100] * 10)
        self.bot.send_buttons(A, text, (("sim", "Sim"),))
        accepted = [body for _, body in self.telegram.calls if len(body["text"]) <= 1500]
        self.assertEqual(" ".join(body["text"] for body in accepted).split(), text.split())
        self.assertEqual([i for i, body in enumerate(accepted) if "reply_markup" in body], [len(accepted) - 1])

    def test_telegram_asks_to_wait(self):
        answers = [(429, {"ok": False, "error_code": 429, "description": "Too Many Requests: retry after 3", "parameters": {"retry_after": 3}}), None]
        self.telegram.fail["sendMessage"] = lambda body: answers.pop(0)
        with mock.patch.object(telegram.time, "sleep") as sleep:
            self.bot.send_text(A, "oi")
        sleep.assert_called_once_with(3)
        self.assertEqual(len(self.telegram.sent()), 2)
        self.telegram.fail["sendMessage"] = (429, {"ok": False, "error_code": 429, "description": "x", "parameters": {"retry_after": 900}})
        error = self.failure(self.bot.send_text, A, "oi")
        self.assertEqual((str(error), error.wait), (telegram.REASONS[429], 900), "uma espera longa não segura a fila")

    def test_the_token_is_never_in_an_error(self):
        closed = telegram.Bot(TOKEN, f"http://127.0.0.1:{free_port()}", timeout=2)
        self.assertEqual(str(self.failure(closed.call, "getMe")), telegram.NO_ANSWER)
        self.assertEqual(str(self.failure(closed.download, "F1")), telegram.NO_FILE)
        self.telegram.fail["getMe"] = (400, {"ok": False, "description": f"Bad Request at /bot{TOKEN}/getMe"})
        self.assertIn("•••", self.failure(self.bot.call, "getMe").technical)
        with mock.patch.object(telegram, "_open", side_effect=telegram.urllib.error.URLError(f"https://api.telegram.org/bot{TOKEN}/getMe")):
            self.assertIn("•••", self.failure(self.bot.call, "getMe").technical)
        self.assertIn("Falta o token", str(self.failure(telegram.Bot("", self.telegram.url).call, "getMe")))

    def test_strange_answers(self):
        for answer in ((200, "não é json"), (200, "[1]"), (502, "<html>"), (200, {"ok": False})):
            self.telegram.fail["getMe"] = answer
            self.assertEqual(str(self.failure(self.bot.check)), telegram.NO_ANSWER, answer)
        self.telegram.fail["getMe"] = (200, {"ok": True, "result": {"id": "1", "username": "x"}})
        self.failure(self.bot.check)
        self.telegram.fail["getUpdates"] = (200, {"ok": True, "result": {"x": 1}})
        self.assertEqual(self.bot.updates(), [])

    def test_a_redirect_does_not_carry_the_token(self):
        other = TS.FakeServer()
        self.addCleanup(other.close)
        self.telegram.route_list[f"/bot{TOKEN}/getMe"] = (302, "", {"Location": other.url + "/pegou"})
        self.failure(self.bot.call, "getMe")
        self.assertEqual(other.requests, [])

    def test_the_file(self):
        self.telegram.file("F1", b"\xff\xd8foto")
        self.assertEqual(self.bot.download("F1"), (b"\xff\xd8foto", ""))
        with mock.patch.object(telegram.tables, "service_limit", lambda service, field: 0):
            self.assertEqual(str(self.failure(self.bot.download, "F1")), telegram.BIG_FILE)
        self.assertEqual(str(self.failure(self.bot.download, "F2")), telegram.NO_FILE, "o arquivo não está mais lá")
        self.telegram.fail["getFile"] = (400, {"ok": False, "description": "Bad Request: file is too big"})
        self.assertEqual(str(self.failure(self.bot.download, "F1")), telegram.BIG_FILE)
        for path in ("../getMe", "/etc/passwd", ""):
            self.telegram.fail["getFile"] = (200, {"ok": True, "result": {"file_path": path}})
            self.assertEqual(str(self.failure(self.bot.download, "F1")), telegram.NO_FILE)

    def test_half_a_file_is_not_a_file(self):
        self.telegram.route_list[f"/file/bot{TOKEN}/photos/F1.jpg"] = lambda h, body: (200, b"x" * 70_000)
        whole = telegram.Bot._read

        def cut(bot, request, timeout, limit):
            if "/file/" in request.full_url:
                raise telegram.http.client.IncompleteRead(b"x" * 10, 100)
            return whole(bot, request, timeout, limit)
        with mock.patch.object(telegram.Bot, "_read", cut):
            self.assertEqual(str(self.failure(self.bot.download, "F1")), telegram.NO_FILE)


class AccountTest(WithTelegram):
    """O token e o código que liga uma pessoa."""

    def test_the_token_is_checked_and_stays_on_the_server(self):
        self.connect()
        e = S.app_state()["telegram"]
        self.assertEqual((e["on"], e["token"], e["bot"], e["botfather"]), (True, "••••xxxx", {"name": "Casa de Exemplo", "username": "casa_exemplo_bot", "url": "https://t.me/casa_exemplo_bot"},
                                                                          "https://t.me/BotFather"))
        self.assertEqual([(p["name"], p["account"], p["gone"]) for p in e["people"]], [("Ana", "", False), ("Beto", "", False)])
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(os.stat(self.account.path).st_mode), 0o600)
        self.nothing_leaked()

    def test_a_bad_token_is_not_saved(self):
        for bad, why in (("", "incompleto"), ("oi", "incompleto"), ("123456789:curto", "incompleto"), (TOKEN[:-1] + "y", "recusou o token"), (TOKEN[:-1] + "z", "recusou o token")):
            with self.subTest(bad[-6:]), self.assertRaisesRegex(ValueError, why):
                self.account.set_token(bad)
        self.telegram.webhook = "https://outro.exemplo/bot"
        with self.assertRaisesRegex(ValueError, "Outro programa usa esse bot"):
            self.account.set_token(TOKEN)
        self.account.address = lambda: f"http://127.0.0.1:{free_port()}"
        with self.assertRaisesRegex(ValueError, "não respondeu"):
            self.account.set_token(TOKEN)
        self.assertEqual(self.account.read(), {"token": "", "bot": {}, "people": {}})
        self.assertIsNone(self.account.bot())
        self.nothing_leaked()

    def test_the_code_in_a_message(self):
        for text, code in (("K7M2-9QXP", "K7M29QXP"), ("/start K7M29QXP", "K7M29QXP"), ("/start@casa_exemplo_bot k7m29qxp", "K7M29QXP"), (" k7m2 9qxp ", "K7M29QXP"), ("obrigado", ""),
                           ("K7M29QX", ""), ("/start", ""), (None, ""), ("K7M2-9QXP e mais um texto", "")):
            self.assertEqual(telegram_account.code_in(text), code, text)

    def test_the_code_works_once_and_for_ten_minutes(self):
        self.connect()
        clock = [1000.0]
        self.account.now = lambda: clock[0]
        first = self.account.new_code("person.ana")
        second = self.account.new_code("person.ana")
        self.assertEqual(self.account.link(first, 1, "X"), "", "o código novo derruba o de antes")
        clock[0] += telegram_account.CODE_LASTS + 1
        self.assertEqual(self.account.link(second, 1, "X"), "", "vencido")
        third = self.account.new_code("person.ana")
        self.assertEqual(self.account.link(third, 1, "Ana"), "person.ana")
        self.assertEqual(self.account.link(third, 2, "X"), "", "já usado")
        self.assertEqual((self.account.person_of(1), self.account.person_of(2)), ("person.ana", ""))
        with open(self.account.path, encoding="utf-8") as f:
            self.assertNotIn(third, f.read())

    def test_guessing_ends_the_codes(self):
        self.connect()
        code = self.account.new_code("person.ana")
        for _ in range(telegram_account.MAX_WRONG):
            self.account.link("BBBBBBBB", 1, "X")
        self.assertEqual(self.account.link(code, 1, "X"), "")

    def test_an_account_belongs_to_one_person(self):
        self.connect(("person.ana", ANA))
        self.assertEqual(self.account.link(self.account.new_code("person.beto"), ANA["id"], "Ana"), "person.beto")
        self.assertEqual(list(self.account.read()["people"]), ["person.beto"])

    def test_only_who_manages_the_house_connects_people(self):
        says_who_manages(self, S)
        self.connect(("person.beto", BETO))
        server = TS.ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()

        def post(route, body, who):
            status, data = TS.request_url(f"http://127.0.0.1:{server.server_address[1]}/api/{route}", "POST", body, {"X-Remote-User-Id": who})
            return status, json.loads(data)
        with via_panel(S), mock.patch.object(self.inbox, "listen", lambda *a: None), mock.patch.object(S.ACCESS, "all_items", True), \
                mock.patch.object(S, "ha_people", lambda: [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana"}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto"}]):
            for route, body in (("token", {"token": TOKEN}), ("forget", {}), ("link", {"person": "person.beto"}), ("unlink", {"person": "person.beto"})):
                self.assertEqual(post("telegram/" + route, body, "u-beto")[0], 403, route)
            self.assertIn("person.beto", self.account.read()["people"])
            status, r = post("telegram/link", {"person": "person.ana"}, "u-ana")
            self.assertEqual((status, r["person"], r["seconds"]), (200, "person.ana", 600))
            self.assertRegex(r["code"], r"^[A-Z2-9]{4}-[A-Z2-9]{4}$")
            self.assertEqual(r["url"], "https://t.me/casa_exemplo_bot?start=" + r["code"].replace("-", ""))
            self.assertNotIn(r["code"], json.dumps(S.app_state()), "quem abre o CorrerIA e não administra não vê o código")
            self.assertEqual(post("telegram/link", {"person": "person.ninguem"}, "u-ana"), (400, {"erro": "Essa pessoa não está mais na casa."}))
            status, r = post("telegram/unlink", {"person": "person.beto"}, "u-ana")
            self.assertEqual((status, [p["account"] for p in r["telegram"]["people"]]), (200, ["", ""]))
            self.assertEqual(post("telegram/token", {"token": TOKEN}, "u-ana")[0], 200)
            self.assertEqual(post("telegram/outra", {}, "u-ana")[0], 404)
            self.assertIsNone(post("telegram/forget", {}, "u-ana")[1]["telegram"]["bot"])
            self.assertEqual(post("telegram/link", {"person": "person.ana"}, "u-ana"), (400, {"erro": "Salve antes o token do bot."}))
        self.assertFalse(os.path.exists(self.account.path))

    def test_the_token_and_the_people_stay_out_of_the_export(self):
        self.connect(("person.ana", ANA))
        with zipfile.ZipFile(io.BytesIO(S.export_zip())) as z:
            inside = "".join(z.read(n).decode() for n in z.namelist())
        self.assertNotIn(TOKEN, inside)
        self.assertNotIn(str(ANA["id"]), inside)

    def test_someone_who_left_the_house_can_still_be_disconnected(self):
        self.connect(("person.ana", ANA))
        self.account.link(self.account.new_code("person.carla_souza"), 5, "Carla")
        gone = S.app_state()["telegram"]["people"][-1]
        self.assertEqual(gone, {"id": "person.carla_souza", "name": "Carla Souza", "account": "Carla", "gone": True})
        telegram_inbox.answer_screen("/api/telegram/unlink", {"person": gone["id"]})
        self.assertEqual(len(S.app_state()["telegram"]["people"]), 2)

    def test_a_table_never_sends_the_token_elsewhere(self):
        good = S.tables.OTHERS.data("service-addresses")
        for bad in ("https://api.telegram.org.exemplo.com", "http://api.telegram.org", "https://exemplo.com", "https://api.telegram.org/"):
            with self.subTest(bad), self.assertRaises(ValueError):
                S.tables.OTHERS.valid["service-addresses"]({**good, "telegram": bad})
        self.assertEqual(S.tables.address("telegram"), "https://api.telegram.org")


class ConversationTest(WithTelegram):
    """A conversa: o mesmo caminho do WhatsApp, com quem a casa ligou."""

    def setUp(self):
        super().setUp()
        self.connect(("person.ana", ANA))
        self.app = TS.FakeApp("GerencIA")
        self.addCleanup(self.app.close)
        self.app.publish(S.SHARE_DIR, "gerencia")

    ia, CREATE = TS.TestWithTools.ia, TS.TestWithTools.CREATE

    def test_it_reads_and_answers(self):
        self.ia({"chamar": [{"ferramenta": "gerencia_resumo", "argumentos": {}}]}, {"resposta": "Você tem **3 contas**."}, {"resposta": "Ontem, 2."})
        self.assertEqual(self.say("O que vence?"), ["Você tem 3 contas."])
        self.assertEqual(self.telegram.calls[-1][1]["entities"], [{"type": "bold", "offset": 9, "length": 8}])
        self.assertIn("pelo Telegram", self.fake.requests[0])
        self.assertIn("que pelo Telegram você ajuda só com os módulos", self.fake.requests[0])
        self.assertIn("Quem está conversando: Ana", self.fake.requests[0])
        self.assertEqual((self.app.done[0]["cliente"], self.app.done[0]["pessoa"]), ("Telegram", {"id": "person.ana", "nome": "Ana"}))
        self.assertEqual(self.say("e ontem?"), ["Ontem, 2."])
        self.assertIn("IA [usou: gerencia_resumo {}]: Você tem **3 contas**.", self.fake.requests[2], "a conversa vai junto")
        self.assertEqual([m["texto"] for m in S.history_log(A)][::2], ["O que vence?", "e ontem?"])
        self.assertEqual((S.history_log(B), S.read_conversations()["conversas"]), ([], {}), "cada pessoa a sua, e fora da do WhatsApp")
        e = S.app_state()
        self.assertEqual([(r["tipo"], r["quem"]) for r in e["telegram"]["messages"]], [("enviada", "Ana"), ("recebida", "Ana")] * 2)
        self.assertEqual(e["registro"], [], "as Últimas mensagens do WhatsApp são só dele")
        self.nothing_leaked()

    def test_the_change_waits_for_the_yes(self):
        self.ia(TS.POST)
        self.assertEqual(self.say("lança 32,50 de feira"), ["Vou fazer isto:\n• Lançar R$ 32,50 de Feira hoje\n\nToque em Sim para confirmar."])
        code = S.pending_id(A)
        self.assertEqual(self.telegram.buttons(), [[(f"sim:{code}", "Sim"), (f"nao:{code}", "Não")]])
        self.assertEqual(self.app.done, [])
        self.assertEqual(self.receive(tap(f"sim:{code}", message_id=77)), ["Feito!\n• Lançado: Feira · R$ 32.5."])
        self.assertEqual(self.app.done[-1]["argumentos"], {"descricao": "Feira", "valor": 32.5})
        calls = [c for c in self.telegram.calls if c[0] in ("answerCallbackQuery", "editMessageReplyMarkup")]
        self.assertEqual([c[0] for c in calls], ["answerCallbackQuery", "editMessageReplyMarkup"])
        self.assertEqual(calls[1][1], {"chat_id": ANA["id"], "message_id": 77}, "os botões saem: já foi respondida")
        self.assertEqual(self.receive(tap(f"sim:{code}")), [S.NO_WAIT], "o segundo toque não faz de novo nem gasta a IA")
        self.assertEqual((len(self.app.done), len(self.fake.requests)), (1, 1))

    def test_the_yes_and_the_no_by_text(self):
        self.ia(TS.POST, TS.POST)
        self.say("lança 32,50 de feira")
        self.assertEqual(self.say("não"), ["Tudo bem, não mudei nada."])
        self.say("lança 32,50 de feira")
        self.assertTrue(self.say("Sim!")[0].startswith("Feito!"))
        self.assertEqual(len(self.app.done), 1)

    def test_the_button_of_an_old_message_does_not_confirm_another_change(self):
        self.ia(TS.POST, TS.RENT)
        self.say("lança 32,50 de feira")
        old = S.pending_id(A)
        self.say("lança 2500 de aluguel")
        self.assertEqual(self.receive(tap(f"sim:{old}")), [S.SWAPPED])
        self.assertEqual(self.app.done, [])
        for strange in ("sim:xyz", "apaga", "sim:1a2b3c4d5", "", "SIM"):
            self.assertEqual(self.receive(tap(strange)), [], strange)
        self.assertTrue(self.receive(tap(f"sim:{S.pending_id(A)}"))[0].startswith("Feito!"))
        self.assertEqual([f["argumentos"]["descricao"] for f in self.app.done], ["Aluguel"])

    def test_a_tap_that_comes_without_the_message(self):
        """Desde a API 10.5, um bot pode receber o toque sem a mensagem."""
        self.ia(TS.POST)
        self.say("lança 32,50 de feira")
        t = tap(f"sim:{S.pending_id(A)}")
        del t["callback_query"]["message"]
        self.assertTrue(self.receive(t)[0].startswith("Feito!"))

    def test_someone_nobody_connected_gets_one_sentence_and_no_ai(self):
        self.ia()
        self.assertEqual(self.say("Quanto a Ana gastou?", STRANGER), [telegram_inbox.NOT_LINKED])
        self.assertEqual(self.say("responde!", STRANGER), [], "uma frase só")
        self.assertEqual(self.receive(tap("sim:1a2b3c4d", STRANGER)), [])
        self.assertEqual((self.fake.requests, self.app.done, S.read_conversations()["telegram"]), ([], [], {}))
        self.assertEqual([(r["tipo"], r["quem"]) for r in S.app_state()["telegram"]["messages"]], [("bloqueada", "Fulano")])
        self.assertNotIn(str(STRANGER["id"]), "\n".join(self.logged) + json.dumps(S.app_state()))

    def test_the_code_connects_and_greets(self):
        self.assertEqual(self.say("BBBB-BBBB", BETO), [telegram_inbox.WRONG_CODE])
        code = self.account.new_code("person.beto")
        self.assertEqual(self.say(f"/start {code}", BETO), ["Oi, Beto! Pergunte ou peça algo aos módulos, em texto, áudio, foto ou PDF."])
        self.assertEqual(self.account.person_of(BETO["id"]), "person.beto")
        self.assertNotIn(code, json.dumps(S.read_conversations()) + "\n".join(self.logged))
        self.assertEqual(self.say("/start", BETO), ["Oi, Beto! Pergunte ou peça algo aos módulos, em texto, áudio, foto ou PDF."], "e o /start não gasta a IA")

    def test_a_stranger_cannot_try_code_after_code(self):
        answers = [self.say("BBBB-BBBB", STRANGER) for _ in range(telegram_inbox.CODE_TRIES + 2)]
        self.assertEqual(answers, [[telegram_inbox.WRONG_CODE]] * telegram_inbox.CODE_TRIES + [[], []])
        with mock.patch.object(telegram_inbox, "MAX_STRANGERS", 3):
            for n in range(10):
                self.say("oi", {"id": n + 1, "first_name": "\u202eX\n" * 40})
            self.assertEqual(len(self.inbox._strangers), 3)
        self.assertTrue(all("\n" not in r["quem"] and "\u202e" not in r["quem"] for r in S.app_state()["telegram"]["messages"]))

    def test_a_group_gets_no_answer(self):
        self.ia()
        for chat in ({"id": -1001, "type": "supergroup"}, {"id": -5, "type": "group"}, {"id": -2, "type": "channel"}, {"id": ANA["id"]}):
            self.assertEqual(self.receive(message(ANA, chat, text="O que vence?")), [])
        self.assertEqual(self.receive(message({**ANA, "is_bot": True}, text="oi")), [])
        self.assertEqual(self.receive({"update_id": 1, "message": "estranho"}), [])
        self.assertEqual(self.telegram.calls, [])

    def test_disconnecting_ends_the_conversation_at_once(self):
        self.ia(TS.POST)
        self.say("lança 32,50 de feira")
        code = S.pending_id(A)
        telegram_inbox.answer_screen("/api/telegram/unlink", {"person": "person.ana"})
        self.assertEqual((S.pending_id(A), S.read_conversations()["telegram"], S.read_conversations()["ultimo_app"]), (None, {}, {}))
        self.receive(tap(f"sim:{code}"))
        self.assertEqual(self.say("lança 10"), [telegram_inbox.NOT_LINKED])
        self.assertEqual(self.app.done, [])

    def test_the_message_that_comes_again_after_a_restart(self):
        self.ia({"resposta": "Nada."})
        again = message(ANA, text="O que vence?")
        self.assertEqual(self.receive(again), ["Nada."])
        self.inbox = telegram_inbox.Inbox()  # o app reiniciou antes de dizer ao Telegram que recebeu
        self.inbox._queue = lambda address, work: work()
        self.assertEqual(self.receive(again), [])

    def test_what_arrived_while_the_app_was_off(self):
        self.ia()
        old = int(time.time()) - telegram_inbox.LATE_AFTER - 60
        self.assertEqual(self.say("liga a luz da sala", date=old), [telegram_inbox.LATE])
        self.assertEqual(self.say("e a da cozinha", date=old), [], "uma vez por leva")
        self.assertEqual(self.fake.requests, [])
        self.ia({"resposta": "Pronto."})
        with mock.patch.object(self.bot, "_set_clock", lambda response: None):  # a hora da casa, errada depois de faltar luz: vale a do Telegram
            self.bot.clock = old + 5
            self.assertEqual(self.say("liga a luz da sala", date=old), ["Pronto."])

    def test_photo_pdf_audio_and_what_it_does_not_read(self):
        self.telegram.file("grande", b"\xff\xd8foto")
        self.telegram.file("nota", b"%PDF-1.4")
        self.telegram.file("voz", b"OggS")
        seen = []
        self.swap(S, "handle_attachment", lambda bot, m, address, who: seen.append((m["type"], m[m["type"]], bot.download(m[m["type"]]["id"])[0])))
        self.receive(message(ANA, photo=[{"file_id": "pequena", "width": 90, "height": 60}, {"file_id": "grande", "width": 1280, "height": 960}], caption="quanto deu?"))
        self.receive(message(ANA, document={"file_id": "nota", "mime_type": "application/pdf", "file_name": "conta.pdf"}))
        self.assertEqual(seen, [("image", {"id": "grande", "mime_type": "image/jpeg", "caption": "quanto deu?"}, b"\xff\xd8foto"),
                                ("document", {"id": "nota", "mime_type": "application/pdf", "filename": "conta.pdf", "caption": ""}, b"%PDF-1.4")])
        self.ia({"resposta": "Duas contas."})
        with mock.patch.object(S.SPEECH, "text", return_value="o que vence hoje") as listen:
            self.assertEqual(self.receive(message(ANA, voice={"file_id": "voz", "mime_type": "audio/ogg"})), ["Duas contas."])
        self.assertEqual(listen.call_args[0][:2], (b"OggS", "ogg"))
        self.assertEqual(self.receive(message(ANA, voice={"file_id": "sumiu"})), ["Não consegui ouvir o áudio. Mande de novo ou escreva a pergunta, por favor."])
        for kind in ("sticker", "video", "location", "animation"):
            self.assertEqual(self.receive(message(ANA, **{kind: {"x": 1}, "document": {"file_id": "x"}})), [S.TEXT_ONLY], kind)
        self.assertEqual(self.receive(message(ANA, pinned_message={"message_id": 1})), [], "um aviso do próprio Telegram não é uma pergunta")

    def test_the_album_is_one_question(self):
        rv = TS.TestWithTools.resolvia_create(self)
        self.telegram.file("F1", b"\xff\xd81")
        self.telegram.file("F2", b"\xff\xd82")
        self.ia({"chamar": [{"ferramenta": "resolvia_criar_tarefa", "argumentos": {"texto": "Comprar pilhas", "lista": "Compras"}, "resumo": "Pôr Comprar pilhas em Compras"}]})
        with mock.patch.object(S, "ALBUM_SEC", 0.4):
            for n, caption in ((1, "adiciona na lista de compras"), (2, "")):
                self.inbox.receive(message(ANA, photo=[{"file_id": f"F{n}", "width": 9, "height": 9}], media_group_id="7", caption=caption), self.bot)
            self.assertTrue(TS.wait(self.telegram.sent))
        self.assertEqual(len(self.fake.requests), 1)
        self.assertIn("2 fotos (foto JPG)", self.fake.requests[0])
        if self.telegram.buttons():
            self.say("sim")
        self.assertEqual(len(next(x for x in rv.done if x["nome"] == "criar_tarefa")["anexos"]), 2)

    def test_a_round_by_telegram(self):
        S.save_config({"rondas_on": True})
        self.assertRegex(self.say("/ronda")[0], r"^(Qual ronda\?|Nenhuma ronda disponível)")
        step = S.rounds.ROUNDS["compras"]["etapas"][0]["id"]
        S.ACTIVE_ROUNDS[A] = {"id": "compras", "onde": "", "i": 0, "etapas": [step], "opcoes": [], "em": time.time()}
        self.ia({"resposta": "Anotado."})
        self.say("Quanto gastei?")
        self.assertEqual(self.telegram.buttons()[-1], [("proxima", "Próxima"), ("sair", "Sair da ronda")])
        self.assertEqual(self.receive(tap("sair")), ["Saí da Ronda de compras."])
        self.assertEqual(S.ACTIVE_ROUNDS, {})

    def test_the_round_goes_on_after_a_restart_for_two_hours(self):
        S.save_config({"rondas_on": True})
        step = S.rounds.ROUNDS["compras"]["etapas"][0]["id"]
        for hours, stays in ((1, True), (3, False)):
            S.ACTIVE_ROUNDS.clear()
            S._write_now({A: {"id": "compras", "onde": "", "i": 0, "etapas": [step], "opcoes": [], "em": time.time() - hours * 3600}})
            S.back_rounds()
            self.assertEqual(A in S.ACTIVE_ROUNDS, stays, hours)
        S.finish_rounds()

    def test_each_person_reaches_only_the_modules_they_open(self):
        """O login da Ana não abre o GerencIA: pelo Telegram também não, e isso não fica valendo para os outros."""
        os.makedirs(os.path.join(S.SHARE_DIR, "gerencia"), exist_ok=True)
        with open(os.path.join(S.SHARE_DIR, "gerencia", "acesso.json"), "w", encoding="utf-8") as f:
            json.dump({"versao": 1, "todos": False, "quem": [S.access_control.brand("u-beto")]}, f)
        self.account.link(self.account.new_code("person.beto"), BETO["id"], "Beto")
        self.ia({"resposta": "Não vejo as contas."}, {"resposta": "Três contas."})
        self.say("O que vence?")
        self.say("O que vence?", BETO)
        without, with_it = self.fake.requests if len(self.fake.requests) == 2 else ("", self.fake.requests[0])
        self.assertNotIn("gerencia_resumo", without)
        self.assertIn("gerencia_resumo", with_it)
        self.assertEqual(S.apps.outside(), frozenset())

    def test_it_never_gets_what_only_a_screen_or_an_administrator_has(self):
        """Nem a internet, nem o que é de quem administra: o mesmo que no WhatsApp, para todos."""
        self.ia({"resposta": "Oi."}, do_research=lambda q: self.fail("não pesquisa"))
        self.swap(S.CENTRAL.pages, "is_on", lambda: True)
        self.say("pesquisa na internet o preço do arroz")
        for tool in ("internet_pesquisar", "correria_ler_pagina", "correria_programar"):
            self.assertNotIn(tool, self.fake.requests[0])
        options = json.loads(S.options_text())
        self.assertTrue(options["telegram"])
        self.assertIn("o Telegram", options["so_na_tela"])
        self.assertNotIn("telegram", json.dumps(S.CHANGE_OPTIONS_F, ensure_ascii=False).lower().replace("pelo whatsapp e pelo telegram", ""))

    def test_without_the_ai_and_switched_off(self):
        S.save_config({"ia_on": False})
        self.assertEqual(self.say("oi"), [S.AI_DISABLED])
        with mock.patch.object(self.inbox, "listen", lambda *a: None):
            S.save_config({"ia_on": True, "telegram_on": False})
        self.assertEqual(self.say("oi"), [], "desligado com a mensagem ainda na fila")
        self.assertFalse(S.app_state()["telegram"]["on"])

    def test_the_answer_that_did_not_go(self):
        self.ia({"resposta": "Nada."}, TS.POST)
        self.telegram.fail["sendMessage"] = (403, {"ok": False, "description": "Forbidden: bot was blocked by the user"})
        self.say("oi")
        self.assertEqual(S.app_state()["telegram"]["messages"][0]["texto"], "A pessoa bloqueou o bot no Telegram.")
        self.telegram.fail["sendMessage"] = lambda body: (400, {"ok": False, "description": "Bad Request: BUTTON_DATA_INVALID"}) if "reply_markup" in body else None
        self.assertIn("Vou fazer isto", self.say("lança 32,50 de feira")[-1], "sem os botões, vai o texto: escrever sim também vale")
        self.nothing_leaked()

    def test_is_it_a_scam_by_telegram(self):
        self.ia()
        with mock.patch.object(S, "scam_signals", lambda text, do_print=False: "Suspeita."):
            self.assertEqual(self.say("Seu Pix foi bloqueado, clique em http://banco-exemplo.top/x", forward_origin={"type": "user"}), ["Suspeita."])
        self.assertEqual(self.fake.requests, [])

    def test_old_messages_leave_with_the_others(self):
        self.ia({"resposta": "Nada."})
        self.say("oi")
        c = S.read_conversations()
        for m in c["telegram"][str(ANA["id"])]:
            m["em"] = "2020-01-01T00:00:00"
        S._write_conversations(c)
        self.assertEqual(S.history_log(A), [])
        self.assertGreaterEqual(S.clear_stale_conversations(), 2)
        self.assertEqual(S.read_conversations()["telegram"], {})

    def test_the_messages_can_be_cleared(self):
        self.ia({"resposta": "Nada."})
        self.say("oi")
        S.record("recebida", "Beto", "do WhatsApp")
        with contextlib.closing(TS.http.client.HTTPConnection("127.0.0.1", self.panel())) as c:
            c.request("POST", "/api/registro/limpar", json.dumps({"canal": "telegram"}), {"Content-Type": "application/json"})
            e = json.loads(c.getresponse().read())
        self.assertEqual((e["telegram"]["messages"], [r["texto"] for r in e["registro"]]), ([], ["do WhatsApp"]))

    def panel(self):
        server = TS.ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server.server_address[1]

    def test_the_usage_says_it_was_telegram(self):
        self.ia({"resposta": "Nada."})
        self.say("oi")
        self.assertEqual(S.settings.CHANNEL.kind, "telegram")


class ListeningTest(WithTelegram):
    """A escuta de verdade, contra o Telegram de mentira, com uma linha para cada pessoa."""
    IN_LINE = False

    def setUp(self):
        super().setUp()
        self.connect(("person.ana", ANA))
        self.answered = []
        self.swap(S.incoming, "answer_message", lambda bot, m, address, who, c: self.answered.append(m["text"]["body"]))
        self.swap(telegram_inbox, "RETRY", 0.05)

    def test_it_listens_confirms_and_stops(self):
        self.inbox.restart()
        self.telegram.deliver(message(ANA, text="um"), message(ANA, text="dois"))
        self.assertTrue(TS.wait(lambda: self.answered == ["um", "dois"]))
        self.assertTrue(TS.wait(lambda: not self.telegram.waiting), "o que foi tratado é confirmado")
        self.assertTrue(TS.wait(lambda: self.telegram.offsets[-1] is None), "sem nada à espera, o número de antes não vale mais")
        S.save_config({"telegram_on": False})
        asked = len(self.telegram.offsets)
        self.telegram.deliver(message(ANA, text="três"))
        time.sleep(0.8)
        self.assertEqual(self.answered, ["um", "dois"])
        self.assertLessEqual(len(self.telegram.offsets), asked + 1)

    def test_a_slow_answer_does_not_hold_the_others(self):
        self.account.link(self.account.new_code("person.beto"), BETO["id"], "Beto")
        free = threading.Event()
        self.addCleanup(free.set)

        def answer(bot, m, address, who, c):
            if who["nome"] == "Ana":
                free.wait(5)
            self.answered.append(who["nome"])
        with mock.patch.object(S.incoming, "answer_message", answer):
            self.inbox.restart()
            self.telegram.deliver(message(ANA, text="um"), message(BETO, text="dois"))
            self.assertTrue(TS.wait(lambda: self.answered == ["Beto"]))
            free.set()
            self.assertTrue(TS.wait(lambda: self.answered == ["Beto", "Ana"]))

    def test_no_internet_and_then_it_comes_back(self):
        self.telegram.fail["getUpdates"] = (502, "<html>")
        self.inbox.restart()
        self.assertTrue(TS.wait(lambda: S.app_state()["telegram"]["problem"] == telegram.NO_ANSWER))
        self.telegram.fail.clear()
        self.telegram.deliver(message(ANA, text="um"))
        self.assertTrue(TS.wait(lambda: self.answered == ["um"]))
        self.assertTrue(TS.wait(lambda: S.app_state()["telegram"]["problem"] == ""))
        self.assertEqual(len([line for line in self.logged if "502" in line]), 1, "uma linha no registro, não uma a cada tentativa")
        self.nothing_leaked()

    def test_a_refused_token_stops_until_another_one(self):
        self.telegram.fail["getUpdates"] = (401, {"ok": False, "description": "Unauthorized"})
        self.inbox.restart()
        self.assertTrue(TS.wait(lambda: S.app_state()["telegram"]["problem"] == telegram.BAD_TOKEN))
        self.telegram.fail.clear()
        asked = len(self.telegram.requests)
        time.sleep(0.3)
        self.assertEqual(len(self.telegram.requests), asked)
        telegram_inbox.answer_screen("/api/telegram/token", {"token": TOKEN})
        self.telegram.deliver(message(ANA, text="um"))
        self.assertTrue(TS.wait(lambda: self.answered == ["um"]))

    def test_another_program_with_the_same_bot(self):
        self.telegram.fail["getUpdates"] = (409, {"ok": False, "description": "Conflict: terminated by other getUpdates request"})
        self.inbox.restart()
        self.assertTrue(TS.wait(lambda: S.app_state()["telegram"]["problem"] == telegram.OTHER_PROGRAM))

    def test_one_bad_message_does_not_stop_the_rest(self):
        self.inbox.restart()
        secret = f"falhou com {TOKEN}"
        with mock.patch.object(S.incoming, "answer_message", side_effect=[RuntimeError(secret), None]) as answer:
            self.telegram.deliver({"update_id": 1, "message": {"from": {"id": ANA["id"]}, "chat": {"type": "private"}, "message_id": 1, "photo": 5}}, message(ANA, text="um"), message(ANA, text="dois"))
            self.assertTrue(TS.wait(lambda: answer.call_count == 2))
        self.assertEqual([r["texto"] for r in S.app_state()["telegram"]["messages"]], [S.ERROR_TXT])
        self.assertTrue(any("TypeError" in line for line in self.logged))
        self.nothing_leaked()

    def test_typing_goes_on_until_the_answer(self):
        with mock.patch.object(S.incoming, "answer_message", lambda *a: time.sleep(0.3)):
            self.inbox.restart()
            self.telegram.deliver(message(ANA, text="um"))
            self.assertTrue(TS.wait(lambda: ("sendChatAction", {"chat_id": ANA["id"], "action": "typing"}) in self.telegram.calls))


class OldHouseTest(TS.Base):
    def test_a_house_from_before_starts_with_it_off(self):
        self.assertFalse(S.load_config()["telegram_on"])
        e = S.app_state()["telegram"]
        self.assertEqual((e["on"], e["bot"], e["token"], e["messages"]), (False, None, "", []))
        with self.assertRaisesRegex(ValueError, "Ligado ou desligado"):
            S.save_config({"telegram_on": "sim"})
        self.assertTrue(re.search(r"conversas_do_telegram", S.VIEW_MODES["v_mensagens_do_telegram"]))


if __name__ == "__main__":
    unittest.main()

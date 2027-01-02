"""O bot do Telegram (integrations/telegram.py) no limite: o tamanho da resposta e do arquivo, quanto espera, a mensagem comprida demais e a resposta torta. Telegram de mentira, sem rede."""
import email.message
import io
import json
import time
import unittest
import unittest.mock as mock
import urllib.error

from integrations import telegram as T

MB = 1024 * 1024
ANA = "tg:42"


class Response(io.BytesIO):
    """O que o Telegram manda; length: o que ficou por ler."""

    def __init__(self, data, status=200, left=0):
        super().__init__(data)
        self.status, self.length, self.headers = status, left, email.message.Message()


class Base(unittest.TestCase):
    def setUp(self):
        self.asked, self.answers, self.naps = [], [], []
        self.bot = T.Bot("123456:token-inventado-de-teste", "http://telegram.exemplo")
        for target, name, value in ((T, "_open", self.open), (T.time, "sleep", self.naps.append), (T.key_domains, "to", lambda *a: None)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)

    def open(self, request, timeout):
        self.asked.append((request.full_url.rsplit("/", 1)[1], json.loads(request.data or b"{}"), timeout))
        a = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(a, Exception):
            raise a
        if isinstance(a, int) or isinstance(a, tuple):
            code, body = a if isinstance(a, tuple) else (a, {})
            raise urllib.error.HTTPError(request.full_url, code, "x", {}, io.BytesIO(json.dumps(body).encode()))
        return a if isinstance(a, Response) else Response(json.dumps({"ok": True, "result": a}).encode())

    def refused(self, f, *a):
        with self.assertRaises(T.TelegramError) as e:
            f(*a)
        return e.exception


class TheAnswers(Base):
    def test_how_much_it_reads(self):
        """Uma resposta de cinco megabytes chega inteira; a que veio pela metade é um erro, também no tamanho exato."""
        text = "a" * (5 * MB - 30)
        self.answers = [text]
        self.assertEqual(self.bot.call("getMe"), text)
        for size in (9, 10):
            self.answers = [Response(b"x" * size, left=5)]
            self.assertRaises(T.http.client.IncompleteRead, self.bot._read, T.urllib.request.Request("http://telegram.exemplo/a"), 5, 10)
        self.answers = [Response(b"x" * 10)]
        self.assertEqual(self.bot._read(T.urllib.request.Request("http://telegram.exemplo/a"), 5, 10), (200, b"x" * 10))
        self.answers = [(400, "a" * 50)]
        self.assertEqual(len(self.bot._read(T.urllib.request.Request("http://telegram.exemplo/a"), 5, 10)[1]), 11)

    def test_how_long_it_waits(self):
        """O pedido comum, 20 segundos; o que espera uma mensagem, 15 a mais do que o Telegram segura."""
        self.answers = [[5, {"update_id": "x"}, {"update_id": 7}]]
        self.assertEqual(self.bot.updates(), [{"update_id": 7}])
        self.bot.call("getMe")
        self.assertEqual([(t, b.get("timeout")) for _, b, t in self.asked], [(65, 50), (20, None)])

    def test_what_each_refusal_says(self):
        for answer, says, wait in ((400, T.REFUSED, 0), (499, T.REFUSED, 0), (500, T.NO_ANSWER, 0), (401, T.BAD_TOKEN, 0), ((429, {"parameters": {"retry_after": 1}}), T.REASONS[429], 1), ((429, {"parameters": {"retry_after": 0}}), T.REASONS[429], 0),
                                   ((429, {"parameters": {"retry_after": "9"}}), T.REASONS[429], 0), (Response(b'{"ok": false, "result": 5}'), T.NO_ANSWER, 0), ((502, {"ok": True}), T.NO_ANSWER, 0)):
            self.answers = [answer]
            e = self.refused(self.bot.call, "getMe")
            self.assertEqual((str(e), e.wait), (says, wait))

    def test_the_bot_of_this_token(self):
        self.answers = [{"id": 1, "username": "casa_bot"}, None]
        self.assertEqual(self.bot.check(), {"id": 1, "username": "casa_bot", "name": "casa_bot"})
        for me in ([1], "x", {"username": "casa_bot"}, {"id": 1}):
            self.answers = [me]
            self.assertEqual(str(self.refused(self.bot.check)), T.NO_ANSWER)
        self.answers = [{"id": 1, "username": "casa_bot"}, {"url": "http://outro.exemplo"}]
        self.assertEqual(str(self.refused(self.bot.check)), T.OTHER_PROGRAM)


class TheMessages(Base):
    def test_a_message_too_long(self):
        """Cada recusa por tamanho corta pela metade, até 200 letras; abaixo disso o problema é outro."""
        self.answers = [(400, {"description": "Bad Request: message is too long"})]
        with mock.patch.object(T.tables, "service_limit", lambda *a: 400):
            self.refused(self.bot._send, ANA, "a " * 300)
        self.assertEqual([len(b["text"]) > most // 2 and len(b["text"]) <= most for (_, b, _), most in zip(self.asked, (400, 200, 100))], [True] * 3)
        self.assertEqual(len(self.asked), 3)
        self.asked.clear()
        self.answers = [(400, {"description": "chat not found"})]
        self.refused(self.bot._send, ANA, "a " * 300)
        self.assertEqual(len(self.asked), 1)

    def test_when_telegram_asks_to_wait(self):
        """Espera de 1 a 30 segundos e manda de novo; mais que isso, ou sem dizer quanto, não espera."""
        for wait, naps in ((1, [1]), (30, [30]), (31, None), (0, None)):
            self.naps.clear()
            self.answers = [(429, {"parameters": {"retry_after": wait}}), {"message_id": 1}]
            if naps:
                self.bot._send(ANA, "oi")
            else:
                self.refused(self.bot._send, ANA, "oi")
            self.assertEqual(self.naps, naps or [])

    def test_typing(self):
        """O «digitando…» aparece enquanto a resposta não vem."""
        self.answers = [True]
        end = time.monotonic() + 5
        with self.bot.typing(ANA):
            while not self.asked and time.monotonic() < end:
                pass
        self.assertEqual(self.asked[0][:2], ("sendChatAction", {"chat_id": self.asked[0][1]["chat_id"], "action": "typing"}))


class TheFiles(Base):
    def down(self, path, data=b"x"):
        self.answers = [{"file_path": path}, data if isinstance(data, Exception) else Response(data)]
        return self.bot.download("f1")

    def test_the_biggest_file(self):
        """O arquivo do tamanho certo desce inteiro; com um byte a mais, não."""
        with mock.patch.object(T.tables, "service_limit", lambda *a: 2):
            self.down("fotos/a.jpg", b"x" * (2 * MB))
            self.assertEqual(str(self.refused(self.down, "fotos/a.jpg", b"x" * (2 * MB + 1))), T.BIG_FILE)

    def test_a_path_that_leaves_the_folder(self):
        for path in ("", "../a", "fotos/../../a", "/etc/a"):
            self.assertEqual(str(self.refused(self.down, path)), T.NO_FILE)
            self.assertEqual(len(self.asked), 1, "não pede o arquivo")
            self.asked.clear()

    def test_why_it_did_not_come(self):
        """O registro diz o motivo, ou o tipo do erro quando não há um, e nunca o token."""
        for error, why in ((urllib.error.URLError("sem rota até 123456:token-inventado-de-teste"), "sem rota até •••"), (TimeoutError(), "TimeoutError")):
            self.assertEqual(self.refused(self.down, "a.jpg", error).technical, f"o arquivo não desceu ({why})")


if __name__ == "__main__":
    unittest.main()

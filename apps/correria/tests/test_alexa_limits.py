"""A Alexa no limite: a fala e o item do tamanho exato, a resposta pela metade da Amazon, o que vence na hora em ponto, e o alarme de agora. Amazon de mentira (Ana, Beto)."""
import datetime
import json

from integrations import alexa as A
from tests import test_alexa as T
from tests.test_alexa import BEDROOM, END, KITCHEN, LIVING_ROOM, MP3, NOW

DAY, LIMIT = 86400, 8388608  # 8 MB


class Talks(T.Base):
    def setUp(self):
        super().setUp()
        self.enter()

    def spoken(self, text):
        self.a.speak(text, [LIVING_ROOM])
        return [n["operationPayload"]["textToSpeak"] for n in self.voiced()]

    def test_a_speech_of_the_exact_size(self):
        """250 letras numa fala só; o corte é no fim da frase, se ela passa de um terço, e senão entre palavras."""
        exact = "ana " * 62 + "ab"
        self.assertEqual((len(exact), self.spoken(exact)), (250, [exact]))
        early, tail = "a" * 82 + ". ", "b" * 100 + " " + "c" * 100  # a frase acaba na letra 83: um terço de 250
        self.assertEqual(self.spoken(early + tail), [early + "b" * 100, "c" * 100])
        later = "a" * 69 + ". "
        self.assertEqual(self.spoken(later + tail), [later + "b" * 100, "c" * 100])
        self.assertEqual(self.spoken("a" * 83 + ". " + tail), ["a" * 83 + ".", tail])
        self.assertEqual(self.spoken("ab " + "a" * 247 + " " + "b" * 9), ["ab " + "a" * 247, "b" * 9])
        self.assertEqual(self.spoken("a" * 100 + " " + "a" * 150 + " " + "b" * 9), ["a" * 100, "a" * 150 + " " + "b" * 9])
        self.assertEqual(self.spoken("a " + "x" * 260), ["a", "x" * 250, "x" * 10])

    def test_the_longest_that_fits(self):
        self.assertEqual(sum(map(len, self.spoken("x" * 1500))), 1500)
        address = MP3 + "?" + "x" * (250 - len(f"<audio src='{MP3}?' />"))
        self.assertEqual(self.a.play(address, [LIVING_ROOM])["para"], [LIVING_ROOM])
        self.error(A.LONG_AUDIO, self.a.play, address + "x")
        self.assertEqual(self.a.by("compras", "y" * 256)["texto"], "y" * 256)
        self.error(A.LONG_ITEM, self.a.by, "compras", "y" * 257)

    def test_who_is_without_internet(self):
        """O nome só quando a pessoa escolheu uma caixa só."""
        self.amazon.speakers = [T.box(BEDROOM, "Alexa do Quarto", online=False)]
        self.error(A.NONE_OF_THEM, self.a.speak, "oi")
        self.amazon.speakers.append(T.box(KITCHEN, "Alexa da Cozinha", online=False))
        self.time[0] += 61
        self.error(A.NONE_OF_THEM, self.a.speak, "oi", [BEDROOM, KITCHEN])

    def test_strange_devices(self):
        self.amazon.speakers.append(T.box(123, "Torta"))
        self.assertNotIn("Torta", [d["nome"] for d in self.a.devices()])


class Entrance(T.Base):
    def register(self, status, body):
        self.a = self.new_one()
        self.open_input()
        self.amazon.force["/auth/register"] = [(status, json.dumps(body).encode())]

    def test_the_answer_by_halves(self):
        """Sem um dos dois códigos ninguém entra; só o «depois» da Amazon (429 e 500 em diante) deixa colar o mesmo endereço de novo."""
        half = {"response": {"success": {"tokens": {"bearer": {"refresh_token": "SEGREDO-refresh"}}}}}
        for status, body, says, again in ((200, half, A.NOT_UNDERSTOOD, False), (400, half, A.DID_NOT_ENTER, False), (200, {}, A.DID_NOT_ENTER, False), (429, {}, A.NO_ANSWER, True), (430, {}, A.DID_NOT_ENTER, False),
                                          (499, {}, A.DID_NOT_ENTER, False), (500, {}, A.NO_ANSWER, True)):
            with self.subTest(status=status, body=body):
                self.register(status, body)
                self.error(says, self.a.enter, END)
                self.assertEqual((self.a.state()["ligada"], self.a.state()["entrando"]), (False, again))

    def test_the_site_of_the_account(self):
        """A conta pode ser de outro país; um site que não é da Amazon, ou uma resposta que falhou, não muda nada."""
        for welcome, site in (((200, b'{"alexaHostName": "alexa.amazon.com"}'), "amazon.com"), ((200, b'{"alexaHostName": "alexa.exemplo.com"}'), "amazon.com.br"),
                              ((500, b'{"alexaHostName": "alexa.amazon.com"}'), "amazon.com.br"), ((201, b'{"alexaHostName": "alexa.amazon.com"}'), "amazon.com.br"), ((200, b"{}"), "amazon.com.br")):
            self.a = self.new_one()
            self.amazon.force["/api/welcome"], self.amazon.site = [welcome], site
            self.assertEqual(self.enter()["site"], site)
            self.a.leave()

    def test_the_same_device_when_it_starts_again(self):
        self.enter()
        series = self.kept()["serie"]
        self.a.inbound_address("br")
        self.assertEqual((len(series), self.kept()["pedido"]["serie"]), (32, series))

    def test_the_file_of_a_strange_site(self):
        self.enter()
        good = self.kept()
        for change, is_in in (({}, True), ({"site": "exemplo.com"}, False), ({"pais": "zz"}, False)):
            with open(self.file, "w", encoding="utf-8") as f:
                json.dump({**good, **change}, f)
            self.assertIs(self.new_one().state()["ligada"], is_in)


class Codes(T.Base):
    def setUp(self):
        super().setUp()
        self.enter()

    def test_cookies_for_four_days(self):
        self.a.devices()
        start = self.kept()["cookies_em"]
        self.amazon.requests.clear()
        self.time[0] = start + 4 * DAY - 1
        self.a.all_lists()
        self.assertEqual(len([p for p in self.amazon.src("/auth/token") if "auth_cookies" in p[3]]), 0)
        self.time[0] += 1
        self.a.all_lists()
        self.assertEqual(len([p for p in self.amazon.src("/auth/token") if "auth_cookies" in p[3]]), 1)

    def test_the_old_cookies_try_again_in_one_hour(self):
        self.a.devices()
        self.time[0] = self.kept()["cookies_em"] + 4 * DAY
        self.amazon.force["/auth/token"], self.amazon.force["/exchangetoken"] = [(503, b"")] * 2, [(503, b"")]
        self.a.devices()
        self.amazon.requests.clear()
        self.time[0] += 3600
        self.a.devices()
        self.assertEqual(len(self.amazon.src("/auth/token")), 1)

    def test_the_access_one_minute_before_it_ends(self):
        self.a.devices()
        for left, renewed in ((61, 0), (60, 1)):
            self.time[0] = self.kept()["vence"] - left
            self.amazon.requests.clear()
            self.a.create_alarm(LIVING_ROOM, datetime.datetime.fromtimestamp(self.time[0] + 7200))
            self.assertEqual(len([p for p in self.amazon.src("/auth/token") if "requested_token_type=access_token" in p[3]]), renewed, left)

    def test_a_code_in_an_answer_that_failed(self):
        """O código que vem numa resposta de erro não serve, e o 200 sem código também não."""
        for status, body in ((500, {"access_token": "SEGREDO-torto"}), (200, {})):
            self.time[0] = self.kept()["vence"]
            self.amazon.force["/auth/token"] = [(status, json.dumps(body).encode())]
            self.error(A.NO_ANSWER, self.a.create_alarm, LIVING_ROOM, datetime.datetime.fromtimestamp(self.time[0] + 7200))
            self.assertNotEqual(self.kept()["acesso"], "SEGREDO-torto")

    def test_cookies_in_an_answer_that_failed(self):
        self.a.devices()
        self.time[0] = self.kept()["cookies_em"] + 4 * DAY
        torn = json.dumps({"response": {"tokens": {"cookies": {".amazon.com.br": [{"Name": "session-token", "Value": "SEGREDO-torto"}]}}}}).encode()
        self.amazon.force["/auth/token"], self.amazon.force["/exchangetoken"] = [(503, torn)], [(503, torn)]
        self.a.devices()
        self.assertNotIn("SEGREDO-torto", json.dumps([self.kept(), self.amazon.requests]))

    def test_strange_cookies(self):
        rows = [{"Name": "a", "Value": None}, {"Name": None, "Value": "b"}, {"Name": "c", "Value": '"d"'}]
        self.assertEqual(A.Alexa._cookies_of({"Amazon.com": rows}), {".amazon.com": {"c": "d"}})

    def test_the_answer_300(self):
        """Nenhum 300 é um «deu certo»: a entrada caiu."""
        self.amazon.force["/preview"] = [(300, b"")] * 2
        self.error(A.REFUSED, self.a.speak, "oi", [LIVING_ROOM])
        self.assertEqual(len(self.amazon.src("/preview")), 2)

    def test_the_biggest_answer(self):
        body = json.dumps({"devices": self.amazon.speakers[:1]}).encode()
        self.amazon.force["/devices-v2"] = [(200, body + b" " * (LIMIT - len(body))), (200, body + b" " * (LIMIT - len(body) + 1))]
        self.assertEqual([d["nome"] for d in self.a.devices()], ["Alexa da Sala"])
        self.time[0] += 61
        self.error(A.NOT_UNDERSTOOD, self.a.devices)


class ListsAndNotices(T.Base):
    def setUp(self):
        super().setUp()
        self.enter()

    def test_strange_lists(self):
        self.amazon.force["/lists/fetch"] = [(200, json.dumps({"listInfoList": [{"listId": 7, "listName": "Torta"}, {"listId": "L2", "listType": "TODO"}]}).encode())]
        self.assertEqual([x["id"] for x in self.a.all_lists()], ["L2"])
        self.amazon.force["/items/fetch"] = [(200, json.dumps({"itemInfoList": [{"itemId": 7}, {}, None, {"itemId": "a", "itemName": "Café"}], "nextToken": 5}).encode())]
        self.amazon.requests.clear()
        self.assertEqual([x["texto"] for x in self.a.items("L2")], ["Café"])
        self.assertEqual(len(self.amazon.src("/items/fetch")), 1, "uma continuação torta não pede outra página")

    def notice(self, **more):
        self.amazon.notices = [{"id": "A", "type": "Alarm", "status": "ON", "originalDate": "2026-12-29", "originalTime": "07:00:00.000", **more}]
        n, = self.a.notices()
        return n["quando"], n["repete"], n["restam"]

    def test_when_it_rings(self):
        self.assertEqual(self.notice(), ("2026-12-29T07:00:00", [], None))
        self.assertEqual(self.notice(originalDate="2026-12-28", originalTime="10:00:00.000"), (None, [], None), "o de agora já tocou")
        self.assertEqual(self.notice(originalDate="2026-12-28", originalTime="10:00:00.000", recurringPattern="XXXX-WXX-1"), ("2027-01-04T10:00:00", [0], None))
        rule = lambda *r: {"rRuleData": {"recurrenceRules": list(r)}}  # noqa: E731
        self.assertEqual(self.notice(**rule("FREQ=WEEKLY;BYDAY=WE,FR")), ("2026-12-30T07:00:00", [2, 4], None))
        self.assertEqual([self.notice(**rule(r)) for r in ("FREQ=WEEKLY", "FREQ=MONTHLY;BYDAY=MO")], [(None, None, None)] * 2, "a repetição que não sei ler não inventa um dia")

    def test_the_timer_that_stopped(self):
        stopped = {"type": "Timer", "triggerTime": 0}
        self.assertEqual([self.notice(**stopped, status=s, remainingTime=r)[2] for s, r in (("PAUSED", 90999), ("PAUSED", None), ("ON", 90000))], [90, None, None])

    def test_an_alarm_for_this_minute(self):
        self.error(A.ALREADY_PASSED, self.a.create_alarm, LIVING_ROOM, datetime.datetime.fromtimestamp(NOW))

"""Os limites dos assuntos acompanhados, das páginas vigiadas, do rastreio e do Aprovar no celular: o minuto exato em que algo vence, a linha mais
longe onde o preço ainda vale e a quem cada aviso chega. Assuntos, páginas e pessoas inventados."""
import unittest
import unittest.mock as mock
from datetime import date, datetime, timedelta
from types import SimpleNamespace

from tests import test_approvals as made
from helpers import page_text
from services import topic_follow as F
from services import topic_rules as T
from services import tracking as R
from services import watch_rules as W

A = made.P  # approvals.py
ANA = {"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["mobile_app_ana"]}
BETO = {"id": "person.beto", "nome": "Beto", "usuario": "u-beto", "celulares": []}


class TestTopicRules(unittest.TestCase):
    def test_when_a_failed_search_is_made_again(self):
        self.assertEqual((T.RETRY, T.SAYS_AFTER), (21_600, 259_200), "seis horas, e três dias para dizer o motivo")

    def test_an_address_has_no_spaces_and_up_to_253_letters(self):
        self.assertEqual(T.domain_of("https://www.lojalume.exemplo/a"), "lojalume.exemplo")
        self.assertEqual(T.domain_of("lojalume.exemplo/a é bom"), "")
        for letters, good in ((57, True), (58, False)):  # três partes de 63, os pontos e o .com: 192 + 57 + 4
            host = ".".join(["a" * 63] * 3 + ["b" * letters, "com"])
            self.assertEqual((len(host) <= 253, T.domain_of(host)), (good, host if good else ""))

    def test_a_day_of_almost_a_year_ago_has_its_year(self):
        class Fixed(date):
            @classmethod
            def today(cls):
                return cls(2026, 12, 26)
        with mock.patch.object(T, "date", Fixed):
            for days, says in ((329, "31/01"), (330, "30/01/2026")):
                self.assertEqual(T.day_says(Fixed.today() - timedelta(days=days)), says)

    def test_an_answer_that_begins_with_the_list(self):
        self.assertEqual(T._objects('"novidades": [1, 2]', "novidades"), ([1, 2], True))
        self.assertEqual(T._objects('{"novidades": [1, 2', "novidades"), ([1, 2], False))
        for without in ("[1]", '"novidades": 3'):
            self.assertEqual(T._objects(without, "novidades"), (None, False))

    def test_the_source_of_each_piece_of_news(self):
        cited = [("Saiu a Ilha Azul.", "https://site.exemplo/ilha"), ("E também o Vale Verde 2.", "https://site.exemplo/vale")]
        r = T.accept([{"nome": "Vale Verde 2", "porque": "É a continuação."}], [], [], date(2026, 12, 1), cited=cited)
        self.assertEqual([x["link"] for x in r], ["https://site.exemplo/vale"])
        for size, goes in ((2000, True), (2001, False)):
            link = "https://site.exemplo/".ljust(size, "a")
            self.assertEqual(bool(T.accept([{"nome": "Vale", "link": link}], [link], [], date(2026, 12, 1))), goes, size)


class TestTopicFollow(unittest.TestCase):
    def setUp(self):
        self.news, self.noted, self.delivered = [{"id": "n1", "nome": "Vale Verde 2", "porque": "", "link": "https://site.exemplo/v"}], [], []
        self.topic = {"id": "t1", "assunto": "jogos", "recebe": ["person.ana"], "onde": "celular", "hora": "09:00",
                      "aviso": {"ids": ["n1"], "foram": [], "desde": "2026-12-20", "ate": 2000}}
        topics = SimpleNamespace(is_on=lambda: self.on[0], news=lambda i: self.news, items=lambda: [self.topic], now=lambda: 1000,
                                 turn_on=lambda on: None, note_delivery=lambda *a: self.noted.append(a))
        self.on = [True, True]
        for where, name, new in ((F.context, "TOPICS", topics), (F.config, "load_config", lambda: {"ia_on": self.on[1], "telegram_on": False}), (F, "_again", {}),
                                 (F.home_assistant, "ha_people", lambda: [BETO, ANA]), (F.settings, "log", lambda *a: None)):
            p = mock.patch.object(where, name, new)
            p.start()
            self.addCleanup(p.stop)

    def test_it_needs_the_option_and_the_ai(self):
        for self.on[:], on in (((True, True), True), ((True, False), False), ((False, True), False)):
            self.assertEqual(bool(F.is_on()), on)

    def test_a_long_name_of_a_site(self):
        asked = []
        with mock.patch.object(F.web_research, "site_address", lambda name, subject: asked.append(len(name)) or "lojalume.exemplo"):
            r = F.find_site("x" * (T.MAX_SITE * 6), "jogos")
        self.assertEqual((asked, len(r["nome"])), ([T.MAX_SITE * 4], T.MAX_SITE))

    def test_whose_screen_comes_back(self):
        with mock.patch.object(F.state, "app_state", lambda who: who):
            self.assertEqual([F.answer("/api/assuntos/mudar", {"ligado": True}, None, who) for who in ("u-ana", None)], ["u-ana", "_"])

    def test_the_buttons_last_a_week(self):
        until = []
        with mock.patch.object(F.time, "time", lambda: 1000), mock.patch.object(F.home_alerts.BUTTONS, "new_ones", lambda *a: until.append(a[4]) or []), \
                mock.patch.object(F.notices, "send_notice", lambda *a, **k: 1):
            self.assertTrue(F._to_phones(self.topic, self.news, self.topic["aviso"], [ANA], []))
        self.assertEqual(until, [1000 + 604_800])

    def test_who_blocked_the_bot(self):
        for code, done, kept in ((None, True, ["Ana"]), (403, True, []), (404, False, [])):
            records = []
            bot = mock.Mock()
            if code:
                bot.send_text.side_effect = F.telegram.TelegramError("recusou", code=code)
            with mock.patch.object(F.context, "TELEGRAM", SimpleNamespace(bot=lambda bot=bot: bot)), mock.patch.object(F.messages, "record", lambda kind, who, *a, **k: records.append(who)):
                self.assertEqual(F._to_telegram(self.topic, self.news, self.topic["aviso"], {"person.ana": "1"}, []), done, code)
            self.assertEqual(records, kept)

    def test_nothing_to_say_or_nobody_to_tell(self):
        with mock.patch.object(F, "_telegram", side_effect=AssertionError("nada a mandar")):
            self.assertTrue(F._deliver({**self.topic, "recebe": []}, self.topic["aviso"]))
            self.news = []
            self.assertTrue(F._deliver(self.topic, self.topic["aviso"]))

    def test_until_when_a_notice_is_tried(self):
        moment = lambda stamp: SimpleNamespace(timestamp=lambda: stamp, hour=10)  # noqa: E731
        tried = []
        with mock.patch.object(F, "_deliver", lambda topic, waiting: bool(tried.append(1))), mock.patch.object(F.tracking, "is_awake", lambda m: True):
            F._again["t1"] = 1500
            for stamp, tries, given_up in ((1499, 0, 0), (1500, 1, 0), (1500, 1, 0)):
                F.notify(moment(stamp))
                self.assertEqual((len(tried), sum(len(n) == 3 for n in self.noted)), (tries, given_up), stamp)
            for stamp, given_up in ((2000, 0), (2001, 1)):
                F._again.clear()
                F.notify(moment(stamp + 0))
                self.assertEqual(sum(len(n) == 3 for n in self.noted), given_up, stamp)


def page(*lines, price="", stock=None):
    return page_text.Page("Loja Lume", [page_text.Line(x, False) for x in lines], price, stock)


class TestWatchRules(unittest.TestCase):
    def test_a_line_of_exactly_the_size(self):
        self.assertEqual((W.short("a casa azul", 11), W.short("a casa azul", 10)), ("a casa azul", "a casa az…"))

    def test_the_words_to_look_for(self):
        self.assertEqual(W.words_of("vagas da TV 8 b"), ["vagas", "tv", "8"], "duas letras ou um número; uma letra solta, não")
        for a, b, same in (("plano", "planos", True), ("planos", "plano", True), ("caro", "caros", False), ("plano", "plana", False)):
            self.assertEqual(W._same(a, b), same, (a, b))

    def test_which_price_of_the_line(self):
        for line, prices in (("De R$ 299,90 por R$ 199,90", ["R$ 199,90"]), ("De volta por R$ 199,90", ["R$ 199,90"]), ("Azul R$ 10,00 ou R$ 12,00", ["R$ 10,00", "R$ 12,00"])):
            self.assertEqual(W._prices(line), prices, line)

    def test_how_far_from_its_name_the_price_may_be(self):
        for between, price in ((3, "R$ 30,00"), (4, "R$ 99,00")):
            lines = ["Plano anual", *(f"linha {n}" for n in range(between)), "R$ 30,00"]
            self.assertEqual(W._price(page(*lines, price="R$ 99,00"), ["anual"]), price, between)
            self.assertEqual(W._price(page("De R$ 50,00", *lines[1:]), []), "R$ 30,00" if between == 3 else "R$ 50,00", "o «de» e o «por» em linhas separadas")

    def test_which_lines_have_a_mark(self):
        for looking, marked in ((False, ["ok", "aberto"]), (True, ["x", "ok", "aberto"])):
            self.assertEqual([line for _, line in W.marks_of(["x", "ok", "", "aberto"], looking)], marked, looking)

    def test_how_much_is_kept(self):
        marks = [(str(n), "a" * 240) for n in range(26)]
        r = W.keep(marks)
        self.assertEqual((len(r["marcas"]), len(r["linhas"])), (26, 25), "vinte e cinco linhas de 240 são as 6.000 letras")

    def test_a_line_that_was_not_kept(self):
        self.assertEqual(W.compare({"marcas": ["a", "b"], "linhas": ["a primeira"]}, []), (["a primeira"], [], 2))

    def test_only_what_changed_is_said(self):
        self.assertNotIn("preço", W.say("o preço e o estoque", [W.AVAILABLE], [W.GONE], 1))
        self.assertEqual(W.say("o preço e o estoque", ["R$ 10,00"], ["R$ 12,00"], 1), "O preço subiu de R$ 10,00 para R$ 12,00.")

    def test_the_ai_knows_what_the_person_wants(self):
        for look, says in (("as <vagas> de natação", True), ("", False), (None, False)):
            r = W.ask_ai(look, ["a"], ["b"])
            self.assertEqual(("A pessoa quer saber de" in r, "as vagas de natação" in r), (says, says), look)

    def test_the_size_of_the_sentence(self):
        for size, good in ((7, False), (8, True), (220, True), (221, False)):
            self.assertEqual(bool(W.checked("a" * (size - 1) + ".", [], [])), good, size)


class TestTracking(unittest.TestCase):
    def test_the_day_it_arrived(self):
        now = datetime(2026, 12, 26, 12)
        for more, day in (({}, "2026-12-24"), ({"delivered_at": "2026-12-23T10:00:00Z"}, "2026-12-23")):
            p = R.new("p1", "AB123", "Livro", "2026-12-20")
            R.apply(p, {"status": "delivered", "status_updated_at": "2026-12-24T10:00:00Z", **more,
                        "events": [{"description": "Saiu de Aurora", "status": "in_transit", "timestamp": "2026-12-22T10:00:00Z"}]}, now)
            self.assertEqual(p["entregue"], day, more)

    def test_thirty_days_without_news(self):
        for day, quiet in (("2026-11-26", False), ("2026-11-25", True)):
            self.assertEqual(R.is_quiet({"dia": day}, date(2026, 12, 26)), quiet, day)

    def test_the_quota_comes_back_in_that_second(self):
        quota = {"resta": 0, "limite": 1000, "volta": 5000}
        self.assertEqual(R.hours_between(40, quota, 5000), 4)
        self.assertEqual(R.hours_between(40, quota, 4999), 24)

    def test_the_same_parcel_by_code_and_by_email(self):
        by_code = {**R.new("p1", "AB123", "Livro", "2026-12-20"), "tirada": True}
        email = {"de": "Loja Lume", "site": "lojalume.exemplo", "rastreio": "AB123"}
        both = R.join([email], [by_code])[0]
        self.assertEqual((both["site"], both["tirada"], both["de"]), ("lojalume.exemplo", True, "Loja Lume"), "quem tirou da tela pelo código continua sem ela")
        self.assertIs(R.join([{**email, "tirada": "2026-12-25"}], [{**by_code, "tirada": False}])[0]["tirada"], True)


class TestApprovals(unittest.TestCase):
    def setUp(self):
        self.h = made.Module("setUp")
        self.h.setUp()
        self.addCleanup(self.h.doCleanups)
        self.a = self.h.a
        sending = mock.patch.object(self.a, "_send_notice", lambda p: None)
        sending.start()
        self.addCleanup(sending.stop)

    def ask(self, text="abrir o portão"):
        return self.a.ask_for(made.CLAUDE, text)[0]

    def test_the_longest_request(self):
        self.assertIn("até 80 letras", self.ask("x" * 81))
        self.assertNotIn("letras", self.ask("x" * 80))

    def test_an_answer_nobody_waited_for(self):
        for now, same in ((299, True), (300, False)):
            p = A.Request(made.CLAUDE, "abrir o portão", 300, "14:05")
            p.state, p.said = "acabou", ("Abri o portão.", False)
            self.a.requests, self.h.t = {"x-claude": p}, now
            self.assertEqual(self.ask() == "Abri o portão.", same, now)

    def test_five_minutes_after_a_no(self):
        self.a.no["x-claude"] = (0, "Ana")
        for now, says in ((60, "só depois das 14:05."), (299, "só depois das 14:05."), (300, None)):  # o Não foi às 14:00
            self.h.t = now
            r = self.a._deny("x-claude", now)
            self.assertTrue(says in r if says else r is None, (now, r))

    def test_six_notices_in_an_hour(self):
        for now, refused in ((3599, True), (3600, False)):
            self.a.trips["x-claude"] = [0] * 6
            self.assertEqual(bool(self.a._deny("x-claude", now)), refused, now)

    def test_only_one_listens(self):
        started = []
        with mock.patch.object(A.threading, "Thread", lambda **k: SimpleNamespace(start=lambda: started.append(1), is_alive=lambda: True)):
            for row, starts in ((SimpleNamespace(is_alive=lambda: True), 0), (SimpleNamespace(is_alive=lambda: False), 1), (None, 1)):
                started.clear()
                self.a.row = row
                self.a._listening(0)
                self.assertEqual(len(started), starts)
        self.a.row = None

    def test_the_listening_ends_when_the_request_does(self):
        p = A.Request(made.CLAUDE, "abrir o portão", 300, "14:05")
        ended = []
        with mock.patch.object(self.a, "_open_items", lambda: [p]), mock.patch.object(self.a, "_finish_up", lambda *a, **k: ended.append(a[1])):
            for self.h.t, follows, over in ((299, True, []), (300, False, [A.EXPIRED])):
                self.assertEqual((self.a._follows(), ended), (follows, over))


if __name__ == "__main__":
    unittest.main()

"""As páginas vigiadas e o leitor Crawl4AI, no limite: quem passa a receber, quando o aviso sai, quanto cada leitura espera e o endereço que fica. Nada de rede; casa inventada (Ana, Beto)."""
import io
import unittest
import unittest.mock as mock
import urllib.error
from datetime import datetime

from tests.base import import_server
import_server()
from integrations import crawl4ai as C  # noqa: E402
from services import page_watch as W  # noqa: E402

URL = "https://loja.exemplo.com/mesa"


class Base(unittest.TestCase):
    def swap(self, where, name, new):
        p = mock.patch.object(where, name, new)
        p.start()
        self.addCleanup(p.stop)
        return new


class TheWatched(Base):
    def setUp(self):
        self.changes, self.marks, self.sent, self.receivers = [], [], [], []
        self.pages = [{"id": "p1", "avisar": True, "avisou": ""}]
        self.swap(W.context, "WATCHED", mock.Mock(choices=lambda: {"recebe": self.receivers}, change=lambda *a: self.changes.append(a), pages=lambda: self.pages, mark=lambda i, **k: self.marks.append((i, k))))
        self.swap(W.settings, "TOKEN", "inventado")
        self.swap(W, "_notice", {"again": 0.0})
        self.swap(W.tracking, "is_awake", lambda moment: True)
        self.swap(W.watch_rules, "notice", lambda p: ("Mudou", "a mesa"))
        self.swap(W.notices, "people_with_phone", lambda every: [{"id": "person.ana", "celulares": ["cel"]}])
        self.works = True
        self.swap(W.notices, "send_notice", lambda *a, **k: self.sent.append(a) or self.works)

    def test_who_starts_to_receive(self):
        """Quem liga as Páginas vigiadas começa recebendo, se ninguém recebia; desligar ou só gravar não põe ninguém."""
        ana, nobody = {"id": "person.ana"}, {"id": ""}
        W._change({"ligado": True}, ana)
        W._change({"ligado": True}, nobody)
        W._change({"ligado": False}, ana)
        W._change({}, ana)
        W._change({"ligado": True, "recebe": ["person.beto"]}, ana)
        self.receivers = ["person.beto"]
        W._change({"ligado": True}, ana)
        self.assertEqual(self.changes, [(True, ["person.ana"]), (True, None), (False, None), (None, None), (True, ["person.beto"]), (True, None)])

    def test_who_sees_the_answer(self):
        self.swap(W.state, "app_state", lambda login: login)
        self.assertEqual([W.answer("/api/paginas/mudar", {}, {"id": ""}, login) for login in ("u-ana", "")], ["u-ana", "_"])

    def test_when_the_notice_goes(self):
        """Sem ninguém para receber, ou sem o Home Assistant, a mudança não fica devendo um aviso; o que não foi tenta de novo na hora marcada."""
        now = datetime(2026, 11, 9, 10, 0)
        W.notify(now)
        self.assertEqual((self.marks, self.sent), ([("p1", {"avisar": False})], []))
        self.receivers = ["person.ana"]
        self.marks.clear()
        with mock.patch.object(W.settings, "TOKEN", None):
            W.notify(now)
        self.assertEqual((self.marks, self.sent), ([("p1", {"avisar": False})], []))
        self.marks.clear()
        self.works = False
        W.notify(now)
        self.assertEqual((self.marks, len(self.sent)), ([], 1))
        again = W._notice["again"]
        self.assertEqual(again, now.timestamp() + W.notices.AGAIN_EVERY)
        self.works = True
        W.notify(datetime.fromtimestamp(again - 1))
        self.assertEqual(len(self.sent), 1)
        W.notify(datetime.fromtimestamp(again))
        self.assertEqual((self.marks, len(self.sent)), ([("p1", {"avisar": False, "avisou": "2026-11-09"})], 2))


class TheReader(Base):
    def setUp(self):
        self.asked, self.patience, self.answer = [], 40, (200, {}, {})
        self.swap(C, "patience", lambda: self.patience)

    def home(self, page, status=200):
        self.swap(C, "_ask", lambda address, key, body, timeout, **k: self.asked.append((body, timeout)) or (status, {"results": [page]}, {}))
        return C._read_home("http://casa", "senha", URL)

    def cloud(self, page, status=200):
        self.swap(C, "_ask", lambda address, key, body, timeout, **k: self.asked.append((body, timeout)) or (status, {"data": page}, {}))
        return C._read_cloud("chave", URL)

    def test_how_long_each_reading_waits(self):
        """A página tem dez segundos a menos que a leitura, e ao menos dez; a resposta, cinco a mais que ela."""
        self.home({"success": True})
        self.patience = 15
        self.home({"success": True})
        self.cloud({"ok": True})
        self.assertEqual([(b["crawler_config"]["params"]["page_timeout"], t) for b, t in self.asked[:2]], [(30_000, 45), (10_000, 20)])
        self.assertEqual((self.asked[2][0]["timeout"], self.asked[2][1]), (15, 20))

    def test_a_page_that_did_not_open(self):
        for read, good, bad in ((self.home, {"success": True}, {"success": False}), (self.cloud, {"ok": True}, {"ok": False})):
            self.assertEqual(read(good)["url"], URL)
            for page, status in ((bad, 200), (good, 500), ({}, 200)):
                with self.assertRaises(C.Refused):
                    read(page, status)

    def test_where_it_stopped(self):
        """O endereço em que a página foi parar, quando um desvio levou a outro."""
        other = "https://loja.exemplo.com/mesa-nova"
        self.assertEqual([self.home({"success": True, **p})["url"] for p in ({"redirected_url": other, "url": URL}, {"url": other}, {"redirected_url": None, "url": None})], [other, other, URL])
        self.assertEqual([self.cloud({"ok": True, **p})["url"] for p in ({"final_url": other}, {"final_url": ""})], [other, URL])

    def test_the_biggest_answer(self):
        self.assertEqual(C.MAX_BYTES, 12_582_912)
        body = b'{"a": 1}'
        self.swap(C, "MAX_BYTES", len(body))

        def opens(raw, status):
            def open_(req, timeout):
                if status != 200:
                    raise urllib.error.HTTPError("x", status, "x", {}, io.BytesIO(raw))
                r = mock.MagicMock(status=200, headers={})
                r.read = io.BytesIO(raw).read
                r.__enter__.return_value = r
                return r
            self.swap(C, "_opener", mock.Mock(open=open_))
            return C._ask("http://casa", "chave", {}, 5)[:2]
        for status in (200, 500):
            self.assertEqual(opens(body, status), (status, {"a": 1}))
            with self.assertRaisesRegex(OSError, "grande demais"):
                opens(body + b" ", status)

    def test_what_is_missing(self):
        """Em casa, o endereço e a senha; na nuvem, a chave."""
        ready = lambda place, url="", token="", key="": C.is_ready({"crawl4ai_place": place, "crawl4ai_url": url, "crawl4ai_token": token, "crawl4ai_key": key})  # noqa: E731
        self.assertEqual([ready("home", "u", "t"), ready("home", "u"), ready("home", "", "t"), ready("home", key="k"), ready("cloud", key="k"), ready("cloud", "u", "t")], [True, False, False, False, True, False])

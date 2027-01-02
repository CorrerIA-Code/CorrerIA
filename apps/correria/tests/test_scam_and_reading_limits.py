"""O print do golpe, a lista do Google, a leitura de uma página, o rastreio pelo código, os preços das IAs e o alarme na Alexa, no limite. Casa inventada (Ana); nada de rede."""
import base64
import copy
import types
import unittest
import unittest.mock as mock
from datetime import date, datetime, timedelta

from tests.base import import_server
import_server()
from ai import official_prices  # noqa: E402
from data import tables  # noqa: E402
from integrations import alexa_devices, safe_browsing as G  # noqa: E402
from services import page_reading as R, parcel_tracking as K, scam_check as C  # noqa: E402


class Base(unittest.TestCase):
    def swap(self, where, name, new):
        p = mock.patch.object(where, name, new)
        p.start()
        self.addCleanup(p.stop)
        return new


class TheScam(Base):
    def setUp(self):
        self.time, self.texts = [1000.0], []
        self.swap(C, "time", mock.Mock(time=lambda: self.time[0]))
        self.swap(C, "SCAM_ASKS", {})
        self.swap(C, "SCAM_PHOTO", {})
        self.swap(C, "scam_signals", lambda text, do_print=False: self.texts.append((text, do_print)) or "conferido")
        self.swap(C.answer, "STEPS", {})

    def ask(self, text, **k):
        self.texts.clear()
        C.is_scam("ana", text, **k)
        return [t for t, _ in self.texts]

    def test_how_much_text_is_enough(self):
        """Com a pergunta, 40 letras já são uma mensagem; a que vem depois de «cole a mensagem aqui», 60; com um link, qualquer tamanho."""
        plain = lambda n: "x" * n  # noqa: E731
        self.assertEqual([bool(self.ask("É golpe?\n" + t)) for t in (plain(39), plain(40), "https://exemplo.com/x")], [False, True, True])
        for n, good in ((59, False), (60, True)):
            C.SCAM_ASKS["ana"] = 1000.0
            self.assertEqual(bool(self.ask(plain(n))), good)

    def test_how_long_it_remembers(self):
        """A pergunta sem mensagem espera a resposta por um tempo certo."""
        for after, good in ((C.SCAM_SEC, True), (C.SCAM_SEC + 1, False)):
            C.SCAM_ASKS["ana"] = 1000.0
            self.time[0] = 1000.0 + after
            self.assertEqual(bool(self.ask("x" * 60)), good)

    def test_the_last_ten_pictures(self):
        for n in range(11):
            C.is_scam(f"p{n}", "", photos=[{"b64": "x"}])
        self.assertEqual(list(C.SCAM_PHOTO), [f"p{n}" for n in range(1, 11)])

    def test_a_print_with_little_text(self):
        for said, good in (("1234567", False), ("12345678", True), ("sem texto nenhum aqui", False)):
            self.swap(C.home_ai, "read_ai_file", lambda photos, ask, said=said: said)
            self.assertEqual(bool(self.ask("É golpe?", photos=[{"b64": "x"}])), good, said)


class TheListOfGoogle(Base):
    def test_the_small_sums(self):
        self.assertEqual([G._seconds(t) for t in ("300s", "300.5s", "86400s", "86401s", "x", None)], [300, 300, 86400, 86400, 0, 0])
        self.assertEqual(G._escape(" !~\x7f#%é"), "%20!~%7F%23%25%E9")
        for size in range(1, 40):
            data = bytes(range(size))
            self.assertEqual([G._bytes(f(data).decode().rstrip("=")) for f in (base64.b64encode, base64.urlsafe_b64encode)], [data, data], size)
        self.assertEqual(G.MAX_BYTES, 524_288)

    def test_how_long_an_answer_is_kept(self):
        """O que o Google respondeu vale até a hora que ele disse; a memória cheia recomeça."""
        asked, time = [], [1000.0]
        self.swap(G, "time", mock.Mock(time=lambda: time[0]))
        self.swap(G, "_ask", lambda key, prefixes: asked.append(list(prefixes)) or ([], 60))
        c = G.Checker(lambda: "chave", lambda *a: None)
        for after, times in ((0, 1), (59, 1), (60, 2)):
            time[0] = 1000.0 + after
            c._lookup("chave", [b"a"])
            self.assertEqual(len(asked), times)
        with mock.patch.object(G, "MAX_KEPT", 2):
            c._lookup("chave", [b"b"])
            c._lookup("chave", [b"c"])
            self.assertEqual(sorted(c.kept), [b"a", b"b", b"c"])
            c._lookup("chave", [b"d"])
            self.assertEqual(sorted(c.kept), [b"d"])

    def test_how_many_links(self):
        c = G.Checker(lambda: "chave", lambda *a: None)
        c.check = lambda links: {}
        says = lambda n: c.lines(" ".join(f"https://site{k}.exemplo.com/x{k}" for k in range(n)))[1][0].split(" na lista")[0]  # noqa: E731
        self.assertEqual([says(1), says(G.MAX_LINKS), says(G.MAX_LINKS + 1)], ["O link não está", "Os links não estão", f"Só conferi os {G.MAX_LINKS} primeiros links, e eles não estão"])


class TheReading(Base):
    def reader(self, **config):
        c = {"reader_on": True, "reader_engine": "", "crawl4ai_place": "cloud", "crawl4ai_key": "", **config}
        self.time = [1000.0]
        return R.PageReading(lambda: c, mock.Mock(available=lambda: True), lambda *a: None, lambda: self.time[0])

    def test_a_page_that_came_empty(self):
        """Só os scripts e o lugar vazio, ou menos de 400 letras à vista: precisa de um navegador."""
        page = lambda n: types.SimpleNamespace(lines=[types.SimpleNamespace(text="x" * (n - 9)), types.SimpleNamespace(text="y" * 9)])  # noqa: E731
        script, root = "<script>x</script>", '<div id="root"></div>'
        self.assertEqual([R.needs_browser(h, page(n)) for h, n in ((script, 399), (script, 400), (script + root, 5000), (root, 10), ("<p>", 10))], [True, False, True, False, False])

    def test_which_choices(self):
        """Com as escolhas que a tela acabou de mandar, são elas que valem."""
        r = self.reader()
        self.assertEqual([r.is_on(), r.is_on({**r.config(), "reader_on": False})], [True, False])

    def test_the_rules_of_a_site_until_when(self):
        r, tried = self.reader(), []
        self.swap(R.internet, "open_", lambda *a, **k: tried.append(1) or (_ for _ in ()).throw(OSError("fora")))
        for until, times in ((1001.0, 0), (1000.0, 1)):
            r.sites["https://a.exemplo.com"] = (until, "regras", "")
            try:
                got = r._rules("https://a.exemplo.com")
            except R.Refused:
                got = None
            self.assertEqual(len(tried), times)
            if not times:
                self.assertEqual(got, ("regras", ""))

    def test_the_answer_of_the_site(self):
        r = self.reader()
        r._check_robots = lambda address: None
        self.swap(R, "check_address", lambda a: a)
        page = {"url": "https://a.exemplo.com/", "html": "<p>oi</p>", "title": "A", "text": "oi"}
        self.assertEqual([r._checked({**page, "status": s}, page["url"], "x")["status"] for s in (200, 399)], [200, 399])
        for status in (400, 404):
            with self.assertRaises(R.Refused):
                r._checked({**page, "status": status}, page["url"], "x")

    def test_the_letters_the_server_says(self):
        r = self.reader()
        r._check_robots = lambda address: None
        for charset in ("iso-8859-1", None):
            answer = mock.MagicMock(geturl=lambda: "https://a.exemplo.com/", headers=mock.Mock(get_content_type=lambda: "text/html", get_content_charset=lambda charset=charset: charset, get=lambda *a: None, items=lambda: []))
            answer.__enter__.return_value = answer
            self.swap(R.internet, "open_", lambda *a, answer=answer, **k: answer)
            self.swap(R, "_read_all", lambda r, size: b"<p>oi</p>")
            self.swap(R, "is_wall", lambda *a: False)
            self.assertEqual(r._fetch("https://a.exemplo.com/", 99)[2], charset or "")

    def test_how_much_goes_to_the_ai(self):
        says = lambda n: "a página continua" in R.for_ai({"title": "A", "url": "u", "text": "x" * n})  # noqa: E731
        self.assertEqual([says(12_000), says(12_001)], [False, True])


class TheParcels(Base):
    def setUp(self):
        self.changes, self.marks = [], []
        self.account = {"chave": "", "documento": "", "erro": "", "nomes": {"loggi": "Loggi"}, "pedem_cpf": None}
        self.emails = {"recebe": []}
        self.swap(K.context, "TRACKED", mock.Mock(now=lambda: 1000.0, account=lambda: self.account, quota=lambda: {"limite": 100, "resta": 30, "volta": 1_800_000_000}, choices=lambda: {"ligado": True, "avisos": True}, asks_document=lambda slug: slug == "loggi"))
        self.swap(K.context, "EMAILS", mock.Mock(choices=lambda: self.emails, do_change=self.changes.append))

    def test_when_it_tries_again(self):
        """O aviso que não foi espera a hora marcada, e sai nela."""
        again, sent = datetime(2026, 11, 9, 10, 0), []
        self.emails["recebe"] = ["person.ana"]
        K.context.TRACKED.parcels = lambda: [{"id": "p1", "avisar": "mudou"}]
        for where, name, new in ((K.settings, "TOKEN", "inventado"), (K.tracking, "is_awake", lambda m: True), (K, "_notice", {"again": again.timestamp()}), (K.notices, "people_with_phone", lambda every: []), (K.parcels, "everything", lambda: []),
                                 (K.tracking, "notices", lambda items, day: sent.append(day) or [])):
            self.swap(where, name, new)
        for after, times in ((-1, 0), (0, 1)):
            K.notify(again + timedelta(seconds=after))
            self.assertEqual(len(sent), times)

    def test_what_the_screen_says(self):
        self.assertEqual(K.on_screen()["cota"]["usado"], 70)

    def test_who_delivers(self):
        """O nome da lista; senão, o que a encomenda trouxe; senão, o código com a letra grande."""
        self.assertEqual([K.courier_name({"transportadora": s, "transportadora_nome": n}) for s, n in (("loggi", "LOGGI S.A."), ("zum", "Zum Entregas"), ("zum", ""))], ["Loggi", "Zum Entregas", "Zum"])

    def test_why_there_is_no_news(self):
        says = lambda missing, courier: "o CPF tem de ser" in K.why_silent({"falta": missing, "transportadora": courier})  # noqa: E731
        self.assertEqual([says("tracking_not_found", "loggi"), says("tracking_not_found", "zum"), says("offline", "loggi"), says("", "loggi")], [True, False, False, False])

    def test_the_document(self):
        self.assertEqual([K._document(d) for d in ("529.982.247-25", "11.222.333/0001-81", "", None)], ["52998224725", "11222333000181", "", ""])
        for bad in ("529.982.247-24", "11.222.333/0001-80", "5299822472", "112223330001811", "529982247251"):
            with self.assertRaisesRegex(ValueError, "número trocado"):
                K._document(bad)

    def test_who_starts_to_receive(self):
        """Quem liga o rastreio começa recebendo, se ninguém recebia."""
        self.swap(K.state, "app_state", lambda login: login)
        ana = {"id": "person.ana"}
        self.assertEqual([K.answer("/api/rastreio/mudar", b, p, login) for b, p, login in (({"ligado": True}, ana, "u-ana"), ({"ligado": False}, ana, ""), ({"avisos": True}, ana, ""), ({"ligado": True}, {"id": ""}, ""))], ["u-ana", "_", "_", "_"])
        self.assertEqual(self.changes, [{"recebe": ["person.ana"]}])


class TheAlexa(Base):
    def test_the_alarm_of_which_day(self):
        """Sem dia nem repetição, a próxima vez dessa hora: a que já passou, ou a de agora mesmo, é amanhã."""
        now, made = datetime(2026, 11, 9, 7, 0), []
        self.swap(alexa_devices, "datetime", mock.Mock(now=lambda: now, strptime=datetime.strptime))
        self.swap(alexa_devices, "ALEXA", mock.Mock(account=mock.Mock(create_alarm=lambda where, q, days: made.append(q)), names=lambda ids: ["Sala"]))
        today, tomorrow = now, now + timedelta(days=1)
        for time, days, day, when in (("07:01", [], "", today.replace(minute=1)), ("07:00", [], "", tomorrow), ("06:59", [], "", datetime(2026, 11, 10, 6, 59)), ("06:00", [0], "", datetime(2026, 11, 9, 6, 0)), ("06:00", [], "2026-11-09", datetime(2026, 11, 9, 6, 0))):
            alexa_devices.alexa_alarm("sala", time, days, day)
            self.assertEqual(made[-1], when)

    def test_how_many_boxes(self):
        self.assertIsNone(alexa_devices.alexa_post("/api/alexa/outra", {"onde": ["x"] * 60}))
        for bad in (["x"] * 61, "x", [5]):
            with self.assertRaisesRegex(ValueError, "Escolha uma Alexa"):
                alexa_devices.alexa_post("/api/alexa/outra", {"onde": bad})

    def test_which_module(self):
        """A lista de compras vai para o módulo certo, e só com ele ligado."""
        linked = [{"app": "gerencia", "ferramentas": ["x"]}, {"app": "resolvia", "ferramentas": ["y"]}, {"app": "economia", "ferramentas": []}]
        self.swap(alexa_devices.context, "APPS", mock.Mock(item_list=lambda: linked, use=lambda a, *args, **k: a["app"]))
        self.assertEqual(alexa_devices._alexa_use("resolvia", "resumo", {}), "resolvia")
        with self.assertRaises(LookupError):
            alexa_devices._alexa_use("economia", "lista", {})


class ThePrices(Base):
    def test_the_table(self):
        """A faixa de pedido grande, de mil a cem milhões; ao menos um modelo; lida até depois de amanhã, pelo fuso."""
        good = copy.deepcopy(tables.TABLES.data(tables.AI_PRICES))

        def is_valid(change):
            table = copy.deepcopy(good)
            change(table)
            try:
                official_prices.check_table(table)
                return True
            except ValueError:
                return False
        self.assertTrue(is_valid(lambda t: None))
        self.assertFalse(is_valid(lambda t: t.update(modelos={})))
        name = next(iter(good["modelos"]))
        self.assertTrue(is_valid(lambda t: t.update(modelos={name: t["modelos"][name]})))
        big = lambda n: lambda t: t["modelos"][name][0].update(grande={"entrada": 1, "saida": 1, "acima": n})  # noqa: E731
        self.assertEqual([is_valid(big(n)) for n in (999, 1000, 100_000_000, 100_000_001)], [False, True, True, False])
        company = next(iter(good["empresas"]))
        read = lambda days: lambda t: t["empresas"][company].update(lido=(date.today() + timedelta(days=days)).isoformat())  # noqa: E731
        with mock.patch.object(official_prices, "date", mock.Mock(wraps=date, today=lambda today=date.today(): today)):
            self.assertEqual([is_valid(read(d)) for d in (2, 3)], [True, False])

"""Os limites das listas da Alexa, do álbum do Google Fotos e do relógio: quantos itens podem sumir de uma vez, até quando uma foto lida ainda vale e
onde a resposta falada é cortada. Listas, fotos e pessoas inventadas."""
import datetime
import io
import json
import os
import unittest
import unittest.mock as mock
from types import SimpleNamespace

from tests.base import temp_folder
from integrations import echo_devices as E
from integrations import photo_album as F
from integrations import watch_app as W

NOW = 1_800_000_000.0
MEGA = 1024 * 1024
LINK = "https://photos.google.com/share/A?key=C"
ANA = {"id": "person.ana", "nome": "Ana"}


def pair(a, b, name, done_a=False, done_b=False):
    return {"a": a, "b": b, "na": name, "nb": name, "fa": done_a, "fb": done_b}


class TestEchoLists(unittest.TestCase):
    def setUp(self):
        self.t, self.log, self.done, self.account = [NOW], [], [], SimpleNamespace()
        self.h = E.Home(temp_folder(self), lambda: {}, None, lambda: "https://casa.exemplo", None, lambda *a: self.log.append(a[0]), account=self.account,
                        converter=lambda pcm: b"ID3", clock=lambda: self.t[0])

    def side(self, items):
        return SimpleNamespace(from_alexa="compras", app="economia", items=lambda: items, delete=lambda i, text: self.done.append(i), by=lambda text: self.done.append(text))

    def test_what_was_done_on_one_side_stays_on_the_other(self):
        for a, b, deletes in ((True, False, False), (False, True, False), (False, False, True)):
            _, does = E.compare([pair("a1", "b1", "leite", a, b)], {}, {"b1": ("Leite", False)})
            self.assertEqual("apagar" in [x[1] for x in does], deletes, (a, b))

    def test_the_one_to_buy_counts_when_the_name_is_repeated(self):
        for first, second, goes in ((True, False, ["a2"]), (False, False, ["a1"]), (False, True, ["a1"]), (True, True, [])):
            _, does = E.compare([], {"a1": ("leite", first), "a2": ("leite", second)}, {})
            self.assertEqual([x[2]["a"] for x in does], goes, (first, second))

    def test_which_notices_are_on_the_screen(self):
        notices = [{"id": n, "aparelho": "e1", "tipo": kind, "ligado": on} for n, kind, on in ((1, "lembrete", True), (2, "lembrete", False), (3, "alarme", False), (4, "alarme", True))]
        self.account.devices, self.account.notices = lambda: [{"id": "e1", "nome": "Sala", "tipo": "x", "online": True}], lambda: notices
        with mock.patch.object(E, "when", lambda a: ""):
            self.assertEqual([x["id"] for x in self.h.screen()["avisos"]], [1, 3, 4], "o alarme desligado continua lá, para ligar de novo")

    def test_a_recording_of_less_than_half_a_second(self):
        self.account.play = lambda url, ids: self.h.audio(url.rsplit("/", 1)[1][:-4]) and {"para": [], "fora": []}
        self.account._speakers = dict
        self.h.written(b"x" * 12_800)  # 0,4 s de 16 mil amostras de 2 bytes
        with self.assertRaisesRegex(E.AlexaError, "Não ouvi nada"):
            self.h.written(b"x" * 12_799)

    def test_how_many_recordings_are_kept(self):
        self.account.play = lambda url, ids: names.append(url.rsplit("/", 1)[1][:-4]) or self.h.audio(names[-1]) and {"para": [], "fora": []}
        self.account._speakers, names = dict, []
        for _ in range(12):
            self.h.written(b"x" * 20_000)
        self.assertEqual(list(self.h._audios), names[2:], "as dez últimas")
        self.t[0] += 600
        self.h.written(b"x" * 20_000)
        self.assertEqual(list(self.h._audios), names[12:], "as que venceram saem")

    def check(self, side, equalized):
        with mock.patch.object(self.h, "_sides", lambda: [(side, "x")]), mock.patch.object(self.h, "is_enabled", lambda: True), \
                mock.patch.object(self.h, "_equalize", lambda side, with_, B: equalized.append(B)):
            self.h.check()

    def test_when_the_lists_are_compared(self):
        for passed, changed, error, goes in ((299, False, "", 0), (300, False, "", 1), (299, True, "", 1), (299, True, "caiu", 0), (899, False, "caiu", 0), (900, False, "caiu", 1)):
            equalized, B = [], {"b1": ("Leite", False)}
            self.h._time, self.h._watched_items, self.h._errors = NOW - passed, {"compras": {} if changed else B}, {"compras": error}
            self.check(self.side(B), equalized)
            self.assertEqual(len(equalized), goes, (passed, changed, error))

    def test_an_error_is_noted_once(self):
        side = self.side({})
        for sentence in ("caiu", "caiu", "voltou e caiu de outro jeito"):
            self.h._errored(side, sentence)
        self.assertEqual(self.log, ["Alexa, lista de compras: caiu", "Alexa, lista de compras: voltou e caiu de outro jeito"])

    def equalize(self, gone, total):
        """Some da Alexa esta quantidade de itens, de tantos: quantos o app apaga na hora."""
        names = [f"item {n}" for n in range(total)]
        self.account.items = lambda which: [{"id": f"a{n}", "texto": x, "feito": False} for n, x in enumerate(names) if n >= gone]
        self.h._est, self.done = {"compras": {"com": "x", "pares": [pair(f"a{n}", f"b{n}", x) for n, x in enumerate(names)], "sumiu": 0}}, []
        side = self.side({f"b{n}": (x, False) for n, x in enumerate(names)})
        self.h._equalize(side, "x", side.items())
        return len(self.done)

    def test_too_many_gone_at_once(self):
        for gone, total, deleted in ((3, 3, 3), (4, 7, 0), (4, 8, 4), (4, 4, 0), (5, 9, 0), (5, 10, 5)):
            self.assertEqual(self.equalize(gone, total), deleted, f"{gone} de {total}")

    def test_the_name_alexa_gave(self):
        for text, name in (("Leite desnatado", "leite desnatado"), ("", "leite")):
            self.account.by, pairs = lambda which, v, text=text: {"id": "a9", "texto": text}, []
            self.h._make(self.side({}), "alexa", "por", pair("", "b1", "leite"), "Leite", {}, {}, pairs)
            self.assertEqual((pairs[0]["a"], pairs[0]["na"]), ("a9", name))

    def test_the_id_of_what_just_came_in(self):
        new = pair("a1", "", "leite")
        self.h._find(self.side({"b3": ("leite", False), "b2": ("leite", False), "b1": ("leite", True)}), [new], {"b2"})
        self.assertEqual(new["b"], "b3", "nem o que já tem par nem o que já foi comprado")


class TestAlbum(unittest.TestCase):
    def album(self, **k):
        self.link = [LINK]
        return F.Photos(temp_folder(self), lambda: self.link[0], log=lambda *a: self.log.append(" ".join(a)), **k)

    def setUp(self):
        self.log = []

    def answer(self, photos, following=None):
        """A resposta da rota do álbum, com o que vem junto e não interessa."""
        data = [None, photos] if following is None else [None, photos, following]
        return (")]}'\n\n" + json.dumps([["curto", 1], ["wrb.fr", "x"], "solto", {"a": 1, "b": 2, "c": 3}, ["wrb.fr", "x", json.dumps(data)]])).encode()

    def item(self, n, *more):
        return [f"chave-{n}", [f"https://lh3.googleusercontent.com/{n}"], *more]

    def test_the_photos_and_when_each_came_in(self):
        photos, following = F.items(self.answer([self.item(1, 100), self.item(2, 100, None, None), self.item(3, 100, None, None, 300), self.item(4, 100, None, None, "x")]).decode())
        self.assertEqual(([x["em"] for x in photos], following), ([100, 100, 300, 100], ""))

    def test_the_sizes(self):
        for size, fits in ((10, True), (11, False)):
            r = io.BytesIO(bytes(size))
            r.geturl = lambda: LINK
            with mock.patch.object(F.internet, "open_", lambda *a, r=r, **k: r):
                if fits:
                    self.assertEqual(len(F._open(None, 10)[1]), size)
                else:
                    self.assertRaises(F.AlbumError, F._open, None, 10)

    def opener(self, pages, limits=None, final=LINK):
        """Um Google de mentira: a página do álbum, as respostas em ordem e as fotos."""
        pages = list(pages)

        def opens(req, limit):
            if limits is not None:
                limits.append(limit)
            if "googleusercontent" in req.full_url:
                return req.full_url, b"" if req.full_url.split("/")[-1].startswith("ruim") else b"\xff\xd8foto"
            return (final, b'snAcKc\', request:["A",null,null,"C"]') if req.full_url == LINK else (req.full_url, pages.pop(0))
        return opens

    def test_it_reads_until_the_last_page(self):
        for pages, photos in (([("p2", 1), ("", 2)], 2), ([("p2", 1), ("p2", 2)], 2)):  # a que aponta para ela mesma também é a última
            r = F.read_album(LINK, self.opener(self.answer([self.item(n, 100)], following) for following, n in pages))
            self.assertEqual(len(r), photos)

    def test_an_address_that_is_not_google(self):
        with self.assertRaises(F.AlbumError):
            F.read_album(LINK, self.opener([self.answer([self.item(1, 100)], "")], final="https://fora.exemplo/share/A"))

    def test_an_album_of_exactly_the_chosen_size(self):
        photos = [{"id": f"{n:016x}", "em": n} for n in range(3)]
        self.assertEqual(F.choose(photos, 3), photos)
        self.assertEqual(len(F.choose(photos, 2)), 2)

    def test_how_much_is_read_and_what_did_not_come(self):
        limits = []
        a = self.album(open_=self.opener([self.answer([self.item(1, 100), self.item("ruim1", 100), self.item("ruim2", 100)], "")], limits))
        with mock.patch.object(F.shutil, "disk_usage", lambda p: SimpleNamespace(free=5_000_000)), mock.patch.object(F.number_options, "copy", lambda k: 5):
            a.iteration(NOW)
        self.assertEqual(limits, [12 * MEGA] * 5, "a página, a lista e as três fotos")
        self.assertEqual(self.log, ["Fotos: 1 guardadas, 2 sem resposta."])

    def test_the_room_left_on_the_disk(self):
        for free, copied in ((5_000_000, 1), (4_999_999, 0)):
            a = self.album(open_=self.opener([self.answer([self.item(1, 100)], "")]))
            with mock.patch.object(F.shutil, "disk_usage", lambda p, free=free: SimpleNamespace(free=free)), mock.patch.object(F.number_options, "copy", lambda k: 5):
                a.iteration(NOW)
            self.assertEqual(len(a.ids()), copied, free)

    def test_when_the_album_is_read_again(self):
        a, copies = self.album(), []
        with mock.patch.object(a, "_copy", lambda *k: copies.append(1) or ""):
            for error, passed, again in (("", 0, 0), ("", 86_399, 0), ("", 86_400, 1), ("caiu", 3539, 0), ("caiu", 3540, 1)):
                a._note_down(album=F._brand(LINK), em=NOW - passed, erro=error, quantas=F.HOW_MANY.start)
                copies.clear()
                a.iteration(NOW)
                self.assertEqual(len(copies), again, (error, passed))

    def test_what_saving_read_serves_for_ten_minutes(self):
        a = self.album(open_=self.opener([self.answer([], "")] * 2))
        for passed, serves in ((599, True), (600, False)):
            a._read_data = (LINK, ["lida ao salvar"], NOW - passed)
            with mock.patch.object(F.time, "time", lambda: NOW):
                self.assertEqual(a._read_once(LINK) == ["lida ao salvar"], serves, passed)

    def test_which_files_are_copies_and_how_much_they_take(self):
        a = self.album()
        for name in ("0123456789abcdef.jpg", "retrato.jpg", "0123456789abcdef.txt", "0123456789abcde0.tmp"):
            with open(os.path.join(a.folder, name), "wb"):
                pass
        self.assertEqual(a.ids(), ["0123456789abcdef"])
        for size, mb in ((3_670_016, 4), (3_670_015, 3)):  # três megas e meio, e um byte a menos
            with mock.patch.object(a, "_size", lambda size=size: size):
                self.assertEqual(a.state()["mb"], mb)


class TestWatch(unittest.TestCase):
    def watch(self, **k):
        self.t = [NOW]
        tools = SimpleNamespace(find=lambda fid, *a: None, is_muted=lambda fid: self.muted, every_one=lambda: [])
        return W.Watch(k.pop("tools", tools), lambda: SimpleNamespace(closed=lambda: []), lambda: [], k.pop("talk", None), lambda: True, lambda text: False,
                       today=lambda: datetime.date(2026, 12, 26), now=lambda: self.t[0])

    def test_where_a_spoken_answer_is_cut(self):
        self.assertEqual(W.is_short("a" * 320), ("a" * 320, False))
        self.assertEqual(W.is_short("a" * 321), ("a" * 319 + "…", True))
        for size, whole in ((40, False), (41, True)):  # uma frase curta demais não basta
            first = "a" * (size - 1) + "."
            text = W.is_short(f"{first} {'b ' * 200}")[0]
            self.assertEqual(text == first, whole, size)

    def test_the_id_and_the_tone_of_each_item(self):
        on, off = ({"nome": f"cronologia_{x}", "args": {"id": "r1"}} for x in ("marcar", "desmarcar"))
        base = {"nome": "Regar", "detalhe": "", "feito": False}
        groups = self.watch()._groups({"grupos": [{"titulo": "Hoje", "itens": [{**base, "liga": on, "tom": "atrasado"}, {**base, "desliga": off}, {**base, "liga": on, "desliga": off}, base]}]})
        self.assertEqual([(x["id"], x["tom"]) for x in groups[0]["itens"]], [("cronologia|r1", "atrasado"), ("cronologia|r1", ""), ("cronologia|r1", ""), ("", "")])

    def test_whose_day_it_is(self):
        me = []
        with mock.patch.object(W, "its", lambda c, r, name, others: me.append(name) or (c, r)), mock.patch.object(W.T, "day", lambda *a: {"titulo": "Hoje", "grupos": []}):
            for person in (ANA, {"id": "person.x"}):
                self.muted = ""
                self.watch()._day(person, "u-ana")
        self.assertEqual(me, ["Ana", ""])

    def test_the_hour_of_the_screen(self):
        w = self.watch()
        self.t[0] = 1000.5
        self.assertEqual(w._screen("Hoje", [], [], "Nada")["em"], 1_000_500)

    def test_undo_for_ten_minutes(self):
        w = self.watch()
        for passed, still in ((600, ["t1"]), (601, [])):
            w.done_list = {"u-ana": {"t1": (NOW, "Hoje", {})}}
            self.t[0] = NOW + passed
            self.assertEqual(list(w._recents("u-ana")), still, passed)

    def test_why_a_touch_did_nothing(self):
        item = {"id": "cronologia|r1", "feito": False, "liga": {"nome": "cronologia_marcar", "args": {}}, "desliga": None}
        for self.muted, says in (("O CronologIA não respondeu.", "O CronologIA não respondeu."), ("", W.LEFT)):
            with self.assertRaises(ValueError) as e:
                self.watch()._mark({"id": item["id"], "feito": True, "dia": "2026-12-26"}, ANA, "u-ana", lambda: ("", [{"titulo": "Hoje", "itens": [item]}], []))
            self.assertEqual(str(e.exception), says)

    def test_only_a_change_with_its_code_waits_for_the_yes(self):
        for more, waits in (({"confirmar": True, "mudanca": "m1"}, True), ({"confirmar": True}, False), ({"mudanca": "m1"}, False)):
            w = self.watch(talk=lambda *a, more=more: {"mensagens": [{"papel": "ia", "texto": "Apago a tarefa?", **more}]})
            self.assertEqual(w.ask({"texto": "apaga"}, ANA, "u-ana"), {"texto": "Apago a tarefa?", "mais": False, **({"mudanca": "m1"} if waits else {})}, more)


if __name__ == "__main__":
    unittest.main()

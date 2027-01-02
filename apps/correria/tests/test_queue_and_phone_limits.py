"""Os limites do Programar, dos preços do models.dev, da Foto da NASA, dos quadros prontos e do que vem do celular: os minutos de cada espera, dois
computadores na mesma fila e o que fica quando a resposta vem incompleta. Tudo inventado."""
import contextlib
import gzip
import io
import json
import os
import runpy
import shutil
import time
import unittest
import unittest.mock as mock

from tests import test_coding as coding
from tests import test_nasa as nasa
from tests.base import temp_folder
from ai import prices as PR
from board import catalog as K
from integrations import coding_helper as A
from integrations import nasa_photo as N
from services import coding_queue as P
from services import from_phone as F

ANA = {"id": "person.ana", "nome": "Ana"}
STORE, HOUSE = "b" * 12, "c" * 12
MEGA = 1024 * 1024


class TestQueue(unittest.TestCase):
    def setUp(self):
        self.h = coding.TheQueue("test_so_quem_assina")
        self.h.setUp()
        self.addCleanup(self.h.doCleanups)
        self.p = self.h.p
        now = mock.patch.object(self.p, "_notifies", lambda p, title, text: self.h.notices.append((title, text)))  # na hora, e não noutra linha
        now.start()
        self.addCleanup(now.stop)

    def at_work(self, program="claude", project=STORE):
        """Um pedido que o computador já pegou."""
        self.h.occasion()
        pid = self.p.ask_for("Corrige o total", project, program, ANA)
        self.h.occasion(i_have=[pid])
        return pid

    def other_pc(self):
        """Outro computador: (o dele, o de antes), para trocar quem assina."""
        before = self.h.m
        new = self.p.enter(json.dumps({"codigo": self.h.code(), "nome": "Notebook"}).encode())
        return new, before

    def test_the_code_lasts_fifteen_minutes(self):
        for seconds, entered in ((899, True), (900, False)):
            code = self.h.code()
            self.h.time[0] += seconds
            self.assertEqual(bool(self.p.enter(json.dumps({"codigo": code, "nome": f"PC {seconds}"}).encode())), entered, seconds)

    def sign(self, n):
        key = bytes.fromhex(self.h.m["chave"])
        status, body, _ = self.p.occasion(f"{self.h.m['id']}.{n}.{A.sign(key, 'pedido', 'vez', n, b'{}')}", b"{}")
        return status, json.loads(body)

    def test_the_clock_of_the_computer_may_be_ten_minutes_wrong(self):
        now = int(self.h.time[0] * 1000)
        self.assertEqual(self.sign(now - 600_001), (409, {"agora": now}))
        self.assertEqual(self.sign(now - 600_000)[0], 200)
        self.assertEqual(self.sign(now + 600_001)[0], 409)
        self.assertEqual(self.sign(now + 600_000)[0], 200)
        self.assertEqual(self.sign(now + 600_000), (409, {"agora": now + 600_001}), "o próximo número, e não o de agora, que já passou")

    def test_each_computer_has_its_own_requests(self):
        pid = self.at_work()
        new, before = self.other_pc()
        self.h.m = new
        self.h.occasion(projetos=[{"id": "d" * 12, "nome": "Site"}])
        self.assertEqual(self.h.ped()["estado"], "fazendo", "o outro computador não diz nada deste pedido")
        self.h.m = before
        self.h.occasion([self.h.end(pid, 5)], [pid])
        queued = self.p.ask_for("Outro", HOUSE, "claude", ANA)
        self.h.m = new
        self.assertEqual(self.h.occasion(projetos=[]), {}, "nem pega o que é do outro")
        self.p.remove(new["id"])
        self.assertEqual({x["id"]: x["estado"] for x in self.p.screen()["pedidos"]}, {pid: "pronto", queued: "fila"})
        self.p.remove(before["id"])
        self.assertEqual({x["id"]: x["estado"] for x in self.p.screen()["pedidos"]}, {pid: "pronto", queued: "erro"}, "o que já acabou fica como estava")

    def test_what_the_screen_says_of_a_computer(self):
        self.h.occasion()
        m = self.p.screen()["maquinas"][0]
        self.assertEqual((m["velho"], m["programas"]["claude"]["versao"], [x["id"] for x in m["projetos"]][:1]), (False, "1", [STORE]))
        self.h.occasion(v="1", programas={"claude": {"tem": True}})
        m = self.p.screen()["maquinas"][0]
        self.assertEqual((m["velho"], m["programas"]["claude"]["versao"]), (True, ""))
        self.p.alive.clear()
        self.assertEqual(self.p.screen()["maquinas"][0]["projetos"], [], "o CorrerIA acabou de ligar e o computador ainda não falou")

    def test_the_answer_goes_again_every_five_seconds(self):
        pid = self.at_work()
        asks = self.h.ev(pid, 1, "pede", k="k1", motivo="rodar os testes", comando="npm test")
        self.h.occasion([asks], [pid])
        self.p.answer(pid, True, ANA, "k1")
        says = {"dizer": [{"id": pid, "k": "k1", "sim": True}]}
        for more, expected in ((0, says), (4.9, {}), (0.1, says)):
            self.h.time[0] = round(self.h.time[0] + more, 1)
            self.assertEqual(self.h.occasion(i_have=[pid]), expected, more)
        self.h.occasion([self.h.ev(pid, 2, "respondida", k="outra")], [pid])
        self.assertEqual(self.h.ped()["estado"], "pede", "a resposta era de outra pergunta")
        self.h.occasion([self.h.ev(pid, 3, "respondida", k="k1")], [pid])
        self.h.occasion([self.h.ev(pid, 4, "respondida", k="k1")], [pid])  # de novo, sem pergunta nenhuma
        self.assertEqual(self.h.ped()["estado"], "fazendo")

    def test_the_notice_says_the_error_or_the_answer(self):
        for n, (more, text) in enumerate((({}, "Pronto."), ({"erro": "Sem espaço no disco."}, "Sem espaço no disco."))):
            pid = self.at_work(project=(STORE, HOUSE)[n])
            self.h.occasion([self.h.end(pid, 9, enviar=[], **more)], [pid])
            self.assertEqual(self.h.notices[-1][1], text)

    def test_the_longest_request(self):
        self.h.occasion()
        self.p.ask_for("x" * 100_000, STORE, "claude", ANA)
        self.assertEqual(len(self.h.ped()["pedido"]), 100_000)

    def test_who_asked(self):
        self.h.occasion()
        for project, who, name in ((STORE, ANA, "Ana"), (HOUSE, None, "")):
            self.p.ask_for("Corrige", project, "claude", who)
            self.assertEqual(self.h.ped()["quem"], name)

    def test_only_an_open_project_goes_on(self):
        pid = self.at_work()
        self.h.occasion([self.h.end(pid, 9)], [pid])
        self.h.op["fora"] = [STORE]
        self.assertEqual(self.h.error(self.p.resume, pid, "Mais um", ANA), "Esse projeto não está mais liberado.")
        self.h.op["fora"] = [HOUSE]
        self.p.resume(pid, "Mais um", ANA)
        self.assertEqual(self.h.ped()["pedido"], "Mais um")

    def test_the_older_ones_by_page(self):
        pid = self.at_work()
        self.h.occasion([self.h.end(pid, 9)], [pid])
        kept = next(x for x in self.p.requests if x["id"] == pid)
        os.makedirs(self.p.folder, exist_ok=True)
        ids = [f"{n:012x}" for n in range(1, 41)]
        for n, i in enumerate(ids):
            with open(os.path.join(self.p.folder, f"{n:012d}-{i}.json"), "w", encoding="utf-8") as f:
                json.dump({**kept, "id": i} if n else ["estragado"], f)
        r = self.p.older()
        self.assertEqual(([x["id"] for x in r["pedidos"]], r["mais"]), (ids[:0:-1], False), "os quarenta cabem numa página, e o estragado não aparece")
        shutil.copy(os.path.join(self.p.folder, f"{39:012d}-{ids[39]}.json"), os.path.join(self.p.folder, f"{40:012d}-{'f' * 12}.json"))
        self.assertTrue(self.p.older()["mais"])


class TestPrices(unittest.TestCase):
    def test_where_the_prices_come_from(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("CORRERIA_MODELS_DEV", None)
            self.assertEqual(runpy.run_module("ai.prices")["URL"], "https://models.dev/api.json")
            os.environ["CORRERIA_MODELS_DEV"] = "http://127.0.0.1:1/precos"
            self.assertEqual(runpy.run_module("ai.prices")["URL"], "http://127.0.0.1:1/precos")

    def test_one_bad_number_drops_the_whole_row(self):
        good = {"input": 2, "output": 10, "cache_read": 0.2, "cache_write": 2.5}
        self.assertEqual(PR._row(good, True), (2, 10, 0.2, 2.5))
        for field in ("cache_read", "cache_write"):
            self.assertIsNone(PR._row({**good, field: "grátis"}, True), field)

    def test_the_size_of_the_long_text(self):
        tier = lambda size, kind="context": {"tier": {"type": kind, "size": size}}  # noqa: E731
        self.assertEqual([PR._size(x) for x in (tier(1), tier(200_000))], [1, 200_000])
        for bad in ("x", {"tier": "x"}, {}, tier(0), tier(-1), tier("200"), tier(True), tier(200_000, "horas")):
            self.assertIsNone(PR._size(bad), bad)

    def test_the_biggest_answer(self):
        most, zipped = 20 * MEGA, [""]

        class Answer(io.BytesIO):
            headers = property(lambda self: {"Content-Encoding": zipped[0]})
        for size, fits in ((most, True), (most + 1, False)):
            raw = bytes(size)
            for zipped[0], body in (("", raw), ("gzip", gzip.compress(raw, 1))):
                with mock.patch.object(PR.internet, "open_", lambda *a, body=body, **k: Answer(body)), \
                        contextlib.nullcontext() if fits else self.assertRaisesRegex(PR.BadAnswer, "grande demais"):
                    self.assertEqual(len(PR.download()), size)

    def test_once_a_day(self):
        for name, seconds, due in (("23h59", 86_399, False), ("24h", 86_400, True)):
            self.assertEqual(PR.Prices._is_due(mock.Mock(asked_at=1000, read_at=None, now=lambda s=seconds: 1000 + s)), due, name)


class TestNasa(unittest.TestCase):
    def test_a_text_of_exactly_the_limit(self):
        self.assertEqual(N.plain("a lua cheia", 11), "a lua cheia")
        self.assertEqual(N.plain("a lua cheia", 10), "a lua…")

    def test_a_photo_already_of_the_right_size(self):
        address = nasa.ASSET + "/a.jpg?w=1920&h=1080&crop=faces,focalpoint"
        self.assertEqual(N.smaller(address), address, "nem uma letra muda")

    def test_the_biggest_photo(self):
        for size, fits in ((10, True), (11, False)):
            with mock.patch.object(N.internet, "open_", lambda *a, size=size, **k: io.BytesIO(bytes(size))), \
                    contextlib.nullcontext() if fits else self.assertRaisesRegex(N.NasaError, "grande demais"):
                self.assertEqual(len(N._open("https://exemplo", 10)), size)

    def photo(self, body=nasa.JPG):
        limits, days = [], [nasa.photo("2026-11-16")]

        def opener(url, limit):
            limits.append(limit)
            return json.dumps(days).encode() if "apod-basic" in url else body
        n = N.NasaPhoto(temp_folder(self), lambda: True, lambda *a: None, lambda: nasa.ADDRESS, lambda *a: None, opener)
        return n, limits

    def test_how_much_is_read(self):
        n, limits = self.photo()
        n.step(nasa.NOON)
        self.assertEqual(limits, [2 * MEGA, 20 * MEGA], "2 MB de lista e 20 MB de foto")

    def test_which_files_are_photos(self):
        for body, kind in ((b"RIFF\0\0\0\0WEBPfoto", "image/webp"), (b"RIFF\0\0\0\0WAVEsom", None), (b"OUTR\0\0\0\0WEBPx", None)):
            n, _ = self.photo(body)
            n.step(nasa.NOON)
            s = n._read()
            self.assertEqual((s.get("kind"), s["error"]), (kind, "" if kind else N.SILENT), body)

    def test_when_to_ask_again(self):
        due, t = self.photo()[0]._due, nasa.NOON
        night = time.mktime((2026, 11, 17, 3, 0, 0, 0, 0, -1))
        for why, s, now, asks in (
                ("deu erro agora", {"asked": t, "error": "x"}, t, False), ("há meio segundo", {"asked": t - 0.5, "error": "x"}, t, False),
                ("59 minutos depois do erro", {"asked": t - 3599, "error": "x"}, t, False), ("uma hora depois do erro", {"asked": t - 3600, "error": "x"}, t, True),
                ("a de hoje ainda não saiu, 5h59", {"asked": t - 21_599, "latest": "2026-11-15"}, t, False), ("6h depois", {"asked": t - 21_600, "latest": "2026-11-15"}, t, True),
                ("outro dia, antes das 3h", {"id": "a", "asked": t, "latest": "2026-11-16"}, night - 1, False), ("às 3h", {"id": "a", "asked": t, "latest": "2026-11-16"}, night, True),
                ("o relógio voltou", {"asked": t + 60}, t, True)):
            self.assertEqual(due(s, now), asks, why)

    def test_it_looks_every_half_hour(self):
        n, _ = self.photo()
        naps = []

        def wait(seconds):
            naps.append(seconds)
            raise InterruptedError
        with mock.patch.object(n, "step"), mock.patch.object(n.wake, "wait", wait), self.assertRaises(InterruptedError):
            n.loop()
        self.assertEqual(naps, [1800])


class TestReadyBoards(unittest.TestCase):
    def test_each_board_shows_its_own_kind(self):
        lines = [{"nome": kind, "tipo": kind, "tom": tone} for kind, tone in (
            ("remedio", "hoje"), ("serie", ""), ("manutencao", "hoje"), ("garantia", ""), ("consumivel", ""), ("tarefa", "atrasado"), ("aviso", "atrasado"), ("tarefa-de-hoje", "hoje"))]
        for board, shown in (("remedios", ["remedio"]), ("atrasadas", ["tarefa"]), ("episodios", ["serie"]), ("manutencoes", ["manutencao"]), ("garantias", ["garantia"]),
                             ("estoque", ["garantia", "consumivel"])):
            self.assertEqual([x["nome"] for x in lines if K.FILTER[board][0](x)], shown, board)


class TestFromPhone(unittest.TestCase):
    def setUp(self):
        self.item, self.told, self.kept, self.used = {"id": "m1", "login": "u-ana", "nome": "Ração"}, [], None, []
        self.modules = [{"app": a, "nome": a, "ferramentas": "/x"} for a in ("cronologia", "memoria", "economia")]
        items = mock.Mock(item=lambda mid, login: self.item, do_change=lambda mid, **k: self.kept)
        items.only_one = lambda mid: contextlib.nullcontext()
        for where, name, new in ((F, "SENT_ITEMS", items), (F.home_assistant, "ha_people", lambda: [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana"}]),
                                 (F.context.APPS, "item_list", lambda: self.modules), (F.context.APPS, "use", lambda app, tool, *a, **k: self.used.append((app["app"], tool)) or ""),
                                 (F, "where_to_store", lambda: [{"id": "compras", "nome": "Lista de compras"}]), (F, "how_login", lambda login: contextlib.nullcontext())):
            p = mock.patch.object(where, name, new)
            p.start()
            self.addCleanup(p.stop)

    def test_the_item_that_left_while_it_was_stored(self):
        self.assertEqual(F.store_from_phone("m1", "u-ana", "compras")["feito"]["onde"], "compras")
        self.assertEqual(self.used, [("economia", "por_na_lista")])

    def test_undo_in_the_module_where_it_went(self):
        self.item["feito"] = {"onde": "memoria", "desfaz": ["memoria", "apagar_folha", {"id": "f1"}]}
        with mock.patch.object(F, "_phone_notice", lambda x, *a: self.told.append((x["nome"], a[0]))):
            F.undo_from_phone("m1", "desfazer", ANA)  # o item já saiu da lista: o aviso usa o de antes
            self.kept = {**self.item, "nome": "Ração de gato"}
            F.undo_from_phone("m1", "desfazer", ANA)
        self.assertEqual(self.used, [("memoria", "apagar_folha")] * 2)
        self.assertEqual(self.told, [("Ração", "📥 Desfeito. Onde guardar?"), ("Ração de gato", "📥 Desfeito. Onde guardar?")])

    def test_until_when_the_buttons_of_the_notice_work(self):
        until, day = [], 86_400
        with mock.patch.object(F, "_login_folks", lambda login: {**ANA, "celulares": ["ana", "tablet"]}), mock.patch.object(F.state, "shortcut", lambda: ""), \
                mock.patch.object(F.home_alerts.BUTTONS, "new_ones", lambda *a: until.append(a[4]) or []), mock.patch.object(F.time, "time", lambda: 1000), \
                mock.patch.object(F.mcp_server, "send_for_approval", lambda cel, *a: cel in goes), mock.patch.object(F.number_options, "chosen", lambda k: days):
            for days, subject, seconds in ((None, "celular", 365 * day), (30, "celular", 30 * day), (30, "celular-desfazer", day)):
                goes = ["ana"]
                self.assertTrue(F._phone_notice(self.item, "x", "y", {"a": "A"}, subject), "um dos celulares recebeu")
                self.assertEqual(until[-1], 1000 + seconds, subject)
            goes = []
            self.assertFalse(F._phone_notice(self.item, "x", "y"))

    def test_it_only_listens_with_home_assistant(self):
        with mock.patch.object(F.settings, "TOKEN", ""), mock.patch.object(F.config, "load_config", lambda: {"mandar_on": True}), mock.patch.object(F.threading, "Thread") as t:
            F.listen_phone()
        t.assert_not_called()

    def test_a_fallen_connection_is_noted_once(self):
        steps, notes = iter([OSError("caiu"), OSError("caiu"), None, OSError("caiu"), None]), []
        turns = iter([True] * 5 + [False])

        def listen(*a):
            e = next(steps)
            if e:
                raise e
        with mock.patch.object(F.ws_ha, "listen", listen), mock.patch.object(F.config, "load_config", lambda: {"mandar_on": next(turns)}), \
                mock.patch.object(F.settings, "log", lambda *a: notes.append(a)):
            F._phone_loop(lambda s: None)
        self.assertEqual(len(notes), 2, "uma linha cada vez que cai, e não a cada tentativa")


if __name__ == "__main__":
    unittest.main()

"""O leitor de páginas que esperam o JavaScript, sem um Chrome: quanto espera, o que pesa, quem é morto no fim e o que não é página. O relógio é de mentira."""
import os
import types
import unittest
import unittest.mock as mock

from integrations import page_reader as R
from tests.base import temp_folder

URL = "https://loja.exemplo.com/"


class Clock:
    """Anda de 0,25 em 0,25 a cada espera; passou de mil, o laço não acaba."""

    def __init__(self):
        self.now, self.turns = 1000.0, 0

    def monotonic(self):
        return self.now

    def sleep(self, _seconds):
        self.now += 0.25
        self.turns += 1
        if self.turns > 1000:
            raise AssertionError("não acaba")


class Base(unittest.TestCase):
    def setUp(self):
        self.clock, self.logs = Clock(), []
        self.reader = R.PageReader(lambda *a: self.logs.append(" ".join(map(str, a))), program=__file__)
        p = mock.patch.object(R, "time", self.clock)
        p.start()
        self.addCleanup(p.stop)


class TheWait(Base):
    def wait(self, state, idle=(), until=30.0, heavy=lambda: False):
        """Quantos segundos esperou. state(segundos): o que a página diz de si."""
        start = self.clock.now = 1000.0
        self.clock.turns = 0
        self.reader._run = lambda tools, tab, frame, script: state(self.clock.now - start)
        self.reader._wait(types.SimpleNamespace(idle=set(idle)), "s1", "f1", start + until, heavy)
        return self.clock.now - start

    def test_until_it_stops_growing(self):
        """Parada há 0,7 s sem pedido nenhum, ou há 4 s com um que não acaba. A que cresce e a que ainda carrega não estão paradas."""
        still = lambda t: {"size": 5, "ready": "complete"}  # noqa: E731
        self.assertEqual([self.wait(still, ["f1"]), self.wait(still, ["outro"])], [0.75, 4])
        self.assertEqual(self.wait(lambda t: {"size": min(t, 3), "ready": "complete"}, ["f1"]), 3.75)
        self.assertEqual(self.wait(lambda t: {"size": 5, "ready": "complete" if t >= 3 else "loading"}, ["f1"]), 3.5)

    def test_it_keeps_time_to_bring_the_page(self):
        """Os últimos 6 segundos são para trazer o que já apareceu."""
        self.assertEqual(self.wait(lambda t: {"size": t, "ready": "complete"}, until=20), 14)

    def test_it_is_weighed_about_once_a_second(self):
        seen = []
        self.wait(lambda t: {"size": t, "ready": "complete"}, until=26, heavy=lambda: seen.append(self.clock.now))
        gaps = [b - a for a, b in zip(seen, seen[1:])]
        self.assertTrue(gaps and all(1 <= g <= 1.5 for g in gaps), gaps)
        with self.assertRaises(R.Refused) as e:
            self.wait(lambda t: {"size": t}, heavy=lambda: True)
        self.assertEqual(str(e.exception), R.TOO_BIG)


class TheProcess(Base):
    def test_only_its_own_memory(self):
        """O peso é o do Chrome desta página, e um dos dois limites basta: a memória ou o disco."""
        mine, other = (4242, 4242, R.MAX_MEMORY), (9, 9, 90_000)
        for processes, disk, heavy in (([mine, other], R.MAX_DISK, False), ([mine, (4243, 4242, 1)], 0, True), ([], R.MAX_DISK + 1, True)):
            with mock.patch.object(R, "_processes", lambda p=processes: p), mock.patch.object(R, "_folder_size", lambda folder, d=disk: d):
                self.assertEqual(self.reader._too_heavy(types.SimpleNamespace(pid=4242), "/x"), heavy)

    def test_the_door_that_does_not_open(self):
        """Desiste no fim do tempo, ou na hora em que o Chrome fecha."""
        folder = temp_folder(self)
        for alive, turns in ((None, 8), (1, 0)):
            self.clock.now, self.clock.turns = 1000.0, 0
            self.assertRaises(OSError, self.reader._door, folder, types.SimpleNamespace(poll=lambda a=alive: a), 1002.0)
            self.assertEqual(self.clock.turns, turns)
        with open(os.path.join(folder, "DevToolsActivePort"), "w", encoding="ascii") as f:
            f.write("4567\n/devtools/browser/x")
        self.assertEqual(self.reader._door(folder, types.SimpleNamespace(poll=lambda: None), 1002.0), (4567, "/devtools/browser/x"))

    def test_it_has_a_group_of_its_own(self):
        """O grupo dele é o que se mata no fim: no do servidor, o CorrerIA cairia junto."""
        gate = types.SimpleNamespace(server_address=("127.0.0.1", 1234))
        for system, own in (("linux", True), ("win32", False)):
            with mock.patch.object(R.subprocess, "Popen") as popen, mock.patch.object(R.sys, "platform", system):
                self.reader._start("/tmp/x", gate, None)
            self.assertIs(popen.call_args.kwargs["start_new_session"], own)

    def test_who_is_born_in_the_middle_dies_too(self):
        """O que se multiplica é morto até não sobrar nenhum, cinco vezes no máximo."""
        for rounds, dead in (([[7, 8], [9], [], [10]], [7, 8, 9]), ([[n] for n in range(20, 29)], [20, 21, 22, 23, 24])):
            killed = []
            self.reader._belong_to = lambda user, r=iter(rounds): next(r)
            with mock.patch.object(R.os, "killpg", create=True), mock.patch.object(R.os, "kill", lambda pid, signal, k=killed: k.append(pid)):
                self.reader._stop(mock.Mock(pid=4242), ("991", "991"))
            self.assertEqual(killed, dead)


class TheVisit(Base):
    def visit(self, went=None, state=None, page=None):
        self.reader._open_tab = lambda tools: "s1"
        self.reader._wait = lambda *a: {"url": URL, "status": 200} if state is None else state
        self.reader._run = lambda *a: {"title": "Loja", "text": "oi", "html": "<p>oi</p>"} if page is None else page
        tools = types.SimpleNamespace(call=lambda *a: {"frameId": "f1", **(went or {})})
        with mock.patch.object(R, "check_address", lambda url: url):
            return self.reader._visit(tools, URL, 1030.0, None)

    def test_what_is_a_page(self):
        self.assertEqual(self.visit(), {"url": URL, "status": 200, "title": "Loja", "text": "oi", "html": "<p>oi</p>"})
        self.assertEqual(self.visit(state={"url": URL, "status": "x"}, page={"html": "<p>"}), {"url": URL, "status": 0, "title": "", "text": "", "html": "<p>"})

    def test_what_is_not(self):
        """Um arquivo para baixar, o que não abriu, a página do próprio Chrome e a vazia."""
        for k, says in (({"went": {"isDownload": True}}, R.IS_FILE), ({"went": {"errorText": "net::ERR_ABORTED"}}, R.IS_FILE), ({"went": {"errorText": "net::ERR_FAILED"}}, R.NOT_OPEN),
                        ({"state": {"url": "about:blank"}}, R.NOT_OPEN), ({"state": {}}, R.NOT_OPEN), ({"page": {"text": "oi"}}, R.NOT_OPEN)):
            with self.assertRaises(R.Refused) as e:
                self.visit(**k)
            self.assertEqual(str(e.exception), says, k)


if __name__ == "__main__":
    unittest.main()

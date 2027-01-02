"""Os prazos da lista de modelos (ai/model_list.py) e do aviso de acesso estranho (services/access_log.py), até o segundo em que mudam. Relógio de mentira, sem rede."""
import ipaddress
import json
import os
import unittest
import unittest.mock as mock
from datetime import date, datetime, timedelta

from ai import model_list as M
from services import access_log as L
from shared import model_lifecycle
from tests.base import temp_folder

NOW = datetime(2026, 12, 25, 10, 0).timestamp()
HOUR, DAY = 3600, 86400
OLD, NEW = "claude-opus-5-5", "claude-opus-5-6"


class TheModels(unittest.TestCase):
    def setUp(self):
        self.time = NOW
        self.m = M.Models(os.path.join(temp_folder(self), "modelos.json"), lambda *a: None, lambda: self.time)

    def after(self, seconds, f):
        self.time = NOW + seconds
        got = f()
        self.time = NOW
        return got

    def test_how_long_each_thing_is_worth(self):
        """A lista, 12 horas; o modelo que não respondeu, 20 horas; o aviso do que saiu do ar, 30 dias."""
        self.m.stash("claude", [{"id": NEW}, {"id": OLD}])
        self.m.did_not_answer("claude", NEW)
        self.m.replaced("claude", OLD, NEW)
        for f, seconds in ((lambda: self.m.stale("claude"), 12 * HOUR), (lambda: self.m.can_try("claude", NEW), 20 * HOUR), (lambda: self.m.has_left("claude", NEW) is None, 30 * DAY)):
            self.assertEqual([self.after(s, f) for s in (0, seconds - 1, seconds)], [False, False, True], seconds)

    def leaves_in(self, days):
        day = (date(2026, 12, 25) + timedelta(days=days)).isoformat()
        return mock.patch.object(model_lifecycle, "leaves", lambda model: {"dia": day} if model == OLD else None)

    def test_the_last_day_still_warns(self):
        for days, warns in ((1, True), (0, False), (30, True), (31, False)):
            with self.leaves_in(days):
                self.assertEqual(self.m.leaving("claude", OLD) is not None, warns, days)

    def test_seen_first_and_told_later(self):
        """Quem já viu na tela não vê de novo porque o celular contou depois."""
        self.m.stash("claude", [{"id": NEW}, {"id": OLD}])
        with self.leaves_in(10):
            self.m.saw("claude", OLD)
            self.m.did_notify("claude", OLD)
            self.assertEqual((self.m.rows("claude", OLD), self.m.rows("claude", OLD, to_be_notified=True)), ([], []))
        with self.leaves_in(9):
            self.assertEqual(len(self.m.rows("claude", OLD)), 1, "o dia mudou: conta de novo")

    def test_a_line_that_is_not_a_text(self):
        """Sem uma linha que se entenda, cada modelo é o seu: nenhum some por causa do outro."""
        for line in (5, None, ""):
            self.assertEqual(sorted(x["id"] for x in M.from_claude([{"id": OLD, "line": line}, {"id": "claude-sonnet-5", "line": line}])[0]), [OLD, "claude-sonnet-5"])


class TheAccess(unittest.TestCase):
    def setUp(self):
        self.file, self.time = os.path.join(temp_folder(self), "acessos.json"), NOW
        for name in ("from_claude",):
            p = mock.patch.object(L, name, lambda ip: False)
            p.start()
            self.addCleanup(p.stop)
        self.log = self.new_one()

    def new_one(self):
        return L.AccessLog(self.file, lambda *a: None, lambda: self.time)

    def strange(self, after, ip="203.0.113.7"):
        self.time = NOW + after
        return self.log.strange("c1", ipaddress.ip_address(ip))

    def test_the_same_place_once_a_week(self):
        """A mesma rede, uma vez em sete dias; outra rede, com uma hora entre uma e outra."""
        self.assertEqual([self.strange(0), self.strange(1, "203.0.113.99"), self.strange(HOUR - 1, "198.51.100.1"), self.strange(HOUR, "198.51.100.1")], [True, False, False, True])
        self.assertEqual([self.strange(7 * DAY - 1), self.strange(7 * DAY)], [False, True])

    def test_the_week_is_kept_in_the_file(self):
        """O minuto que grava não esquece o lugar antes dos sete dias."""
        self.strange(0)
        for after, warns in ((7 * DAY - 1, False), (7 * DAY, True)):
            self.time = NOW + after
            self.log.dirty = True
            self.log.stash()
            self.log = self.new_one()
            self.assertEqual(self.strange(after), warns)

    def test_the_notice_that_reached_nobody(self):
        """Tenta de novo em dez minutos, e não na hora cheia nem logo em seguida."""
        self.strange(0)
        self.log.did_not_go("c1", ipaddress.ip_address("203.0.113.7"))
        self.assertEqual([self.strange(1), self.strange(599), self.strange(600)], [False, False, True])

    def test_a_connection_that_ends_leaves_the_file(self):
        """A conexão apagada sai do arquivo; apagar uma que não existe não desfaz o que ainda falta gravar."""
        self.strange(0)
        self.log.stash()
        self.assertEqual(list(self.saved()["ias"]), ["c1"])
        self.log.remove("c1")
        self.log.remove("nenhuma")
        self.log.stash()
        self.assertEqual(self.saved()["ias"], {})

    def saved(self):
        with open(self.file, encoding="utf-8") as f:
            return json.load(f)

    def test_a_broken_file(self):
        """Só os números valem como hora de um aviso: um texto no lugar não pode derrubar a conta."""
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"ias": {"c1": {"avisos": {"a": "ontem", "b": True, "c": NOW - 9 * DAY}}}}, f)
        self.assertTrue(self.strange(0))
        self.assertEqual(sorted(self.log.data()["ias"]["c1"]["avisos"]), ["203.0.113.0/24", "c"])


if __name__ == "__main__":
    unittest.main()

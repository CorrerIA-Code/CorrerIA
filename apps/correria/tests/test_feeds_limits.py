"""O que os quadros pedem aos módulos (board/feeds.py): quando vale o guardado, quando um fio busca de novo e o que some para quem não abre um módulo. Sem rede e sem fio de verdade."""
import json
import unittest
import unittest.mock as mock

from tests.base import import_server

import_server()
from board import feeds as F  # noqa: E402

NOW = 1_800_000_000.0


class Base(unittest.TestCase):
    def setUp(self):
        self.threads = []
        for target, name, value in ((F.time, "time", lambda: NOW), (F.threading, "Thread", lambda target, daemon, **k: self.threads.append(target) or mock.Mock()), (F.settings, "TOKEN", "x"),
                                    (F.settings, "log", lambda *a: None)):
            self.swap(target, name, value)

    def swap(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)
        return value

    def asks(self, f, *a, **k):
        """(o que veio, quantos fios foram buscar)."""
        self.threads.clear()
        return f(*a, **k), len(self.threads)


class TheNumbersOfTheModules(Base):
    def test_when_it_asks_again(self):
        """Dentro do prazo, o guardado; passado dele, o guardado e um fio só; sem nada, espera a resposta."""
        c = self.swap(F, "_apps_cache", {"t": NOW - F.APPS_BOARD_SEC + 1, "v": {"a": 1}, "indo": False})
        self.assertEqual(self.asks(F._apps_board), ({"a": 1}, 0))
        c["t"] -= 1
        self.assertEqual((self.asks(F._apps_board), self.asks(F._apps_board)), (({"a": 1}, 1), ({"a": 1}, 0)))
        fetch = self.swap(F, "_fetch_apps", mock.Mock(side_effect=lambda: c.update(v={"b": 2}, t=NOW)))
        c.update(v=None, t=NOW)
        self.assertEqual((self.asks(F._apps_board), fetch.call_count), (({"b": 2}, 0), 1))

    def test_who_does_not_open_a_module(self):
        """O módulo que a pessoa não abre não aparece, nem na lista dos que não responderam."""
        value = {"gerencia": 1, "resolvia": 2, "correria:mudos": {"gerencia": "GerencIA", "memoria": "MemorIA"}}
        for no, shown in ((set(), value), ({"gerencia"}, {"resolvia": 2, "correria:mudos": {"memoria": "MemorIA"}}), ({"gerencia", "memoria"}, {"resolvia": 2})):
            with mock.patch.object(F.apps, "outside", lambda n=no: n):
                self.assertEqual(([F._only_openable(v) for v in (None, {})], F._only_openable(dict(value))), ([None, {}], shown))


class TheQuotas(Base):
    def test_what_came(self):
        c = self.swap(F, "_quotas_cache", {"t": 0.0, "v": None, "indo": True})
        for says, kept in (({"apps": [1]}, [1]), ({"apps": {}}, []), ([1], []), ({}, [])):
            with mock.patch.object(F.app_tools, "quotas_text", lambda force, s=says: json.dumps(s)):
                F._fetch_quotas()
            self.assertEqual(c, {"t": NOW, "v": kept, "indo": False})

    def test_when_it_asks_again(self):
        """O Atualizar e a primeira vez esperam; quem já está buscando não busca duas vezes."""
        c = self.swap(F, "_quotas_cache", {"t": NOW, "v": [1], "indo": False})
        fetch = self.swap(F, "_fetch_quotas", mock.Mock())
        for v, going, force, times in (([1], False, False, 0), ([1], False, True, 1), ([1], True, True, 0), (None, False, False, 1), (None, True, False, 0), (None, False, True, 1)):
            c.update(v=v, indo=going)
            fetch.reset_mock()
            self.assertEqual((self.asks(F._quotas_board, force), fetch.call_count), ((v or [], 0), times), (v, going, force))


class TheHouse(Base):
    def test_the_rounds_that_are_late(self):
        """O exemplo só aparece no modo de desenvolver e sem ronda de verdade atrasada."""
        late = [{"nome": "Quintal"}]
        for token, dev, rows, on, shown in (("", True, [], True, F.ROUNDS_BOARD_SAMPLE), ("", True, late, True, late), ("x", True, [], True, []), ("", False, [], True, []), ("x", False, late, True, late),
                                            ("x", False, late, False, None)):
            with mock.patch.object(F.settings, "TOKEN", token), mock.patch.object(F.settings, "DEV", dev), mock.patch.dict(F.settings.STATE, {"rondas_atrasadas": rows}), \
                    mock.patch.object(F.config, "enabled_rounds", lambda o=on: o):
                self.assertEqual(F.rounds_board(), shown)

    def test_the_board_does_not_wait(self):
        """Velho, o quadro mostra o de antes e um fio busca; quem espera (a ferramenta da IA) recebe o novo, mesmo com um fio já buscando."""
        new = {"apps": [], "faltam": []}
        self.swap(F.context, "IND", mock.Mock(all_items=mock.Mock(return_value=new)))
        for age, going, wait, got in ((0, False, False, ("velho", 0)), (1e6, False, False, ("velho", 1)), (1e6, True, False, ("velho", 0)), (1e6, True, True, ("novo", 0)), (0, True, True, ("velho", 0)),
                                      (1e6, False, True, ("novo", 0))):
            old = {"apps": [1], "faltam": []}
            with mock.patch.object(F, "_board_home", {"t": NOW - age, "v": old, "indo": going}):
                v, threads = self.asks(F._home_board, wait)
            self.assertEqual(("novo" if v is new else "velho" if v is old else v, threads), got, (age, going, wait))


if __name__ == "__main__":
    unittest.main()

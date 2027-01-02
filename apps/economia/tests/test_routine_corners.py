"""O que o módulo faz sozinho de tempos em tempos, nos cantos: o prazo redondo, as lojas que contam, a chave recusada e o Adicionar do CorrerIA. Lojas,
chaves e listas inventadas."""
import importlib
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from support import category, clean, server

NOW = datetime(2026, 6, 20, 12, 0, tzinfo=timezone.utc)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)


class Routine(Base):
    def setUp(self):
        self.R = importlib.import_module("stores.routine")

    def test_when_it_is_old(self):
        """Com dois dias redondos já passou do prazo; um segundo antes, não."""
        for at, old in (("2026-06-18T12:00:00+00:00", True), ("2026-06-18T12:00:01+00:00", False), (None, True)):
            self.assertEqual(self.R._stale(at, 2, NOW), old, at)

    def test_which_stores_count(self):
        """Só as que têm endereço e a casa acompanha: nunca a online, nem a rede que ficou sem loja."""
        of = {"categorias": [category("mercados", [("merc-sol", "Sol", 1), ("merc-lua", "Lua", 90)]), category("online", [("onli-mar", "Mar", None)])]}
        of["categorias"][0]["redes"].append({"id": "merc-rio", "nome": "Rio"})
        self.assertEqual(self.R.tracked_store_names({"lojas": {"manter": ["merc-rio"]}}, of), {"Sol"})

    def test_the_map_that_failed_waits(self):
        began = []
        self.swap(self.R.config, "load_config", lambda: {})
        self.swap(self.R, "each_store", lambda cfg: 30)
        self.swap(self.R.threading, "Thread", lambda target, args, daemon: mock.Mock(start=lambda: began.append(args)))
        wait = timedelta(hours=self.R.STORES_WAIT_H)
        for ago, runs in ((wait - timedelta(seconds=1), 0), (wait, 1)):
            self.swap(self.R, "ROUTINE", {**self.R.ROUTINE, "lojas_rodando": False, "lojas_falhou": NOW - ago})
            self.R.stores_on_the_spot(NOW)
            self.assertEqual(len(began), runs, ago)


class Keys(Base):
    def test_the_mark_of_a_key(self):
        """A marca muda com a chave, e sem chave não há marca."""
        keys = importlib.import_module("integrations.keys")
        marks = []
        for kept in ({"key": "abc"}, {"key": "abd"}, {"key": None}, None):
            self.swap(keys, "secret_keys", lambda kept=kept: {"serpapi": kept})
            marks.append(keys._key_brand("serpapi"))
        self.assertEqual((len(marks[0]), len(marks[1]), marks[2:]), (16, 16, ["", ""]))
        self.assertNotEqual(marks[0], marks[1])

    def test_a_test_that_passed_is_no_refusal(self):
        keys = importlib.import_module("integrations.keys")
        words = "O SerpApi recusou a chave."
        self.assertTrue(keys.REFUSED_KEY.search(words))
        for ok, refused in ((False, ["serpapi"]), (True, [])):
            keys.note_refusal("serpapi", {"ok": ok, "msg": words})
            self.assertEqual(list(self.S.read_json(keys.REFUSED_LIST, {})), refused)


class AddFromTheCenter(Base):
    def test_what_can_be_added(self):
        """Com as listas prontas ligadas e nenhuma lista, o item não teria onde entrar."""
        new = importlib.import_module("integrations.correria_economia").correria_new
        on, one = {"opcoes": {"listas": True}}, {"listas": [{"id": "l1", "nome": "Semanal"}]}
        for cfg, kinds in (({}, ["item", "reposicao"]), (on, ["reposicao"]), ({**on, **one}, ["item", "reposicao"]), (one, ["item", "reposicao"]), ({**on, "listas": ["torta", {"id": "l1"}]}, ["reposicao"])):
            self.assertEqual([x["tipo"] for x in new(cfg)], kinds, cfg)


if __name__ == "__main__":
    unittest.main()

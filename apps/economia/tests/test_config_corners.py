"""As opções da casa nos cantos: a lista padrão, o disco que não leu, de onde os dados voltaram e a quantidade de um item. Dados inventados."""
import importlib
import unittest
from unittest import mock

from support import clean, server


class Config(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.C = importlib.import_module("data.config")

    def setUp(self):
        self.log.clear()
        self.C.DID_NOT_OPEN.clear()
        self.addCleanup(self.C.DID_NOT_OPEN.clear)

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_one_list_is_always_the_default(self):
        cfg = {"listas": ["torta", {"id": "l1", "nome": "Semanal"}, {"id": "l2", "nome": "Mensal"}, {"id": "l3"}]}
        self.assertEqual(self.C.default_list(cfg)["id"], "l1")
        self.C.normalize_default_lists(cfg)
        self.assertEqual([x.get("padrao") for x in cfg["listas"][1:]], [True, None, None])
        cfg = {"listas": [{"id": "l1", "nome": "Semanal"}, {"id": "l2", "nome": "Mensal", "padrao": True}]}
        self.C.normalize_default_lists(cfg)
        self.assertEqual(self.C.default_list(cfg)["id"], "l2")
        self.assertIsNone(self.C.normalize_default_lists("torto"))

    def test_the_disk_that_did_not_read(self):
        """Tenta cinco vezes e desiste; no Registro, uma linha só enquanto durar."""
        tries = []

        def read(name):
            tries.append(name)
            raise PermissionError("ocupado")
        self.swap(self.C.time, "sleep", lambda s: None)
        self.swap(self.C.documents, "DATABASE", mock.Mock(read=read))
        with self.assertRaises(PermissionError):
            self.C._open_config()
        self.assertEqual(len(tries), 5)
        for _ in range(2):
            self.assertEqual(self.C._rollback_version(), {})
            self.assertEqual(self.log, ["dados: não consegui ler o config.json (ocupado)"])

    def redo(self, version, backup):
        written = {}
        base = mock.MagicMock(file="x", return_order=lambda versions: [("2026-06-02", "v1.json"), ("2026-06-01", None)], from_backup=backup)
        base.read.side_effect = lambda name: (_ for _ in ()).throw(ValueError("torto")) if name == "config" else {}
        self.swap(self.C.documents, "DATABASE", base)
        for thing, name, new in ((self.C, "_store_bad", lambda *a: True), (self.C, "_redo", lambda docs: None), (self.C.data_files, "write_json", lambda path, d: written.update({path: d})),
                                 (self.C.data_files, "read_json", version), (self.C.versions, "list_versions", lambda: []), (self.C.safe_files, "delete", lambda path: None)):
            self.swap(thing, name, new)
        self.C._redo_database("torto")
        return written.get(self.C.CAME_BACK_PATH)

    def broken(self, *_):
        raise ValueError("cortado")

    def test_where_it_came_back_from(self):
        """A tela diz de qual versão, ou que foi da cópia do dia; o Registro diz qual não abriu."""
        self.assertEqual(self.redo(lambda *a: {"lista": []}, self.broken), {"em": "2026-06-02", "versao": "v1.json"})
        self.assertEqual(self.redo(self.broken, lambda doc: {"lista": []}), {"em": "2026-06-01", "versao": "a cópia do dia"})
        self.assertIn("dados: não consegui voltar à v1.json (cortado)", self.log)
        self.assertIsNone(self.redo(self.broken, self.broken))
        self.assertIn("dados: não consegui voltar à cópia do dia (cortado)", self.log)

    def test_when_the_inventory_is_turned_off(self):
        """Só sem a Reposição do InventarIA o que veio dele é esquecido."""
        forgot = []
        self.swap(self.C.inventory, "_inv_forget", lambda: forgot.append(1))
        for on, times in ((True, 0), (False, 1)):
            forgot.clear()
            self.swap(self.C.restock, "restock_enabled", lambda cfg, what, on=on: on)
            self.C.write_config({"lista": []})
            self.assertEqual(len(forgot), times)

    def test_how_many_of_an_item(self):
        self.assertEqual([self.C.item_qty({"qtd": q}) for q in (1, 2, 99, 100, 0, "3", "torto", None)], [1, 2, 99, 1, 1, 3, 1, 1])


if __name__ == "__main__":
    unittest.main()

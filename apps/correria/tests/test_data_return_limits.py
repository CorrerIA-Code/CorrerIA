"""O banco e os arquivos que não abrem: o que volta de cada versão, o que se diz à pessoa, e o banco bom que ninguém troca. Nada do disco de verdade."""
import contextlib
import json
import os
import threading
import unittest
import unittest.mock as mock

from tests.base import import_server, temp_folder
import_server()
from data import store  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.logs, self.written = [], {}
        self.swap(store.settings, "log", lambda *a: self.logs.append(" ".join(map(str, a))))
        self.swap(store, "_write", lambda path, text: self.written.update({os.path.basename(path): json.loads(text)}))

    def swap(self, where, name, new):
        p = mock.patch.object(where, name, new)
        p.start()
        self.addCleanup(p.stop)
        return new


class AFileThatDoesNotOpen(Base):
    def test_what_came_back_from_the_same_version(self):
        """Os arquivos que voltaram da mesma versão ficam juntos no aviso; os de outra, não."""
        path = os.path.join(temp_folder(), "mcp.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write("torto")
        version = "2026-11-08T10:00:00"
        self.swap(store, "_open_json", mock.Mock(side_effect=ValueError("torto")))
        self.swap(store, "_where", lambda p: p)
        self.swap(store, "_store_bad", lambda p, e: True)
        self.swap(store, "_BAD_ONES", {})
        self.swap(store, "DID_NOT_OPEN_LIST", set())
        self.swap(store.backups, "list_items", lambda d: [{"em": version, "nome": "v1.zip"}])
        self.swap(store.backups, "open_", lambda d, n: b"zip")
        self.swap(store.backups, "one_file", lambda z, n: "{}")
        for before, files in (({"em": version, "arquivos": ["google.json"]}, ["google.json", "mcp.json"]), ({"em": "2026-11-01T10:00:00", "arquivos": ["google.json"]}, ["mcp.json"]), ({"em": version}, ["mcp.json"]), ({}, ["mcp.json"])):
            store._BAD_ONES.clear()
            self.swap(store, "read_json", lambda p, before=before: before)
            with contextlib.suppress(ValueError):  # o de mentira nunca abre
                store._rollback_version(path)
            self.assertEqual(self.written[os.path.basename(store.CAME_BACK_PATH)], {"em": version, "arquivos": files})


class TheDatabase(Base):
    def database(self, **k):
        db = mock.Mock(lock=threading.RLock(), file=__file__, **k)
        self.bad = []
        self.swap(store, "DATABASE", db)
        self.swap(store, "_store_bad", lambda file, why: self.bad.append(str(why)) or self.can_store)
        self.can_store = True
        return db

    def test_a_good_one_stays(self):
        """Antes de importar: o banco que abre fica como está; o que não abre é guardado ao lado, com o primeiro motivo, e só aí refeito."""
        doc = next(iter(store.DOCS))

        def read(n):
            if n == doc and broken:
                raise ValueError("linha torta")
            raise FileNotFoundError
        for broken, check, why in ((False, "", []), (True, "", ["linha torta"]), (True, "página torta", ["página torta"]), (False, "página torta", ["página torta"])):
            db = self.database(check=lambda check=check: check, read=read, check_rows=read)
            store._whole_database()
            self.assertEqual((self.bad, db.redo.called), (why, bool(why)))
        db = self.database(check=lambda: "página torta", read=read, check_rows=read)
        self.can_store = False
        store._whole_database()
        self.assertFalse(db.redo.called, "sem guardar o ruim, nada é refeito")

    def test_the_versions_of_an_old_format(self):
        """A versão de antes de mudar o banco é marcada, para a volta saber a ordem; a que não abre é dita pelo nome, e a cópia do dia também."""
        doc = next(iter(store.DOCS))

        def read(n):
            if n == doc:
                raise ValueError("torto")
            raise FileNotFoundError
        db = self.database(read=read, from_backup=mock.Mock(side_effect=ValueError("sem cópia")), return_order=mock.Mock(return_value=[("2026-11-08", "v1.zip"), ("2026-11-07", "")]))
        self.swap(store, "DID_NOT_OPEN_LIST", set())
        self.swap(store.backups, "list_items", lambda d: [{"em": "2026-11-08", "nome": "v1.zip", "motivo": "importar"}, {"em": "2026-11-01", "nome": "v0.zip", "motivo": store.backups.REASONS["antiga"]}])
        self.swap(store.backups, "open_", mock.Mock(side_effect=OSError("sumiu")))
        store._redo_database("torto")
        db.return_order.assert_called_once_with([("2026-11-08", "v1.zip", False), ("2026-11-01", "v0.zip", True)])
        self.assertEqual([t.split(" (")[0] for t in self.logs[:2]], ["Dados: não consegui voltar à v1.zip", "Dados: não consegui voltar à cópia do dia"])

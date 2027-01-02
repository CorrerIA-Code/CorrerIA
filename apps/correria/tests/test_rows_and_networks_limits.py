"""O banco linha a linha, igual com o arquivo de antes, e as listas de fora no limite: as redes da Cloudflare e os sites do «É golpe?». Casa inventada."""
import copy
import json
import os
import unittest
import unittest.mock as mock

from tests.base import import_server, temp_folder
import_server()
from data import row_database as R, tables  # noqa: E402
from services import known_networks as N, scam_lists  # noqa: E402
from tests import test_known_networks as TK  # noqa: E402

V4, V6 = TK.V4, TK.V6

DOCS = {"principal": {"arquivo": "config.json", "principal": True}, "conversas": {"arquivo": "conversas.json", "mapas": {"itens": "conversas"}}}
ROWS = {f"{who}|{n}": {"texto": f"{who} {n}"} for who in ("u-ana", "u-anb", "u-beto") for n in range(3)}


class TheRows(unittest.TestCase):
    def setUp(self):
        self.db = R.RowDatabase(temp_folder(), "x", DOCS, log=lambda *a: None)

    def old(self):
        """O mesmo, ainda no arquivo de antes."""
        db = R.RowDatabase(temp_folder(), "x", DOCS, log=lambda *a: None)
        db._is_valid = lambda: False
        db._read_old = lambda doc: {"itens": copy.deepcopy(ROWS)}
        return db

    def test_the_rows_of_one_person(self):
        """Só as de quem começa assim: a da «u-anb» não vem junto da «u-ana». No banco ou no arquivo de antes, a resposta é a mesma."""
        self.db.change("conversas", {"itens": ROWS}, {})
        for db in (self.db, self.old()):
            ids = lambda *a, db=db, **k: [i for i, _ in db.rows("conversas", "itens", *a, **k)]  # noqa: E731
            self.assertEqual(ids("u-ana"), ["u-ana|0", "u-ana|1", "u-ana|2"])
            self.assertEqual((ids("u-ana", last=2), ids("u-ana", until="u-ana|2"), ids("u-ana", last=1, until="u-ana|2")), (["u-ana|1", "u-ana|2"], ["u-ana|0", "u-ana|1"], ["u-ana|1"]))
            self.assertEqual(len(ids("")), 9)
            self.assertEqual(db.rows("conversas", "itens", "u-beto|1"), [("u-beto|1", {"texto": "u-beto 1"})])
            self.assertEqual(db.rows("conversas", "itens", "u-beto|1", path="$.texto"), [("u-beto|1", "u-beto 1")])
            self.assertEqual([db.count("conversas", "itens", *a) for a in (("u-ana",), ("u-ana", "u-ana|2"), ("u-ana", "u-ana|0"), ("",), ("u-z",))], [3, 2, 0, 9, 0])
            self.assertEqual([v for _, v in db.fields("conversas", "itens", ["u-anb", "u-ana"], "$.texto")], [["u-anb 0", "u-anb 1", "u-anb 2"], ["u-ana 0", "u-ana 1", "u-ana 2"]])

    def test_the_text_of_a_document(self):
        self.db.change("conversas", {"itens": ROWS}, {})
        self.assertEqual(json.loads(self.db.raw_text("conversas"))["itens"], ROWS)
        empty = R.RowDatabase(temp_folder(), "x", DOCS, log=lambda *a: None)
        with self.assertRaises(FileNotFoundError):
            empty.raw_text("conversas")
        self.assertFalse(os.path.exists(empty.file), "perguntar não cria um banco")


class TheNetworks(unittest.TestCase):
    new, refresh = TK.TestCloudflare.new, TK.TestCloudflare.refresh

    def setUp(self):
        TK.TestCloudflare.setUp(self)

    def test_in_numbers(self):
        self.assertEqual((N.EVERY, N.RETRY, N.MAX_BYTES), (604_800, 21_600, 32_768))
        with self.assertRaisesRegex(ValueError, "não é da internet"):
            N.read([*V4[1:], "10.0.0.0/8", *V6], N.CLOUDFLARE)

    def test_the_list_that_shrinks(self):
        """A nova não encolhe para menos da metade: de 17 redes, 9 valem e 8 não."""
        v4 = [f"{n}.0.0.0/8" for n in range(20, 37)]
        before = N.read([*v4, *V6], N.CLOUDFLARE)
        self.assertEqual(len(N.read([*v4[:9], *V6], N.CLOUDFLARE, before)), 9 + len(V6))
        with self.assertRaisesRegex(ValueError, "só 8 de IPv4"):
            N.read([*v4[:8], *V6], N.CLOUDFLARE, before)

    def test_not_twice_in_the_same_second(self):
        """Lida ou tentada agora, não pergunta de novo, nem depois de reiniciar."""
        self.assertTrue(self.refresh(self.new()))
        self.assertFalse(self.refresh(self.new()))
        self.assertEqual(len(self.asked), 2)
        self.when += N.EVERY
        c = self.new()
        self.answers["ips-v4"] = OSError("fora")
        self.refresh(c)
        self.refresh(c)
        self.assertEqual(len(self.asked), 3)

    def test_what_is_said_when_it_changes(self):
        """A mesma lista, em outra ordem, não é uma mudança."""
        c = self.new()
        self.assertTrue(self.refresh(c))
        self.assertEqual(len([t for t in self.logs if "a lista mudou" in t]), 1)
        self.when += N.EVERY
        self.answers["ips-v4"] = "\n".join(reversed(V4))
        self.assertFalse(self.refresh(c))
        self.assertEqual(len([t for t in self.logs if "a lista mudou" in t]), 1)

    def test_the_biggest_list(self):
        for size, good in ((32_768, True), (32_769, False)):
            with mock.patch.object(N.urllib.request, "urlopen", lambda request, timeout, size=size: TK.Answer("1.1.1.0/24".ljust(size), self.final)):
                if good:
                    self.assertEqual(self.new()._ask("ips-v4"), ["1.1.1.0/24"])
                else:
                    with self.assertRaisesRegex(ValueError, "grande demais"):
                        self.new()._ask("ips-v4")


class TheScamLists(unittest.TestCase):
    def test_one_is_enough(self):
        """Uma marca e um serviço só já são uma lista; nenhum, não."""
        data = tables.OTHERS.data("scam-signs")
        one = {**data, "servicos": dict(list(data["servicos"].items())[:1]), "marcas": data["marcas"][-1:]}
        scam_lists.check_table(one)
        for bad in ({"servicos": {}}, {"marcas": []}):
            with self.assertRaises(ValueError):
                scam_lists.check_table({**one, **bad})

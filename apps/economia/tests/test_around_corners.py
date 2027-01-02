"""O que vem de fora e o que se guarda, nos cantos: a cota do mês, o backup que volta com as fotos, o que a casa já tem e as lojas do mapa. Lojas,
itens e números inventados."""
import importlib
import json
import os
import unittest
import zipfile
from unittest import mock

from support import clean, server


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)


class Quotas(Base):
    def setUp(self):
        self.Q = importlib.import_module("integrations.quotas")

    def test_what_is_left_of_the_month(self):
        """Com o que o serviço diz ou, só com o limite do plano, pela conta daqui."""
        self.assertEqual(self.Q.count_quota("a", 100, how_many_of=3), {"usadas": 3, "limite": 100, "restam": 97})
        self.assertEqual(self.Q.count_quota("a", 100), {"usadas": 4, "limite": 100, "restam": 96})
        self.assertEqual(self.Q.count_quota("a", 100, 40), {"usadas": 60, "limite": 100, "restam": 40})
        self.assertEqual(self.Q.count_quota("a"), {"usadas": 61})

    def test_which_number_is_the_month(self):
        """Cada número tem o prazo dele, em segundos; de 28 dias (2.419.200) em diante é o mês."""
        for policy, limits, left, month in (("2000;w=2419200, 50;w=1", "2000, 50", "1500, 49", (2000, 1500)), ("50;w=1, 90;w=86400", "50, 90", "49, 80", (None, None)),
                                            ("50;w=1, 90;w=2419199", "50, 90", "49, 80", (None, None)), (None, "50, 2000", "49, 1500", (2000, 1500))):
            self.assertEqual(self.Q.brave_month_quota({"X-RateLimit-Policy": policy, "X-RateLimit-Limit": limits, "X-RateLimit-Remaining": left}), month, policy)


class Backup(Base):
    def setUp(self):
        self.B = importlib.import_module("data.backup")
        self.name = "economia-20260620-090000.zip"
        self.assertTrue(self.B.BACKUP_RE.match(self.name))
        os.makedirs(self.S.SHARE, exist_ok=True)

    def zip(self, **photos):
        config = json.dumps({"lista": [{"produto": "Café"}]}).encode()
        with zipfile.ZipFile(os.path.join(self.S.SHARE, self.name), "w") as z:
            z.writestr("config.json", config)
            for n, d in photos.items():
                z.writestr(f"fotos-item/{n}.jpg", d)
        return len(config)

    def test_one_that_is_not_there(self):
        with self.assertRaisesRegex(self.S.SearchError, "Backup não encontrado"):
            self.B.restore_backup("economia-20260619-090000.zip")

    def test_the_photos_come_back(self):
        """A foto no tamanho máximo volta; a maior e a que não é JPEG, não."""
        most, start = self.B.purchase_photos.MAX, b"\xff\xd8\xff"
        kept = []
        self.swap(self.B.purchase_photos, "writes", lambda folder, name, d: kept.append((name, len(d))))
        names = [c * 16 for c in "abc"]
        self.zip(**dict(zip(names, (start + b"x" * (most - 3), start + b"x" * (most - 2), b"texto"))))
        self.B.restore_backup(self.name)
        self.assertEqual(kept, [(names[0], most)])

    def test_the_largest_backup(self):
        size = self.zip()
        self.swap(self.B.settings, "MAX_BACKUP", size)
        self.B.restore_backup(self.name)
        self.swap(self.B.settings, "MAX_BACKUP", size - 1)
        with self.assertRaisesRegex(self.S.SearchError, "o máximo para restaurar"):
            self.B.restore_backup(self.name)


class AtHome(Base):
    def setUp(self):
        self.H = importlib.import_module("services.at_home")
        self.swap(self.H, "_HOME", {"d": None, "t": 0.0, "falhou": 0.0})
        self.now, self.asked, self.link = 10_000.0, [], {"url": "http://casa.example", "chave": "k"}
        self.items = [{"nome": "Fita", "comodo": 1, "quantidade": 9999}, {"nome": "Cola", "comodo": 2, "quantidade": 10_000}]
        self.swap(self.H.time, "time", lambda: self.now)
        self.swap(self.H.inventory, "_integration_of", lambda app: self.link)
        self.swap(self.H.inventory, "read_parts", self.read)

    def read(self, base, key, route):
        self.asked.append(route)
        if self.items is None:
            raise OSError("fora do ar")
        return {"itens": self.items, "comodos": [{"id": 1, "nome": "Escritório"}]}

    def test_five_minutes_of_memory(self):
        first = self.H._home_over_there()
        self.assertEqual(first, {"itens": [{"nome": "Fita", "onde": "Escritório", "q": 9999}, {"nome": "Cola", "onde": ""}], "aviso": ""})
        for after, times in ((299, 2), (300, 4)):
            self.now = 10_000.0 + after
            self.assertEqual(self.H._home_over_there(), first)
            self.assertEqual(len(self.asked), times, after)

    def test_half_a_minute_after_a_failure(self):
        """Sem resposta, fica o que já se sabia, e só tenta de novo depois de 30 segundos."""
        self.items = None
        outside = {"itens": [], "aviso": self.H.inventory.INV_OUTSIDE}
        for now, times in ((10_000, 1), (10_029, 1), (10_030, 2)):
            self.now = float(now)
            self.assertEqual(self.H._home_over_there(), outside)
            self.assertEqual(len(self.asked), times, now)
        self.H._HOME["d"] = {"itens": [{"nome": "Fita", "onde": ""}]}
        self.assertEqual(self.H._home_over_there()["itens"], [{"nome": "Fita", "onde": ""}])

    def test_without_a_key(self):
        self.link = {"url": "http://casa.example"}
        self.assertEqual((self.H._home_over_there()["itens"], self.asked), ([], []))

    def test_what_still_lasts(self):
        """O consumível conta quando dura mais do que a semana em que ele já pede a compra."""
        self.items = []
        self.swap(self.H.dates, "today_br", lambda: "2026-06-20")
        self.swap(self.H.restock, "restock_enabled", lambda cfg, what: True)
        for until, has in (("2026-06-27", False), ("2026-06-28", True)):
            self.swap(self.H.restock, "_stored_consumables", lambda until=until: [{"nome": "Café", "dura_ate": until}])
            self.assertEqual("Café" in self.H.at_home(["Café"], {})["itens"], has, until)


class HouseStores(Base):
    def test_what_is_on_the_map(self):
        stores = importlib.import_module("stores.house_stores")
        self.S.write_json(stores.map_mod.MAP_STORES, {"lojas": {"mercados": [{"nome": "Sol"}, "torta", {"site": "x"}], "padarias": [{"nome": "Lua"}], "farmacias": "torto"}})
        self.assertEqual(stores.on_the_map(), {"mercados": [{"nome": "Sol"}]})

    def test_a_broken_store_in_the_last_search(self):
        stores = importlib.import_module("stores.house_stores")
        self.S.write_json(stores.stores_direct.SITE_STORES, {"sol": {"nome": "Sol"}})
        self.S.write_json(self.S.OFFERS, {"categorias": [{"id": "mercados", "redes": ["torta", {"id": "merc-sol", "nome": "Sol"}]}], "lista": []})
        stores.keep_used()
        self.assertEqual(self.S.read_json(stores.stores_direct.SITE_STORES, {}), {"sol": {"nome": "Sol"}})


if __name__ == "__main__":
    unittest.main()

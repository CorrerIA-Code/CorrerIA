"""As fotos da pasta e o bot do Telegram, no limite: a foto de 20 MB, a lista de cinco minutos, a pasta funda e o código no segundo em que vence. Casa inventada (Ana, Beto)."""
import json
import os
import unittest
import unittest.mock as mock

from integrations import photo_folder as P, telegram_account as T
from tests.base import temp_folder
from tests.photo_samples import jpeg

MB20 = 20971520


class TheFolder(unittest.TestCase):
    def setUp(self):
        self.log, self.now = [], 1000
        self.f = P.PhotoFolder(temp_folder(), lambda *a: self.log.append(" ".join(map(str, a))), lambda: self.now)
        self.f.create()

    def put(self, name, size=None):
        path = os.path.join(self.f.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(jpeg())
            if size:
                f.truncate(size)

    def test_the_biggest_photo(self):
        """Até 20 MB, na conta e na hora de abrir; a que cresceu depois da conta não abre."""
        self.put("certa.jpg", MB20)
        self.put("grande.jpg", MB20 + 1)
        self.assertEqual(self.f.count(), {"n": 1, "fora": {"formato": 0, "tamanho": 1, "estragadas": 0}})
        code, = self.f.ids()
        opened = []
        with mock.patch.object(P.photo_files, "clean", lambda data: opened.append(len(data)) or (b"x", "image/jpeg")):
            self.assertEqual(self.f.read(code), (b"x", "image/jpeg"))
            self.put("certa.jpg", MB20 + 1)
            self.assertIsNone(self.f.read(code))
        self.assertEqual((opened, self.log), ([MB20], ["Fotos: um arquivo da pasta não abriu (grande demais)."]))

    def test_the_list_for_five_minutes(self):
        self.put("a.jpg")
        self.assertEqual(self.f.count()["n"], 1)
        self.put("b.jpg")
        self.now += 299
        self.assertEqual(self.f.count()["n"], 1)
        self.now += 1
        self.assertEqual(self.f.count()["n"], 2)

    def test_how_deep_and_how_many(self):
        """Desce até a pasta mais funda que vale, e para no número de arquivos."""
        with mock.patch.object(P, "MAX_DEPTH", 2):
            for name in ("a.jpg", "1/b.jpg", "1/2/c.jpg", "1/2/3/d.jpg"):
                self.put(name)
            self.assertEqual(self.f.count()["n"], 3)
        with mock.patch.object(P, "MAX_FILES", 6), mock.patch.object(P, "MAX_DEPTH", 2):  # três fotos e as três pastas do caminho
            self.assertEqual(self.f.count(force=True)["n"], 3)
        with mock.patch.object(P, "MAX_FILES", 1):
            self.assertLessEqual(self.f.count(force=True)["n"], 1)


class TheBot(unittest.TestCase):
    def setUp(self):
        self.now, self.path = 1000.0, os.path.join(temp_folder(), "telegram.json")
        self.a = T.TelegramAccount(self.path, lambda: "http://x", lambda *a: None, lambda: self.now)
        self.token = "123456789:" + "A" * 35

    def write(self, data):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def test_the_code_in_a_message(self):
        """Com espaços ou hífens entre as letras, até o dobro do tamanho."""
        code = "BCDF2345"
        self.assertEqual([T.code_in(t) for t in (code, " ".join(code), "/start " + code, " ".join(code) + " .", "B C D F 2 3 4 5 " * 2, "B  C D F 2 3 4 5", "B  C  D F 2 3 4 5")], [code, code, code, "", "", code, ""])

    def test_what_was_kept(self):
        self.write({"token": self.token, "people": {"person.ana": {"id": 7}, "person.beto": 5, "person.davi": {"id": "x"}}})
        self.assertEqual((self.a.read()["token"], self.a.read()["people"]), (self.token, {"person.ana": {"id": 7}}))

    def test_the_code_until_the_second(self):
        for late, who in ((-1, "person.ana"), (0, "")):
            self.write({"token": self.token})
            code = self.a.new_code("person.ana")
            self.now += T.CODE_LASTS + late
            self.assertEqual(self.a.link(code, 7, "Ana"), who)

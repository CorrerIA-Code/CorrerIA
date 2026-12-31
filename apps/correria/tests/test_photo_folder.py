"""A pasta de fotos da casa (integrations/photo_folder.py): o que conta, o que fica de fora, o atalho que não vale, a foto que chega depois. Fotos inventadas."""
import importlib
import os
import tempfile
import unittest
import unittest.mock as mock

importlib.import_module("tests.base")  # o caminho do app
from tests.photo_samples import PLACE, jpeg, png, webp
from integrations import photo_folder


class FolderTest(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.media, self.now, self.log = os.path.join(t.name, "media"), 1000.0, []
        self.outside = os.path.join(t.name, "fora")
        os.makedirs(self.outside)
        self.f = photo_folder.PhotoFolder(self.media, lambda *a: self.log.append(" ".join(map(str, a))), lambda: self.now)

    def put(self, name, data=None, when=None):
        path = os.path.join(self.f.root, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(jpeg() if data is None else data)
        if when:
            os.utime(path, (when, when))
        return path

    def shortcut(self, target, name):
        try:
            os.symlink(target, os.path.join(self.f.root, name), target_is_directory=os.path.isdir(target))
        except OSError:
            self.skipTest("este computador não deixa criar atalhos")

    def test_the_folder_is_born_on_demand(self):
        self.assertEqual(self.f.count(), {"n": 0, "fora": {"formato": 0, "tamanho": 0, "estragadas": 0}})
        self.assertFalse(os.path.exists(self.f.root), "olhar não cria nada")
        self.f.create()
        self.f.create()
        self.assertTrue(os.path.isdir(os.path.join(self.media, "correria", "fotos")))
        with mock.patch.object(photo_folder.os, "makedirs", side_effect=PermissionError), self.assertRaisesRegex(ValueError, "Não consegui criar a pasta"):
            self.f.create()

    def test_what_counts(self):
        for name, data in (("a.jpg", None), ("b.JPEG", None), ("praia/c.png", png()), ("praia/2025/d.webp", webp()), ("1/2/3/4/5/6/7/8/j.jpg", None)):
            self.put(name, data)
        for name in ("e.heic", "f.HEIF", "g.mp4", "leia.txt", ".escondida.jpg", "@eaDir/h.jpg", ".lixo/i.jpg"):
            self.put(name)
        with mock.patch.object(photo_folder, "MAX_PHOTO", len(png()) + len(jpeg()) + 1):
            self.put("grande.jpg", b"x" * (len(png()) + len(jpeg()) + 2))
            self.assertEqual(self.f.count(force=True), {"n": 5, "fora": {"formato": 2, "tamanho": 1, "estragadas": 0}})
        self.assertEqual({self.f.read(i)[1] for i in self.f.ids()}, {"image/jpeg", "image/png", "image/webp"})
        self.assertFalse(any(PLACE in self.f.read(i)[0] for i in self.f.ids()), "o local não sai")

    def test_the_new_photo_and_the_changed_one(self):
        path = self.put("a.jpg", when=500)
        before = self.f.ids()
        self.put("b.jpg")
        self.now += photo_folder.FRESH - 1
        self.assertEqual(self.f.ids(), before, "a lista vale uns minutos")
        self.now += 1
        self.assertEqual(len(self.f.ids()), 2)
        self.put("a.jpg", jpeg(6), when=900)
        self.f.count(force=True)
        self.assertNotIn(before[0], self.f.ids(), "a foto trocada tem outro código: o navegador guarda a de antes")
        self.assertIsNone(self.f.read(before[0]))
        kept = self.f.ids()
        os.remove(path)
        self.assertEqual(sum(self.f.read(i) is None for i in kept), 1, "a que acabou de sair")

    def test_a_shortcut_never_leads_outside(self):
        with open(os.path.join(self.outside, "segredo.jpg"), "wb") as f:
            f.write(jpeg())
        self.put("a.jpg")
        self.shortcut(os.path.join(self.outside, "segredo.jpg"), "b.jpg")
        self.shortcut(self.outside, "c")
        self.assertEqual(self.f.count(force=True)["n"], 1)

    def test_a_folder_that_became_a_shortcut(self):
        self.put("praia/a.jpg")
        code = self.f.ids()[0]
        self.assertTrue(self.f.read(code))
        os.rename(os.path.join(self.f.root, "praia"), os.path.join(self.outside, "praia"))
        self.shortcut(os.path.join(self.outside, "praia"), "praia")
        self.assertIsNone(self.f.read(code))

    def test_a_code_never_becomes_a_path(self):
        self.put("a.jpg")
        for code in ("", None, "../../options.json", "a.jpg", "0" * 16):
            self.assertIsNone(self.f.read(code))

    def test_a_damaged_file_leaves_the_round(self):
        self.put("a.jpg")
        self.put("b.jpg", b"\xff\xd8\xff nada")
        self.assertEqual(self.f.count()["n"], 2)
        self.assertEqual(sum(self.f.read(i) is None for i in self.f.ids()), 1)
        self.assertEqual((self.f.count(), len(self.f.ids())), ({"n": 1, "fora": {"formato": 0, "tamanho": 0, "estragadas": 1}}, 1))
        self.assertEqual(self.f.count(force=True)["n"], 1, "relida, continua fora")
        self.assertEqual(len(self.log), 1)
        self.assertNotIn("b.jpg", self.log[0], "o nome do arquivo não vai para o registro")
        self.put("b.jpg", when=700)
        self.assertEqual(self.f.count(force=True), {"n": 2, "fora": {"formato": 0, "tamanho": 0, "estragadas": 0}}, "consertada, volta")

    def test_a_big_folder(self):
        for n in range(8):
            self.put(f"{n}.jpg", when=100 + n)
        for n in range(1100):
            self.put(f"muitas/{n}.jpg", when=200 + n)
        self.assertEqual((self.f.count(force=True)["n"], len(self.f.ids())), (1108, 1108), "nada é copiado: passam todas")
        with mock.patch.object(photo_folder, "MAX_FILES", 3):
            self.assertLessEqual(self.f.count(force=True)["n"], 3, "a pasta também conta, e a ordem é a do disco")


if __name__ == "__main__":
    unittest.main()

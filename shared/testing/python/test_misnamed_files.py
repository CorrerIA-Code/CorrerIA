"""O arquivo que umas versões gravaram com o nome errado (misnamed_files.py): volta para o nome dele sem perder nada do que estava em nenhum dos dois."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

APP = str(Path(__file__).resolve().parents[1] / "app")
if APP not in sys.path:
    sys.path.insert(0, APP)
from shared import misnamed_files as M  # noqa: E402


class TakeBack(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.right, self.wrong, self.said = os.path.join(self.dir, "certo.json"), os.path.join(self.dir, "wrong.json"), []

    def put(self, path, value):
        with open(path, "w", encoding="utf-8") as f:
            f.write(value if isinstance(value, str) else json.dumps(value))

    def read(self, path):
        with open(path, encoding="utf-8") as f:
            return f.read()

    def take(self, **more):
        return M.take_back(self.right, self.wrong, log=self.said.append, **more)

    def test_nothing_to_bring(self):
        self.put(self.right, {"on": True})
        self.assertFalse(self.take())
        self.assertEqual((json.loads(self.read(self.right)), self.said), ({"on": True}, []))

    def test_only_the_wrong_one(self):
        self.put(self.wrong, {"on": True})
        self.assertTrue(self.take())
        self.assertEqual((json.loads(self.read(self.right)), os.listdir(self.dir)), ({"on": True}, ["certo.json"]))

    def test_both_are_joined_and_a_second_time_does_nothing(self):
        self.put(self.right, {"on": True, "recebe": ["ana"], "hora": "08:00", "so_antes": 1})
        self.put(self.wrong, {"on": False, "recebe": ["beto", "ana"], "hora": "09:00", "so_depois": 2})
        self.assertTrue(self.take())
        self.assertEqual(json.loads(self.read(self.right)), {"on": True, "recebe": ["ana", "beto"], "hora": "09:00", "so_antes": 1, "so_depois": 2})
        self.assertEqual(os.listdir(self.dir), ["certo.json"])
        self.assertFalse(self.take())

    def test_one_that_does_not_open_leaves_both_as_they_are(self):
        for right, wrong in (("{estrag", '{"on": true}'), ('{"on": true}', "{estrag"), ("[1]", '{"on": true}')):
            with self.subTest(right=right, wrong=wrong):
                self.put(self.right, right)
                self.put(self.wrong, wrong)
                self.assertFalse(self.take())
                self.assertEqual((self.read(self.right), self.read(self.wrong)), (right, wrong))
                self.assertIn("os dois continuam na pasta", self.said[-1])


if __name__ == "__main__":
    unittest.main()

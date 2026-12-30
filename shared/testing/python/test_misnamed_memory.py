"""A Memória da IA que umas versões gravaram em ai_memory.json (ai_memory.py): as frases voltam para o memoria_ia.json, o arquivo que os oito módulos
leem, e nenhuma se perde."""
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
from shared import ai_memory as M  # noqa: E402


class MisnamedMemory(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.right, self.wrong = os.path.join(self.dir, "memoria_ia.json"), os.path.join(self.dir, M.MISNAMED)
        M._STORED.clear()
        self.addCleanup(M._STORED.clear)

    def put(self, path, *texts):
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"versao": 1, "lista": [{"id": f"id{i}", "texto": t, "em": "", "app": "MemorIA"} for i, t in enumerate(texts)]}, f)

    def texts(self, items):
        return [x["texto"] for x in items]

    def test_the_two_become_one_at_the_first_reading(self):
        self.put(self.right, "A feira é no sábado", "Creme é Higiene")
        self.put(self.wrong, "creme é higiene", "O Beto não come glúten")
        self.assertEqual(self.texts(M.read(self.right)), ["A feira é no sábado", "Creme é Higiene", "O Beto não come glúten"])
        self.assertEqual(os.listdir(self.dir), ["memoria_ia.json"])

    def test_only_the_wrong_one(self):
        self.put(self.wrong, "A feira é no sábado")
        self.assertEqual(self.texts(M.remember("Creme é Higiene", "GerencIA", file=self.right)), ["A feira é no sábado", "Creme é Higiene"])
        self.assertEqual(os.listdir(self.dir), ["memoria_ia.json"])

    def test_a_module_still_to_be_updated_writes_there_again(self):
        self.put(self.right, "A feira é no sábado")
        M.read(self.right)
        self.put(self.wrong, "Creme é Higiene")
        self.assertEqual(self.texts(M.read(self.right, recent=True)), ["A feira é no sábado", "Creme é Higiene"])

    def test_what_does_not_open_stays(self):
        self.put(self.right, "A feira é no sábado")
        with open(self.wrong, "w", encoding="utf-8") as f:
            f.write("{estrag")
        self.assertEqual(self.texts(M.read(self.right)), ["A feira é no sábado"])
        self.assertEqual(sorted(os.listdir(self.dir)), [M.MISNAMED, "memoria_ia.json"])

    def test_what_does_not_fit_stays_beside(self):
        self.put(self.right, *[f"Frase número {i}" for i in range(M.MAX_SENTENCES)])
        self.put(self.wrong, "O Beto não come glúten")
        self.assertEqual(len(M.read(self.right)), M.MAX_SENTENCES)
        self.assertEqual(sorted(os.listdir(self.dir)), [M.MISNAMED + ".sobra", "memoria_ia.json"])


if __name__ == "__main__":
    unittest.main()

"""Os vetores nos cantos: a resposta estragada do CorrerIA, o guardado estragado e quantos textos por pedido. Nenhum pedido sai daqui."""
import importlib
import io
import json
import os
import unittest
from unittest import mock

from support import clean, server


class Embeddings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, cls.folder, cls.log = server()
        cls.addClassCleanup(clean, cls.folder)
        cls.E = importlib.import_module("ai.embeddings")

    def test_an_answer_without_vectors(self):
        central = {"url": "http://central.example", "embeddings": {"rota": "/api/textos", "modelo": "m"}}
        for vectors, ok in (([[0.5, 1]], True), (["torto"], False), ([[]], False), ([[1], [2]], False)):
            with mock.patch.object(self.E, "_NO_PROXY", mock.Mock(open=lambda req, timeout, vectors=vectors: io.BytesIO(json.dumps({"vetores": vectors}).encode()))):
                if ok:
                    self.assertEqual(self.E.via_correria(["leite"], central, "k", "economia"), ("m", vectors))
                else:
                    with self.assertRaisesRegex(self.E.SemanticError, "sem os vetores"):
                        self.E.via_correria(["leite"], central, "k", "economia")

    def test_what_was_kept_came_broken(self):
        """O arquivo de outra forma vale como vazio, e não derruba a comparação."""
        for i, (kept, read) in enumerate((({"v": {"a": "b"}}, {"a": "b"}), ({"v": "torto"}, {}), (["torto"], {}))):
            file = os.path.join(self.folder, f"vetores{i}.json")
            with open(file, "w", encoding="utf-8") as f:
                json.dump(kept, f)
            self.assertEqual(self.E.Cache(file)._read(), read)

    def test_how_many_at_once(self):
        self.assertEqual([self.E.batch_of({"limites": {"textos_por_pedido": n}}) for n in (1, 0, -1)], [1, 100, 100])


if __name__ == "__main__":
    unittest.main()

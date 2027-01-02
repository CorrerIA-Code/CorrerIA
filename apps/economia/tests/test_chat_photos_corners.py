"""A foto que chega pela Conversa, nos cantos: de qual anexo ela vem, a nota com o dia e o total dela e a dica da pessoa. Fotos e notas inventadas."""
import base64
import importlib
import unittest
from unittest import mock

from support import clean, server

PHOTO = {"tipo": "image/jpeg", "b64": base64.b64encode(b"foto").decode()}


class ChatPhotos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.F = importlib.import_module("assistant.files")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_which_photo(self):
        """Com a lista de anexos vazia, vale o anexo da mensagem; e o começo «data:» pode vir junto."""
        self.assertEqual(self.F.correria_photos(PHOTO, []), [(b"foto", "image/jpeg")])
        self.assertEqual(self.F.correria_photos(None, [dict(PHOTO, b64="data:image/jpeg;base64," + PHOTO["b64"])]), [(b"foto", "image/jpeg")])
        with self.assertRaisesRegex(self.F.schema.ToolError, "A foto não abriu"):
            self.F.correria_photos(dict(PHOTO, b64="data:image/png;base64"))

    def test_the_invoice(self):
        """O gasto entra no dia da nota, com o total dela; o total impossível dá lugar à soma dos itens."""
        kept = []
        self.swap(self.F.spending, "expense_record", lambda *a: kept.append(a))
        self.swap(self.F.dates, "today_br", lambda: "2026-06-20")
        for data, total, out in (("2026-06-18", 30, ("2026-06-18", "Sol", 30, "nota")), ("2026-06-18", 10_000_000, ("2026-06-18", "Sol", 25, "nota")), (None, None, ("2026-06-20", "Sol", 25, "nota")), ("2026-07-18", 9_999_999, ("2026-06-20", "Sol", 9_999_999, "nota"))):
            self.swap(self.F.requests, "call_ai_task", lambda *a, data=data, total=total, **k: {"loja": "Sol", "data": data, "total": total, "itens": [{"produto": "Café", "preco": 20}, {"produto": "Sal", "preco": 5}]})
            self.F.read_correria_invoice([(b"foto", "image/jpeg")])
            self.assertEqual(kept[-1], out)

    def test_the_hint(self):
        said = []

        def read(job, photos, hint):
            said.append(hint)
            self.F.state.READINGS[job].update(status="pronto", itens=[{"produto": "Café"}])
        self.swap(self.F.reading, "read_list", read)
        for hint in ({"dica": " lista da Ana "}, {}):
            self.F.read_correria_file(hint, PHOTO)
        self.assertEqual(said, ["lista da Ana", ""])


if __name__ == "__main__":
    unittest.main()

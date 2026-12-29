"""As bases abertas de produtos (open_facts.py): um pedido só para as quatro, o que é «não está lá» e o que é «ninguém respondeu», e o limite do minuto. A
base é de mentira, com a forma da documentação."""
import io
import json
import sys
import unittest
import urllib.error
from pathlib import Path

APP = str(Path(__file__).resolve().parents[1] / "app")
if APP not in sys.path:
    sys.path.insert(0, APP)
from shared import open_facts as F  # noqa: E402


def answer(product, status="success"):
    return json.dumps({"code": "7891000100103", "status": status, "product": product}).encode()


class Fake:
    def __init__(self, *replies):
        self.replies, self.asked = list(replies), []

    def __call__(self, req, timeout=None):
        self.asked.append((req.full_url, req.get_header("User-agent")))
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, int):
            raise urllib.error.HTTPError("https://exemplo.test", reply, "x", {}, None)
        if isinstance(reply, Exception):
            raise reply
        return io.BytesIO(reply)


class Read(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.facts = F.OpenFacts("AppExemplo", per_minute=3, clock=lambda: self.now)

    def test_one_request_for_the_four(self):
        fake = Fake(answer({"product_type": "petfood", "product_name": "Ração Exemplo"}))
        p = self.facts.read("7891000100103", "product_name,brands", opener=fake)
        self.assertEqual((p["product_name"], F.base_name(p)), ("Ração Exemplo", "Open Pet Food Facts"))
        self.assertEqual(fake.asked, [("https://world.openfoodfacts.org/api/v3.6/product/7891000100103?product_type=all&fields=product_type,product_name,brands", "AppExemplo/1.0 (+https://github.com/CorrerIA-Code/CorrerIA)")])
        for kind, name in (("beauty", "Open Beauty Facts"), ("product", "Open Products Facts"), ("food", "Open Food Facts"), (None, "Open Food Facts"), ("novo", "Open Food Facts")):
            self.assertEqual(F.base_name({"product_type": kind}), name)

    def test_not_there_is_not_the_same_as_no_answer(self):
        for reply in (404, answer(None), answer({"product_name": "X"}, "failure"), b"[]"):
            self.now += 60
            self.assertEqual(self.facts.read("1", "x", opener=Fake(reply)), {})
        for reply in (429, 503, 500, urllib.error.URLError("x"), b"{"):
            self.now += 60
            with self.subTest(reply=reply), self.assertRaises(F.NoAnswer):
                self.facts.read("1", "x", opener=Fake(reply))

    def test_the_minute(self):
        fake = Fake(404)
        for _ in range(3):
            self.facts.read("1", "x", opener=fake)
        self.assertEqual(self.facts.room(), 0)
        with self.assertRaises(F.NoAnswer):
            self.facts.read("1", "x", opener=fake)
        self.assertEqual(len(fake.asked), 3, "a quarta nem sai")
        self.now = 60
        self.assertEqual(self.facts.room(), 3)
        self.facts.read("1", "x", opener=fake)
        self.assertEqual(self.facts.room(), 2)


if __name__ == "__main__":
    unittest.main()

"""Como a Alexa do CorrerIA e o Kindle do OdisseIA se apresentam à Amazon (shared/python/amazon_app.py): a tabela errada não entra."""
import json
import os
import unittest

import run

run.as_package()
from shared import amazon_app  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with open(os.path.join(ROOT, "shared", "tables", "amazon-app.json"), encoding="utf-8") as f:
    TODAY = json.load(f)["data"]
DATA = {"aparelho": "A1EXEMPLO1234", "versao": "2.3.45.0", "ios": "28.0", "mapa": "7.0.1", "chrome": "160.0.0.0", "kindle": "20000200", "outros_aparelhos": ["A2EXEMPLO1234"]}


class AmazonAppTest(unittest.TestCase):
    def test_what_goes_to_amazon(self):
        amazon_app.check_table(TODAY)
        amazon_app.check_table(DATA)
        self.assertEqual(amazon_app.phone_agent(DATA), "AmazonWebView/Amazon Alexa/2.3.45.0/iOS/28.0/iPhone")
        self.assertIn(" Chrome/160.0.0.0 Safari/", amazon_app.browser_agent(DATA))
        self.assertEqual(amazon_app.bundle_version(DATA), "2.3.45")

    def test_a_wrong_table(self):
        for field, value in (("aparelho", "a1exemplo1234"), ("aparelho", "A1#EXEMPLO12"), ("versao", "2.3.45.0\r\nX: 1"), ("versao", "2"), ("ios", 28.0), ("mapa", ""), ("chrome", "160 "), ("kindle", "2000x"), ("kindle", None),
                             ("outros_aparelhos", "A2EXEMPLO1234"), ("outros_aparelhos", ["x"]), ("outros_aparelhos", ["A2EXEMPLO1234"] * 51)):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                amazon_app.check_table({**DATA, field: value})
        for data in (None, [], {}):
            with self.assertRaises(ValueError):
                amazon_app.check_table(data)


if __name__ == "__main__":
    unittest.main()

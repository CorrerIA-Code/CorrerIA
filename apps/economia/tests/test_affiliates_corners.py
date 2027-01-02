"""O AliExpress e a Shopee pela API, nos cantos: a hora do pedido, a recusa com motivo e a nota mínima. Chaves, produtos e respostas inventados; nenhum
pedido sai daqui."""
import importlib
import io
import json
import unittest
import urllib.parse
from unittest import mock

from support import clean, server


class Affiliates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.A = importlib.import_module("integrations.aliexpress")
        cls.P = importlib.import_module("integrations.shopee")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_the_request_and_the_refusal(self):
        """A hora vai em milésimos de segundo, e a recusa diz o motivo que veio."""
        sent = []

        def open_it(kind, req, timeout):
            sent.append(urllib.parse.parse_qs(urllib.parse.urlsplit(req.full_url).query))
            return io.BytesIO(json.dumps({"a_b_response": {"resp_result": {"resp_code": 300, "resp_msg": "limite do dia"}}}).encode())
        self.swap(self.A, "aliexpress_keys", lambda: ("app", "senha"))
        self.swap(self.A.key_domains, "open_with_key", open_it)
        self.swap(self.A.time, "time", lambda: 1234.5)
        with self.assertRaises(self.A.AliExpressError):
            self.A.aliexpress_query("a.b", {})
        self.assertTrue([x for x in self.log if "limite do dia" in x], "o motivo fica no Registro")
        self.assertEqual(sent[0]["timestamp"], ["1234500"])

    def test_the_lowest_grade(self):
        """No AliExpress, de 90% de avaliações boas em diante; na Shopee, de 4,5 em diante. Sem nota, entra."""
        for grade, kept in (("90%", 1), ("90.5%", 1), ("89.9%", 0), (None, 1)):
            self.swap(self.A, "aliexpress_enabled", lambda cfg: True)
            self.swap(self.A, "aliexpress_products", lambda name, grade=grade: [{"product_title": "Café Sol 500g", "target_sale_price": "20", "evaluate_rate": grade}])
            self.assertEqual(len(self.A.search_aliexpress({}, ["Café Sol 500g"])), kept, grade)
        for node, kept in (({"ratingStar": "4.5"}, 1), ({"ratingStar": "4.4"}, 0), ({}, 1), ({"priceMin": None}, 0)):
            self.swap(self.P, "shopee_enabled", lambda cfg: True)
            self.swap(self.P, "shopee_products", lambda name, node=node: [{"productName": "Café Sol 500g", "priceMin": "20", **node}])
            self.assertEqual(len(self.P.search_shopee({}, ["Café Sol 500g"])), kept, node)


if __name__ == "__main__":
    unittest.main()

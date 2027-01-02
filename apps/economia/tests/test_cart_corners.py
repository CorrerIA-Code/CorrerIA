"""O carrinho simulado no site da loja, nos cantos: a resposta torta do catálogo e o desconto pequeno. Lojas inventadas."""
import importlib
import unittest
from unittest import mock

from support import CEP, clean, server


class Cart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, _ = server()
        cls.addClassCleanup(clean, folder)
        cls.C = importlib.import_module("stores.cart")

    def setUp(self):
        self.swap(self.C.stores_direct, "all_direct", lambda: {"sol": {"nome": "Sol", "site": "https://sol.example"}})
        self.swap(self.C, "vtex_seller", lambda k, cep: "1")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_the_catalog_answers_anything(self):
        for answer, sku in (([{"items": [{"itemId": "101"}]}], "101"), ({"error": "x"}, None), ([], None), (["torto"], None), ([{"items": []}], None), ([{"items": ["torto"]}], None), (None, None)):
            self.swap(self.C.web, "http_json", lambda url, answer=answer: answer)
            self.assertEqual(self.C.vtex_sku("sol", "https://sol.example/cafe/p"), sku, answer)

    def test_nothing_to_put(self):
        for items in ([], None, "Café", {"produto": "Café"}):
            with self.assertRaisesRegex(self.S.SearchError, "^Nenhum item para pôr no carrinho"):
                self.C.simulate_cart({"cep": CEP}, "onli-sol", items)

    def test_a_small_discount(self):
        """Cinquenta centavos a menos já é «de R$ 10,50»; o mesmo preço, não."""
        self.S.write_json(self.S.OFFERS, {"lista": [{"produto": n, "links": {"sol": f"https://sol.example/{n.lower()}/p"}} for n in ("Arroz", "Leite")]})
        self.swap(self.C, "vtex_sku", lambda key, link: "101" if "arroz" in link else "102")
        body = {"items": [{"id": i, "quantity": 1, "listPrice": was, "sellingPrice": 1000, "price": 1000, "availability": "available"} for i, was in (("101", 1050), ("102", 1000))]}
        self.swap(self.C.web, "http_post_json", lambda *a, **k: body)
        got = self.C.simulate_cart({"cep": CEP}, "merc-sol", [{"produto": "Arroz", "quantidade": 1}, {"produto": "Leite", "quantidade": 1}])
        self.assertEqual([(r["produto"], r["preco"], r.get("de")) for r in got["itens"]], [("Arroz", 10, 10.5), ("Leite", 10, None)])


if __name__ == "__main__":
    unittest.main()

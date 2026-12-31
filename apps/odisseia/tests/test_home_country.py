"""O preço de um jogo na Steam vem do país da casa (o do Home Assistant ou o do site), na moeda de lá; sem ele, do Brasil, em reais."""
import json
import unittest
import unittest.mock as mock
from urllib.parse import parse_qs, urlsplit

from tests import support  # noqa: F401  (põe o app no caminho)
from integrations import game_stores, steam_prices
from shared import home_country


def store_item(text=None, cents=5990):
    return {"response": {"store_items": [{"appid": 5, "name": "Ventos de Sal", "best_purchase_option": {"final_price_in_cents": cents, **({"formatted_final_price": text} if text else {})}}]}}


class TestHomeCountry(unittest.TestCase):
    def setUp(self):
        self.addCleanup(home_country.use, None)

    def steam(self, home, text):
        home_country.use(home and (lambda: {"country": home}))
        asked = []
        with mock.patch.object(game_stores, "ASK_FOR", lambda _method, url, *_more: asked.append(url) or (200, json.dumps(store_item(text)).encode())):
            item = game_stores.steam_items([5])[5]
        self.assertEqual(item["nome"], "Ventos de Sal")
        context = json.loads(parse_qs(urlsplit(asked[0]).query)["input_json"][0])["context"]
        return context["country_code"], item["preco"] and (item["preco"]["valor"], item["preco"]["moeda"])

    def test_the_price_on_steam(self):
        self.assertEqual(self.steam(None, "R$ 59,90"), ("BR", (59.9, "BRL")))
        self.assertEqual(self.steam(None, None), ("BR", (59.9, "BRL")))
        self.assertEqual(self.steam("PT", "59,90€"), ("PT", (59.9, "EUR")))
        self.assertEqual(self.steam("US", "$59.90"), ("US", (59.9, "USD")))
        self.assertEqual(self.steam("KZ", "5 990₸"), ("KZ", None), "uma moeda que não se reconhece não vira reais")
        self.assertEqual(self.steam("PT", None), ("PT", None))

    def test_what_steam_leaves_out(self):
        self.assertEqual([steam_prices.price(x) for x in (None, {}, {"final_price_in_cents": "x"})], [None] * 3)
        self.assertEqual(steam_prices.price({"final_price_in_cents": 1999, "original_price_in_cents": 7996}), {"valor": 19.99, "moeda": "BRL", "corte": 75})

    def test_the_library_of_epic(self):
        home_country.use(lambda: {"country": "PT"})
        asked = []

        def ask(_store, _method, url, *_more, **_options):
            asked.append(url)
            if "/bulk/items" in url:
                return {}
            return [] if "playtime" in url else {"records": [{"catalogItemId": "c1", "namespace": "n1", "appName": "x"}]}
        with mock.patch.object(game_stores, "ask_for", ask):
            game_stores._epic_read({"acesso": "a", "conta_id": "1"}, {})
        q = parse_qs(urlsplit(next(u for u in asked if "/bulk/items" in u)).query)
        self.assertEqual((q["country"], q["locale"]), (["PT"], ["pt-BR"]))


if __name__ == "__main__":
    unittest.main()

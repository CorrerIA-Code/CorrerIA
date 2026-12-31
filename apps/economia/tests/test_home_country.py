"""O país da casa (o do Home Assistant ou o do site) vai nas buscas de lugar e de produto; sem ele, o Brasil. O idioma e a moeda continuam os daqui."""
import io
import json
import unittest
import unittest.mock as mock
import urllib.error
from urllib.parse import parse_qs, urlsplit

from support import Scenario

NEAR = (-23.5, -46.6)


class TestHomeCountry(Scenario):
    def setUp(self):
        super().setUp()
        from shared import home_country
        self.country = home_country
        self.addCleanup(home_country.use, None)

    def asked(self, call, *answers):
        """O que cada pedido leva para fora: os campos do endereço e o corpo."""
        from shared import key_domains
        seen, queue = [], list(answers)

        def opens(req, timeout=0):
            body = req.data.decode() if req.data else ""
            seen.append({**{k: v[0] for k, v in parse_qs(urlsplit(req.full_url).query).items()}, **(json.loads(body) if body.startswith("{") else {k: v[0] for k, v in parse_qs(body).items()})})
            if queue and not isinstance(queue[0], bytes):
                raise queue.pop(0)
            r = io.BytesIO(queue.pop(0) if queue else b"{}")
            r.headers = {}
            return r
        from assistant import schema
        from integrations import tomtom
        with mock.patch.object(key_domains, "_opener", lambda _service: mock.Mock(open=opens)), mock.patch.object(tomtom, "OPENER", mock.Mock(open=opens)):
            try:
                call()
            except (self.S.SearchError, schema.ToolError) as e:
                seen.append(str(e))
        return seen

    def test_the_searches_take_the_country_of_the_home(self):
        from integrations import aliexpress, google_routes, tomtom
        from stores import map as stores_map, sites
        S = self.S
        S.write_secrets({"google": {"key": "k"}, "tomtom": {"key": "k"}, "aliexpress": {"app_key": "1", "secret": "s"}})
        tomtom.forget_refusal()
        self.addCleanup(tomtom.forget_refusal)
        for home, code in ((None, "BR"), ({"country": "PT"}, "PT"), ({"country": None}, "BR")):
            self.country.use(home and (lambda home=home: home))
            with self.subTest(home=home):
                self.assertEqual(self.asked(lambda: google_routes._lugar_google("Rua das Flores", NEAR))[0]["regionCode"], code)
                self.assertEqual({a["regionCode"] for a in self.asked(lambda: (stores_map.google_markets(*NEAR, 2000, "k"), stores_map.google_scan(*NEAR, 2000, ["mercados"], "k")))}, {code})
                new, old = self.asked(lambda: tomtom.find_place("Rua das Flores", NEAR), urllib.error.HTTPError("u", 403, "x", {}, io.BytesIO(b"{}")))[:2]
                self.assertEqual((new["countryCodesIso2"], old["countrySet"], old["language"]), (code, code, "pt-BR"))
                tomtom.forget_refusal()
                item = self.asked(lambda: aliexpress.aliexpress_products("fone"))[0]
                self.assertEqual((item["ship_to_country"], item["target_currency"], item["target_language"]), (code, "BRL", "PT"))
                found = self.asked(lambda: sites.brave_search("mercado", "k"))[0]
                self.assertEqual((found["country"], found["search_lang"]), (code, "pt-br"))

    def test_a_country_that_brave_does_not_know(self):
        from stores import sites
        self.country.use(lambda: {"country": "AO"})
        refuses = lambda body: urllib.error.HTTPError("u", 422, "x", {}, io.BytesIO(json.dumps(body).encode()))  # noqa: E731
        no_country, no_key = {"error": {"code": "VALIDATION", "meta": {"errors": [{"type": "enum", "loc": ["query", "country"]}]}}}, {"error": {"code": "SUBSCRIPTION_TOKEN_INVALID"}}
        self.assertEqual([a["country"] for a in self.asked(lambda: sites.brave_search("mercado", "k"), refuses(no_country))], ["AO", "ALL"])
        asked = self.asked(lambda: sites.brave_search("mercado", "k"), refuses(no_key))
        self.assertEqual((len(asked), asked[0]["country"]), (2, "AO"), "a chave recusada não se pede de novo")
        self.assertIn("O Brave recusou a chave.", asked[1])


if __name__ == "__main__":
    unittest.main()

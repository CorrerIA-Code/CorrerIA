"""Uma chave só sai para o domínio do dono dela (shared/keys/key-domains.json): com um endereço trocado, nada sai, e a tela diz o de sempre."""
import os
import unittest
import unittest.mock as mock

from support import Scenario

AWAY, KEY = "https://exemplo.com", "segredo-inventado"


class TestKeysGoingOut(Scenario):
    def refuses(self, module, name, call, said=""):
        """said: a frase da tela; sem ela, vale a de quem chamou, como na conexão que cai."""
        with self.subTest(module.__name__), mock.patch.object(module, name, AWAY), mock.patch.dict(os.environ, SENTIDO_GEMINI=""), mock.patch("urllib.request.OpenerDirector.open", side_effect=AssertionError("a chave saiu")):
            with self.assertRaises(Exception) as e:
                call()
        self.assertNotIsInstance(e.exception, AssertionError)
        self.assertIn(said, str(e.exception))
        self.assertNotIn(KEY, f"{e.exception} {self.log}")

    def test_no_key_goes_to_another_site(self):
        from ai import embeddings
        from flyers import instagram
        from integrations import aliexpress, google_routes, mercado_livre, serpapi, shopee, tomtom
        from stores import map as stores_map, sites
        S = self.S
        S.write_secrets({"tomtom": {"key": KEY}, "shopee": {"app_id": "1", "secret": KEY}, "aliexpress": {"app_key": "1", "secret": KEY}})
        tomtom.forget_refusal()
        self.addCleanup(tomtom.forget_refusal)
        self.refuses(embeddings, "GEMINI", lambda: embeddings.via_gemini(["leite"], KEY, "gemini-embedding-001"), "Sem conexão com o Gemini.")
        self.refuses(instagram, "GRAPH", lambda: instagram.graph_get("/me", {}, KEY))
        self.refuses(S.settings, "ALIEXPRESS_API", lambda: aliexpress.aliexpress_query("x", {}), "O AliExpress não respondeu.")
        self.refuses(S.settings, "SHOPEE_API", lambda: shopee.shopee_query("{x}"), "A Shopee não respondeu.")
        self.refuses(google_routes, "ROUTES_ROUTE", lambda: google_routes._routes_post(google_routes.ROUTES_ROUTE, {}, KEY, "x"), "Sem conexão com o Routes do Google.")
        self.refuses(mercado_livre, "ML_API", lambda: mercado_livre.ml_request("/users/me", token=KEY))
        self.refuses(tomtom, "API", lambda: tomtom.find_place("Rua das Flores", (-23.5, -46.6)), tomtom.SILENT)
        self.refuses(sites, "BRAVE", lambda: sites.brave_search("mercado", KEY))
        self.refuses(stores_map, "GOOGLE_TEXT", lambda: stores_map.google_site("Mercado Lua", -23.5, -46.6, KEY))
        self.refuses(stores_map, "GOOGLE_PLACES", lambda: stores_map.google_stores(-23.5, -46.6, 1000, ["mercados"], KEY))
        self.refuses(stores_map, "GOOGLE_TEXT", lambda: stores_map.google_post(stores_map.GOOGLE_TEXT, {}, KEY, "places.id"))
        self.refuses(serpapi, "SERPAPI_CACHE", lambda: serpapi.serpapi_ask(AWAY, {"api_key": KEY}), "O SerpApi não respondeu.")


if __name__ == "__main__":
    unittest.main()

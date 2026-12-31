"""A chave da SI5, a do Google e a do SerpApi só saem para o domínio do dono delas (shared/keys/key-domains.json): com um endereço trocado, nada sai, e a tela diz o de sempre."""
import unittest
import unittest.mock as mock

from _boot import UnitBase, server as S  # noqa: F401
from integrations import barcodes, image_search  # noqa: E402

AWAY, KEY = "https://exemplo.com", "segredo-inventado"


class TestKeysGoingOut(UnitBase):
    def test_no_key_goes_to_another_site(self):
        with mock.patch.object(image_search, "vision_key", return_value=KEY), mock.patch.object(image_search.settings, "VISION_API", AWAY), mock.patch("urllib.request.OpenerDirector.open", side_effect=AssertionError("a chave saiu")):
            with self.assertRaises(barcodes.SI5Error) as e:
                barcodes.query_si5("7891000100103", KEY, base_url=AWAY)
            self.assertIn("Não consegui falar com a SI5 Global agora.", str(e.exception))
            with self.assertLogs(image_search.settings.log, "INFO") as logged:
                for call, said in ((lambda: image_search.vision_analyze(b"foto"), "O Google Cloud Vision não respondeu. Tente de novo."), (lambda: image_search.serpapi_ask(AWAY, {"api_key": KEY}), "O SerpApi não respondeu. Tente de novo.")):
                    self.assertEqual(self.assertApiError(502, call).msg, said)
        self.assertEqual(len(logged.output), 2)
        self.assertNotIn(KEY, " ".join(logged.output))


if __name__ == "__main__":
    unittest.main()

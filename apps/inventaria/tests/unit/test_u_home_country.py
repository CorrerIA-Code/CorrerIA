"""As fotos da internet saem do Google do país da casa (o do Home Assistant ou o do site); sem ele, do Brasil. O preço continua do Brasil: o InventarIA só conta em reais."""
import unittest
import unittest.mock as mock

from _boot import UnitBase, server as S  # noqa: F401
from integrations import image_search  # noqa: E402
from shared import home_country  # noqa: E402

PHOTO = {"images_results": [{"original": "https://exemplo.com/cafeteira.jpg", "link": "https://exemplo.com/cafeteira"}]}


class TestHomeCountry(UnitBase):
    def asked(self, home):
        self.addCleanup(home_country.use, None)
        home_country.use(home and (lambda: home))
        with mock.patch.object(image_search, "serpapi_search", return_value=PHOTO) as search:
            self.assertEqual(len(image_search.serpapi_find_images("Cafeteira Aurora")["pairs"]), 1)
        q = search.call_args[0][0]
        self.assertEqual(q["hl"], "pt")
        return q["gl"], q.get("google_domain")

    def test_the_photos(self):
        self.assertEqual(self.asked(None), ("br", "google.com.br"))
        self.assertEqual(self.asked({"country": "PT"}), ("pt", None))
        self.assertEqual(self.asked({"country": "GB"}), ("uk", None), "o Reino Unido, para o Google, é uk")

    def test_the_price_stays_in_brazil(self):
        self.addCleanup(home_country.use, None)
        home_country.use(lambda: {"country": "PT"})
        with mock.patch.object(image_search, "serpapi_search", return_value={}) as search, mock.patch.object(image_search.ML_CONDITIONS, "ask", return_value={}), self.assertApi():
            image_search.serpapi_find_grocery({"name": "Cafeteira Aurora"})
        self.assertEqual([(q.get("gl") or q.get("amazon_domain")) for q in (c[0][0] for c in search.call_args_list)], ["br", "amazon.com.br"])

    def assertApi(self):
        return self.assertRaises(image_search.settings.ApiError)


if __name__ == "__main__":
    unittest.main()

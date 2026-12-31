"""O país da casa vem do Home Assistant; sem ele, é o Brasil."""
import unittest
from unittest import mock

from shared import home_country


class HomeCountry(unittest.TestCase):
    def setUp(self):
        self.addCleanup(home_country.use, None)

    def test_the_country_of_home_assistant(self):
        self.assertEqual((home_country.code(), home_country.told()), ("BR", ""), "sem o Home Assistant: o Brasil, sem dizer que a casa é de lá")
        for config, expected in (({"country": "PT"}, "PT"), ({"country": "us"}, "US"), ({"country": None}, "BR"), ({}, "BR"), (None, "BR"), ({"country": "Brasil"}, "BR")):
            home_country.use(lambda c=config: c)
            self.assertEqual(home_country.code(), expected, config)
            self.assertEqual(home_country.told(), "" if expected == "BR" else expected, config)
        home_country.use(lambda: {"country": "BR"})
        self.assertEqual(home_country.told(), "BR")

    def test_it_asks_once_an_hour_and_a_silence_changes_nothing(self):
        asked, now = [], [1000.0]

        def read():
            asked.append(1)
            if len(asked) == 2:
                raise OSError("parado")
            return {"country": "PT"}
        with mock.patch.object(home_country.time, "time", lambda: now[0]):
            home_country.use(read)
            self.assertEqual([home_country.code() for _ in range(5)], ["PT"] * 5)
            self.assertEqual(len(asked), 1)
            now[0] += 3601
            self.assertEqual((home_country.code(), len(asked)), ("PT", 2), "parado, vale o que já se sabia")
            now[0] += 301
            self.assertEqual((home_country.code(), len(asked)), ("PT", 3))


if __name__ == "__main__":
    unittest.main()

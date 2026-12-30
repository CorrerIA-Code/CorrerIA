"""As duas listas que o robô lê inteiras para o site: os fusos do Windows e os códigos do WeatherAPI.com. Respostas inventadas, no formato das de verdade."""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import fetch  # noqa: E402
import outside_lists as lists  # noqa: E402
import update  # noqa: E402

ZONE = '<mapZone other="{}" territory="{}" type="{}"/>'


def zones_page(*rows):
    return "\n".join(ZONE.format(*r) for r in [("Lugar Standard Time", "ZZ", " ".join(f"Lugar/L{i}" for i in range(400))), ("E. South America Standard Time", "001", "America/Sao_Paulo"), *rows]).encode()


BRAZIL = (("E. South America Standard Time", "BR", "America/Sao_Paulo"), ("SA Western Standard Time", "BR", "America/Manaus America/Porto_Velho"), ("SA Pacific Standard Time", "BR", "America/Rio_Branco America/Eirunepe"), ("UTC-02", "BR", "America/Noronha"))
SAID = {1000: "Sunny", 1003: "Partly cloudy", 1009: "Overcast", 1042: "Severe smog", 1066: "Patchy snow possible", 1072: "Patchy freezing drizzle possible", 1087: "Thundery outbreaks possible", 1117: "Blizzard", 1186: "Moderate rain at times",
        1192: "Heavy rain at times", 1207: "Moderate or heavy sleet", 1237: "Ice pellets", 1246: "Torrential rain shower", 1276: "Moderate or heavy rain with thunder", 1282: "Moderate or heavy snow with thunder"}


def codes_page(more=None):
    return json.dumps([{"code": k, "day": v, "night": v} for k, v in {**{2000 + i: "Mist" for i in range(40)}, **SAID, **(more or {})}.items()]).encode()


class OutsideLists(unittest.TestCase):
    def test_os_fusos(self):
        found = lists.zones(download=lambda url: zones_page(*BRAZIL))["fusos"]
        self.assertEqual([found[f"America/{z}"] for z in ("Porto_Velho", "Eirunepe", "Noronha")], ["SA Western Standard Time", "SA Pacific Standard Time", "UTC-02"])
        for page in (b"", zones_page(*BRAZIL[:2]), b"<html>"):
            with self.subTest(page[:30]), self.assertRaisesRegex(fetch.WrongPage, "achei"):
                lists.zones(download=lambda url, page=page: page)

    def test_os_codigos_do_tempo(self):
        found = lists.weather(download=lambda url: codes_page())["weatherapi"]
        self.assertEqual({k: found[str(k)] for k in SAID}, {1000: "sunny", 1003: "partlycloudy", 1009: "cloudy", 1042: "fog", 1066: "snowy", 1072: "snowy-rainy", 1087: "lightning", 1117: "snowy", 1186: "rainy", 1192: "pouring", 1207: "snowy-rainy",
                                                            1237: "hail", 1246: "pouring", 1276: "lightning-rainy", 1282: "snowy"})
        with self.assertRaisesRegex(fetch.WrongPage, "não sei que tempo é: 1999 «Frogs»"):
            lists.weather(download=lambda url: codes_page({1999: "Frogs"}))
        for page in (b"[]", b"{}", b"<html>", b'[{"code": "x"}]'):
            with self.subTest(page), self.assertRaises(fetch.WrongPage):
                lists.weather(download=lambda url, page=page: page)

    def test_os_telefones(self):
        rows = "".join(f'<territory id="{a}{b}" countryCode="{100 + n}" x="1">' for n, (a, b) in enumerate((a, b) for a in "CDEFGHIJKL" for b in "ABCDEFGHIJKLMNOPQRSTU"))
        page = rows + """<territory id="BR" countryCode="55" internationalPrefix="00"><fixedLine><nationalNumberPattern>
          (?: [14689][1-9]| 2[12478]| 3[1-578]| 5[13-5]| 7[13-579] )[2-5]\\d{7}</nationalNumberPattern></fixedLine></territory>"""
        found = lists.phones(download=lambda url: page.encode())
        self.assertEqual((found["paises"]["BR"], len(found["ddds"]), [d in found["ddds"] for d in ("11", "20", "51", "52", "76", "99")]), ("55", 67, [True, False, True, False, False, True]))
        for bad in (b"", rows.encode(), page.replace("[14689][1-9]", "(").encode(), page.replace("[14689]", "[1]").encode()):
            with self.subTest(bad[-60:]), self.assertRaises(fetch.WrongPage):
                lists.phones(download=lambda url, bad=bad: bad)

    def test_o_robo_le_as_tres_toda_semana(self):
        self.assertTrue({update.ZONES, update.WEATHER, update.PHONES} <= set(update.WEEKLY))
        for url in (lists.ZONES, lists.WEATHER, lists.PHONES):
            self.assertTrue(fetch.allowed(url), url)
        self.assertEqual(lists.count({"fusos": {"a": "b", "c": "d"}}), "2 na lista")


if __name__ == "__main__":
    unittest.main()

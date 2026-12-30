"""Duas listas de fora que o site do CorrerIA usa, lidas inteiras uma vez por semana: o nome que o Windows (e o Outlook) dá a cada fuso, do CLDR, e o que quer dizer cada código
de tempo do WeatherAPI.com."""
import json
import re

import fetch

ZONES = "https://raw.githubusercontent.com/unicode-org/cldr/main/common/supplemental/windowsZones.xml"
WEATHER = "https://www.weatherapi.com/docs/weather_conditions.json"
ZONE = re.compile(r'<mapZone other="([^"]+)" territory="([A-Z]{2}|ZZ|\d{3})" type="([^"]+)"')
HOME = ("America/Sao_Paulo", "America/Manaus", "America/Rio_Branco", "America/Noronha")
# o texto em inglês de cada código e o tempo que ele é no Home Assistant; vale o primeiro que casa
KINDS = ((r"snow.*thunder|blizzard", "snowy"), (r"rain.*thunder", "lightning-rainy"), (r"thunder", "lightning"), (r"ice pellets|\bhail", "hail"), (r"sleet|freezing (?:rain|drizzle)", "snowy-rainy"),
         (r"snow", "snowy"), (r"^heavy rain|^moderate or heavy rain|torrential", "pouring"), (r"rain|drizzle", "rainy"), (r"fog|smog|mist|haze|dust|smoke|sand|ash", "fog"),
         (r"partly cloudy", "partlycloudy"), (r"cloudy|overcast", "cloudy"), (r"sunny|clear", "sunny"), (r"wind|squall|tornado|storm", "windy"))


def zones(_today="", download=fetch.download):
    """{"fusos": {o nome da IANA: o do Windows}}."""
    found = {}
    for windows, territory, names in ZONE.findall(download(ZONES).decode("utf-8", "replace")):
        if territory != "001":  # o 001 repete o principal de cada um
            found.update(dict.fromkeys(names.split(), windows))
    if len(found) < 300 or not all(name in found for name in HOME):
        raise fetch.WrongPage(f"achei {len(found)} fusos")
    return {"fusos": dict(sorted(found.items()))}


def weather(_today="", download=fetch.download):
    """{"weatherapi": {o código: o tempo no Home Assistant}}."""
    try:
        rows = {str(int(x["code"])): " ".join(str(x["day"]).split()) for x in json.loads(download(WEATHER))}
    except (ValueError, LookupError, TypeError) as e:
        raise fetch.WrongPage("a lista de códigos do WeatherAPI mudou de forma") from e
    out = {code: next((kind for pattern, kind in KINDS if re.search(pattern, said, re.I)), "") for code, said in rows.items()}
    unknown = [f"{code} «{rows[code][:60]}»" for code, kind in out.items() if not kind]
    if len(out) < 40 or unknown:
        raise fetch.WrongPage(f"não sei que tempo é: {', '.join(unknown)}" if unknown else f"achei {len(out)} códigos")
    return {"weatherapi": dict(sorted(out.items(), key=lambda x: int(x[0])))}


def count(data):
    """O tamanho da lista, para o registro."""
    return f"{len(next(iter(data.values())))} na lista"

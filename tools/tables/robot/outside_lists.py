"""As listas de fora lidas inteiras uma vez por semana: o nome que o Windows (e o Outlook) dá a cada fuso, do CLDR; o que quer dizer cada código de tempo do WeatherAPI.com; e o
código de telefone de cada país com os DDDs do Brasil, do libphonenumber, do Google."""
import json
import re

import fetch

ZONES = "https://raw.githubusercontent.com/unicode-org/cldr/main/common/supplemental/windowsZones.xml"
WEATHER = "https://www.weatherapi.com/docs/weather_conditions.json"
PHONES = "https://raw.githubusercontent.com/google/libphonenumber/master/resources/PhoneNumberMetadata.xml"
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


def phones(_today="", download=fetch.download):
    """{"paises": {o código do país: o do telefone}, "ddds": [os do Brasil]}. Os DDDs saem do padrão dos fixos: vale o que casa com ele."""
    page = download(PHONES).decode("utf-8", "replace")
    countries = {m[1]: m[2] for m in re.finditer(r'<territory\b[^>]*?\bid="([A-Z]{2})"[^>]*?\bcountryCode="([1-9]\d{0,2})"', page)}
    brazil = re.search(r'<territory\b[^>]*\bid="BR".*?<fixedLine>.*?<nationalNumberPattern>(.*?)</nationalNumberPattern>', page, re.S)
    pattern = re.sub(r"\s+", "", brazil[1]) if brazil else ""
    try:
        ddds = [str(n) for n in range(11, 100) if re.fullmatch(pattern, f"{n}33331234")]
    except re.error as e:
        raise fetch.WrongPage("o padrão dos telefones do Brasil mudou de forma") from e
    if len(countries) < 200 or countries.get("BR") != "55" or not 60 <= len(ddds) <= 80 or "11" not in ddds:
        raise fetch.WrongPage(f"achei {len(countries)} países e {len(ddds)} DDDs")
    return {"paises": dict(sorted(countries.items())), "ddds": ddds}


def count(data):
    """O tamanho da lista, para o registro."""
    return f"{len(next(iter(data.values())))} na lista"

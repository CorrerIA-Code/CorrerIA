"""Os feriados que os módulos calculam sem internet, conferidos com a BrasilAPI: a tabela tem as datas fixas e as contadas da Páscoa, e o robô diz quando
a lista oficial de um dos próximos anos tem uma data a mais ou a menos. Quem muda a tabela é uma pessoa: um feriado novo é uma lei."""
import datetime
import json

import fetch

API = "https://brasilapi.com.br/api/feriados/v1/{}"
YEARS = 3  # o ano de hoje e os dois que vêm
FEWEST = 8


class WrongList(Exception):
    """A lista não veio como devia."""


def easter(year):
    g = year % 19
    b, c = divmod(year, 100)
    h = (19 * g + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    i, k = divmod(c, 4)
    w = (32 + 2 * (b % 4) + 2 * i - h - k) % 7
    m = (g + 11 * h + 22 * w) // 451
    month, day = divmod(h + w - 7 * m + 114, 31)
    return datetime.date(year, month, day + 1)


def calculated(data, year):
    """{AAAA-MM-DD: nome}, a mesma conta dos módulos."""
    days = {(easter(year) + datetime.timedelta(days=x["dias"])).isoformat(): x["nome"] for x in data["da_pascoa"]}
    return {**days, **{f"{year}-{x['dia']}": x["nome"] for x in data["fixos"] if year >= x.get("desde", 0)}}


def read(raw, year):
    """{AAAA-MM-DD: nome} da BrasilAPI."""
    try:
        found = {x["date"]: str(x["name"])[:60] for x in json.loads(raw) if datetime.date.fromisoformat(x["date"]).year == year}
    except (ValueError, KeyError, TypeError) as e:
        raise WrongList(f"a lista de {year} veio noutro formato") from e
    if len(found) < FEWEST:
        raise WrongList(f"a lista de {year} só tem {len(found)} feriados")
    return found


def compare(table, today, download=fetch.download):
    """As diferenças, uma por linha: «2027-07-02 Feriado novo: só na BrasilAPI»."""
    lines, first = [], int(today[:4])
    for year in range(first, first + YEARS):
        official, ours = read(download(API.format(year)), year), calculated(table["data"], year)
        lines += [f"{day} {official[day]}: só na BrasilAPI" for day in sorted(official.keys() - ours.keys())]
        lines += [f"{day} {ours[day]}: só na nossa tabela" for day in sorted(ours.keys() - official.keys())]
    return lines

"""Os feriados que os módulos calculam sem internet, conferidos com os da BrasilAPI, no projeto aberto dela (o robots.txt não deixa um robô perguntar à API): a tabela tem as datas fixas e as contadas da Páscoa, e o robô diz quando
a lista oficial de um dos próximos anos tem uma data a mais ou a menos. Quem muda a tabela é uma pessoa: um feriado novo é uma lei."""
import datetime
import re

import fetch

LIST = "https://raw.githubusercontent.com/BrasilAPI/BrasilAPI/main/services/holidays/index.js"
MOVES = re.compile(r"setDate\(movingDate\.getDate\(\) ([+-]) (\d{1,3})\)|\bname: '([^']{1,60})'")
FIXED = re.compile(r"\[\s*'(\d\d-\d\d)',\s*'([^']{1,60})',?\s*\]")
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


def read(raw):
    """[(dias depois da Páscoa, nome)] e [(MM-DD, nome, desde que ano)], do jeito que a BrasilAPI os calcula."""
    text = raw.decode("utf-8", "replace")
    try:
        moving = text[text.index("const easterDate"):text.index("function getNationalHolidays")]
        fixed = text[text.index("function getNationalHolidays"):text.index("return fixedHolidays")]
    except ValueError as e:
        raise WrongList("a lista veio noutro formato") from e
    days, after = [], 0
    for sign, many, name in MOVES.findall(moving):
        if name:
            days.append((after, name))
        else:
            after += int(sign + many)
    always, *later = re.split(r"if \(year >= (\d{4})\)", fixed)
    dates = [(d, n, 0) for d, n in FIXED.findall(always)]
    dates += [(d, n, int(year)) for year, part in zip(later[::2], later[1::2]) for d, n in FIXED.findall(part)]
    if len(days) + len(dates) < FEWEST or not days:
        raise WrongList(f"a lista só tem {len(days) + len(dates)} feriados")
    return days, dates


def official_days(moving, fixed, year):
    """{AAAA-MM-DD: nome} da BrasilAPI num ano."""
    return {**{(easter(year) + datetime.timedelta(days=n)).isoformat(): name for n, name in moving}, **{f"{year}-{d}": name for d, name, since in fixed if year >= since}}


def compare(table, today, download=fetch.download):
    """As diferenças, uma por linha: «2027-07-02 Feriado novo: só na BrasilAPI»."""
    lines, first, (moving, fixed) = [], int(today[:4]), read(download(LIST))
    for year in range(first, first + YEARS):
        official, ours = official_days(moving, fixed, year), calculated(table["data"], year)
        lines += [f"{day} {official[day]}: só na BrasilAPI" for day in sorted(official.keys() - ours.keys())]
        lines += [f"{day} {ours[day]}: só na nossa tabela" for day in sorted(ours.keys() - official.keys())]
    return lines

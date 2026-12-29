"""Os feriados nacionais que o GerencIA calcula quando a BrasilAPI não respondeu: os de data fixa e os que dependem da Páscoa. As datas vêm da tabela de
app/tables ou da mais nova que o data/tables.py baixou; a mesma conta da tela (web/helpers/cash-math.js) e do holidays.js."""
import json
import os
import re
from datetime import date, timedelta

DAY = re.compile(r"(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])")


def _is_name(value):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 60


def check_table(data):
    """Confere a tabela inteira ({"fixos": [{dia, nome, desde}], "da_pascoa": [{dias, nome}]}); levanta ValueError no primeiro erro."""
    fixed, moving = (data.get("fixos"), data.get("da_pascoa")) if isinstance(data, dict) else (None, None)
    if not isinstance(fixed, list) or not 5 <= len(fixed) <= 30 or not all(isinstance(x, dict) for x in fixed):
        raise ValueError("feriados: as datas fixas")
    for x in fixed:
        if not DAY.fullmatch(str(x.get("dia"))) or not _is_name(x.get("nome")) or type(x.get("desde", 2000)) is not int or not 1900 <= x.get("desde", 2000) <= 2200:
            raise ValueError(f"feriados: a data {x.get('dia')!r}")
    if not isinstance(moving, list) or len(moving) > 15 or not all(isinstance(x, dict) and type(x.get("dias")) is int and abs(x["dias"]) <= 100 and _is_name(x.get("nome")) for x in moving):
        raise ValueError("feriados: os que dependem da Páscoa")


def _bundled():
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", "holidays.json"), encoding="utf-8") as f:
        return json.load(f)["data"]


_rules = _bundled()
_years = {}


def use_table(data):
    """Passa a calcular com esta tabela."""
    global _rules
    _rules = data
    _years.clear()


def easter(year):
    """O domingo de Páscoa do ano (o cálculo de Meeus, o gregoriano)."""
    g = year % 19
    b, c = divmod(year, 100)
    h = (19 * g + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * (b % 4) + 2 * i - h - k) % 7
    m = (g + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def calculated(year):
    """{AAAA-MM-DD: nome} dos feriados nacionais do ano, sem internet."""
    if year not in _years:
        sunday = easter(year)
        out = {(sunday + timedelta(days=x["dias"])).isoformat(): x["nome"] for x in _rules["da_pascoa"]}
        out.update({f"{year}-{x['dia']}": x["nome"] for x in _rules["fixos"] if year >= x.get("desde", 0)})  # Tiradentes na Páscoa
        _years[year] = dict(sorted(out.items()))
    return _years[year]

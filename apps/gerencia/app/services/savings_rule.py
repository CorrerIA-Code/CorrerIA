"""Quanto a poupança rende: o rendimento que o Banco Central publica ou, sem ele, a conta da lei com a Selic e a TR, com os números da tabela de app/tables ou da mais nova
que o data/tables.py baixou. A mesma conta da tela (web/helpers/investments-math.js)."""
import json
import math
import os
from datetime import date

TABLE = "savings-rule"
LIMITS = {"selic_acima_de": 100, "mensal": 10, "parte_da_selic": 100}


def _is_day(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def check_table(data):
    """Confere a tabela ({"regras": [{desde, selic_acima_de, mensal, parte_da_selic}]}, em ordem); levanta ValueError."""
    rules = data.get("regras") if isinstance(data, dict) else None
    if not isinstance(rules, list) or not rules or not all(isinstance(r, dict) and _is_day(r.get("desde")) and all(type(r.get(k)) in (int, float) and 0 < r[k] <= most for k, most in LIMITS.items()) for r in rules):
        raise ValueError("poupança: a regra")
    days = [r["desde"] for r in rules]
    if days != sorted(set(days)):
        raise ValueError("poupança: a ordem dos dias")


def _bundled():
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", f"{TABLE}.json"), encoding="utf-8") as f:
        return json.load(f)["data"]


_table = _bundled()


def use_table(data):
    global _table
    _table = data


def published(indices):
    """O rendimento do mês que o Banco Central publicou, em %; None sem ele ou com um índice digitado à mão, que faz a conta mudar."""
    value = indices.get("poupanca")
    return value if indices.get("fonte") == "bcb" and type(value) in (int, float) and math.isfinite(value) and 0 < value < 10 else None


def yearly_rate(indices, selic, tr, day=None):
    """A taxa anual (decimal), com o rendimento de um mês repetido por doze. selic e tr: decimais, a TR ao mês."""
    month = published(indices)
    if month is not None:
        return (1 + month / 100) ** 12 - 1
    day = day or date.today().isoformat()
    rules = _table["regras"]
    rule = next((r for r in reversed(rules) if r["desde"] <= day), rules[0])
    extra = rule["mensal"] / 100 if selic * 100 > rule["selic_acima_de"] else (1 + rule["parte_da_selic"] / 100 * selic) ** (1 / 12) - 1
    return ((1 + extra) * (1 + tr)) ** 12 - 1

"""O IOF da compra no exterior com o cartão, pelo dia da compra: a tabela de app/tables ou a mais nova que o data/tables.py baixou."""
import json
import os
from datetime import date

TABLE, MAX_RATE = "card-iof", 25  # o máximo que a lei deixa o governo pôr


def _is_day(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def check_table(data):
    """Confere a tabela ({"exterior": [{desde, aliquota}]}, em ordem); levanta ValueError."""
    rows = data.get("exterior") if isinstance(data, dict) else None
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) and _is_day(r.get("desde")) and type(r.get("aliquota")) in (int, float) and 0 <= r["aliquota"] <= MAX_RATE for r in rows):
        raise ValueError("IOF: o dia ou a alíquota")
    days = [r["desde"] for r in rows]
    if days != sorted(set(days)):
        raise ValueError("IOF: a ordem dos dias")


def _bundled():
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", f"{TABLE}.json"), encoding="utf-8") as f:
        return json.load(f)["data"]


_table = _bundled()


def use_table(data):
    global _table
    _table = data


def rate(day):
    """A alíquota, em %, no dia (AAAA-MM-DD); antes da primeira linha, a dela."""
    rows = _table["exterior"]
    return next((r["aliquota"] for r in reversed(rows) if r["desde"] <= day), rows[0]["aliquota"])

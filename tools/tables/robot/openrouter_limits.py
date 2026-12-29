"""Os limites grátis do OpenRouter, da página de limites dele, e o nome do modelo automático, da lista pública de modelos. Uma página que não foi entendida não muda nada."""
import json

import ai_prices
import fetch

PAGE, SOURCE, MODELS = "https://openrouter.ai/docs/api_reference/limits.md", "https://openrouter.ai/docs/api_reference/limits", "https://openrouter.ai/api/v1/models"
NAME = "Limites do OpenRouter"
MAX_LIMIT, MAX_JUMP, FEWEST_MODELS = 1_000_000, 20, 50


def _number(text, what):
    digits = text.replace(",", "")
    if not digits.isascii() or not digits.isdigit() or not 0 < int(digits) <= MAX_LIMIT:
        raise fetch.WrongPage(f"limite estranho em {what}: {text[:40]}")
    return int(digits)


def read_page(text):
    """{por_minuto, por_dia, por_dia_com_credito, creditos}, da tabela dos modelos grátis: uma linha para quem comprou menos do que tantos créditos e outra para os demais."""
    rows = [row for table in ai_prices.markdown_tables(text) for row in table if {"Requests per minute", "Requests per day"} <= row.keys()]
    who = [next(iter(row.values())) for row in rows]
    if len(rows) != 2 or not who[0].startswith("Less than ") or not who[1].startswith("At least ") or who[0].split()[-1] != who[1].split()[-1]:
        raise fetch.WrongPage("não achei a tabela dos modelos grátis")
    minutes = {_number(row["Requests per minute"], "por minuto") for row in rows}
    if len(minutes) != 1:
        raise fetch.WrongPage("dois limites por minuto")
    return {"por_minuto": minutes.pop(), "por_dia": _number(rows[0]["Requests per day"], "por dia"), "por_dia_com_credito": _number(rows[1]["Requests per day"], "por dia com crédito"), "creditos": _number(who[0].split()[-1], "créditos")}


def has_automatic(raw, model):
    """O modelo automático continua na lista de modelos?"""
    try:
        ids = {m["id"] for m in json.loads(raw)["data"]}
    except (ValueError, LookupError, TypeError) as e:
        raise fetch.WrongPage("a lista de modelos mudou de forma") from e
    if len(ids) < FEWEST_MODELS:
        raise fetch.WrongPage(f"a lista de modelos veio com {len(ids)}")
    return model in ids


def update(table, today, get=fetch.page):
    """(a tabela nova ou None, [o que mudou], o automático continua lá)."""
    old, now = table["data"], read_page(get(PAGE))
    for field, value in now.items():
        if not old[field] / MAX_JUMP <= value <= old[field] * MAX_JUMP:
            raise fetch.WrongPage(f"{field} foi de {old[field]} para {value}")
    changed = [f"{field.replace('_', ' ')}: {value}" for field, value in now.items() if value != old[field]]
    return {**table, "updated": today, "data": {**old, **now}} if changed else None, changed, has_automatic(get(MODELS), old["automatico"])

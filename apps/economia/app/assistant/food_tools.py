"""Ferramenta: o que cada um não pode comer."""
from assistant import schema
from helpers import text_economia as text
from services import food_rules

WHOLE_HOUSE = "A casa toda"


def _sentence(row):
    parts = []
    if row["nao_pode"] or row["outras"]:
        parts.append("não pode " + ", ".join([food_rules.spoken(k) for k in row["nao_pode"]] + row["outras"]))
    if row["evita"]:
        parts.append("evita " + ", ".join(food_rules.spoken(k) for k in row["evita"]))
    return f"- {row['nome'] or WHOLE_HOUSE}: {'; '.join(parts)}"


def _tool_food(a, cfg, of):
    """Sem pessoa, lê. Com pessoa, as listas dadas ficam no lugar das de antes; apagar tira a pessoa. As alergias do CronologIA se mudam lá."""
    name = " ".join(str(a.get("pessoa") or "").split())[:40]
    if not name:
        mine, theirs = food_rules.own_people(cfg), food_rules.from_cronologia()
        rows = [_sentence(r) for r in mine] + [_sentence(r) + " (do CronologIA: muda-se lá)" for r in theirs]
        return "\n".join(["O que cada um não pode comer:", *rows]) if rows else "Ninguém marcou nada.", None
    if text.norm(name) == text.norm(WHOLE_HOUSE):
        name = ""
    people = food_rules.own_people(cfg)
    before = next((r for r in people if text.norm(r["nome"]) == text.norm(name)), None)
    others = [r for r in people if r is not before]
    if a.get("apagar") is True:
        if not before:
            return f"{name or WHOLE_HOUSE} não está aqui.", None
        cfg["comida"] = others
        return f"{name or WHOLE_HOUSE} saiu.", {"tipo": "comida", "produto": name or WHOLE_HOUSE}
    row = dict(before or {"nome": name})
    for field in ("nao_pode", "evita", "outras"):
        if a.get(field) is not None:
            if not isinstance(a[field], list) or field != "outras" and set(a[field]) - set(food_rules.known_ids()):
                raise schema.ToolError(f"{field}: uma lista de {', '.join(food_rules.known_ids())}." if field != "outras" else "outras: uma lista de palavras.")
            row[field] = a[field]
    if a.get("nao_pode") is not None and a.get("evita") is None:
        row["evita"] = [k for k in row.get("evita") or [] if k not in row["nao_pode"]]
    cleaned = food_rules.clean([row])
    if not cleaned:
        raise schema.ToolError("Diga nao_pode, evita ou outras; para tirar a pessoa, apagar true.")
    if cleaned[0] == before:
        return f"Já estava assim.\n{_sentence(before)}", None
    cfg["comida"] = [*others, cleaned[0]]
    return "Anotado.\n" + _sentence(cleaned[0]) + "\nNão é conselho de saúde: sem aviso não quer dizer que pode.", {"tipo": "comida", "produto": name or WHOLE_HOUSE}

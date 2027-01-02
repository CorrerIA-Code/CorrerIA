"""A fruta e a verdura da época, pelo estado da casa e pelo mês: a tabela produce-season. O estado que não está nela fica sem aviso. A irmã da tela é o
web/helpers/season.js: mudou uma, mude a outra (o tests/test_season.py compara as duas)."""
import re

from helpers import dates, text_economia as text
from shared.live_tables import bundled, is_page

SEASON_TABLE = "produce-season"
PRODUCE_WORDS = re.compile(r"[a-z0-9 |?()!:\[\]]{2,1200}")  # sem repetição: nenhuma palavra da tabela prende a conta
MONTH_KEYS = tuple(f"{m:02d}" for m in range(1, 13))
RARE_MONTHS, SHOWN = 6, 10  # quem aparece em mais meses do que isto nunca está «fora da época»; quantos nomes a linha da feira diz
SEASON = {}


def compiled_words(said):
    if not isinstance(said, str) or not PRODUCE_WORDS.fullmatch(said):
        raise ValueError("as palavras")
    return re.compile(rf"(?:{said})\b", re.A)


def check_season(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro."""
    rows, states = (data.get("produtos"), data.get("estados")) if isinstance(data, dict) else (None, None)
    if not isinstance(rows, list) or not 20 <= len(rows) <= 300 or not isinstance(states, dict) or not states:
        raise ValueError("a época: os produtos ou os estados")
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or not re.fullmatch(r"[a-z]{2,20}", str(row.get("id"))) or row["id"] in ids or not isinstance(row.get("nome"), str) or not 2 <= len(row["nome"]) <= 40:
            raise ValueError("a época: um produto")
        ids.add(row["id"])
        compiled_words(row.get("palavras"))
    compiled_words(data.get("outro"))
    for uf, state in states.items():
        months = state.get("meses") if isinstance(state, dict) else None
        if not re.fullmatch(r"[A-Z]{2}", uf) or not is_page(state.get("fonte")) or not isinstance(months, dict) or set(months) != set(MONTH_KEYS):
            raise ValueError(f"a época: {uf}")
        if not all(isinstance(found, list) and 5 <= len(found) <= 150 and set(found) <= ids for found in months.values()):
            raise ValueError(f"a época: um mês de {uf}")


def use_season(data):
    SEASON.clear()
    SEASON.update(data, regras=[(row["id"], compiled_words(row["palavras"])) for row in data["produtos"]], outra=compiled_words(data["outro"]))


use_season(bundled(SEASON_TABLE))


def produce_of(name):
    """O id da fruta ou da verdura de um item; "" quando ele é outra coisa (o «Suco de manga», o «Tomate pelado»)."""
    said = text.norm(name)
    if any(SEASON["outra"].match(said, at.start()) for at in re.finditer(r"\b[a-z]", said)):
        return ""
    return next((key for key, rule in SEASON["regras"] if rule.match(said)), "")


def _months_of(uf):
    return ((SEASON["estados"].get(uf) or {}).get("meses")) or {}


def season_of(name, uf, today=None):
    """"dentro", "fora" ou "": fora só o que é de poucos meses e não está neste, no de antes nem no de depois."""
    key, months, month = produce_of(name), _months_of(uf), int((today or dates.today_br())[5:7])
    if not key or not months:
        return ""
    if key in months[f"{month:02d}"]:
        return "dentro"
    near = (months[f"{(month + 10) % 12 + 1:02d}"], months[f"{month % 12 + 1:02d}"])
    count = sum(key in found for found in months.values())
    return "fora" if 0 < count <= RARE_MONTHS and not any(key in found for found in near) else ""


def in_season(uf, month):
    """Os nomes do que está na época, os mais comuns primeiro; [] no estado que a tabela não tem."""
    names = {row["id"]: row["nome"] for row in SEASON["produtos"]}
    return [names[key] for key in _months_of(uf).get(month) or []]


def season_txt(name, uf, today=None):
    return {"dentro": "na época", "fora": "fora da época: costuma custar mais"}.get(season_of(name, uf, today), "")


def season_for_screen(uf):
    """O que a página precisa: os meses do estado da casa; None no que a tabela não tem."""
    return {"meses": _months_of(uf), "produtos": SEASON["produtos"], "outro": SEASON["outro"]} if _months_of(uf) else None

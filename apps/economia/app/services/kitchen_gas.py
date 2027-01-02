"""O botijão de gás na Reposição: quantos dias faltam para trocar. A tela faz a mesma conta no web/helpers/refuels.js."""
import re
from datetime import date

from helpers import dates, text_economia as text
from services import restock

NAMES = re.compile(r"\b(?:botijao|bujao|gas de cozinha|gas glp|glp)\b|^gas(?: p ?13)?$")  # a água com gás não é ele


def days_to_swap(cfg, today=None):
    """Quantos dias faltam pela Reposição (negativo: já passou); None sem o botijão nela."""
    ends = [restock.restock_next(r) for r in restock.restock_items(cfg) if NAMES.search(text.norm(r.get("nome")))]
    return (date.fromisoformat(min(ends)) - date.fromisoformat(today or dates.today_br())).days if ends else None


def days_txt(days):
    """«faltam 12 dias para trocar»."""
    if days < 0:
        return "já passou do dia de trocar"
    return "é hoje o dia de trocar" if not days else f"falta{'m' if days > 1 else ''} {days} dia{'s' if days > 1 else ''} para trocar"

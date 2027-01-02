"""O Esqueceu alguma coisa?: o que a casa costuma levar, não está na lista e já deve ter acabado. Sai das compras guardadas, sem IA. A mesma conta do
web/helpers/forgotten.js."""
from datetime import date, timedelta

from data import config
from helpers import dates, text_economia as text
from services import item_record

ENOUGH, AHEAD, STALE = 3, 3, 4  # compras para haver um costume; dias antes de acabar; quantos intervalos sem comprar até deixar de ser costume


def _is_due(item, today):
    bought = {d for d in item.get("compras") or [] if dates.data_ok(d)}
    rhythm = item_record.pace(item) if len(bought) >= ENOUGH else None
    if not rhythm:
        return False
    soon = (date.fromisoformat(today) + timedelta(days=AHEAD)).isoformat()
    last_call = (date.fromisoformat(max(bought)) + timedelta(days=rhythm["media"] * STALE)).isoformat()
    return rhythm["volta"] <= soon and today <= last_call


def usual_and_missing(cfg, today=None):
    """Os nomes, o que a casa mais leva primeiro."""
    today = today or dates.today_br()
    here = {text.norm(config.name_of_item(i)) for i in cfg.get("lista") or []}
    due = [i for i in cfg.get("historico") or [] if isinstance(i, dict) and text.norm(config.name_of_item(i)) not in here and _is_due(i, today)]
    return [config.name_of_item(i) for i in sorted(due, key=lambda i: (-len(set(i["compras"])), text.norm(config.name_of_item(i))))]

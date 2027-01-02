"""Até quando olhar o que está acabando: 7 dias ou, na véspera e no dia da compra, até a compra seguinte. A mesma conta do web/helpers/next-trip.js (o
tests/test_next_trip.py compara as duas)."""
import statistics
from collections import Counter
from datetime import datetime, timedelta

from helpers import dates

DAYS, MOST_DAYS = 7, 45
EVE = 2  # a dois dias da compra, a conta já é a dela
BIG, TRIPS = 3, 8  # uma compra de verdade leva 3 itens ou mais; o ritmo sai das últimas 8
WEEK_IDS = ("seg", "ter", "qua", "qui", "sex", "sab", "dom")


def _date_of(iso):
    return datetime.strptime(iso, "%Y-%m-%d")


def _by_week(days, today):
    """Os dois próximos dias de mercado que a casa disse, contando hoje."""
    ahead = [today + timedelta(days=n) for n in range(15) if WEEK_IDS[(today + timedelta(days=n)).weekday()] in days]
    return ahead[0], ahead[1]


def _by_pace(cfg, today):
    """A próxima compra e a seguinte, pelo ritmo; None sem três compras grandes."""
    bought = Counter(d for where in ("lista", "historico") for i in cfg.get(where) or [] if isinstance(i, dict)
                     for d in {c for c in i.get("compras") or [] if dates.data_ok(c)})
    trips = sorted(_date_of(d) for d, n in bought.items() if n >= BIG and _date_of(d) <= today)[-TRIPS:]
    if len(trips) < 3:
        return None
    each = timedelta(days=statistics.median_low([(b - a).days for a, b in zip(trips, trips[1:])]))
    nxt = max(today, trips[-1] + each)
    return nxt, nxt + each


def trips_ahead(cfg, today=None):
    """(o dia da próxima compra, o da seguinte), em AAAA-MM-DD; None sem saber."""
    routine, today = cfg.get("cotidiano") if isinstance(cfg.get("cotidiano"), dict) else {}, _date_of(today or dates.today_br())
    days = [d for d in routine.get("mercado") or [] if d in WEEK_IDS]
    found = _by_week(days, today) if days else _by_pace(cfg, today)
    return tuple(d.strftime("%Y-%m-%d") for d in found) if found else None


def window(cfg, today=None):
    """Quantos dias à frente o Acabando olha."""
    today, ahead = today or dates.today_br(), trips_ahead(cfg, today)
    if not ahead or (_date_of(ahead[0]) - _date_of(today)).days > EVE:
        return DAYS
    return min(MOST_DAYS, max(DAYS, (_date_of(ahead[1]) - _date_of(today)).days))

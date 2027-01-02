"""Datas: agora, hoje e escrever o dia."""
import os
import re
import time
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from flyers import aggregators
from shared import usage_days


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def house_day(at=None):
    """O dia AAAA-MM-DD na casa de um instante em segundos (o de agora, sem ele). O fuso é o que o Home Assistant ou o site dá no TZ."""
    return usage_days.day_of(at)


def house_minute(ts):
    """Os minutos do dia na casa, no mesmo fuso do house_day."""
    there = time.localtime(ts) if os.environ.get("TZ") else time.gmtime(ts - 3 * 3600)
    return there.tm_hour * 60 + there.tm_min
def house_now():
    """O dia e a hora na casa, sem fuso: o horário das lojas é o do relógio dela."""
    return datetime.now() if os.environ.get("TZ") else datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=3)




def today_br():
    """O dia de hoje na casa."""
    return house_day()


def day_of(stored):
    """O dia na casa de um instante guardado em UTC; o texto que já é só um dia fica como está, e o que não é data dá ""."""
    at = _when(stored)
    day = str(stored or "")[:10] if at is None else house_day(at)
    return day if data_ok(day) else ""


def data_ok(v):
    """A data AAAA-MM-DD, se ela existe (2027-02-31, não), ou None."""
    return v if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) and _date_exists(v) else None


@lru_cache(maxsize=4096)
def _date_exists(v):
    try:
        return bool(datetime.strptime(v, "%Y-%m-%d"))
    except ValueError:
        return False


def _when(iso):
    """Um instante ISO 8601 (com fuso ou Z) em segundos; None se não for um."""
    try:
        d = datetime.fromisoformat(str(iso or "").replace("Z", "+00:00"))
        return d.timestamp() if d.tzinfo else None
    except ValueError:
        return None


def is_within(iso, days):
    """O instante é dos últimos dias; sem ele, não."""
    at = _when(iso)
    return at is not None and at >= datetime.now(timezone.utc).timestamp() - days * 86400


def _month_br():
    return today_br()[:7]
MONTHS = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6, "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}


def iso_date(txt):
    """"29/10/2026", "29/10/26" ou "29/10" (ano de hoje) → "2026-10-29"."""
    m = aggregators.BR_DATE.search(str(txt or ""))
    if not m:
        return None
    year = m.group(3)
    a = (int(year) + (2000 if len(year) == 2 else 0)) if year else int(today_br()[:4])
    try:
        return datetime(a, int(m.group(2)), int(m.group(1))).date().isoformat()
    except ValueError:
        return None


def watched_txt(p, before=", "):
    """«, visto em 21/12» do preço que não veio na última busca, e «, a casa pagou, em 03/01/2027» do que ela disse; "" no de agora."""
    if p.get("pago"):
        return f'{before}{"visto na oferta" if p.get("oferta") else "visto na prateleira" if p.get("prateleira") else "a casa pagou"}, em {br_date(p["pago"])}'
    return f'{before}visto em {br_date(p["visto"])[:5]}' if p.get("visto") else ""


def br_date(iso):
    return f"{iso[8:10]}/{iso[5:7]}/{iso[0:4]}"


def _when_search(of):
    """«da busca de 12/12/2026»: o dia dos preços da última busca ("" sem ele)."""
    d = day_of((of or {}).get("gerado_em"))
    return f"da busca de {br_date(d)}" if d else ""

"""Quanto já se usou de cada serviço de graça."""
import os
import re
import threading

from data import files as data_files
from helpers import dates
import settings

API_QUOTAS = os.path.join(settings.DATA, "cotas_api.json")
_QUOTAS_LOCK = threading.Lock()
MONTH_WINDOW = 28 * 86400  # segundos: o prazo de um mês, no menor


def read_quota(service):
    d = (data_files.read_json(API_QUOTAS, {}) or {}).get(service)
    if not isinstance(d, dict) or d.get("mes") != dates._month_br():
        return None
    return {k: v for k, v in d.items() if k != "mes"}


def count_quota(service, limit=None, remain=None, how_many_of=1):
    month = dates._month_br()
    with _QUOTAS_LOCK:
        everything = data_files.read_json(API_QUOTAS, {}) or {}
        current = everything.get(service) if isinstance(everything.get(service), dict) and everything[service].get("mes") == month else {"mes": month, "usadas": 0}
        if limit is not None and remain is not None:
            current.update({"limite": int(limit), "restam": max(0, int(remain)), "usadas": max(0, int(limit) - int(remain))})
        else:
            current["usadas"] = int(current.get("usadas") or 0) + how_many_of
            if limit:
                current["limite"] = int(limit)
                current["restam"] = max(0, int(limit) - current["usadas"])
            else:  # um limite de antes não vale para o plano de agora
                current.pop("limite", None)
                current.pop("restam", None)
        everything[service] = current
        data_files.write_json(API_QUOTAS, everything)
        return {k: v for k, v in current.items() if k != "mes"}


def brave_month_quota(headers):
    """(limite, restam) do mês, pelos cabeçalhos do Brave; (None, None) no plano sem limite de buscas por mês, que é o de hoje: o que acaba é o crédito, e
    ele não vem na resposta. Cada cabeçalho traz um número por prazo, e o X-RateLimit-Policy diz o prazo de cada um («50;w=1, 0;w=2592000»); 0 é sem limite.
    https://api-dashboard.search.brave.com/documentation/guides/rate-limiting"""
    limits, remaining = ([int(x) for x in re.findall(r"\d+", str(headers.get(name) or ""))] for name in ("X-RateLimit-Limit", "X-RateLimit-Remaining"))
    windows = [int(x) for x in re.findall(r"w=(\d+)", str(headers.get("X-RateLimit-Policy") or ""))] or [1, MONTH_WINDOW]
    month = next((i for i, seconds in enumerate(windows) if seconds >= MONTH_WINDOW), None)
    if month is None or month >= min(len(limits), len(remaining)) or not limits[month]:
        return None, None
    return limits[month], remaining[month]

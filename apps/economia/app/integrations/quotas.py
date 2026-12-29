"""Quanto já se usou de cada serviço de graça."""
import os
import re
import threading

from data import files as data_files
from helpers import dates
import settings

COTAS_API = os.path.join(settings.DATA, "cotas_api.json")
_COTAS_TRAVA = threading.Lock()
MONTH_WINDOW = 28 * 86400  # segundos: o prazo de um mês, no menor


def cota_ler(servico):
    d = (data_files.ler_json(COTAS_API, {}) or {}).get(servico)
    if not isinstance(d, dict) or d.get("mes") != dates._mes_br():
        return None
    return {k: v for k, v in d.items() if k != "mes"}


def cota_contar(servico, limite=None, restam=None, quantas=1):
    mes = dates._mes_br()
    with _COTAS_TRAVA:
        tudo = data_files.ler_json(COTAS_API, {}) or {}
        atual = tudo.get(servico) if isinstance(tudo.get(servico), dict) and tudo[servico].get("mes") == mes else {"mes": mes, "usadas": 0}
        if limite is not None and restam is not None:
            atual.update({"limite": int(limite), "restam": max(0, int(restam)), "usadas": max(0, int(limite) - int(restam))})
        else:
            atual["usadas"] = int(atual.get("usadas") or 0) + quantas
            if limite:
                atual["limite"] = int(limite)
                atual["restam"] = max(0, int(limite) - atual["usadas"])
            else:  # um limite de antes não vale para o plano de agora
                atual.pop("limite", None)
                atual.pop("restam", None)
        tudo[servico] = atual
        data_files.gravar_json(COTAS_API, tudo)
        return {k: v for k, v in atual.items() if k != "mes"}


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

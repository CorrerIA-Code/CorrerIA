"""Quanto já se usou de cada serviço de graça."""
import os
import re
import threading

from data import files as data_files
from helpers import dates
import settings

COTAS_API = os.path.join(settings.DATA, "cotas_api.json")
_COTAS_TRAVA = threading.Lock()


def cota_ler(servico):
    d = (data_files.ler_json(COTAS_API, {}) or {}).get(servico)
    if not isinstance(d, dict) or d.get("mes") != dates._mes_br():
        return None
    return {k: v for k, v in d.items() if k != "mes"}


def cota_contar(servico, limite=None, restam=None):
    mes = dates._mes_br()
    with _COTAS_TRAVA:
        tudo = data_files.ler_json(COTAS_API, {}) or {}
        atual = tudo.get(servico) if isinstance(tudo.get(servico), dict) and tudo[servico].get("mes") == mes else {"mes": mes, "usadas": 0}
        if limite is not None and restam is not None:
            atual.update({"limite": int(limite), "restam": max(0, int(restam)), "usadas": max(0, int(limite) - int(restam))})
        else:
            atual["usadas"] = int(atual.get("usadas") or 0) + 1
            if limite:
                atual["limite"] = int(limite)
                atual["restam"] = max(0, int(limite) - atual["usadas"])
        tudo[servico] = atual
        data_files.gravar_json(COTAS_API, tudo)
        return {k: v for k, v in atual.items() if k != "mes"}


def _brave_cota_cab(cab):
    """Lê X-RateLimit-Limit e X-RateLimit-Remaining do Brave (ex. '1, 2000' -> limite mensal 2000)."""
    def ultimo(v):
        partes = [int(x) for x in re.findall(r"\d+", str(v or ""))]
        return partes[-1] if partes else None
    lim, rem = ultimo(cab.get("X-RateLimit-Limit")), ultimo(cab.get("X-RateLimit-Remaining"))
    return (lim, rem) if lim and rem is not None and lim >= 10 else (2000, None)

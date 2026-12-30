"""O Limite por mês do GerencIA."""
import json
import re
import time
import urllib.request

from services import spending_limit
from data import config
from helpers import dates
from integrations import inventory, web
from services import restock

# ---------- O Limite por mês do GerencIA ----------
_LIMITS = {"t": 0.0, "d": None}  # a última resposta do GerencIA, por um minuto
LIM_EXCLUDED = "Sem resposta do GerencIA."


def _limits_from_there():
    """GET /api/integracao/limites do GerencIA, com a chave do integracao.json dele: {"ate", "limites"} ou {"aviso"}."""
    if _LIMITS["d"] and time.time() - _LIMITS["t"] < 60:
        return _LIMITS["d"]
    j = inventory._integration_of("gerencia") or {}
    if not j.get("limites"):
        return {"aviso": "Atualize o GerencIA (1.216.0 ou mais novo)."}
    for base in (j.get("url"), j.get("ip_url")):
        if not j.get("chave") or not re.match(r"https?://[^\s/]+", str(base or "")):
            continue
        req = urllib.request.Request(str(base).rstrip("/") + "/api/integracao/limites",
                                     headers={"Authorization": "Bearer " + str(j["chave"]), "X-App": "EconomIA", "Accept": "application/json"})
        try:
            with inventory._NO_PROXY.open(req, timeout=6) as r:
                d = json.loads(web._read_it(r, 200_000).decode("utf-8") or "null")
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and isinstance(d.get("ate"), str) and dates.data_ok(d["ate"]):
            _LIMITS.update(t=time.time(), d={"ate": d["ate"], "limites": spending_limit.clean(d)})
            return _LIMITS["d"]
    return {"aviso": LIM_EXCLUDED}


def grocery_limit(cfg=None):
    """O que a página e a ferramenta do Roteiro usam: {tem, ligado, aviso, categorias[, ate, nome, gasto, limite]}. Desligado, nada é
    pedido ao GerencIA."""
    cfg = cfg if cfg is not None else config.load_config()
    out = {"tem": inventory._integration_of("gerencia") is not None, "ligado": restock.restock_enabled(cfg, "limite"), "aviso": "", "categorias": []}
    if not out["ligado"]:
        return out
    if not out["tem"]:
        return dict(out, aviso="O GerencIA não está neste Home Assistant.")
    d = _limits_from_there()
    if d.get("aviso"):
        return dict(out, aviso=d["aviso"])
    x = spending_limit.chooses(d["limites"], cfg["repor"].get("limite_cat"))
    out.update(ate=d["ate"], categorias=[c["nome"] for c in d["limites"]])
    if not d["limites"]:
        out["aviso"] = "Ponha o Limite por mês na categoria, no GerencIA: Mais › Caixa › Categorias."
    elif not x:
        out["aviso"] = "Escolha a categoria do mercado."
    return dict(out, **(x or {}))

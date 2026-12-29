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
_LIMITES = {"t": 0.0, "d": None}  # a última resposta do GerencIA, por um minuto
LIM_FORA = "Sem resposta do GerencIA."


def _limites_de_la():
    """GET /api/integracao/limites do GerencIA, com a chave do integracao.json dele: {"ate", "limites"} ou {"aviso"}."""
    if _LIMITES["d"] and time.time() - _LIMITES["t"] < 60:
        return _LIMITES["d"]
    j = inventory._integracao_de("gerencia") or {}
    if not j.get("limites"):
        return {"aviso": "Atualize o GerencIA (1.216.0 ou mais novo)."}
    for base in (j.get("url"), j.get("ip_url")):
        if not j.get("chave") or not re.match(r"https?://[^\s/]+", str(base or "")):
            continue
        req = urllib.request.Request(str(base).rstrip("/") + "/api/integracao/limites",
                                     headers={"Authorization": "Bearer " + str(j["chave"]), "X-App": "EconomIA", "Accept": "application/json"})
        try:
            with inventory._SEM_PROXY.open(req, timeout=6) as r:
                d = json.loads(web._le(r, 200_000).decode("utf-8") or "null")
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and isinstance(d.get("ate"), str) and dates.data_ok(d["ate"]):
            _LIMITES.update(t=time.time(), d={"ate": d["ate"], "limites": spending_limit.limpa(d)})
            return _LIMITES["d"]
    return {"aviso": LIM_FORA}


def limite_mercado(cfg=None):
    """O que a página e a ferramenta do Roteiro usam: {tem, ligado, aviso, categorias[, ate, nome, gasto, limite]}. Desligado, nada é
    pedido ao GerencIA."""
    cfg = cfg if cfg is not None else config.ler_config()
    out = {"tem": inventory._integracao_de("gerencia") is not None, "ligado": restock.repor_ligado(cfg, "limite"), "aviso": "", "categorias": []}
    if not out["ligado"]:
        return out
    if not out["tem"]:
        return dict(out, aviso="O GerencIA não está neste Home Assistant.")
    d = _limites_de_la()
    if d.get("aviso"):
        return dict(out, aviso=d["aviso"])
    x = spending_limit.escolhe(d["limites"], cfg["repor"].get("limite_cat"))
    out.update(ate=d["ate"], categorias=[c["nome"] for c in d["limites"]])
    if not d["limites"]:
        out["aviso"] = "Ponha o Limite por mês na categoria, no GerencIA: Mais › Caixa › Categorias."
    elif not x:
        out["aviso"] = "Escolha a categoria do mercado."
    return dict(out, **(x or {}))

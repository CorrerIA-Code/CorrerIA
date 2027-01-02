"""O Limite por mês do GerencIA."""
import json
import time

from services import spending_limit
from data import config
from helpers import dates
from integrations import inventory
from services import restock

# ---------- O Limite por mês do GerencIA ----------
_LIMITS = {"t": 0.0, "d": None}  # a última resposta do GerencIA, por um minuto
LIM_EXCLUDED = "Sem resposta do GerencIA."


def _dated(get, route):
    d = json.loads(get(route).decode("utf-8") or "null")
    if not isinstance(d, dict) or not isinstance(d.get("ate"), str) or not dates.data_ok(d["ate"]):
        raise ValueError("sem o dia")
    return d


def _limits_from_there():
    """GET /api/integracao/limites do GerencIA, com a chave do integracao.json dele: {"ate", "limites"} ou {"aviso"}."""
    if _LIMITS["d"] and time.time() - _LIMITS["t"] < 60:
        return _LIMITS["d"]
    if not (inventory._integration_of("gerencia") or {}).get("limites"):
        return {"aviso": "Atualize o GerencIA (1.216.0 ou mais novo)."}
    code, d, _ = inventory.ask_module("gerencia", "limites", read=_dated)
    if code != 200:
        return {"aviso": LIM_EXCLUDED}
    _LIMITS.update(t=time.time(), d={"ate": d["ate"], "limites": spending_limit.clean(d)})
    return _LIMITS["d"]


def grocery_limit(cfg=None):
    """O que a página e a ferramenta do Roteiro usam: {tem, ligado, aviso, categorias[, ate, nome, gasto, limite]}. Desligado, nada é
    pedido ao GerencIA."""
    cfg = cfg if cfg is not None else config.load_config()
    out = {"tem": inventory._integration_of("gerencia") is not None, "ligado": restock.restock_enabled(cfg, "limite"), "aviso": "", "categorias": []}
    if not out["ligado"]:
        return out
    if not out["tem"]:
        return dict(out, aviso="O GerencIA não está nesta casa.")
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

"""O que já tem em casa."""
import json
import re
import time
import urllib.request
from datetime import datetime, timedelta

from services import emcasa
from data import config
from helpers import dates
from integrations import inventory, web
from services import restock

# ---------- Os itens do InventarIA na lista de compras ----------
_CASA = {"t": 0.0, "d": None, "falhou": 0.0}  # a última resposta do InventarIA: vale 5 minutos e, com ele fora do ar, até ele voltar


def _casa_de_la():
    """GET /api/integracao/itens e /comodos do InventarIA: {"itens": [{nome, onde, q?}], "aviso"}. A quantidade vem desde o 1.231.0."""
    if _CASA["d"] and time.time() - _CASA["t"] < 300:
        return dict(_CASA["d"], aviso="")
    if time.time() - _CASA["falhou"] < 30:
        return dict(_CASA["d"] or {"itens": []}, aviso=inventory.INV_FORA)
    j = inventory._integracao_de("inventario") or {}
    for base in (j.get("url"), j.get("ip_url")):
        if not j.get("chave") or not re.match(r"https?://[^\s/]+", str(base or "")):
            continue
        lidos = {}
        try:
            for rota in ("comodos", "itens"):
                req = urllib.request.Request(str(base).rstrip("/") + "/api/integracao/" + rota,
                                             headers={"Authorization": "Bearer " + str(j["chave"]), "X-App": "EconomIA", "Accept": "application/json"})
                with inventory._SEM_PROXY.open(req, timeout=6) as r:
                    d = json.loads(web._le(r, 2_000_000).decode("utf-8") or "null")
                lidos[rota] = [x for x in d[rota] if isinstance(x, dict)] if isinstance(d, dict) and isinstance(d.get(rota), list) else None
        except (OSError, ValueError):
            continue
        if lidos["itens"] is None:
            continue
        nome = lambda x: " ".join(str(x.get("nome") or "").split())[:120]  # noqa: E731
        comodo = {str(c.get("id")): nome(c)[:60] for c in lidos["comodos"] or []}
        itens = [{"nome": nome(x), "onde": comodo.get(str(x.get("comodo")), ""),
                  **({"q": x["quantidade"]} if type(x.get("quantidade")) is int and 0 < x["quantidade"] <= 9999 else {})} for x in lidos["itens"][:2000] if nome(x)]
        _CASA.update(t=time.time(), d={"itens": itens}, falhou=0.0)
        return {"itens": itens, "aviso": ""}
    _CASA["falhou"] = time.time()
    return dict(_CASA["d"] or {"itens": []}, aviso=inventory.INV_FORA)


def em_casa(nomes=(), cfg=None):
    """O que a página, a foto e as ferramentas usam: {tem, ligado, aviso, total, itens: {nome: {txt, quais}}}. Desligado, nada é pedido
    ao InventarIA."""
    cfg = cfg if cfg is not None else config.ler_config()
    out = {"tem": inventory._integracao_de("inventario") is not None, "ligado": restock.repor_ligado(cfg, "casa"), "aviso": "", "total": 0, "itens": {}}
    if not out["ligado"]:
        return out
    if not out["tem"]:
        return dict(out, aviso="O InventarIA não está neste Home Assistant.")
    d = _casa_de_la()
    ate = (datetime.strptime(dates.hoje_br(), "%Y-%m-%d") + timedelta(days=emcasa.FOLGA + 1)).date().isoformat()
    cons = restock._consumiveis_guardados()
    for n in nomes:
        x = emcasa.acha(n, d["itens"], cons, ate)
        if x:
            out["itens"][n] = x
    return dict(out, aviso=d["aviso"], total=len(d["itens"]))


def em_casa_txt(x):
    """O que a casa já tem, para as ferramentas: «a casa já tem 2, no Escritório (Fita crepe Lume)»."""
    return "a casa já tem" + re.sub(r"^Tem(?: em casa)?", "", x["txt"]) + (f" ({x['quais']})" if x["quais"] else "")


def _aviso_em_casa(produto, cfg):
    x = em_casa([produto], cfg)["itens"].get(produto)
    return f" Avise a pessoa: {em_casa_txt(x)}." if x else ""

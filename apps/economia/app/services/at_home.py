"""O que já tem em casa."""
import json
import re
import time
import urllib.request
from datetime import datetime, timedelta

from services import at_home_rules
from data import config
from helpers import dates
from integrations import inventory, web
from services import restock

# ---------- Os itens do InventarIA na lista de compras ----------
_HOME = {"t": 0.0, "d": None, "falhou": 0.0}  # a última resposta do InventarIA: vale 5 minutos e, com ele fora do ar, até ele voltar


def _home_over_there():
    """GET /api/integracao/itens e /comodos do InventarIA: {"itens": [{nome, onde, q?}], "aviso"}."""
    if _HOME["d"] and time.time() - _HOME["t"] < 300:
        return dict(_HOME["d"], aviso="")
    if time.time() - _HOME["falhou"] < 30:
        return dict(_HOME["d"] or {"itens": []}, aviso=inventory.INV_OUTSIDE)
    j = inventory._integration_of("inventario") or {}
    for base in (j.get("url"), j.get("ip_url")):
        if not j.get("chave") or not re.match(r"https?://[^\s/]+", str(base or "")):
            continue
        read_set = {}
        try:
            for route in ("comodos", "itens"):
                req = urllib.request.Request(str(base).rstrip("/") + "/api/integracao/" + route,
                                             headers={"Authorization": "Bearer " + str(j["chave"]), "X-App": "EconomIA", "Accept": "application/json"})
                with inventory._NO_PROXY.open(req, timeout=6) as r:
                    d = json.loads(web._read_it(r, 2_000_000).decode("utf-8") or "null")
                read_set[route] = [x for x in d[route] if isinstance(x, dict)] if isinstance(d, dict) and isinstance(d.get(route), list) else None
        except (OSError, ValueError):
            continue
        if read_set["itens"] is None:
            continue
        name = lambda x: " ".join(str(x.get("nome") or "").split())[:120]  # noqa: E731
        room = {str(c.get("id")): name(c)[:60] for c in read_set["comodos"] or []}
        items = [{"nome": name(x), "onde": room.get(str(x.get("comodo")), ""),
                  **({"q": x["quantidade"]} if type(x.get("quantidade")) is int and 0 < x["quantidade"] <= 9999 else {})} for x in read_set["itens"][:2000] if name(x)]
        _HOME.update(t=time.time(), d={"itens": items}, falhou=0.0)
        return {"itens": items, "aviso": ""}
    _HOME["falhou"] = time.time()
    return dict(_HOME["d"] or {"itens": []}, aviso=inventory.INV_OUTSIDE)


def at_home(names=(), cfg=None):
    """O que a página, a foto e as ferramentas usam: {tem, ligado, aviso, total, itens: {nome: {txt, quais}}}. Desligado, nada é pedido
    ao InventarIA."""
    cfg = cfg if cfg is not None else config.load_config()
    out = {"tem": inventory._integration_of("inventario") is not None, "ligado": restock.restock_enabled(cfg, "casa"), "aviso": "", "total": 0, "itens": {}}
    if not out["ligado"]:
        return out
    if not out["tem"]:
        return dict(out, aviso="O InventarIA não está neste Home Assistant.")
    d = _home_over_there()
    until = (datetime.strptime(dates.today_br(), "%Y-%m-%d") + timedelta(days=at_home_rules.SLACK + 1)).date().isoformat()
    cons = restock._stored_consumables()
    for n in names:
        x = at_home_rules.finds(n, d["itens"], cons, until)
        if x:
            out["itens"][n] = x
    return dict(out, aviso=d["aviso"], total=len(d["itens"]))


def at_home_txt(x):
    """O que a casa já tem, para as ferramentas: «a casa já tem 2, no Escritório (Fita crepe Lume)»."""
    return "a casa já tem" + re.sub(r"^Tem(?: em casa)?", "", x["txt"]) + (f" ({x['quais']})" if x["quais"] else "")


def _home_notice(product, cfg):
    x = at_home([product], cfg)["itens"].get(product)
    return f" Avise a pessoa: {at_home_txt(x)}." if x else ""

"""O que já tem em casa."""
import re
import time
from datetime import datetime, timedelta

from services import at_home_rules
from data import config
from helpers import dates
from integrations import inventory
from services import restock
from shared.text_sizes import NAME

# ---------- Os itens do InventarIA na lista de compras ----------
_HOME = {"t": 0.0, "d": None, "falhou": 0.0}  # a última resposta do InventarIA: vale 5 minutos e, com ele fora do ar, até ele voltar


def _rooms_and_items(get, _):
    read_set = {}
    for what in ("comodos", "itens"):
        d = inventory.read_parts(get, what)
        read_set[what] = [x for x in d[what] if isinstance(x, dict)] if isinstance(d, dict) and isinstance(d.get(what), list) else None
    if read_set["itens"] is None:
        raise ValueError("sem os itens")
    return read_set


def _home_over_there():
    """GET /api/integracao/itens e /comodos do InventarIA: {"itens": [{nome, onde, q?}], "aviso"}."""
    if _HOME["d"] and time.time() - _HOME["t"] < 300:
        return dict(_HOME["d"], aviso="")
    if time.time() - _HOME["falhou"] < 30:
        return dict(_HOME["d"] or {"itens": []}, aviso=inventory.INV_OUTSIDE)
    code, read_set, _ = inventory.ask_module("inventario", "", limit=8_000_000, read=_rooms_and_items)
    if code != 200:
        _HOME["falhou"] = time.time()
        return dict(_HOME["d"] or {"itens": []}, aviso=inventory.INV_OUTSIDE)
    name = lambda x: " ".join(str(x.get("nome") or "").split())[:NAME]  # noqa: E731
    room = {str(c.get("id")): name(c)[:60] for c in read_set["comodos"] or []}
    items = [{"nome": name(x), "onde": room.get(str(x.get("comodo")), ""),
              **({"q": x["quantidade"]} if type(x.get("quantidade")) is int and 0 < x["quantidade"] <= 9999 else {})} for x in read_set["itens"] if name(x)]
    _HOME.update(t=time.time(), d={"itens": items}, falhou=0.0)
    return {"itens": items, "aviso": ""}


def at_home(names=(), cfg=None):
    """O que a página, a foto e as ferramentas usam: {tem, ligado, aviso, total, itens: {nome: {txt, quais}}}. Desligado, nada é pedido
    ao InventarIA."""
    cfg = cfg if cfg is not None else config.load_config()
    out = {"tem": inventory._integration_of("inventario") is not None, "ligado": restock.restock_enabled(cfg, "casa"), "aviso": "", "total": 0, "itens": {}}
    if not out["ligado"]:
        return out
    if not out["tem"]:
        return dict(out, aviso="O InventarIA não está nesta casa.")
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

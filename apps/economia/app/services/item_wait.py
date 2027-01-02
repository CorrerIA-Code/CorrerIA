"""O item que está na lista e não é para comprar agora: o pedido que espera um sim, o que só entra num certo dia, o sem pressa e o que já está em casa. Uma regra só, para o Roteiro, o
Mandar a lista, os sensores e a IA. A tela faz a mesma no web/helpers/item-wait.js.

Os campos do item: pedido {por, em}; a_partir «AAAA-MM-DD», ou «MM», todo ano naquele mês; calma; falta «AAAA-MM-DD», o dia em que alguém disse Acabou."""
import re

from data import config
from helpers import dates, text_economia as text
from services import next_trip, restock, running_out

ASKED, LATER, CALM, HOME = "pedido", "depois", "calma", "casa"
NAMES = {ASKED: "Pedidos", LATER: "Para mais tarde", CALM: "Sem pressa", HOME: "Em casa"}
MONTH = re.compile(r"0[1-9]|1[0-2]")


def starts_on(item, today):
    """O dia em que o item entra na lista: o escolhido ou, para o de todo ano, o primeiro do mês dele. "" sem um."""
    when = str(item.get("a_partir") or "")
    if MONTH.fullmatch(when):
        if when == today[5:7]:
            return f"{today[:7]}-01"
        return f"{int(today[:4]) + (when < today[5:7])}-{when}-01"
    return when if dates.data_ok(when) else ""


def _bought(cfg, item):
    """A última compra que ainda vale: nada depois dela disse que falta. "" sem uma."""
    days = [c for c in item.get("compras") or [] if dates.data_ok(c)]
    last = max(days, default="")
    if not last or str(item.get("falta") or "") >= last or dates.day_of(item.get("desde") or "") > last:
        return ""
    return last


def is_home(cfg, item, today, entries=None, consumables=None, window=None):
    """Foi comprado e não está para acabar: volta à lista sozinho quando o ritmo ou a Reposição disser. Sem ritmo nenhum, espera alguém dizer que acabou."""
    last = _bought(cfg, item)
    if not last:
        return False
    if MONTH.fullmatch(str(item.get("a_partir") or "")):  # o de todo ano: o do ano passado já acabou
        return last[:7] == today[:7]
    return last >= today or not running_out.is_ending(running_out.item_end(cfg, item, entries, consumables), today, next_trip.window(cfg, today) if window is None else window)


def why_waits(cfg, item, today=None, entries=None, consumables=None, window=None):
    """Por que o item espera: pedido, depois, calma ou casa; "" quando é para comprar."""
    if not isinstance(item, dict):
        return ""
    today = today or dates.today_br()
    if isinstance(item.get("pedido"), dict):
        return ASKED
    if starts_on(item, today) > today:
        return LATER
    if item.get("calma") is True:
        return CALM
    return HOME if is_home(cfg, item, today, entries, consumables, window) else ""


def all_waiting(cfg):
    """{nome sem acento: por que espera}, do que está na lista e não é para comprar agora."""
    today, entries, consumables = dates.today_br(), restock.restock_items(cfg), running_out.consumables_read(cfg)
    done = {l.get("id"): restock._bought_from(l) for l in cfg.get("listas") or [] if isinstance(l, dict)} if restock.enabled_lists(cfg) else {}
    found, window = {}, next_trip.window(cfg, today)
    for item in cfg.get("lista") or []:
        name = text.norm(config.name_of_item(item))
        if name:
            found[name] = why_waits(cfg, item, today, entries, consumables, window) or (HOME if _marked(item, name, done) else "")
    return {name: reason for name, reason in found.items() if reason}


def _marked(item, name, done):
    """Marcado como comprado em todas as listas prontas dele por uma versão antiga, sem o dia da compra."""
    lists = (item.get("listas") or []) if isinstance(item, dict) else []
    return bool(lists) and not item.get("compras") and not item.get("falta") and all(name in done.get(l, ()) for l in lists)


def clears_wait(item):
    """A compra resolve a espera: devolve o que tirou, para o Desfazer. O de todo ano continua sendo de todo ano."""
    gone = {k: item.pop(k) for k in ("pedido", "calma", "falta") if k in item}
    if dates.data_ok(item.get("a_partir")):
        gone["a_partir"] = item.pop("a_partir")
    return gone


def wants_now(item, today=None):
    """Alguém disse Acabou, Pôr ou Quero agora: o item é para comprar já. Devolve se mudou algo."""
    today, changed = today or dates.today_br(), False
    for field in ("pedido", "a_partir", "calma"):
        changed = item.pop(field, None) is not None or changed
    if item.get("falta") != today and (changed is False or item.get("compras")):
        item["falta"], changed = today, True
    return changed

"""O que está acabando: uma conta só, para todas as telas, os sensores e a IA. Olha a Reposição, o InventarIA e, sem nada escrito neles, o ritmo das compras.
Entre os dois primeiros, vale o que acaba antes. A tela faz a mesma no web/helpers/running-out.js."""
from datetime import datetime, timedelta

from data import config
from helpers import dates, text_economia as text
from integrations import inventory, purchases
from services import days_away, dog_food, item_record, next_trip, restock


def consumables_read(cfg):
    """Os consumíveis do InventarIA da última leitura, sem esperar por ele; [] com a chave desligada."""
    return (inventory._inv_read() or {}).get("itens") or [] if restock.restock_enabled(cfg, "inventario") else []


def _days(start, end):
    return (datetime.strptime(end, "%Y-%m-%d") - datetime.strptime(start, "%Y-%m-%d")).days


def _of_pace(item):
    rhythm = item_record.pace(item)
    last = max(c for c in item["compras"] if dates.data_ok(c)) if rhythm else None
    return {"quando": rhythm["volta"], "desde": last, "de": "ritmo"} if rhythm else None


def _of_first_bag(cfg, item):
    """O primeiro saco de ração, antes de haver um ritmo: dura pelo que comem os cachorros da casa."""
    bought = [c for c in item.get("compras") or [] if dates.data_ok(c)]
    until = dog_food.first_bag_end(cfg, item, bought[0], item_record.taken(item, bought[0])) if len(set(bought)) == 1 else None
    return {"quando": until, "desde": bought[0], "de": "ritmo"} if until else None


def of_restock(entry):
    """O adiado pelo Já tenho fica quieto até o dia: sem o prazo de antes."""
    waits = restock.postponed(entry)
    return {"quando": restock.restock_next(entry), "desde": restock.restock_since(entry), "de": "reposicao", "rep": entry.get("id"), **({"adiado": True} if waits else {})}


def _of_consumable(consumable):
    until = str(consumable.get("dura_ate") or "")
    return {"quando": until, "desde": None, "de": "inventario"} if dates.data_ok(until) else None


def item_end(cfg, item, entries=None, consumables=None):
    """Quando acaba um item da lista: {"quando", "desde", "de"}, ou None sem saber. desde: de quando conta."""
    days_away.remember_away(cfg)
    name = config.name_of_item(item)
    entry = purchases._restock_from_name(cfg, restock.restock_items(cfg) if entries is None else entries, name)
    if entry and restock.postponed(entry):
        return of_restock(entry)
    consumable = purchases.consumable_of(name, consumables_read(cfg) if consumables is None else consumables)
    written = [end for end in (entry and of_restock(entry), consumable and _of_consumable(consumable)) if end]
    return min(written, key=lambda end: end["quando"]) if written else (_of_pace(item) or _of_first_bag(cfg, item)) if isinstance(item, dict) else None


def days_left(cfg, item, entries=None, consumables=None):
    """Quantos dias faltam para um item da lista acabar; None sem saber."""
    end = item_end(cfg, item, entries, consumables)
    return _days(dates.today_br(), end["quando"]) if end else None


def is_ending(end, today, window=None):
    """Acabou, acaba hoje ou nos próximos dias do prazo (o do next_trip.window, da casa). Nunca antes de um dia da contagem: o que dura 5 dias não está acabando no dia da compra."""
    window = next_trip.DAYS if window is None else window
    if end and end.get("adiado"):
        window = 0
    elif end and end["desde"]:
        window = min(window, _days(end["desde"], end["quando"]) - 1)
    return bool(end) and end["quando"] <= (datetime.strptime(today, "%Y-%m-%d") + timedelta(days=window)).date().isoformat()


def running_out(cfg, consumables=None, today=None):
    """Tudo o que está acabando, o mais atrasado primeiro e cada coisa uma vez: [{"nome", "quando", "de", "rep"?}]. Vem a Reposição, o InventarIA e, do
    ritmo, os itens da lista. Com a casa fora, nada: espera a volta."""
    today = today or dates.today_br()
    if days_away.away_now(cfg, today):
        return []
    consumables = consumables_read(cfg) if consumables is None else consumables
    entries, window = restock.restock_items(cfg), next_trip.window(cfg, today)
    turn = [(r["nome"], end) for r in entries if is_ending(end := of_restock(r), today, window)]
    endings = {name for name, _ in turn}
    answered = [r for r in entries if r["nome"] in endings or restock.postponed(r)]
    seen = {text.norm(r["nome"]) for r in answered} | restock._turn_names(answered)
    for consumable in restock.running_out_consumables(cfg, consumables):
        if text.norm(consumable["nome"]) not in seen:
            seen.add(text.norm(consumable["nome"]))
            turn.append((consumable["nome"], _of_consumable(consumable)))
    for item in cfg.get("lista") or []:
        name = config.name_of_item(item)
        if not name or text.norm(name) in seen:
            continue
        end = item_end(cfg, item, entries, consumables)
        if end and end["de"] == "ritmo" and is_ending(end, today, window):
            seen.add(text.norm(name))
            turn.append((name, end))
    return sorted(({"nome": n, **{k: v for k, v in end.items() if k not in ("desde", "adiado") and v}} for n, end in turn), key=lambda x: (x["quando"], text.norm(x["nome"])))

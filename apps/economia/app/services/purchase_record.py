"""Anotar que um item foi comprado, e desfazer: uma função para cada, usadas pela IA, pela nota fiscal e pela lista do Home Assistant. A tela faz o
mesmo no purchaseToday."""
import os
import secrets
import threading

from data import config, files as data_files
from helpers import dates, text_economia as text
from integrations import inventory, purchases
from services import item_record, item_wait, restock, restock_rhythm, spending
import settings

# O que cada compra de hoje mudou, para o Desfazer: {nome sem acento: o `done` do buy}. Num arquivo, para valer também depois de o módulo reiniciar
DONE_FILE = os.path.join(settings.DATA, "compras_de_hoje.json")
_done_lock = threading.Lock()
MAX_RESTOCK = 200


def remember(done):
    with _done_lock:
        kept = _kept_today()
        before = kept.get(text.norm(done["produto"]))
        if before:  # a segunda anotação do dia (o preço que chegou depois) não esquece o que a primeira mudou
            done = {**before, "pagos": [*(before.get("pagos") or []), *(done.get("pagos") or [])]}
        kept[text.norm(done["produto"])] = done
        data_files.write_json(DONE_FILE, kept)


def _kept_today():
    kept = data_files.read_json(DONE_FILE, {}) or {}
    return {k: v for k, v in kept.items() if isinstance(v, dict) and v.get("dia") == dates.today_br()} if isinstance(kept, dict) else {}


def done_today():
    with _done_lock:
        return list(_kept_today().values())


def forget(name):
    """O que a compra de hoje deste item mudou, e deixa de lembrar; None sem ela."""
    with _done_lock:
        kept = _kept_today()
        done = kept.pop(text.norm(name), None)
        if done:
            data_files.write_json(DONE_FILE, kept)
        return done


def buy(cfg, i, day, *, count=None, size=None, every=None, cons=()):
    """Anota no item i da lista a compra do dia e devolve o que mudou (o undo recebe isso): {produto, dia, nova, listas, rep, antes, nasceu, con, dura_ate}.

    count e size: quantos vieram e quantas vezes o tamanho de sempre (sem eles, a quantidade e o tamanho escolhidos no item). every: (cada, unidade) da
    Reposição, quando a pessoa disse quanto dura. cons: os consumíveis do InventarIA. Uma compra de antes da última só guarda o dia: não marca a lista de
    agora, não recomeça a Reposição nem avisa o InventarIA."""
    items = cfg["lista"]
    if not isinstance(items[i], dict):
        items[i] = {"produto": config.name_of_item(items[i]), "compras": []}
    item, name = items[i], config.name_of_item(items[i])
    bought = item.setdefault("compras", [])
    done = {"produto": name, "dia": day, "nova": day not in bought, "listas": []}
    latest = not any(dates.data_ok(c) and c > day for c in bought)
    if done["nova"]:
        bought.append(day)
        bought.sort()
        usual_count, usual_size = item_record.usual_take(item)
        item_record.note_taken(item, day, count or usual_count, size or usual_size)
        if item.get("origem") == "auto":  # o «entrou sozinho» era desta vez
            item.pop("origem")
    if latest:
        done["listas"] = _mark_lists(cfg, item)
        waited = item_wait.clears_wait(item)
        if waited:
            done["esperava"] = waited
    if done["nova"] or every:
        _restart(cfg, item, day, done, latest, every, cons)
    return done


def _mark_lists(cfg, item):
    """Marca o item como comprado nas listas prontas dele. Devolve as que não estavam marcadas."""
    if not restock.enabled_lists(cfg):
        return []
    key, marked = text.norm(config.name_of_item(item)), []
    for ready in cfg.get("listas") or []:
        if isinstance(ready, dict) and ready.get("id") in (item.get("listas") or []) and key not in restock._bought_from(ready):
            ready["comprados"] = [x for x in ready.get("comprados") or [] if isinstance(x, str)] + [key]
            marked.append(ready["id"])
    return marked


def _restart(cfg, item, day, done, latest, every, cons):
    """A Reposição do item (a dele ou a parecida) volta a contar do dia da compra, pelo que ela trouxe; com `every`, nasce ou muda o intervalo."""
    name, items = done["produto"], restock.restock_items(cfg)
    consumable = purchases.consumable_of(name, cons) if cons and latest and day == dates.today_br() else None
    if consumable:
        done.update(con=consumable["nome"], dura_ate=consumable.get("dura_ate") or "")
    entry = purchases._restock_from_name(cfg, items, name)
    if not entry and every and len(items) < MAX_RESTOCK:
        entry = {"id": "r" + secrets.token_hex(4), "nome": consumable["nome"] if consumable else name, "cada": every[0], "unidade": every[1], "desde": day, "ritmo": True,
                 **({"origem": "inventario"} if consumable else {})}
        items.append(entry)
        done["nasceu"] = True
    if not entry or not (every or latest and entry["desde"] <= day):
        return
    entry["id"] = entry.get("id") or "r" + secrets.token_hex(4)
    interval = ("cada", "unidade", "medido") if every or entry.get("ritmo") else ()
    done.update(rep=entry["id"], antes={k: entry.get(k) for k in ("desde", "vezes", "adiado", *interval)})
    if every:
        entry["cada"], entry["unidade"] = every
        entry.pop("medido", None)
    if latest and entry["desde"] <= day:
        restock.restart(entry, day, item_record.taken(item, day))
    if not every:
        restock_rhythm.settle(cfg, entry)
    cfg["reposicao"] = items


def undo(cfg, done, siblings=()):
    """O contrário do buy: a compra sai, o item volta a faltar nas listas que ele marcou e a Reposição conta de antes. O que mudou depois fica. siblings: as
    outras compras do mesmo dia: o Leite integral e o desnatado, com um Leite só na Reposição, e ela segue contando do outro. Devolve se algo mudou."""
    key, changed = text.norm(done["produto"]), False
    for ready in cfg.get("listas") or []:
        if isinstance(ready, dict) and ready.get("id") in (done.get("listas") or []) and key in restock._bought_from(ready):
            ready["comprados"] = [x for x in ready["comprados"] if text.norm(x) != key]
            changed = True
    for item in cfg.get("lista") or []:
        if done.get("nova") and isinstance(item, dict) and text.norm(config.name_of_item(item)) == key and done["dia"] in (item.get("compras") or []):
            item["compras"] = [c for c in item["compras"] if c != done["dia"]]
            item_record.note_taken(item, done["dia"])
            item.update(done.get("esperava") or {})
            changed = True
    _pass_to_sibling(done, siblings)
    return _undo_restock(cfg, done) or changed


def _pass_to_sibling(done, siblings):
    for field, before in (("rep", "antes"), ("con", "dura_ate")):
        other = next((x for x in siblings if x is not done and done.get(field) and x.get(field) == done[field]), None)
        if other:
            if field == "rep":
                other["antes"] = min(other["antes"], done["antes"], key=lambda x: x["desde"])
                other["nasceu"] = bool(other.get("nasceu") or done.get("nasceu"))
            else:
                other[before] = min(other[before], done[before])
            done[field] = None


def _undo_restock(cfg, done):
    entry = next((r for r in restock.restock_items(cfg) if done.get("rep") and r.get("id") == done["rep"]), None)
    if not entry:
        return False
    if done.get("nasceu"):
        cfg["reposicao"] = [r for r in cfg["reposicao"] if r is not entry]
        return True
    still_counting = entry["desde"] == done["dia"]
    back = {k: v for k, v in done["antes"].items() if still_counting or k in ("cada", "unidade", "medido")}
    for field, value in back.items():
        if value is None:
            entry.pop(field, None)
        else:
            entry[field] = value
    return bool(back)


def undo_paid(done):
    """Tira o preço que foi dito junto com a compra, do gasto do mês e dos preços pagos."""
    for paid in done.get("pagos") or []:
        spending.take_back(paid)


def tell_inventory(done, days=None):
    """Avisa o InventarIA da compra do consumível. Fora da cfg_lock: ele leva até 6 s por endereço."""
    return inventory.inventaria_comprado(done["con"], days) if done.get("con") else {}

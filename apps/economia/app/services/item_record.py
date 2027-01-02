"""O registro de um item: os campos que vão e voltam do histórico, o que cada compra levou e o ritmo delas."""
from datetime import datetime, timedelta

from data import config
from helpers import dates, text_economia as text
from services import days_away

# O que o item leva para o histórico e traz de volta, além do nome e das compras. O `levou` diz quantos vieram em cada compra
KEPT_FIELDS = ("prateleira", "ean", "foto", "similares", "setor", "qtd", "escolha", "levou", "quanto", "recado", "recusados", "desconto", "faixas", "trocas_nao", "congela", "estragou")
MAX_TIMES = 999


def taken(item, day):
    """Quantas vezes o de sempre a compra deste dia levou: {"n": 3} são 3; {"n": 1, "x": 5}, um pacote 5 vezes maior. A compra de antes de isto ser
    guardado vale 1."""
    kept = (item.get("levou") or {}) if isinstance(item, dict) else {}
    purchase = kept.get(day) if isinstance(kept, dict) else None
    times = 1.0
    for field in ("n", "x") if isinstance(purchase, dict) else ():
        value = purchase.get(field, 1)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 < value <= MAX_TIMES:
            times *= value
    return min(times, MAX_TIMES)


def note_taken(item, day, count=1, size=1):
    """Guarda quantos vieram na compra do dia e quantas vezes o tamanho de sempre tem cada um. O comum (1 do de sempre) não ocupa lugar."""
    purchase = {k: round(v, 3) for k, v in (("n", count), ("x", size)) if v and v != 1 and 0 < v <= MAX_TIMES}
    kept = {d: v for d, v in (item.get("levou") or {}).items() if d != day}
    if purchase:
        kept[day] = purchase
    if kept:
        item["levou"] = kept
    else:
        item.pop("levou", None)


def usual_take(item):
    """(quantos, quantas vezes o tamanho) da compra de agora: a quantidade do item ou, com uma embalagem ou um similar escolhidos, um dele, como na conta
    da compra (o shopping_account)."""
    chosen = item.get("escolha") if isinstance(item, dict) else None
    size = 1
    if isinstance(chosen, dict) and not chosen.get("sim"):
        picked, usual = chosen.get("q"), chosen.get("q_base")
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 for v in (picked, usual)):
            size = picked / usual
    picked_one = isinstance(chosen, dict) and bool(chosen.get("q") or chosen.get("sim"))
    return 1 if picked_one else config.item_qty(item), size


def half_up(value):
    """Arredonda a metade para cima, como a tela (Math.round): 10,5 dias são 11 nos dois lugares."""
    return int(value + 0.5)


def average_gap(days):
    """De quantos em quantos dias, em média, são as compras destes dias, sem contar os dias fora (AAAA-MM-DD, em ordem e sem repetir); None com menos de dois."""
    if len(days) < 2:
        return None
    return max(len(days) - 1, days_away.lived(days[0], days[-1])) / (len(days) - 1)


def pace(item):
    """{"media": de quantos em quantos dias, "volta": quando a última compra deve acabar}, ou None com menos de duas compras. Cada compra dura pelo que
    levou: a de 3 dura 3 vezes a de 1. Igual ao pace da tela."""
    days = sorted({c for c in (item.get("compras") or []) if dates.data_ok(c)}) if isinstance(item, dict) else []
    gap = average_gap(days)
    if gap is None:
        return None
    each = gap * (len(days) - 1) / sum(taken(item, d) for d in days[:-1])
    lasts = max(1, half_up(each * taken(item, days[-1])))
    end = (datetime.strptime(days[-1], "%Y-%m-%d") + timedelta(days=lasts)).strftime("%Y-%m-%d")
    return {"media": max(1, half_up(gap)), "volta": days_away.pushed(days[-1], end)}


def merge_taken(target, *others):
    """O que cada compra levou, dos dois registros do mesmo item; o do próprio item vale primeiro."""
    together = {}
    for item in (*reversed(others), target):
        together.update({d: v for d, v in (item.get("levou") or {}).items() if isinstance(v, dict)})
    if together:
        target["levou"] = together
    else:
        target.pop("levou", None)


def goes_to_history(cfg, item, today):
    """O item que sai da lista fica no histórico com as compras e o que a casa escolheu para ele (a mesma regra da página)."""
    history = cfg.setdefault("historico", [])
    item = item if isinstance(item, dict) else {"produto": config.name_of_item(item)}
    key = text.norm(config.name_of_item(item))
    kept = next((x for x in history if isinstance(x, dict) and text.norm(x.get("produto")) == key), None)
    if kept is None:
        kept = {"produto": config.name_of_item(item), "compras": []}
        history.append(kept)
    kept["compras"] = (kept.get("compras") or []) + [c for c in item.get("compras") or [] if dates.data_ok(c) and c not in (kept.get("compras") or [])]
    merge_taken(kept, item)
    kept["saiu"] = today
    for field in KEPT_FIELDS:
        if field == "levou":
            continue
        if item.get(field):
            kept[field] = item[field]
        elif field not in ("ean", "foto"):  # o código e a foto de antes continuam valendo
            kept.pop(field, None)


def of_history(cfg, item):
    """O item da lista leva as compras que o histórico tem com o nome dele, e sai de lá (na página: ofHistory)."""
    key, history = text.norm(config.name_of_item(item)), cfg.get("historico") or []
    found = [h for h in history if isinstance(h, dict) and text.norm(h.get("produto")) == key]
    if found:
        item["compras"] = sorted({c for x in (item, *found) for c in x.get("compras") or [] if dates.data_ok(c)})
        merge_taken(item, *found)
        cfg["historico"] = [h for h in history if h not in found]
    return found


def new_item(cfg, name, **fields):
    """Põe um item na lista, venha de onde vier: com as compras e as escolhas que o histórico tem dele, e com o `desde`, que deixa de fora o preço visto
    antes de ele entrar. Os `fields` valem sobre os do histórico; um None tira."""
    item = {"produto": name, "compras": []}
    for kept in of_history(cfg, item):
        item["produto"] = str(kept["produto"])
        item.update({k: kept[k] for k in KEPT_FIELDS if k != "levou" and kept.get(k)})
    item["desde"] = dates.now()
    for field, value in fields.items():
        if value is None:
            item.pop(field, None)
        else:
            item[field] = value
    cfg.setdefault("lista", []).append(item)
    return item

"""As compras já feitas: as de um item, as de cada dia e loja, e a correção de uma delas, com o gasto e a Reposição refeitos."""
import secrets

from data import config, files as data_files
from helpers import dates, text_economia as text
from integrations import purchases
from services import charts_economia, item_record, paid_here, purchase_record, restock, restock_rhythm, spending
import settings
from shared import safe_files
from shared.text_sizes import NAME

# O que havia antes de cada correção, para o Desfazer do aviso: as últimas 30, até o módulo reiniciar
_BEFORE = {}
KEPT = 30


def known_item(cfg, name):
    """O item da lista ou do Histórico com este nome, ou None."""
    key = text.norm(name)
    for where in ("lista", "historico"):
        for item in cfg.get(where) or []:
            if isinstance(item, dict) and text.norm(config.name_of_item(item)) == key:
                return item
    return None


def _days(item):
    return {d for d in (item or {}).get("compras") or [] if dates.data_ok(d)}


def _store(row):
    return str(row[2] if len(row) > 2 else "")


def of_item(cfg, name):
    """As compras de um item, da mais nova para a mais velha: [{dia, quantos, loja?, preco?}]. O preço é o de cada um."""
    item, paid, out = known_item(cfg, name), spending.paid_for(name), []
    for day in sorted(_days(item) | {p[0] for p in paid}, reverse=True):
        rows = [{"dia": day, "quantos": spending.paid_count(p), "loja": _store(p), "preco": p[1]} for p in paid if p[0] == day]
        out += rows or [{"dia": day, "quantos": round(item_record.taken(item, day), 3)}]
    return out


def last_prices(cfg):
    """{nome do item da lista: {dia, preco, loja, lojas}}: quanto se pagou da última vez, e onde; lojas, a última de cada loja."""
    kept = data_files.read_json(spending.PAID_ALL, {}) or {}
    out = {}
    for item in (cfg or {}).get("lista") or []:
        name = config.name_of_item(item)
        rows = [x for x in kept.get(text.norm(name)) or [] if isinstance(x, list) and len(x) >= 2 and dates.data_ok(x[0])] if isinstance(kept, dict) else []
        if rows:
            row = max(rows, key=lambda x: x[0])
            out[name] = {"dia": row[0], "preco": row[1], "loja": _store(row), "lojas": paid_here.last_by_store(rows)}
    return out


def _stores_of(name, day, paid, entries):
    """As lojas em que o item foi comprado no dia, pelo preço dito e pelas notas."""
    key = text.norm(name)
    said = [_store(p) for p in paid if p[0] == day and _store(p)]
    return said or [e.get("loja") for e in entries if e.get("loja") and (key in (e.get("produtos") or {}) or text.norm(e.get("produto")) == key)]


def trips(cfg, since="", until="9999"):
    """As compras de cada dia e loja, da mais nova para a mais velha: [{dia, loja, total, itens: [{produto, preco?, quantos?}]}]. Sem a loja dita, os itens
    vão para a única do dia ou ficam juntos, sem nome."""
    expenses = spending.expenses_read()
    called, by_day = expenses.get("lojas") or {}, {}
    for where in ("lista", "historico"):
        for item in cfg.get(where) or []:
            for day in _days(item) if isinstance(item, dict) else ():
                if since <= day <= until:
                    by_day.setdefault(day, {})[text.norm(config.name_of_item(item))] = item
    out = []
    for day in sorted({*by_day, *(d for d in expenses["dias"] if dates.data_ok(d) and since <= d <= until)}, reverse=True):
        entries = [e for e in expenses["dias"].get(day) or [] if isinstance(e, dict)]
        groups = {k: {"dia": day, "loja": shown, "total": round(total, 2), "itens": []} for k, (shown, total) in charts_economia.purchases_of_day(entries, called).items()}
        named = [k for k in groups if k]
        for item in by_day.get(day, {}).values():
            name = config.name_of_item(item)
            paid = spending.paid_for(name)
            stores = [called.get(text.norm(s), s) for s in _stores_of(name, day, paid, entries)]
            store = stores[0] if stores else groups[named[0]]["loja"] if len(named) == 1 else ""
            group = groups.setdefault(text.norm(store), {"dia": day, "loja": store, "total": 0, "itens": []})
            row = next((p for p in paid if p[0] == day), None)
            group["itens"].append({"produto": name, **({"preco": row[1], "quantos": spending.paid_count(row)} if row else {})})
        for group in groups.values():
            group["itens"].sort(key=lambda x: text.norm(x["produto"]))
        out += sorted(groups.values(), key=lambda g: (not g["loja"], text.norm(g["loja"])))
    return [g for g in out if g["itens"] or g["total"]]


# ---------------------------------------------------------------- corrigir e apagar

def _paid_row(name, day, store):
    """O preço guardado desta compra: o da loja dita; sem ela, o único do dia."""
    rows = [p for p in spending.paid_for(name) if p[0] == day]
    if store is None:
        return rows[0] if len(rows) == 1 else None
    return next((p for p in rows if text.norm(_store(p)) == text.norm(store)), None)


def _wanted(name, day, store, new):
    """(a compra como fica, a de antes), conferidas: {dia, loja, preco, quantos}."""
    row = _paid_row(name, day, store)
    before = {"dia": day, "loja": _store(row) if row else "", "preco": row[1] if row else None, "quantos": spending.paid_count(row) if row else None}
    after = {**before, **{k: v for k, v in new.items() if v is not None}}
    after["loja"] = " ".join(str(after["loja"]).split())[:NAME]
    if not dates.data_ok(str(after["dia"])) or after["dia"] > dates.today_br():
        raise settings.SearchError("O dia da compra vai até hoje.")
    if new.get("preco") is not None and not spending._paid_amount(new["preco"]):
        raise settings.SearchError("Escreva quanto pagou, em reais.")
    if new.get("quantos") is not None and not spending._paid_quantity(new["quantos"]):
        raise settings.SearchError("Escreva quantos vieram, até 999.")
    after["preco"] = spending._paid_amount(after["preco"]) if after["preco"] else None
    after["quantos"] = spending._paid_quantity(after["quantos"]) if after["quantos"] else None
    return after, before


def _kept_state(cfg, name, days):
    """Tudo o que a correção pode mudar, como estava."""
    item, key = known_item(cfg, name), text.norm(name)
    entry = purchases._restock_from_name(cfg, restock.restock_items(cfg), name)
    expenses = spending.expenses_read()
    return {"produto": name, "compras": list(item.get("compras") or []), "levou": item.get("levou"), "listas": [x["id"] for x in cfg.get("listas") or [] if key in restock._bought_from(x)],
            "rep": dict(entry) if entry else None, "dias": {d: expenses["dias"].get(d) for d in days}, "pagos": spending.paid_for(name)}


def _move_expense(name, before, after):
    """O gasto acompanha: a linha desta compra sai de onde estava, e o preço novo entra no dia e na loja novos. after None: a compra não houve."""
    key, today = text.norm(name), dates.today_br()
    with safe_files.lock(spending.EXPENSES):
        g = spending.expenses_read(today)
        kept, stays = [], False
        for e in g["dias"].get(before["dia"]) or []:
            same = isinstance(e, dict) and text.norm(e.get("loja")) == text.norm(before["loja"])
            if same and e.get("fonte") == "item" and text.norm(e.get("produto")) == key:
                continue
            if same and key in (e.get("produtos") or {}):  # uma nota ou a compra de vários: o total muda pela diferença
                stays = bool(after) and after["dia"] == before["dia"] and text.norm(after["loja"]) == text.norm(before["loja"])
                e = _without_line(e, key, round(after["preco"] * (after["quantos"] or 1), 2) if stays and after["preco"] else None, stays)
                if not e:
                    continue
            kept.append(e)
        g["dias"][before["dia"]] = kept
        if not kept:
            del g["dias"][before["dia"]]
        spending._expenses_write(g, today)
    if after and after["preco"] and not stays:
        spending._expense_record(after["dia"], after["loja"], round(after["preco"] * (after["quantos"] or 1), 2), "item", name)


def _without_line(entry, key, value, stays):
    """A nota com a linha do item pelo valor novo, ou sem ela; None quando não sobra nada."""
    lines = dict(entry["produtos"])
    was = lines.pop(key) or 0
    if stays:
        lines[key] = value if value else was
    total = round(entry["total"] + ((lines.get(key) or 0) - was if was else 0), 2)
    return {**entry, "total": total, "produtos": lines} if total > 0 and lines else None


def _move_paid(name, before, after):
    with safe_files.lock(spending.PAID_ALL):
        h = data_files.read_json(spending.PAID_ALL, {}) or {}
        key = text.norm(name)
        rows = [x for x in h.get(key) or [] if not (isinstance(x, list) and len(x) >= 2 and x[0] == before["dia"] and text.norm(_store(x)) == text.norm(before["loja"]))]
        h[key] = rows
        if not rows:
            h.pop(key)
        data_files.write_json(spending.PAID_ALL, h)
    if after and after["preco"]:
        spending.note_paid(name, after["dia"], after["preco"], after["loja"], after["quantos"] or 1)


def _move_day(cfg, item, before, after):
    """O dia da compra no item, quantos vieram, a lista pronta e a Reposição."""
    name, day, was = config.name_of_item(item), before["dia"], _days(item)
    times, latest = item_record.taken(item, day), max(was, default="")
    other_store = any(p[0] == day for p in spending.paid_for(name))  # o preço já saiu: o que sobra é a compra do mesmo dia em outra loja
    days = was if other_store else was - {day}
    if day in was and not other_store:
        item_record.note_taken(item, day)
    if after:
        days = days | {after["dia"]}
        count = after["quantos"] or times
        item_record.note_taken(item, after["dia"], count if count == int(count) else 1)
    item["compras"] = sorted(days)
    last = max(days, default="")
    if not after and last != latest:  # a compra que não houve: o item volta a faltar
        for ready in cfg.get("listas") or []:
            if isinstance(ready, dict) and text.norm(name) in restock._bought_from(ready):
                ready["comprados"] = [x for x in ready["comprados"] if text.norm(x) != text.norm(name)]
    _recount(cfg, name, latest)


def _recount(cfg, name, was_last):
    """A Reposição conta da última compra que ficou, de qualquer item da lista que seja o mesmo para ela."""
    entries = restock.restock_items(cfg)
    entry = purchases._restock_from_name(cfg, entries, name)
    if not entry:
        return
    same = [i for i in cfg.get("lista") or [] if isinstance(i, dict) and purchases._restock_from_name(cfg, entries, config.name_of_item(i)) is entry]
    last = max(((d, i) for i in [*same, known_item(cfg, name) or {}] for d in _days(i)), key=lambda x: x[0], default=None)
    if last and (entry["desde"] == was_last or last[0] >= entry["desde"]):
        restock.restart(entry, last[0], item_record.taken(last[1], last[0]))
        restock_rhythm.settle(cfg, entry)
        cfg["reposicao"] = entries


def fix_purchase(cfg, name, day, store=None, new=None):
    """Corrige uma compra (new: {dia, loja, preco, quantos}, só o que muda) ou apaga (new None). Muda o cfg; quem chama grava. Devolve o id do Desfazer."""
    item = known_item(cfg, name)
    if not item or not any(r["dia"] == day and (store is None or text.norm(r.get("loja")) == text.norm(store)) for r in of_item(cfg, name)):
        raise settings.SearchError("Não achei essa compra.")
    name = config.name_of_item(item)
    after, before = _wanted(name, day, store, new or {})
    kept = _kept_state(cfg, name, {day, after["dia"]})
    if not new:
        after = None
    _move_expense(name, before, after)
    _move_paid(name, before, after)
    _move_day(cfg, item, before, after)
    if not after and day == dates.today_br():
        purchase_record.forget(name)
    k = secrets.token_hex(8)
    _BEFORE[k] = kept
    for stale in list(_BEFORE)[:-KEPT]:
        del _BEFORE[stale]
    return k


def restore_purchase(cfg, k):
    """O Desfazer da correção: a compra, o gasto e a Reposição como estavam."""
    kept = _BEFORE.pop(str(k), None)
    item = known_item(cfg, kept["produto"]) if kept else None
    if not item:
        raise settings.SearchError("Esta correção não dá mais para desfazer.")
    key, today = text.norm(kept["produto"]), dates.today_br()
    item["compras"] = kept["compras"]
    item.pop("levou", None)
    if kept["levou"]:
        item["levou"] = kept["levou"]
    for ready in cfg.get("listas") or []:
        if isinstance(ready, dict) and ready.get("id") in kept["listas"] and key not in restock._bought_from(ready):
            ready["comprados"] = [*(ready.get("comprados") or []), key]
    if kept["rep"]:
        cfg["reposicao"] = [kept["rep"] if (r.get("id"), r["nome"]) == (kept["rep"].get("id"), kept["rep"]["nome"]) else r for r in restock.restock_items(cfg)]
    with safe_files.lock(spending.EXPENSES):
        g = spending.expenses_read(today)
        for day, entries in kept["dias"].items():
            g["dias"].pop(day, None)
            if entries:
                g["dias"][day] = entries
        spending._expenses_write(g, today)
    with safe_files.lock(spending.PAID_ALL):
        h = data_files.read_json(spending.PAID_ALL, {}) or {}
        h.pop(key, None)
        if kept["pagos"]:
            h[key] = kept["pagos"]
        data_files.write_json(spending.PAID_ALL, h)
    return kept["produto"]

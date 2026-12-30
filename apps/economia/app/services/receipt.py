"""A nota fiscal marca a lista."""
import secrets
import threading

from data import config, export, files as data_files, journal, versions
from helpers import dates, text_economia as text
from integrations import purchases
from matching import vocabulary
from services import list_sync, offers, restock, shopping_list, spending
import settings
import state
from assistant import schema

# O InventarIA manda as linhas da Nota fiscal que ele leu. nota_ver só lê: diz o que da lista está na nota com certeza e o que a pessoa
# precisa escolher. nota_comprei anota a compra, o preço de cada um e o total da nota, e recomeça a Reposição. nota_desfazer volta tudo.
# Nada volta para o InventarIA: a nota já cuidou dos consumíveis de lá
INVOICE_ITEMS = 990  # o máximo de linhas que uma nota fiscal aceita
INVOICE_OPTIONS = 4  # os itens da lista oferecidos em cada linha em dúvida
DONE_INVOICES = {}  # {id: o que cada nota mudou}, as 30 últimas, até o app reiniciar
_invoice_lock = threading.Lock()


def _abbreviated(p, w):
    """A palavra p da nota é a palavra w do item inteira, cortada («deterg», «cr») ou só com algumas letras, na ordem («lte»)?"""
    if p == w or len(p) == 2 and w.startswith(p):
        return True
    if not 3 <= len(p) < len(w) or p[0] != w[0]:
        return False
    letters = iter(w)
    return all(c in letters for c in p)


def _has_abbreviation(item, name):
    """Cada palavra do item está na linha da nota, inteira ou abreviada, e a primeira dele, entre as duas primeiras dela
    («SAB PO OMO 800G» no «Sabão em pó»)."""
    ws, ps = [shopping_list._singularize(w) for w in vocabulary.search_words(item)], [shopping_list._singularize(p) for p in vocabulary.search_words(name)]
    if not ws or not any(_abbreviated(p, ws[0]) for p in ps[:2]):
        return False
    for w in ws:
        p = next((p for p in ps if _abbreviated(p, w)), None)
        if p is None:
            return False
        ps.remove(p)
    return True


def _invoice_home(item, rows):
    """De cada linha da nota ([(nomes, unidade)]): 2, é este item da lista, com certeza; 1, pode ser; 0, não é. A certeza é a regra
    do Buscar item (item_offers) com o tipo do item no começo da linha, como a nota escreve."""
    offer_list = [{"produto": n, "l": l, **({"unidade": unit} if unit else {})} for l, (names, unit) in enumerate(rows) for n in names]
    identical_list, other_ones = offers.offers_for_item(item, offer_list)
    kinds = {shopping_list._singularize(vocabulary.search_words(a)[0]) for a in vocabulary.alternatives(item) if vocabulary.search_words(a)}
    brands, notes_list = vocabulary.vocab()["marcas"], [0] * len(rows)
    for o in identical_list:
        ps = [shopping_list._singularize(p) for p in vocabulary.search_words(o["produto"])]
        while ps and ps[0] in brands and ps[0] not in kinds:
            ps.pop(0)
        notes_list[o["l"]] = max(notes_list[o["l"]], 2 if ps and ps[0] in kinds else 1)
    for o in other_ones:  # o mesmo produto, em outro tamanho
        notes_list[o["l"]] = max(notes_list[o["l"]], 1)
    for o in offer_list:
        if notes_list[o["l"]]:
            continue
        a, b = set(purchases._similar_key(o["produto"])), purchases._similar_key(item)
        # a nota diz menos que o item («CAFE LUME» no «Café Lume tradicional») ou abrevia
        less = a and b and b[0] in a and a < set(b)
        is_short = _has_abbreviation(item, o["produto"]) and not set(b) <= a  # sem abreviar nada, a regra já disse que é outro produto
        notes_list[o["l"]] = 1 if less or is_short else 0
    return notes_list


def _invoice_day(datum):
    """O dia da nota; sem ele ou no futuro (o relógio de quem mandou), hoje."""
    data = str(datum.get("data") or "")
    return data if dates.data_ok(data) and data <= dates.today_br() else dates.today_br()


def invoice_view(datum, app="InventarIA"):
    """{data, itens: [{nome, original?, un?}]} → {certos: [{produto, linhas: [n]}], duvidas: [{linha: n, opcoes: [produto]}]}. O que já
    tem compra e preço nesse dia (a mesma nota outra vez) fica de fora."""
    cfg, data = config.load_config(), _invoice_day(datum)
    rows = []
    for x in (datum.get("itens") if isinstance(datum.get("itens"), list) else [])[:INVOICE_ITEMS]:
        x = x if isinstance(x, dict) else {}
        names = [n for n in dict.fromkeys(" ".join(str(x.get(c) or "").split())[:200] for c in ("nome", "original")) if len(text.norm(n)) >= 2]
        rows.append((names, "kg" if text.norm(x.get("un")) == "kg" else ""))
    if not any(names for names, _ in rows):
        raise schema.ToolError(f"Mande os itens da nota, de 1 a {INVOICE_ITEMS}.")
    by_row = [[] for _ in rows]  # [(nota, palavras do item, produto)]
    for i in cfg.get("lista") or []:
        n = config.name_of_item(i)
        if not n or isinstance(i, dict) and data in (i.get("compras") or []) and any(p[0] == data for p in spending.paid_for(n)):
            continue
        for l, note in enumerate(_invoice_home(n, rows)):
            if note:
                by_row[l].append((note, len(vocabulary.search_words(n)), n))
    correct, doubts = {}, []
    for l, findings in enumerate(by_row):
        yes = [(q, n) for note, q, n in findings if note == 2]
        # «Leite» e «Leite integral» na lista: a linha é do que diz mais
        more = [n for q, n in yes if q == max(x for x, _ in yes)]
        if len(more) == 1:
            correct.setdefault(more[0], []).append(l)
        elif findings:
            doubts.append({"linha": l, "opcoes": more or [n for _, _, n in sorted(findings, key=lambda x: (-x[1], text.norm(x[2])))]})
    # a que mais parece já está certa por outra linha: não pergunta
    out = [{"linha": d["linha"], "opcoes": [n for n in d["opcoes"] if n not in correct][:INVOICE_OPTIONS]} for d in doubts if d["opcoes"][0] not in correct]
    return {"versao": settings.VERSION, "certos": [{"produto": n, "linhas": ls} for n, ls in correct.items()], "duvidas": out}


def _invoice_store(emitter, cfg, of):
    """A loja da nota com o nome das ofertas, para o Quanto pagou e o Gasto por loja falarem da mesma: «SUPERMERCADO LUME LTDA» é o
    Lume. Uma que o app não conhece fica como está na nota."""
    k = f" {text.norm(emitter)} "
    names = [i["nome"] for i in export.followed_networks(cfg, of)[0].values() if len(text.norm(i["nome"])) >= 3 and f" {text.norm(i['nome'])} " in k]
    return max(names, key=len) if names else " ".join(str(emitter or "").split())[:60]


def _invoice_purchase(cfg, i, data):
    """Anota no item i da lista a compra do dia da nota. Devolve (o que o Desfazer desfaz, a mudança para o diário). Uma nota de antes
    da última compra só guarda o dia: não marca a lista de agora nem recomeça a Reposição."""
    item_list = cfg["lista"]
    if not isinstance(item_list[i], dict):
        item_list[i] = {"produto": config.name_of_item(item_list[i]), "compras": []}
    item, name = item_list[i], config.name_of_item(item_list[i])
    purchase_list = item.setdefault("compras", [])
    new_one, current = data not in purchase_list, not any(dates.data_ok(c) and c > data for c in purchase_list)
    if new_one:
        purchase_list.append(data)
        purchase_list.sort()
    without = [l for l in cfg.get("listas") or [] if isinstance(l, dict) and text.norm(name) not in restock._bought_from(l)]
    did_mark = current and shopping_list.mark_bought(cfg, name)
    done = {"produto": name, "nova": new_one, "listas": [l["id"] for l in without if text.norm(name) in restock._bought_from(l)]}
    mud = {"tipo": "compra", "produto": name, "data": data, "marca": did_mark}
    r = purchases._restock_from_name(cfg, restock.restock_items(cfg), name)
    if r and current and r["desde"] < data:
        r["id"] = r.get("id") or "r" + secrets.token_hex(4)
        done.update(rep=r["id"], desde=r["desde"])
        r["desde"] = data
        mud["repor"] = dict(r)
    return done, mud if new_one or did_mark or done.get("rep") else None


def _invoice_write(cfg, changes, app, log_text):
    try:
        versions.store_version("auto")
    except OSError as e:
        settings.log(f"versão anterior: {e}")
    journal._in_journal(changes, config.write_config(cfg, by=app)["rev"])
    settings.log(f"{app}: {log_text}")


def invoice_bought(datum, app="InventarIA"):
    """{data, loja, total, itens: [{produto, valor, qtd}]} → {marcados: [produto], id}. produto: o nome do item na lista; valor, o
    total da linha. O mesmo item em duas linhas soma."""
    data, of, together_list = _invoice_day(datum), data_files.read_json(settings.OFFERS, {}) or {}, {}
    for x in (datum.get("itens") if isinstance(datum.get("itens"), list) else [])[:INVOICE_ITEMS]:
        k = text.norm(x.get("produto")) if isinstance(x, dict) else ""
        if k:
            j = together_list.setdefault(k, [0.0, 0.0])
            j[0] += spending._paid_amount(x.get("valor")) or 0
            j[1] += spending._paid_quantity(x.get("qtd")) or 1
    done, changes, paid_items = [], [], []
    with state.cfg_lock:
        cfg = config.load_config()
        for i, it in enumerate(cfg.get("lista") or []):
            j = together_list.pop(text.norm(config.name_of_item(it)), None)
            if j is None:
                continue
            is_done, mud = _invoice_purchase(cfg, i, data)
            done.append(is_done)
            changes += [mud] if mud else []
            if j[0]:
                paid_items.append({"produto": is_done["produto"], "preco": max(0.01, round(j[0] / j[1], 2))})
        if not done:
            raise schema.ToolError("Estes itens não estão mais na lista do EconomIA.")
        if changes:
            _invoice_write(cfg, changes, app, f"nota fiscal, {len(done)} na lista")
    paid = None
    if paid_items:
        total = round(sum(spending._paid_amount(x.get("valor")) or 0 for x in datum["itens"] if isinstance(x, dict)), 2)
        paid = spending.store_paid({"data": data, "loja": _invoice_store(datum.get("loja"), cfg, of), "itens": paid_items,
                             "total": spending._paid_amount(datum.get("total")) or total}, source="nota")["id"]
    k = secrets.token_hex(8)
    with _invoice_lock:
        DONE_INVOICES[k] = {"data": data, "itens": done, "pago": paid}
        for stale in list(DONE_INVOICES)[:-30]:
            del DONE_INVOICES[stale]
    if changes and list_sync.sync_enabled(cfg):
        list_sync._sync_soon()
    return {"versao": settings.VERSION, "marcados": [f["produto"] for f in done], "id": k}


def invoice_undo(datum, app="InventarIA"):
    """O contrário do nota_comprei: {id}. O que mudou depois fica."""
    with _invoice_lock:
        f = DONE_INVOICES.pop(str(datum.get("id") or ""), None)
    if not f:
        raise schema.ToolError("Esta compra não dá mais para desfazer aqui. Desfaça na lista do EconomIA.")
    with state.cfg_lock:
        cfg, changes = config.load_config(), []
        for x in f["itens"]:
            day = f["data"] if x["nova"] else None
            changed = shopping_list.reopen_item(cfg, x["produto"], day, x["listas"])
            r = next((r for r in restock.restock_items(cfg) if x.get("rep") and r.get("id") == x["rep"] and r["desde"] == f["data"]), None)
            if r:
                r["desde"] = x["desde"]
            if changed or r:
                changes.append({"tipo": "reabriu", "produto": x["produto"], "data": day, "listas": x["listas"], **({"repor": dict(r)} if r else {})})
        if changes:
            _invoice_write(cfg, changes, app, f"nota fiscal desfeita, {len(changes)} na lista")
    if f["pago"]:
        try:
            spending.paid_undo(f["pago"])
        except settings.SearchError as e:  # guardado há muitas compras: o preço fica
            settings.log(f"nota fiscal: {e}")
    return {"versao": settings.VERSION, "ok": True}


INVOICE_ACTIONS = {"nota_ver": invoice_view, "nota_comprei": invoice_bought, "nota_desfazer": invoice_undo}

"""O histórico de preços, e o Espere: costuma baixar."""
import os

from services import price_rhythm
from data import config, documents, export, files as data_files
from helpers import dates, money, text_economia as text
from integrations import inventory, purchases
from services import price_drop, restock, shopping_list
import settings
from shared import safe_files

# O histórico de preços: a cada busca gravada, o menor preço de cada item da lista fica guardado, um por dia ({produto sem acento: {nome,
# dias: {AAAA-MM-DD: [preço, loja]}}}), para saber se o preço de hoje é bom de verdade.
DAY_PRICES = os.path.join(settings.DATA, "precos_dia.json")
PRICES_DAYS_MAX = 400
PRICES_ITEMS_MAX = 600


def note_prices(cfg=None, of=None, today=None):
    """O menor preço de hoje de cada item da lista entra no histórico (o do dia fica com o menor visto no dia). Só o preço visto hoje: o da loja que
    não respondeu e o do item que não foi buscado são de outro dia."""
    when, today = (f"{today}T12:00:00-03:00", today) if today else (dates.now(), dates.today_br())
    of = dict((data_files.read_json(settings.OFFERS, {}) or {}) if of is None else of, gerado_em=when)
    items = [dict(i, mais_barato=price_drop._cheapest_now(i), precos=[p for p in i["precos"] if not p.get("visto")]) for i in export.list_data(cfg, of)[0]]
    with safe_files.lock(DAY_PRICES):  # ler, mudar e gravar de uma vez só
        return _note_prices(items, today)


def _note_prices(items, today):
    hist = data_files.read_json(DAY_PRICES, {}) or {}
    if not isinstance(hist, dict):
        hist = {}
    changed = False
    for i in items:
        mb = i.get("mais_barato")
        k = text.norm(i["produto"])
        h = hist.get(k) if isinstance(hist.get(k), dict) else {}
        days = h.get("dias") if isinstance(h.get("dias"), dict) else {}
        already = days.get(today)
        # O de hoje era de um site que se soube novo só depois: sai, e entra o menor dos outros
        if isinstance(already, list) and len(already) > 1 and any(p.get("site_novo") and str(p.get("loja") or "")[:60] == already[1] for p in i.get("precos") or [] if isinstance(p, dict)):
            already, changed = None, True
            del days[today]
            if not days:
                hist.pop(k, None)
        if not mb or not money.number(mb.get("preco")):
            continue
        if isinstance(already, list) and already and money.number(already[0]) and already[0] <= mb["preco"]:
            continue
        # E a média das lojas do mesmo tamanho (sem os à parte), para a Economia de verdade dos Gráficos
        cmp_ = [money.number(p.get("preco")) for p in i.get("precos") or [] if isinstance(p, dict) and not p.get("a_parte") and money.number(p.get("preco"))]
        days[today] = [round(float(mb["preco"]), 2), str(mb.get("loja") or "")[:60]] + ([round(sum(cmp_) / len(cmp_), 2)] if len(cmp_) > 1 else [])
        hist[k] = {"nome": str(i["produto"])[:120], "dias": {d: days[d] for d in sorted(days)[-PRICES_DAYS_MAX:]}}
        changed = True
    if changed:
        if len(hist) > PRICES_ITEMS_MAX:  # saem os que não têm preço há mais tempo
            for k in sorted(hist, key=lambda x: max(hist[x]["dias"]))[:len(hist) - PRICES_ITEMS_MAX]:
                del hist[k]
        data_files.write_json(DAY_PRICES, hist)
    return changed


def screen_prices(cfg=None, days=120):
    """O histórico de preços dos itens da lista, para o gráfico de cada item: {produto sem acento: [[AAAA-MM-DD, preço,
    loja],...]}, os últimos dias, só de quem tem dois ou mais."""
    cfg = config.raw_config() if cfg is None else cfg
    hist = data_files.read_json(DAY_PRICES, {}) or {}
    out = {}
    for i in (cfg.get("lista") or []) if isinstance(hist, dict) else []:
        k = text.norm(config.name_of_item(i)) if config.name_of_item(i) else ""
        r = _prices_summary(hist[k]) if k and isinstance(hist.get(k), dict) else None
        if r and len(r[0]) >= 2:
            out[k] = [list(x) for x in r[0][-days:]]
    return out


def _prices_summary(h):
    """(dias em ordem [(data, preço, loja)], menor, maior, média) de um item do histórico; None sem preço nenhum."""
    days = sorted((d, v[0], v[1] if len(v) > 1 else "") for d, v in (h.get("dias") or {}).items()
                  if dates.data_ok(d) and isinstance(v, list) and v and money.number(v[0]))
    if not days:
        return None
    ps = [p for _, p, _ in days]
    return days, min(days, key=lambda x: x[1]), max(days, key=lambda x: x[1]), round(sum(ps) / len(ps), 2)


# Espere: costuma baixar. De quanto em quanto tempo o preço de cada item cai (a conta, no price_rhythm.py), só do histórico daqui, com três baixas
# ou mais guardadas. O Dá para esperar só com a prova de que há em casa: a última compra anotada ou o Dura até do InventarIA. O desde da
# Reposição não serve: o Pôr na lista do que acabou também recomeça de hoje.
_WRITE_OFFS = {"m": None, "de": {}}  # o que já foi contado, até o precos_dia.json mudar ou o dia virar


def _drops_of(names, today):
    """{nome sem acento: a conta do price_rhythm.py ou None}."""
    occasion = documents.DATABASE.occasion("precos_dia")
    if not occasion:
        return {}
    m, ks = (occasion, today), {text.norm(n) for n in names}
    src = _WRITE_OFFS["de"] if _WRITE_OFFS["m"] == m else {}
    if ks - set(src):
        hist = data_files.read_json(DAY_PRICES, {}) or {}
        hist = hist if isinstance(hist, dict) else {}
        src = dict(src, **{k: price_rhythm.account(hist[k].get("dias"), today) if isinstance(hist.get(k), dict) else None for k in ks - set(src)})
        _WRITE_OFFS.update(m=m, de=src)
    return {k: src.get(k) for k in ks}


def _has_until(cfg, item, reps):
    """Até quando dura o que há em casa de um item da lista: o Dura até do InventarIA, no que veio de lá; senão, a última compra mais o A
    cada da Reposição. None sem a Reposição ou sem saber quando foi comprado. A mesma conta da página (has_until)."""
    r = purchases._restock_from_name(cfg, reps, config.name_of_item(item))
    if not r:
        return None
    read_data = inventory._inv_read() if r.get("origem") == "inventario" else None
    c = purchases.consumable_of(r["nome"], read_data["itens"]) if read_data else None
    if c and dates.data_ok(c.get("dura_ate")):
        return c["dura_ate"]
    purchase_list = [d for d in ((item.get("compras") if isinstance(item, dict) else None) or []) if dates.data_ok(d) and d <= dates.today_br()]
    return restock.restock_next(r, max(purchase_list)) if purchase_list else None


def home_write_offs(cfg, items=None):
    """{nome sem acento: {"txt", "agora", "proxima", "esperar"}} dos itens da lista (ou só destes) com o ritmo das baixas."""
    today, out = dates.today_br(), {}
    items = [i for i in (cfg.get("lista") or [] if items is None else items) if config.name_of_item(i)]
    src = _drops_of([config.name_of_item(i) for i in items], today) if items else {}
    reps = restock.restock_items(cfg) if any(src.values()) else []
    for i in items:
        b = src.get(text.norm(config.name_of_item(i)))
        if b:
            missing = shopping_list.pace_info(i)[0] if isinstance(i, dict) else None  # quem deve acabar em até 3 dias não espera
            out[text.norm(config.name_of_item(i))] = {"txt": price_rhythm.sentence(b, today), "agora": b["agora"], "proxima": b["proxima"],
                                       "esperar": (missing is None or missing > 3) and price_rhythm.can_be_awaited(b, _has_until(cfg, i, reps), today)}
    return out


def _drop_txt(cfg, item):
    """A linha para as ferramentas de preço; "" sem o ritmo."""
    b = home_write_offs(cfg, [item]).get(text.norm(config.name_of_item(item)))
    return "" if not b else f'{config.name_of_item(item)}: {b["txt"][0].lower()}{b["txt"][1:]}' + (" Dá para esperar: o que há em casa dura até lá." if b["esperar"] else "")


def _contra_media(price, media):
    pct = round((price - media) / media * 100) if media else 0
    return "na média" if pct == 0 else f"{abs(pct)}% {'abaixo' if pct < 0 else 'acima'} da média"

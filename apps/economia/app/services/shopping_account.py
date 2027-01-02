"""A conta da compra, uma só: para cada item, o que levar, quantos, em qual loja e quanto dá; para a lista, as lojas e o total. A mesma do
web/helpers/shopping-account.js, que desenha a lista, o Roteiro e o Quanto pagou?: mudou uma, mude a outra (o tests/test_same_bill.py compara as duas)."""
import copy
import itertools
import math

from data import config
from helpers import money, text_economia as text
from services import cheapest, item_fields, own_discount, restock, travel, vouchers

FIRST_ONES = 16  # as lojas que mais aparecem com bom preço; a mais barata de cada item entra sempre, também fora delas
MAX_SETS = 8000  # até quantas combinações de lojas a conta olha uma a uma; acima, ela melhora a de uma parada a menos
DEFAULT_STOPS, MAX_STOPS = 2, 4
FAR = 5  # km de uma loja sem a distância


def _row(book, name, network, value, obs="", own=True):
    """Uma linha como as do Prices.ranked, para o tamanho ou o similar que a pessoa escolheu: com os descontos, como as outras. own: também os que são só deste item."""
    store = book.info.get(network)
    price = book.price_here(name, network, value, own=own, tiered=False, there=obs) if store and book.is_tracking(network) else None
    return price and {"rede": network, "online": store["cat"] == "online", "loja": store["nome"], "tipo": store["tipo"], **price, **({"obs": obs} if obs else {})}


def _chosen_similar(book, name, network, obs):
    found = next((s for s in book.similar_of(name) if s.get("rede") == network and text.norm(s.get("nome")) == obs), None)
    return found and _row(book, name, network, {"preco": found.get("preco")}, str(found.get("nome")), own=False)


def _chosen_size(book, name, entry, network, quantity, obs):
    """O tamanho escolhido: o de sempre, com o preço do item, ou um dos outros tamanhos."""
    found, prices, base = [], entry.get("precos") or {}, (entry.get("base") or {}).get("quantidade")
    if base and money.same_size(float(base), quantity):
        found = [dict(r, obs=(prices[network] or {}).get("obs") or "") if isinstance(prices.get(network), dict) else r
                 for r in book.ranked(name) if r["rede"] == network and r.get("a_parte") in (None, cheapest.NOT_BOUGHT)]
    for t in entry.get("tamanhos") or []:
        if isinstance(t, dict) and t.get("rede") == network and money.qty_ok(t.get("quantidade")) and money.same_size(float(t["quantidade"]), quantity):
            found.append(_row(book, name, network, {k: t[k] for k in ("preco", "frete") if k in t}, str(t.get("embalagem") or "")))
    found = [r for r in found if r]
    return next((r for r in found if not obs or text.norm(r.get("obs")) == obs), found[0] if found else None)


def chosen(book, item):
    """A linha do que a pessoa escolheu para o item (o Escolher esse, ou a loja dita à IA), com o preço da última busca; None sem escolha ou sem o preço."""
    choice = item.get("escolha") if isinstance(item, dict) else None
    if not isinstance(choice, dict) or not choice.get("rede"):
        return None
    name, network, obs = config.name_of_item(item), str(choice["rede"]), text.norm(choice.get("obs"))
    if choice.get("sim"):
        return _chosen_similar(book, name, network, obs)
    entry = book.entry(name)
    if money.qty_ok(choice.get("q")):
        return _chosen_size(book, name, entry, network, float(choice["q"]), obs) if entry.get("base") else None
    return next((r for r in book.ranked(name, item_fields.price_times(item, entry.get("base"))) if r["rede"] == network and r.get("a_parte") in (None, "novo", cheapest.NOT_BOUGHT)), None)


def take(book, item):
    """{"produto", "n", "rows", "escolha"}: o que levar deste item. rows: onde, do mais barato ao mais caro; com uma escolha da pessoa, só ela. Vale a
    quantidade pedida: o pacote que compensa mais é uma sugestão da tela, e não entra na conta."""
    name, choice = config.name_of_item(item), chosen(book, item)
    n = 1 if choice and (item["escolha"].get("q") or item["escolha"].get("sim")) else item_fields.price_times(item, book.entry(name).get("base"))
    return {"produto": name, "n": n, "rows": [choice] if choice else cheapest.right_ones(book.ranked(name, n)), "escolha": bool(choice)}


NO_LIST = "_nenhuma"  # os itens que não estão em lista pronta nenhuma


def _times_in(item, lists):
    """Em quantas destas listas o item está; sem listas, 1."""
    his = item.get("listas") or [] if isinstance(item, dict) else []
    return sum(1 for x in lists if (x in his if x != NO_LIST else not his)) if lists else 1


def takes(book, only_missing=False, lists=()):
    """O take de cada item da lista; only_missing: só do que falta comprar; lists: só destas listas prontas. O que está em duas vai uma vez, com a
    quantidade das duas."""
    missing = restock.left_to_buy(book.cfg) if only_missing else None
    items = [i for i in book.cfg.get("lista") or [] if config.name_of_item(i) and not (only_missing and isinstance(i, dict) and i.get("setor") == item_fields.FAIR)]  # a feira não tem preço: fica à parte
    return [take(book, _summed(book, i, _times_in(i, lists))) for i in items if _times_in(i, lists) and (missing is None or text.norm(config.name_of_item(i)) in missing)]


def _summed(book, item, times):
    if times < 2:
        return item
    count = min(99, item_fields.price_times(item, book.entry(config.name_of_item(item)).get("base")) * times)
    return {**{k: v for k, v in item.items() if k != "quanto"}, "qtd": count}


def choices_txt(book):
    """{o nome do item: «a casa escolheu o Mercado Lua: R$ 22,00»}, dos itens com uma escolha que tem preço agora."""
    out = {}
    for t in takes(book):
        if t["escolha"]:
            row = t["rows"][0]
            out[text.norm(t["produto"])] = f'a casa escolheu o {row["loja"]}' + (f', {row["obs"]}' if row.get("obs") else "") + f': {money.br_price(row["total"])}'
    return out


def _shipping(row):
    return round(row["preco"] - row["sem_frete"], 2)


def order_lines(lines):
    """Quanto custa cada linha (o item, a loja), com um frete só por loja: o maior dos itens dela, na linha dele."""
    payer = {}
    for at, (_, row) in enumerate(lines):
        if row["rede"] not in payer or _shipping(row) > _shipping(lines[payer[row["rede"]]][1]):
            payer[row["rede"]] = at
    return [round(row["total"] - (0 if payer[row["rede"]] == at else _shipping(row)), 2) for at, (_, row) in enumerate(lines)]


def order_coupon(book, network, lines, values):
    """O cupom da compra toda nesta loja (o of_order do own_discount), com as linhas dela e o que cada uma custa. O frete não conta para o valor mínimo."""
    def freight(row, value):
        return _shipping(row) if value >= row["total"] else 0
    return book.own.of_order(network, [(t["produto"], r.get("la") or r.get("obs") or "", round(v - freight(r, v), 2), r.get("meu") == own_discount.COUPON) for (t, r), v in zip(lines, values, strict=True)
                                       if r["rede"] == network])


def _plan(book, items, stops, online, distance):
    """A compra nestas lojas: cada item na mais barata delas. cupons: os que valem na compra toda de uma loja, já tirados do total."""
    lines, outside = [], []
    for taken in items:
        row = next((r for r in taken["rows"] if (online if r["online"] else r["rede"] in stops)), None)
        if row:
            lines.append((taken, row))
        else:
            outside.append(taken)
    stores, values = {r["rede"] for _, r in lines if not r["online"]}, order_lines(lines)
    coupons = {network: c for network in {r["rede"] for _, r in lines} & set(book.own.coupons) if (c := order_coupon(book, network, lines, values))}
    return {"linhas": [{"item": t, "loja": r, "valor": v} for (t, r), v in zip(lines, values, strict=True)], "cupons": coupons, "fora": outside, "lojas": sorted(stores, key=distance),
            "total": round(sum(values) - sum(c["vale"] for c in coupons.values()), 2)}


def _rank(plan, distance):
    """Primeiro a compra com mais itens; depois, a mais barata, a de menos paradas e a mais perto."""
    return -len(plan["linhas"]), round(plan["total"] * 100), len(plan["lojas"]), sum(map(distance, plan["lojas"]))


def _candidates(items):
    """As lojas que entram na conta: com muitos mercados por perto, o pet shop que só vende a ração também."""
    score, cheapest_ones = {}, set()
    for taken in items:
        street = [r for r in taken["rows"] if not r["online"]]
        cheapest_ones |= {r["rede"] for r in street[:1]}
        for row in street:
            score[row["rede"]] = score.get(row["rede"], 0) + street[0]["preco"] / row["preco"]
    order = sorted(score, key=lambda s: -score[s])
    return [s for at, s in enumerate(order) if at < FIRST_ONES or s in cheapest_ones]


def _sets(ids, k, best):
    """As combinações de k lojas; quando são demais, a melhor de uma parada a menos com cada outra loja."""
    if k <= 1 or math.comb(len(ids), k) <= MAX_SETS:
        return itertools.combinations(ids, k)
    return ((*best["lojas"], s) for s in ids if s not in best["lojas"])


def _without_choice(book, names):
    if not names:
        return book
    plain = [{k: v for k, v in i.items() if k != "escolha"} if isinstance(i, dict) and text.norm(config.name_of_item(i)) in names else i for i in book.cfg.get("lista") or []]
    other = copy.copy(book)
    other.cfg = {**book.cfg, "lista": plain}
    return other


def _paid_with(book, voucher, common, only_missing, lists):
    """Os itens só com as lojas onde o vale passa. A loja escolhida que não o aceita dá lugar às outras."""
    chosen_outside = [text.norm(config.name_of_item(i)) for i in book.cfg.get("lista") or [] if isinstance(i, dict) and isinstance(i.get("escolha"), dict) and not vouchers.passes(book.cfg, i["escolha"].get("rede"), voucher)]
    items = takes(_without_choice(book, [*common, *chosen_outside]), only_missing, lists)
    return [{**t, "rows": [r for r in t["rows"] if vouchers.passes(book.cfg, r["rede"], voucher)]} for t in items]


def _reachable(items, way, distance):
    """Os itens só com as lojas aonde dá para ir deste jeito; a escolhida pela pessoa fica."""
    stores = travel.within({r["rede"]: distance(r["rede"]) for t in items if not t["escolha"] for r in t["rows"] if not r["online"]}, way)
    return [t if t["escolha"] else {**t, "rows": [r for r in t["rows"] if r["online"] or r["rede"] in stores]} for t in items]


def _by_stops(book, priced, stops, online, distance, via):
    """A melhor compra com até 1, 2… paradas. via: as lojas em que a pessoa já vai passar entram sempre, e primeiro só elas."""
    sure = [s for s in via if any(r["rede"] == s for t in priced for r in t["rows"])]
    ids, best, out = [s for s in _candidates(priced) if s not in sure], None, []
    for k in range(max(1, len(sure)), max(len(sure), min(stops, len(ids) + len(sure))) + 1):
        for combo in _sets(ids, k - len(sure), best):
            plan = _plan(book, priced, (*sure, *combo), online, distance)
            if best is None or _rank(plan, distance) < _rank(best, distance):
                best = plan
        best["lojas"].sort(key=lambda s: (s not in sure, distance(s)))
        out.append(best)
    return out or [_plan(book, priced, (), online, distance)]


def itinerary(book, only_missing=True, stops=None, via=(), way="", lists=(), out=(), common=(), voucher=""):
    """O Roteiro que a tela recomenda: {"linhas": [{"item", "loja", "valor"}], "lojas", "fora", "total", "sem_preco", "cupons",
    "lembrar", "costuma"}: cupons, os da compra toda, já no total; lembrar, os que não dá para calcular; costuma, {loja: [(o item sem preço, por que ali)]}. None sem nada com preço. Com menos
    paradas quando a parada a mais economiza pouco. way: como se vai (o travel.py); lists: só destas listas prontas; out: os que
    ficam para depois; common: os que vão na embalagem comum; voucher: só onde este vale passa."""
    items = _paid_with(book, voucher, common, only_missing, lists) if voucher else takes(_without_choice(book, common), only_missing, lists)
    items = [t for t in items if text.norm(t["produto"]) not in out]

    def distance(network):
        km = book.info[network].get("dist")
        return km if isinstance(km, (int, float)) else FAR

    items = _reachable(items, way, distance) if way else items
    priced = [t for t in items if t["rows"]]
    if not priced:
        return None
    if stops is None:
        kept = (book.cfg.get("roteiro") or {}).get("paradas")
        stops = min(MAX_STOPS, max(1, kept)) if isinstance(kept, int) and not isinstance(kept, bool) and kept else DEFAULT_STOPS
    by_stops = _by_stops(book, priced, stops, "online" in (book.cfg.get("categorias") or []), distance, via)
    full = [p for p in by_stops if len(p["linhas"]) == len(by_stops[-1]["linhas"])]
    least = min(p["total"] for p in full)
    plan = next(p for p in full if p["total"] - least < max(5, min(15, least * 0.03)))
    there = {}
    for x in plan["linhas"]:
        there.setdefault(x["loja"]["rede"], []).append((x["item"]["produto"], x["loja"].get("la") or x["loja"].get("obs") or ""))
    unpriced = [t for t in items if not t["rows"]]
    usual = _usual_stops(book, unpriced, plan["lojas"], stops, lambda r: travel.reaches(distance(r), way))
    return dict(plan, costuma=usual,
                lembrar={network: found for network, lines in there.items() if (found := book.own.to_remember(network, lines))}, sem_preco=unpriced, so_la=by_stops[0], todas=by_stops[-1])


def _usual_stops(book, unpriced, stores, stops, can_go):
    """{loja: [(o item, {loja, vezes, de})]}: o item sem preço nenhum vai para a loja em que costuma sair mais barato, se ela já é uma parada ou se cabe
    mais uma (que não vai para o `lojas`). A mesma do usualStops da tela."""
    there, at = {}, set(stores)
    for taken in unpriced:
        network, usual = book.usual_store(taken["produto"]) or ("", None)
        if network and network not in at and len(at) < stops and can_go(network):
            at.add(network)
        if network in at:
            there.setdefault(network, []).append((taken, usual))
    return there


def by_store(book, only_missing=False):
    """([(rede, {itens, total, economia})], quantos itens, o Roteiro): quanto dá a lista inteira em cada loja física. O item com a loja escolhida pela
    pessoa só conta nela. Primeiro as lojas do Roteiro; em cada parte, da que tem mais itens e, entre elas, a de menor total."""
    items, totals, lines = takes(book, only_missing), {}, {}
    for taken in items:
        rows = [r for r in taken["rows"] if not r["online"]]
        average = sum(r["total"] for r in rows) / len(rows) if rows else 0
        for row in rows:
            t = totals.setdefault(row["rede"], {"itens": 0, "total": 0.0, "economia": 0.0})
            t["itens"] += 1
            t["total"] = round(t["total"] + row["total"], 2)
            t["economia"] += average - row["total"]
            lines.setdefault(row["rede"], []).append((taken, row))
    for network in set(totals) & set(book.own.coupons):
        coupon = order_coupon(book, network, lines[network], [r["total"] for _, r in lines[network]])
        if coupon and coupon["vale"]:
            totals[network].update(total=round(totals[network]["total"] - coupon["vale"], 2), economia=totals[network]["economia"] + coupon["vale"])
    plan = itinerary(book, only_missing)
    stops = plan["lojas"] if plan else []
    return sorted(totals.items(), key=lambda kv: (kv[0] not in stops, -kv[1]["itens"], kv[1]["total"], text.norm(book.info[kv[0]]["nome"]))), len(items), plan

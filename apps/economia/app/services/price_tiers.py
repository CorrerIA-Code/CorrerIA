"""O preço que muda com a quantidade: as faixas que a loja publica («a partir de 12 unidades») e as que a casa anotou na loja. A irmã da tela é o
web/helpers/price-tiers.js: mudou uma, mude a outra (o tests/test_price_tiers.py compara as duas)."""
import re
from datetime import datetime, timedelta

from helpers import dates, money
from shared.text import fold

KEPT_DAYS = 30  # a faixa anotada na prateleira é um preço: depois disso, já pode ser outro
MAX_UNITS = 99
_FROM = re.compile(r"\b(?:a partir de|acima de|levando|min(?:imo)?\.?(?: de)?) (\d{1,2}) ?(?:un|unid|unidades?|itens|pecas?|pacotes?|caixas?|latas?|garrafas?)\b", re.A)


def read_units(said):
    """De quantas unidades em diante vale: «A partir de 12 unidades» → 12. None sem uma quantidade."""
    found = _FROM.search(fold(said))
    return int(found[1]) if found and int(found[1]) > 1 else None


def clean_tiers(tiers):
    """[{"n", "preco"}] que fazem sentido, da menor quantidade à maior."""
    good = [{"n": t["n"], "preco": money.number(t.get("preco"))} for t in tiers or [] if isinstance(t, dict) and isinstance(t.get("n"), int) and 1 < t["n"] <= MAX_UNITS]
    return sorted((t for t in good if t["preco"]), key=lambda t: t["n"])


def noted(item, network):
    """As faixas que a casa anotou para este item nesta loja, enquanto valem."""
    oldest = (datetime.strptime(dates.today_br(), "%Y-%m-%d") - timedelta(days=KEPT_DAYS)).strftime("%Y-%m-%d")
    rows = item.get("faixas") if isinstance(item, dict) else None
    return clean_tiers([t for t in rows or [] if isinstance(t, dict) and t.get("rede") == network and str(t.get("em") or "") >= oldest])


def of_price(value, item, network):
    """As faixas de um preço: a anotada pela casa vale no lugar da que a busca trouxe para a mesma quantidade."""
    mine = noted(item, network)
    found = clean_tiers(value.get("faixas")) if isinstance(value, dict) else []
    return sorted([t for t in found if all(t["n"] != m["n"] for m in mine)] + mine, key=lambda t: t["n"])


def unit_at(price, tiers, n):
    """Quanto sai cada uma levando n."""
    return min([price, *(t["preco"] for t in tiers if t["n"] <= n)])


def nearest(cost, each, tiers, n):
    """{"mais", "cada"}: com mais quantas cada uma sai mais barata, só quando as unidades a mais se pagam (a compra não fica mais cara). None sem isso. cost e
    each: quanto dá a compra e quanto sai cada uma, por quantidade."""
    if n != int(n):
        return None
    for t in tiers:
        if t["n"] > n and each(t["n"]) < each(n) and cost(t["n"]) <= cost(n):
            return {"mais": t["n"] - int(n), "cada": each(t["n"])}
    return None


def hint_txt(more):
    """«com mais 1, cada um sai R$ 5,99»."""
    return f'com mais {more["mais"]}, cada um sai {money.br_price(more["cada"])}'


def note_from_offers(entry, offers, is_same):
    """Põe no preço de cada loja a faixa que a oferta de atacado dela diz. entry: o item da busca; is_same(oferta): ela é este item, no mesmo tamanho."""
    for o in offers:
        units, network = read_units(o.get("condicao")) if o.get("tipo") == "atacado" else None, o.get("rede")
        value = (entry.get("precos") or {}).get(network)
        now = money.total_value(value)
        if not units or not now or o["preco_oferta"] >= now or not is_same(o):
            continue
        value = value if isinstance(value, dict) else {"preco": value}
        entry["precos"][network] = dict(value, faixas=clean_tiers([*(t for t in value.get("faixas") or [] if t.get("n") != units), {"n": units, "preco": o["preco_oferta"]}]))

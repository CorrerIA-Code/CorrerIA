"""O menor preço dos jogos e os jogos grátis da Epic. O menor preço vem do IsThereAnyDeal (a chave grátis da casa; o Brasil, em reais) e,
sem a chave, da CheapShark (sem conta; só em dólar): de cada jogo, o melhor preço de agora (a loja, o desconto e o link) e o menor de
todos. Em promoção: com desconto e no menor de todos ou até 10% acima dele. O Grátis na Epic lê as promoções públicas da Epic (sem
conta). Aqui, só os pedidos e as regras."""
import re
import unicodedata
import urllib.parse
from datetime import datetime, timezone

from data import tables
from integrations import game_stores as LJ
from shared import api_versions, home_country
from shared.dates import moment_or_none

EPIC_STORE = "https://store.epicgames.com/pt-BR/p/"
ITAD_KEY_RE = re.compile(r"^[0-9A-Za-z]{20,64}$")
NEAR = 1.10        # até 10% acima do menor de todos ainda é promoção
CS_BATCH = 20     # a CheapShark pede calma: até 20 jogos novos procurados por conferência (os outros na próxima)
EDITIONS = re.compile(r"\b(game of the year|goty|definitive|deluxe|complete|ultimate|gold|standard|enhanced|digital deluxe)\s+edition\b"
                     r"|\bedicao\s+(definitiva|completa|deluxe|de luxo|jogo do ano)\b")


def norm(name):
    """O nome para comparar as lojas: sem acento, maiúscula, ™ e ®, pontuação e o nome da edição."""
    s = unicodedata.normalize("NFKD", re.sub("[\u2122\u00ae\u00a9]", " ", str(name or ""))).encode("ascii", "ignore").decode().lower()
    s = EDITIONS.sub(" ", s)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def _value(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return round(x, 2) if x >= 0 else None


def money(value, currency):
    """R$ 19,90 ou US$ 4,99."""
    if value is None:
        return ""
    s = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("R$ " if currency == "BRL" else "US$ " if currency == "USD" else f"{currency} ") + s


def on_promotion(p):
    """Com desconto e no menor de todos (ou até 10% acima)."""
    a, m = (p or {}).get("atual"), (p or {}).get("menor")
    return bool(a and m and a.get("corte", 0) > 0 and a.get("valor") is not None and m.get("valor") is not None
                and a["valor"] <= m["valor"] * NEAR + 0.005)


# ---------------------------------------------------------------- IsThereAnyDeal

def _q(key, **extra):
    return urllib.parse.urlencode(dict({"key": key}, **extra))


def itad_ids(key, targets, cache):
    """Os números do ITAD (uuid) dos jogos: pelo da Steam, quando se sabe, senão pelo nome. cache: {"a:<appid>" ou
    "n:<nome>": uuid ou ""}; só pede os que faltam."""
    appids = [a["appid"] for a in targets if a.get("appid") and f"a:{a['appid']}" not in cache]
    if appids:
        r = LJ.dic(LJ.ask_for("itad", "POST", f"{tables.address('itad')}/lookup/id/shop/61/{api_versions.version('itad_lookup')}?{_q(key)}", body=[f"app/{a}" for a in appids]), "itad")
        for a in appids:
            cache[f"a:{a}"] = str(r.get(f"app/{a}") or "")
    names = [a["nome"] for a in targets if not cache.get(f"a:{a.get('appid')}") and f"n:{norm(a['nome'])}" not in cache]
    names = list(dict.fromkeys(names))
    if names:
        r = LJ.dic(LJ.ask_for("itad", "POST", f"{tables.address('itad')}/lookup/id/title/{api_versions.version('itad_lookup')}?{_q(key)}", body=names), "itad")
        for n in names:
            cache[f"n:{norm(n)}"] = str(r.get(n) or "")
    return {a["k"]: cache.get(f"a:{a.get('appid')}") or cache.get(f"n:{norm(a['nome'])}") or "" for a in targets}


def _itad_price(x):
    if not isinstance(x, dict):
        return None
    p = x.get("price") if isinstance(x.get("price"), dict) else {}
    v = _value(p.get("amount"))
    if v is None:
        return None
    store = x.get("shop") if isinstance(x.get("shop"), dict) else {}
    return {"valor": v, "moeda": str(p.get("currency") or "BRL")[:3], "loja": str(store.get("name") or "")[:40],
            "corte": max(0, min(100, int(x.get("cut") or 0))) if isinstance(x.get("cut"), (int, float)) else 0,
            "link": str(x.get("url") or "") if str(x.get("url") or "").startswith("https://") else "",
            "em": LJ.iso_day(x.get("timestamp"))}


def itad_prices(key, ids, now):
    """{k: preço} pelo overview do ITAD (o melhor de agora e o menor de todos), no Brasil."""
    uuids = sorted({u for u in ids.values() if u})
    by_uuid = {}
    for i in range(0, len(uuids), 200):
        r = LJ.dic(LJ.ask_for("itad", "POST", f"{tables.address('itad')}/games/overview/{api_versions.version('itad_overview')}?{_q(key, country='BR')}", body=uuids[i:i + 200]), "itad")
        for p in r.get("prices") or []:
            if isinstance(p, dict) and p.get("id"):
                urls = p.get("urls") if isinstance(p.get("urls"), dict) else {}
                by_uuid[p["id"]] = {"fonte": "itad", "atual": _itad_price(p.get("current")), "menor": _itad_price(p.get("lowest")),
                                     "link": str(urls.get("game") or "") if str(urls.get("game") or "").startswith("https://") else "", "em": now}
    return {k: by_uuid[u] for k, u in ids.items() if u in by_uuid}


# ---------------------------------------------------------------- CheapShark (sem conta, em dólar)

def cs_key(a):
    """Como o número de um jogo na CheapShark fica guardado: pelo da Steam ou pelo nome."""
    return f"a:{a['appid']}" if a.get("appid") else f"n:{norm(a['nome'])}"


def cs_ids(targets, cache, per_time=CS_BATCH):
    """Os números da CheapShark (gameID): pelo da Steam ou pelo nome igual; até per_time novos (os outros na próxima)."""
    done = 0
    for a in targets:
        ch = cs_key(a)
        if ch in cache or done >= per_time:
            continue
        done += 1
        q = {"steamAppID": a["appid"]} if a.get("appid") else {"title": a["nome"], "limit": 5}
        r = LJ.ask_for("cheapshark", "GET", f"{tables.address('cheapshark')}/games?" + urllib.parse.urlencode(q))
        if not isinstance(r, list):
            raise LJ.changed("cheapshark")
        did_find = [x for x in r if isinstance(x, dict) and x.get("gameID")]
        if not a.get("appid"):
            did_find = [x for x in did_find if norm(x.get("external")) == norm(a["nome"])]
        cache[ch] = str(did_find[0]["gameID"]) if did_find else ""
    return {a["k"]: cache.get(cs_key(a)) or "" for a in targets}


def cs_stores():
    r = LJ.ask_for("cheapshark", "GET", f"{tables.address('cheapshark')}/stores")
    if not isinstance(r, list):
        raise LJ.changed("cheapshark")
    return {str(x.get("storeID")): str(x.get("storeName") or "")[:40] for x in r if isinstance(x, dict)}


def cs_prices(ids, stores_names, now):
    """{k: preço} pelos números da CheapShark (25 por pedido): a oferta mais barata de agora e o menor de todos."""
    gids = sorted({g for g in ids.values() if g})
    by_gid = {}
    for i in range(0, len(gids), 25):
        r = LJ.dic(LJ.ask_for("cheapshark", "GET", f"{tables.address('cheapshark')}/games?" + urllib.parse.urlencode({"ids": ",".join(gids[i:i + 25])})), "cheapshark")
        for gid, g in r.items():
            if not isinstance(g, dict):
                continue
            offers = [x for x in (g.get("deals") or []) if isinstance(x, dict) and _value(x.get("price")) is not None]
            offers.sort(key=lambda x: _value(x["price"]))
            current = None
            if offers:
                o = offers[0]
                current = {"valor": _value(o["price"]), "moeda": "USD", "loja": stores_names.get(str(o.get("storeID")), ""),
                         "corte": max(0, min(100, round(_value(o.get("savings")) or 0))),
                         "link": "https://www.cheapshark.com/redirect?" + urllib.parse.urlencode({"dealID": o.get("dealID") or ""}), "em": ""}
            cp = g.get("cheapestPriceEver") if isinstance(g.get("cheapestPriceEver"), dict) else {}
            smaller = {"valor": _value(cp.get("price")), "moeda": "USD", "loja": "", "corte": 0, "link": "", "em": LJ.unix_day(cp.get("date"))} if _value(cp.get("price")) is not None else None
            by_gid[str(gid)] = {"fonte": "cheapshark", "atual": current, "menor": smaller, "link": "", "em": now}
    return {k: by_gid[g] for k, g in ids.items() if g in by_gid}


# ---------------------------------------------------------------- Grátis na Epic (as promoções públicas, sem conta)

def _slug(e):
    for item_list in (e.get("catalogNs", {}).get("mappings") if isinstance(e.get("catalogNs"), dict) else None, e.get("offerMappings")):
        for m in item_list if isinstance(item_list, list) else []:
            if isinstance(m, dict) and m.get("pageType") == "productHome" and m.get("pageSlug"):
                return str(m["pageSlug"])
    s = str(e.get("productSlug") or "")
    s = s[:-5] if s.endswith("/home") else s
    return s or str(e.get("urlSlug") or "")


def epic_free(now=None):
    """Os jogos grátis agora na Epic: [{"id", "nome", "ate" (AAAA-MM-DDTHH:MM, UTC), "link"}], pelo fim."""
    now = now or datetime.now(timezone.utc)
    r = LJ.dic(LJ.ask_for("epic_gratis", "GET", tables.address("epic_free_games") + f"?locale=pt-BR&country={(here := home_country.code())}&allowCountries={here}"), "epic_gratis")
    try:
        elems = r["data"]["Catalog"]["searchStore"]["elements"]
    except (KeyError, TypeError):
        raise LJ.changed("epic_gratis") from None
    out = []
    for e in elems if isinstance(elems, list) else []:
        if not isinstance(e, dict) or not e.get("title"):
            continue
        promos = (e.get("promotions") or {}).get("promotionalOffers") if isinstance(e.get("promotions"), dict) else None
        for group in promos if isinstance(promos, list) else []:
            for o in (group or {}).get("promotionalOffers") or [] if isinstance(group, dict) else []:
                ini, end_ = moment_or_none((o or {}).get("startDate")), moment_or_none((o or {}).get("endDate"))
                pct = ((o or {}).get("discountSetting") or {}).get("discountPercentage")
                if ini and end_ and ini <= now <= end_ and pct == 0:
                    slug = _slug(e)
                    out.append({"id": str(e.get("id") or e["title"])[:80], "nome": " ".join(str(e["title"]).split())[:160],
                                "ate": end_.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M"),
                                "link": EPIC_STORE + urllib.parse.quote(slug) if slug and "mystery" not in slug.lower() else "https://store.epicgames.com/pt-BR/free-games"})
    seen_items, uniques = set(), []
    for g in sorted(out, key=lambda g: (g["ate"], g["nome"])):
        if g["id"] not in seen_items:
            seen_items.add(g["id"])
            uniques.append(g)
    return uniques


# ---------------------------------------------------------------- os textos dos avisos e da ferramenta

def price_txt(p):
    """«R$ 19,90 na Nuuvem (−75%); o menor de todos: R$ 17,90»."""
    a, m = (p or {}).get("atual"), (p or {}).get("menor")
    if not a:
        return "sem oferta agora"
    s = money(a["valor"], a["moeda"]) + (f" na {a['loja']}" if a.get("loja") else "") + (f" (−{a['corte']}%)" if a.get("corte") else "")
    if m:
        s += "; o menor de todos" if a["valor"] <= m["valor"] + 0.005 else f"; o menor de todos: {money(m['valor'], m['moeda'])}"
    return s


def until_txt(iso):
    """«até 18/12»."""
    try:
        d = datetime.fromisoformat(iso).replace(tzinfo=timezone.utc).astimezone()
    except ValueError:
        return ""
    return "até " + d.strftime("%d/%m")


def promotion_notice(items):
    """O aviso no celular: [(nome, preço)] dos que entraram em promoção."""
    if not items:
        return None
    rows = [f"• {n}: {price_txt(p)}" for n, p in items[:5]]
    if len(items) > 5:
        rows.append(f"• e mais {len(items) - 5}")
    return {"title": "Jogo em promoção" if len(items) == 1 else f"{len(items)} jogos em promoção", "message": "\n".join(rows)}


def free_notice(items):
    """O aviso dos novos grátis na Epic."""
    if not items:
        return None
    rows = [f"• {g['nome']}, {until_txt(g['ate'])}" for g in items[:5]] + ([f"• e mais {len(items) - 5}"] if len(items) > 5 else [])
    return {"title": "Grátis na Epic", "message": "\n".join(rows)}

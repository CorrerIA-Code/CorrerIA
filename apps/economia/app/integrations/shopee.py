"""A Shopee."""
import hashlib
import json
import time
import urllib.request

from ai import search_prompts
from helpers import money, text_economia as text
from integrations import keys, serpapi, web
from matching import match, size
from search import direct as search_direct, results, silent_stores
from services import shopping_list
import settings
import state
import contextlib

# ---------- Shopee Afiliados: a Open API devolve produto, preço e link, sem IA ----------
# App ID e senha ficam em /data/segredos.json, que não vai para o painel, para o HA nem para as versões.
SHOPEE_ERRORS = {
    10020: "A Shopee recusou o App ID ou a senha. Confira em affiliate.shopee.com.br › Open API.",
    10030: "A Shopee pediu para esperar: consultas demais em pouco tempo.",
    10031: "A Shopee negou o acesso a essa consulta.",
    10032: "A Shopee não reconheceu a conta de afiliado.",
    10033: "A conta de afiliado está congelada na Shopee.",
    10035: "A conta de afiliado não tem acesso à Open API. Peça o acesso em affiliate.shopee.com.br › Open API.",
}


SHOPEE_MUTED = "A Shopee não respondeu. Tente de novo."


class ShopeeError(Exception):
    pass


def shopee_keys():
    sh = keys.secret_keys().get("shopee") or {}
    app, password = str(sh.get("app_id") or "").strip(), str(sh.get("secret") or "").strip()
    return (app, password) if app and password else None


def shopee_ready():
    return shopee_keys() is not None


def shopee_enabled(cfg):
    """A Shopee pela API só com ela marcada em Mais › Lojas ›
    Online, como o AliExpress (aliexpress_enabled); desmarcada, nenhuma consulta sai, mesmo com as chaves."""
    return shopee_ready() and "shopee" in search_prompts.marked_mkts(cfg)


def shopee_query(query):
    key_list = shopee_keys()
    if not key_list:
        raise ShopeeError("Falta o App ID e a senha da Shopee em Mais › Configurações › Integrações › Mais fontes de preço.")
    app, password = key_list
    body = json.dumps({"query": query}, separators=(",", ":"), ensure_ascii=False)
    ts = str(int(time.time()))
    subscription = hashlib.sha256((app + ts + body + password).encode("utf-8")).hexdigest()
    req = urllib.request.Request(settings.SHOPEE_API, data=body.encode("utf-8"), method="POST", headers={
        "Content-Type": "application/json", "User-Agent": "EconomIA",
        "Authorization": f"SHA256 Credential={app}, Timestamp={ts}, Signature={subscription}"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(web._read_it(r, 4_000_000).decode("utf-8") or "{}")
        silent_stores._new_query["rede"] = True
    except urllib.error.HTTPError as e:
        try:
            d = json.loads(web._read_it(e, 200_000).decode("utf-8") or "{}")
        except (ValueError, OSError):
            raise ShopeeError(settings.with_reason(SHOPEE_MUTED, f"erro {e.code}")) from e
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise ShopeeError(settings.with_reason(SHOPEE_MUTED, e)) from e
    errors = d.get("errors") if isinstance(d, dict) else None
    if errors:
        e0 = errors[0] if isinstance(errors[0], dict) else {}
        code_id = (e0.get("extensions") or {}).get("code")
        with contextlib.suppress(TypeError, ValueError):
            code_id = int(code_id)
        raise ShopeeError(SHOPEE_ERRORS.get(code_id) or settings.with_reason("A Shopee recusou a consulta. Veja o motivo no Registro do EconomIA.", e0.get("message") or code_id))
    return (d.get("data") if isinstance(d, dict) else None) or {}


def shopee_products(search_term, limit=20):
    q = ("{productOfferV2(keyword: %s, sortType: 1, page: 1, limit: %d) {nodes {itemId productName priceMin priceMax "
         "productLink offerLink shopName shopType ratingStar sales priceDiscountRate} pageInfo {page limit hasNextPage}}}") % (
        json.dumps(str(search_term)[:80], ensure_ascii=False), int(limit))
    return ((shopee_query(q).get("productOfferV2") or {}).get("nodes")) or []


def testar_shopee():
    try:
        nodes = shopee_products("café 500 g", 5)
    except ShopeeError as e:
        return {"ok": False, "msg": str(e)}
    if not nodes:
        return {"ok": True, "msg": "A Shopee aceitou o App ID e a senha, mas não devolveu produtos no teste."}
    x = nodes[0]
    return {"ok": True, "msg": f"Pronta. Exemplo: {str(x.get('productName') or '')[:60]} por {money.br_price(money.number(x.get('priceMin')) or 0)}."}


def search_shopee(cfg, items=None):
    """Preço de cada item da lista na Shopee, pela Open API do Shopee Afiliados. Devolve [(categoria, parcial)]."""
    names = items or shopping_list.list_names(cfg)
    if not names or not shopee_enabled(cfg):
        return []
    state.SEARCH["etapa"] = "preços na Shopee"
    raw_list, n = [], 0
    for i, name in enumerate(names):
        try:
            nodes = shopee_products(name)
        except ShopeeError as e:
            if serpapi._api_stopped(e, names, i, "Shopee", "shopee"):
                break
            continue
        cands = []
        matches = match.home_list(name, [str(x.get("productName") or "").strip() for x in nodes], translate=False) if nodes else []
        for x, ok in zip(nodes, matches):
            pn = str(x.get("productName") or "").strip()
            price, note = money.number(x.get("priceMin")), money.number(x.get("ratingStar")) or 0
            if not pn or not price or (note and note < 4.5) or not ok or (match.SIMPLE_FOUND.get(text.norm(name)) and match.over_qualified(name, {"nome": pn})):
                continue
            cands.append({"nome": pn[:80], "preco": price, "de": None, "tam": size.name_size(pn),
                          "link": text.source_ok(x.get("productLink")) or text.source_ok(x.get("offerLink"))})
        silent_stores._searched(name, "Shopee", "achou" if cands else "nada")
        if cands:
            n += 1
            ent, _ = search_direct.build_item(name, {"Shopee": cands}, shipping="carrinho")
            raw_list.append(ent)
    settings.log(f"shopee: {n} de {len(names)} item(ns) com preço")
    serpapi._api_came("shopee", n)
    if not raw_list:
        return []
    cat, partial = results.normalize("online", {"lojas": [], "cupons": [], "ofertas": [], "lista": raw_list, "_via": "api"},
                              dict(cfg, lista=[{"produto": x} for x in names]))
    return [(cat, partial)]

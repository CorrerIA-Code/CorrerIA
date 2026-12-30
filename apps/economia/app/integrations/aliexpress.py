"""O AliExpress."""
import hashlib
import json
import re
import time
import urllib.request

from ai import search_prompts
from helpers import money, text_economia as text
from integrations import keys, serpapi, web
from matching import item_name, size
from search import direct as search_direct, results, silent_stores
from services import shopping_list
import settings
import state

# O AliExpress Afiliados: produto, preço em reais e link, sem IA. App Key e App Secret ficam em /data/segredos.json; o App Secret só entra
# na assinatura. A chamada é a do SDK oficial (IOP): POST em /sync, os parâmetros do sistema no endereço e os da consulta no corpo,
# assinados juntos (MD5 de secret + cada nome com o valor, em ordem, + secret, em maiúsculas).
ALIEXPRESS_ERRORS = {
    "InvalidAppKey": "O AliExpress não reconheceu o App Key. Confira em openservice.aliexpress.com › App Management.",
    "IncompleteSignature": "O AliExpress recusou a assinatura: confira o App Secret.",
    "InvalidSignature": "O AliExpress recusou a assinatura: confira o App Secret.",
    "ApiCallLimit": "O AliExpress pediu para esperar: consultas demais em pouco tempo.",
    "AppCallLimited": "O AliExpress pediu para esperar: consultas demais em pouco tempo.",
    "InsufficientPermission": "O EconomIA não tem acesso à API de afiliados. Peça em openservice.aliexpress.com.",
    "InvalidApi": "O EconomIA não tem acesso à API de afiliados. Peça em openservice.aliexpress.com.",
}
ALIEXPRESS_PRODUCTS = "aliexpress.affiliate.product.query"


ALIEXPRESS_MUTED = "O AliExpress não respondeu. Tente de novo."
ALIEXPRESS_REFUSAL = "O AliExpress recusou a consulta. Veja o motivo no Registro do EconomIA."


class AliExpressError(Exception):
    pass


def aliexpress_keys():
    a = keys.secret_keys().get("aliexpress") or {}
    app, password = str(a.get("app_key") or "").strip(), str(a.get("secret") or "").strip()
    return (app, password) if app and password else None


def aliexpress_ready():
    return aliexpress_keys() is not None


def aliexpress_sign(params, password):
    base = password + "".join(f"{k}{params[k]}" for k in sorted(params)) + password
    return hashlib.md5(base.encode("utf-8")).hexdigest().upper()


def aliexpress_query(method, query):
    key_list = aliexpress_keys()
    if not key_list:
        raise AliExpressError("Falta o App Key e o App Secret do AliExpress em Mais › Configurações › Integrações › Mais fontes de preço.")
    app, password = key_list
    sys = {"app_key": app, "method": method, "format": "json", "v": "2.0", "sign_method": "md5", "timestamp": str(int(time.time() * 1000))}
    query = {k: str(v) for k, v in query.items() if v not in (None, "")}
    sys["sign"] = aliexpress_sign(dict(sys, **query), password)
    req = urllib.request.Request(settings.ALIEXPRESS_API + "?" + urllib.parse.urlencode(sys), data=urllib.parse.urlencode(query).encode("utf-8"),
                                 method="POST", headers={"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8", "User-Agent": "EconomIA"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(web._read_it(r, 4_000_000).decode("utf-8") or "{}")
        silent_stores._new_query["rede"] = True
    except urllib.error.HTTPError as e:
        raise AliExpressError(settings.with_reason(ALIEXPRESS_MUTED, f"erro {e.code}")) from e
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise AliExpressError(settings.with_reason(ALIEXPRESS_MUTED, e)) from e
    d = d if isinstance(d, dict) else {}
    error = d.get("error_response")
    if isinstance(error, dict):
        code_id = str(error.get("code") or "")
        raise AliExpressError(ALIEXPRESS_ERRORS.get(code_id) or settings.with_reason(ALIEXPRESS_REFUSAL, error.get("sub_msg") or error.get("msg") or code_id))
    rr = (d.get(method.replace(".", "_") + "_response") or {}).get("resp_result")
    if not isinstance(rr, dict):
        return {}
    code_id = str(rr.get("resp_code"))
    if code_id == "405":  # "o resultado está vazio": nenhum produto
        return {}
    if code_id != "200":
        raise AliExpressError(settings.with_reason(ALIEXPRESS_REFUSAL, rr.get("resp_msg") or code_id))
    return rr.get("result") if isinstance(rr.get("result"), dict) else {}


def aliexpress_products(search_term, limit=20):
    r = aliexpress_query(ALIEXPRESS_PRODUCTS, {"keywords": str(search_term)[:80], "page_no": 1, "page_size": int(limit),
                                                  "target_currency": "BRL", "target_language": "PT", "ship_to_country": "BR"})
    ps = r.get("products")
    ps = ps.get("product") if isinstance(ps, dict) else ps
    return [p for p in ps or [] if isinstance(p, dict)]


def aliexpress_price(p):
    """O preço em reais (o da moeda pedida; outra moeda não vale)."""
    for field in ("target_sale_price", "sale_price"):
        currency = str(p.get(field + "_currency") or "BRL").upper()
        v = money.number(p.get(field))
        if v and currency == "BRL":
            return v
    return None


def aliexpress_grade(p):
    """A avaliação positiva em % ("96.5%"), ou None."""
    m = re.match(r"\s*([\d.,]+)", str(p.get("evaluate_rate") or ""))
    return money.number(m.group(1)) if m else None


def testar_aliexpress():
    try:
        ps = aliexpress_products("garrafa térmica", 5)
    except AliExpressError as e:
        return {"ok": False, "msg": str(e)}
    x = next((p for p in ps if aliexpress_price(p)), None)
    if not x:
        return {"ok": True, "msg": "O AliExpress aceitou o App Key e o App Secret, mas não devolveu produtos no teste."}
    return {"ok": True, "msg": f"Pronto. Exemplo: {str(x.get('product_title') or '')[:60]} por {money.br_price(aliexpress_price(x))}."}


def aliexpress_enabled(cfg):
    """Com as chaves e o AliExpress marcado em Mais › Lojas › Online."""
    return aliexpress_ready() and "aliexpress" in search_prompts.marked_mkts(cfg)


def search_aliexpress(cfg, items=None):
    """Preço de cada item da lista no AliExpress, pela API de afiliados. Devolve [(categoria, parcial)], como a Shopee."""
    names = items or shopping_list.list_names(cfg)
    if not names or not aliexpress_enabled(cfg):
        return []
    state.SEARCH["etapa"] = "preços no AliExpress"
    raw_list, n = [], 0
    for i, name in enumerate(names):
        try:
            ps = aliexpress_products(name)
        except AliExpressError as e:
            if serpapi._api_stopped(e, names, i, "AliExpress", "aliexpress"):
                break
            continue
        cands = []
        for x in ps:
            pn = str(x.get("product_title") or "").strip()
            price, note = aliexpress_price(x), aliexpress_grade(x)
            if not pn or not price or (note is not None and note < 90) or not item_name.combines(name, pn):
                continue
            cands.append({"nome": pn[:80], "preco": price, "de": None, "tam": size.name_size(pn), "link": text.source_ok(x.get("product_detail_url"))})
        silent_stores._searched(name, "AliExpress", "achou" if cands else "nada")
        if cands:
            n += 1
            ent, _ = search_direct.build_item(name, {"AliExpress": cands}, shipping="carrinho")
            raw_list.append(ent)
    settings.log(f"aliexpress: {n} de {len(names)} item(ns) com preço")
    serpapi._api_came("aliexpress", n)
    if not raw_list:
        return []
    cat, partial = results.normalize("online", {"lojas": [], "cupons": [], "ofertas": [], "lista": raw_list, "_via": "api"},
                              dict(cfg, lista=[{"produto": x} for x in names]))
    return [(cat, partial)]

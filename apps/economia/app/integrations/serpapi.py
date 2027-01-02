"""O SerpApi: Amazon, Google Shopping e Mercado Livre."""
import contextlib
import json
import os
import re
import urllib.request

from ai import search_prompts
from data import files as data_files
from helpers import dates, money, text_economia as text
from integrations import aliexpress, keys, serpapi_answers, shopee, store_rating, web
from search import silent_stores, store_apis
from services import restock, shopping_list
import settings
import state
from stores import house_stores, names, store_list
from shared import key_domains, mercado_livre_condition, monthly_quota, safe_files

# O SerpApi (Amazon Brasil, Google Shopping Brasil e Mercado Livre): preços pela API, sem IA. A chave fica em /data/segredos.json, com as
# opções amazon, shopping (padrão True) e ml (serpapi_ml_option). Os resultados ficam guardados por 12 h, para economizar buscas do plano
# grátis.
SERPAPI_CACHE = os.path.join(settings.DATA, "serpapi_cache.json")  # a conta do mês; as respostas, no serpapi_answers.py
SERPAPI_MUTED = "O SerpApi não respondeu. Tente de novo."
ML_NOT_SEPARATED = "O Mercado Livre não separou os produtos novos dos usados: os preços dele ficam de fora hoje."


class SerpApiError(settings.StoreApiError):
    pass


def serpapi_conf():
    s = keys.secret_keys().get("serpapi")
    return s if isinstance(s, dict) else {}


def serpapi_key():
    return str(serpapi_conf().get("key") or "").strip() or None


def _serpapi_complete(c):
    """A conta do mês com as usadas e o que resta, uma pela outra quando o SerpApi só diz uma. Sem como saber as duas, None:
    a tela conta com elas e diria «restam 0»."""
    if not isinstance(c, dict) or not c.get("mes"):
        return None
    month, used, remain = c["mes"], c.get("usadas"), c.get("restam")
    if used is None and remain is None:
        return None
    return {**c, "usadas": max(0, month - remain) if used is None else used, "restam": max(0, month - used) if remain is None else remain}


def serpapi_status():
    s = serpapi_conf()
    has = bool(str(s.get("key") or "").strip())
    quota = _serpapi_complete(monthly_quota.this_month((data_files.read_json(SERPAPI_CACHE, {}) or {}).get("_conta"), dates.today_br())) if has else None
    out = {"tem_chave": has, "amazon": s.get("amazon") is not False, "shopping": s.get("shopping") is not False, "ml": serpapi_ml_option(s),
           **keys.key_refusal("serpapi")}
    if quota:
        out["cota"] = quota
    return out


def serpapi_amazon_enabled(cfg):
    """Com a chave do SerpApi, a opção Amazon ligada e a Amazon marcada em Mais › Lojas › Online."""
    return bool(serpapi_key()) and serpapi_conf().get("amazon") is not False and "amazon" in search_prompts.marked_mkts(cfg)


def serpapi_shopping_enabled(cfg=None):
    """Com a chave do SerpApi e a opção Google Shopping ligada."""
    return bool(serpapi_key()) and serpapi_conf().get("shopping") is not False


def serpapi_ml_option(s=None):
    """A chave do Mercado Livre no cartão do SerpApi. Quem não mexeu nela começa com ela ligada só com a Amazon e o
    Google Shopping ligados: quem desligou um dos dois está poupando as buscas do plano, e esta gasta mais uma por item."""
    s = serpapi_conf() if s is None else s
    ml = s.get("ml")
    return ml if isinstance(ml, bool) else s.get("amazon") is not False and s.get("shopping") is not False


def serpapi_ml_enabled(cfg):
    """Com a chave do SerpApi, a opção Mercado Livre ligada e o Mercado Livre marcado em Mais › Lojas › Online."""
    return bool(serpapi_key()) and serpapi_ml_option() and "mercadolivre" in search_prompts.marked_mkts(cfg)


def serpapi_cep(cfg):
    d = re.sub(r"\D", "", str((cfg or {}).get("cep") or ""))
    return f"{d[:5]}-{d[5:]}" if len(d) == 8 else None


def serpapi_ask(url, params):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params),
                                 headers={"Accept": "application/json", "User-Agent": "EconomIA"})
    try:
        with key_domains.open_with_key("serpapi", req, timeout=25) as r:
            d = json.loads(web._read_it(r, 4_000_000).decode("utf-8") or "{}")
        silent_stores._new_query["rede"] = True
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise SerpApiError("O SerpApi recusou a chave. Confira em serpapi.com.") from e
        if e.code == 429:
            raise SerpApiError("Acabou o limite de buscas do SerpApi por agora. Tente de novo mais tarde.") from e
        raise SerpApiError(settings.with_reason(SERPAPI_MUTED, f"erro {e.code}")) from e
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise SerpApiError(settings.with_reason(SERPAPI_MUTED, e)) from e
    d = d if isinstance(d, dict) else {}
    error = str(d.get("error") or "").strip()
    if re.search(r"hasn.t returned any results", error, re.I):  # Respondeu, e não tem nada: não é a consulta recusada
        return {k: v for k, v in d.items() if k != "error"}
    if error:
        lo = error.lower()
        if "invalid api key" in lo or "api key" in lo:
            raise SerpApiError("O SerpApi recusou a chave. Confira em serpapi.com.")
        if "run out" in lo or "exceeded" in lo or "limit" in lo:
            raise SerpApiError("Acabou o limite de buscas do SerpApi por agora. Tente de novo mais tarde.")
        raise SerpApiError(settings.with_reason("O SerpApi recusou a consulta. Veja o motivo no Registro do EconomIA.", error))
    return d


def serpapi_account():
    key = serpapi_key()
    if not key:
        raise SerpApiError("Falta a chave do SerpApi em Mais › Configurações › Integrações › Mais fontes de preço.")
    d = serpapi_ask(settings.SERPAPI_ACCOUNT, {"api_key": key})
    remain = money.integer(d.get("total_searches_left"))
    if remain is None:
        remain = money.integer(d.get("plan_searches_left"))
    month = money.integer(d.get("searches_per_month"))
    used = money.integer(d.get("this_month_usage"))
    quota = {"usadas": used, "restam": remain, "mes": month, "renova": monthly_quota.renewal(d.get("plan_renewal_date"), dates.today_br())}
    full = _serpapi_complete(quota)
    if full:
        quota = full
        with safe_files.lock(SERPAPI_CACHE):
            data_files.write_json(SERPAPI_CACHE, dict(data_files.read_json(SERPAPI_CACHE, {}) or {}, _conta=quota))
    return quota


def serpapi_search(params, cache_key=None):
    key = serpapi_key()
    if not key:
        raise SerpApiError("Falta a chave do SerpApi em Mais › Configurações › Integrações › Mais fontes de preço.")
    with safe_files.lock(SERPAPI_CACHE):
        serpapi_answers.split(SERPAPI_CACHE)
    kept = serpapi_answers.read(cache_key) if cache_key else None
    if kept is not None:
        return kept
    d = serpapi_ask(settings.SERPAPI_API, dict(params, api_key=key))
    if cache_key:
        serpapi_answers.store(cache_key, d)
    # A nota da loja e o Testar agora perguntam no meio de uma busca: relê, para não apagar o que a outra contou enquanto esta esperava
    with safe_files.lock(SERPAPI_CACHE):
        _count_search()
    return d


def forget_answers():
    """Sem a chave, saem os preços guardados, a conta do mês e as notas das lojas."""
    serpapi_answers.clear()
    for file in (SERPAPI_CACHE, store_rating.RECLAME_AQUI):
        with contextlib.suppress(OSError):
            os.remove(file)


def _count_search():
    """Mais uma na conta do mês (chame com a trava do arquivo)."""
    cache = data_files.read_json(SERPAPI_CACHE, {}) or {}
    account = monthly_quota.this_month(cache.get("_conta"), dates.today_br()) if isinstance(cache.get("_conta"), dict) else None
    if account and account.get("mes"):
        account["usadas"] = int(account.get("usadas") or 0) + 1
        if account.get("restam") is not None:
            account["restam"] = max(0, int(account["restam"]) - 1)
        data_files.write_json(SERPAPI_CACHE, dict(cache, _conta=account))


FREE_SHIPPING = ("frete gratis", "entrega gratis", "envio gratis", "frete gratuito", "entrega gratuita", "envio gratuito", "free delivery", "free shipping")
SHIPPING_CONDITION = ("acima de", "a partir de r ", "pedidos de", "compras de", "primeira compra", "primeiro pedido", "devolu", "retir", " on ", " over ")
MIN_SHIPPING = re.compile(r"(acima de|a partir de|over|(?:pedidos|compras) de)\s*r\$\s*[\d.,]+")  # este R$ é o da compra mínima, não o do frete


def _serpapi_shipping(delivery, prime=False, has_prime=False, free_of_charge=FREE_SHIPPING):
    """0 (grátis), o valor do frete ou "carrinho" (só se vê no carrinho). O grátis com condição («em pedidos acima de R$ 79», «na primeira compra») é
    "carrinho": os R$ 79 entravam como se fossem o frete."""
    if prime and has_prime:
        return 0
    txt = " ".join(str(x) for x in delivery) if isinstance(delivery, list) else str(delivery or "")
    n = text.norm(txt)
    if any(k in n for k in free_of_charge):
        return "carrinho" if any(c in f"{n} " for c in SHIPPING_CONDITION) else 0
    m = re.search(r"r\$\s*([\d.,]+)", MIN_SHIPPING.sub(" ", txt.lower()))
    if m and money.number(m.group(1)):
        return money.number(m.group(1))
    return "carrinho"


def serpapi_amazon_products(search_term, cep=None):
    # a Amazon e o Google Shopping ficam no Brasil em qualquer casa: o preço vem na moeda do país pedido, e o EconomIA só soma reais
    params = {"engine": "amazon", "amazon_domain": "amazon.com.br", "language": "pt_BR", "k": str(search_term)[:80]}
    if cep:
        params["delivery_zip"] = cep
    d = serpapi_search(params, cache_key=f"amazon|{text.norm(search_term)}|{cep or ''}")
    return [x for x in (d.get("organic_results") or []) if isinstance(x, dict)]


def names_worth_asking(cfg, items=None):
    """Os itens que valem uma consulta do plano: os pedidos ou, na busca de tudo, os que falta comprar. Os já comprados ficam com o preço de antes."""
    if items:
        return items
    missing, every_one = restock.left_to_buy(cfg), shopping_list.list_names(cfg)
    silent_stores.SPARED.update(k for k in map(text.norm, every_one) if k not in missing)
    return [n for n in every_one if text.norm(n) in missing]


def _amazon_finds(cfg, name):
    has_prime = "prime" in ((cfg.get("online") or {}).get("assinaturas") or [])
    for x in serpapi_amazon_products(name, serpapi_cep(cfg)):
        asin = re.sub(r"[^A-Za-z0-9]", "", str(x.get("asin") or ""))[:16]
        yield {"nome": x.get("title"), "preco": money.number(x.get("extracted_price")) or money.number(x.get("price")), "de": money.number(x.get("extracted_old_price")),
               "nota": money.number(x.get("rating")), "frete": _serpapi_shipping(x.get("delivery"), bool(x.get("prime")), has_prime),
               "link": text.source_ok(x.get("link_clean") or (f"https://www.amazon.com.br/dp/{asin}/" if len(asin) == 10 else x.get("link")))}


def _ml_search(params):
    kept = f"ml|{params['filters']}|{text.norm(params['q'])}" if "filters" in params else None
    return serpapi_search({"engine": "mercado_libre", **params}, cache_key=kept)


ML_CONDITIONS = mercado_livre_condition.Conditions(os.path.join(settings.DATA, "mercado_livre_condicao.json"), _ml_search)


def serpapi_ml_products(search_term):
    """Os anúncios do Mercado Livre, só de produto novo (o filtro é o do próprio site)."""
    try:
        d = ML_CONDITIONS.ask(mercado_livre_condition.NEW, str(search_term)[:80])
    except mercado_livre_condition.NotSeparated as e:
        raise SerpApiError(ML_NOT_SEPARATED) from e
    return [x for x in (d.get("organic_results") or []) if isinstance(x, dict)]


def _link_ml(x):
    """O endereço do anúncio no Mercado Livre, sem o rastro depois do «#»; None na propaganda (o clique passa por outro endereço)
    e no que não leva ao Mercado Livre."""
    u = str(x.get("link") or "").split("#")[0]
    if "/mclics/" in u or re.match(r"https?://click", u):
        return None
    if store_rating.domain_of(u) == "mercadolivre.com.br":
        return text.source_ok(u)
    pid = str(x.get("product_id") or "")
    return f"https://www.mercadolivre.com.br/p/{pid}" if re.fullmatch(r"MLB\d{6,}", pid) else None


def _ml_finds(cfg, name):
    for x in serpapi_ml_products(name):
        link = _link_ml(x)
        if not link:
            continue
        p, src = (v if isinstance(v, dict) else {"extracted": v} for v in (x.get("price"), x.get("old_price")))
        yield {"nome": x.get("title"), "preco": money.number(p.get("extracted")) or money.number(p.get("raw")), "nota": money.number(x.get("rating")), "link": link,
               "de": money.number(src.get("extracted")) or money.number(src.get("raw")), "frete": _serpapi_shipping(x.get("shipping"), free_of_charge=("gratis",))}


# o nome, o artigo dela, se está ligada e o que ela acha
SERPAPI_STORES = {"amazon": ("Amazon", "a", serpapi_amazon_enabled, _amazon_finds), "mercadolivre": ("Mercado Livre", "o", serpapi_ml_enabled, _ml_finds)}


def search_serpapi_store(mkt, cfg, items=None):
    """O preço de cada item da lista na Amazon ou no Mercado Livre, pelo SerpApi. Devolve [(categoria, parcial)]."""
    name, article, is_enabled, findings = SERPAPI_STORES[mkt]
    name_list = names_worth_asking(cfg, items)
    if not name_list or not is_enabled(cfg):
        return []
    state.SEARCH["etapa"] = f"preços n{article} {name}"
    return store_apis.search_items(cfg, name_list, name, findings)


def via_api():
    """Os marketplaces com o preço pela API de afiliados ou pelo SerpApi, pela chave e pela opção guardadas: a tela Lojas diz de onde vem o
    preço também antes da primeira busca e quando a última não achou nada."""
    serp = bool(serpapi_key())
    return [m for m, on in (("shopee", shopee.shopee_ready()), ("aliexpress", aliexpress.aliexpress_ready()), ("amazon", serp and serpapi_conf().get("amazon") is not False),
                            ("mercadolivre", serp and serpapi_ml_option())) if on]


def _shopping_store(name):
    s = re.sub(r"\.com(\.br)?$", "", str(name or "").strip(), flags=re.I).strip()
    if not s:
        return ""
    mk = names.mkt_id(s)
    return store_list.MARKETPLACES[mk] if mk else s[:60]


def _physical_shopping(cfg, cats, already):
    """{store_key: (cat_id, nome)} das lojas físicas acompanhadas que ainda não vieram direto do site."""
    already_keys = {names.store_key(n) for cid, ns in (already or {}).items() if cid != "online" for n in ns}
    followed, out = house_stores.Followed(cfg), {}
    stores = [(cat_id, name) for cat_id, _, name, _ in followed.nearby(cats)] + [(a.get("categoria"), a["nome"]) for a in followed.added(cats)]
    for cat_id, name in stores:
        k = names.store_key(name)
        if cat_id != "online" and k not in already_keys:
            out.setdefault(k, (cat_id, name))
    return out


def serpapi_shopping_products(search_term):
    params = {"engine": "google_shopping", "google_domain": "google.com.br", "gl": "br", "hl": "pt", "q": str(search_term)[:80]}
    d = serpapi_search(params, cache_key=f"shopping|{text.norm(search_term)}")
    return [x for x in (d.get("shopping_results") or []) if isinstance(x, dict)]


def _shopping_finds(mkts, physical, name):
    """Os anúncios das lojas que a casa acompanha: os marketplaces marcados e as lojas físicas."""
    for x in serpapi_shopping_products(name):
        store = _shopping_store(x.get("source"))
        mk = names.mkt_id(store) if store else None
        where = ("online", store_list.MARKETPLACES[mk]) if mk in mkts else None if mk or not store else physical.get(names.store_key(store))
        if not where or (not mk and names.two_formats(store, where[1])):
            continue
        yield {"nome": x.get("title"), "preco": money.number(x.get("extracted_price")) or money.number(x.get("price")), "de": money.number(x.get("extracted_old_price")),
               "nota": money.number(x.get("rating")), "link": text.source_ok(x.get("product_link") or x.get("link")), "onde": where,
               "frete": _serpapi_shipping(x.get("delivery")) if where[0] == "online" else None}


def search_serpapi_shopping(cfg, cats, items=None, already=None):
    """Preços do Google Shopping Brasil (SerpApi) para os marketplaces ativos e lojas físicas acompanhadas."""
    name_list = names_worth_asking(cfg, items)
    if not name_list or not serpapi_shopping_enabled(cfg):
        return []
    mkts = set(search_prompts.marked_mkts(cfg)) if "online" in cats else set()
    physical = _physical_shopping(cfg, cats, already)
    if not mkts and not physical:
        return []  # Nenhuma loja aproveitaria o resultado, e cada item gasta uma busca do plano
    state.SEARCH["etapa"] = "preços no Google Shopping"
    return store_apis.search_items(cfg, name_list, "Google Shopping", lambda _, name: _shopping_finds(mkts, physical, name))


def testar_serpapi():
    try:
        c = serpapi_account()
    except SerpApiError as e:
        return {"ok": False, "msg": str(e)}
    used, remain, month = c.get("usadas"), c.get("restam"), c.get("mes")
    if remain is not None and month:
        if remain <= 0:
            return {"ok": False, "msg": f"A chave vale, mas acabaram as buscas deste mês ({used or month} de {month}).", "cota": c}
        return {"ok": True, "msg": f"Pronta: {used or 0} de {month} buscas usadas neste mês ({'resta' if remain == 1 else 'restam'} {remain}).", "cota": c}
    return {"ok": True, "msg": "Pronta: a chave do SerpApi foi aceita."}

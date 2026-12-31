"""O site de cada loja, pela IA e pela busca."""
import json
import os
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from ai import requests_economia as requests, usage
from data import files as data_files
from helpers import dates, text_economia as text
from integrations import keys, postal_code, quotas, web
from services import official_tables, options
import settings
from shared import api_versions, home_country, key_domains
from stores import direct as stores_direct, names, price_test, store_list, turns

AI_SITES = os.path.join(settings.DATA, "sites_ia.json")
SITES_A_TURN = 15  # lojas por Encontrar lojas: cada uma gasta a chave do Brave ou a IA da casa


def site_instructions(stores, city, uf):
    items = [f"{i}) {l['nome']}" + (f" ({l['endereco']})" if l.get("endereco") else "") for i, l in enumerate(stores, 1)]
    where = f"{city} ({uf})" if city else "a cidade do morador"
    return f"""Use a busca na web agora e ache o site oficial destas lojas de {where}, no Brasil: {'; '.join(items)}.
Para cada uma, o endereço do site da própria loja, de preferência a página de ofertas ou a loja online com preços. Não vale Instagram, Facebook, WhatsApp, iFood, Rappi, Google Maps, guias ou listas de empresas, nem marketplace. Se a loja não tiver site, null. Não invente.
Responda somente com um objeto JSON, sem texto antes ou depois: {{"lojas": [{{"n": 1, "site": "https://... ou null"}}]}}"""


BRAVE = os.environ.get("OFERTAS_BRAVE", "https://api.search.brave.com/res/{v}/web/search")  # a versão vem da tabela (shared/api_versions.py)


def brave_key():
    return str((keys.secret_keys().get("brave") or {}).get("key") or "").strip() or None


def brave_search(q, key, n=10, country=""):
    """Os resultados do Brave no país da casa; num país que o Brave não separa, os do mundo todo (ALL)."""
    req = urllib.request.Request(api_versions.address("brave_search", BRAVE) + "?" + urllib.parse.urlencode({"q": q, "country": country or home_country.code(), "search_lang": "pt-br", "count": n}),
                                 headers={"Accept": "application/json", "X-Subscription-Token": key})
    try:
        with key_domains.open_with_key("brave", req, timeout=20) as r:
            d = json.loads(web._read_it(r, 3_000_000).decode("utf-8") or "{}")
            lim, rem = quotas.brave_month_quota(r.headers)
        quotas.count_quota("brave", limit=lim, remain=rem)
    except urllib.error.HTTPError as e:
        if e.code == 422 and not country and _refused_country(e):
            return brave_search(q, key, n, "ALL")
        if e.code in (401, 403, 422):
            raise settings.SearchError(settings.with_reason("O Brave recusou a chave. Confira em Mais › Configurações › Integrações › Mais fontes de preço.", f"erro {e.code}")) from e
        if e.code == 402:
            raise settings.SearchError("O crédito do mês no Brave acabou. Confira em api-dashboard.search.brave.com.") from e
        if e.code == 429:
            raise settings.SearchError("O Brave pediu para esperar: acabou o limite de buscas do plano. Tente de novo mais tarde.") from e
        raise settings.SearchError(settings.with_reason("O Brave não respondeu. Tente de novo.", f"erro {e.code}")) from e
    return [x for x in ((d.get("web") or {}).get("results") or []) if isinstance(x, dict) and text.url_ok(x.get("url"))]


def _refused_country(e):
    """O 422 é do país, e não da chave? O Brave diz qual campo não aceitou: {"error": {"meta": {"errors": [{"loc": ["query", "country"]}]}}}."""
    try:
        said = json.loads(web._read_it(e, 100_000).decode("utf-8") or "{}")["error"]["meta"]["errors"]
        return any("country" in x["loc"] for x in said)
    except (OSError, ValueError, LookupError, TypeError):
        return False


def _is_guide(host):
    """Uma rede social, um guia ou um marketplace da tabela? O domínio inteiro («x.com») vale só para ele e o que está embaixo, senão a «drogamax.com.br»
    passaria pelo X; o pedaço («google.», «cylex») vale em qualquer parte."""
    return any(f".{host}".endswith(f".{k}") if "." in k[:-1] else k in host for k in store_list.GUIDES)


def site_via_brave(name, city, key):
    """O site da própria loja nos resultados do Brave: o primeiro que não é rede social, guia, marketplace nem site de
    encartes e que tem no endereço ou no título uma palavra do nome da loja."""
    gen = {"agropecuaria", "agropet", "agro", "veterinaria", "acougue", "padaria", "hortifruti", "comercio", "produtos",
           "drogaria", "farmacia", "supermercado", "mercado", "petshop", "center", "store", "brasil"} | set(text.norm(city).split())
    words = [w for w in names.store_key(name).split() if len(w) >= 4 and w not in gen]
    if not words:
        return None  # nome só com palavras genéricas: o resultado seria um chute
    for x in brave_search(f"{name} {city}".strip(), key):
        u = x["url"]
        host = urllib.parse.urlsplit(u).netloc.lower()
        if _is_guide(host) or not names.site_store(u):
            continue
        where = text.norm(u.replace(".", " ").replace("/", " ").replace("-", " ") + " " + str(x.get("title") or ""))
        if any(w in where.split() or w in text.norm(host).replace(" ", "") for w in words):
            return u
    return None


def testar_brave():
    ch = brave_key()
    if not ch:
        return {"ok": False, "msg": "Falta a chave do Brave."}
    try:
        r = brave_search("supermercado site oficial", ch, n=3)
    except settings.SearchError as e:
        return {"ok": False, "msg": str(e)}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "msg": settings.with_reason(settings.NO_TESTING, f"Brave: {e}")}
    c = quotas.read_quota("brave")
    return dict({"ok": True, "msg": "Pronta: o EconomIA procura o site das lojas que o mapa não traz." if r else "O Brave aceitou a chave, mas não trouxe resultados."},
                **({"cota": c} if c else {}))


def sites_by_ai(cfg, stores, force=False):
    """{nome normalizado: site} das lojas sem site no mapa. Primeiro a busca do Brave (sem IA, com chave em Integrações);
    o que faltar, pela busca na web da IA, numa pergunta só. Guardado 30 dias (também o "não tem")."""
    cache = data_files.read_json(AI_SITES, {}) or {}
    month = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(timespec="seconds")
    stale = lambda l: force or (cache.get(text.norm(l["nome"])) or {}).get("em", "") < month  # noqa: E731
    waited = lambda l: (cache.get(text.norm(l["nome"])) or {}).get("em")  # noqa: E731
    changed = False
    ch = brave_key()
    if ch:
        city, _ = postal_code.cep_city(cfg.get("cep"), data_files.read_json(settings.FLYERS, {}) or {})
        for l in turns.longest_waiting([l for l in stores if stale(l)], waited)[:SITES_A_TURN]:
            try:
                u = site_via_brave(l["nome"], city or "", ch)
            except settings.SearchError as e:
                settings.log(f"sites das lojas (Brave): {e}")
                break
            cache[text.norm(l["nome"])] = {"site": u, "em": dates.now(), "via": "brave"}
            changed = True
            settings.log(f"site de {l['nome']} pelo Brave: {u or 'não achei'}")
            time.sleep(official_tables.brave_pause())
    # a IA tenta as que ninguém achou ainda (ou que só o Brave procurou)
    missing = turns.longest_waiting([l for l in stores if stale(l) or (not (cache.get(text.norm(l["nome"])) or {}).get("site")
                                                                       and (cache.get(text.norm(l["nome"])) or {}).get("via") != "ia")], waited)[:SITES_A_TURN]
    if missing and options.is_ai_enabled(cfg):
        city, uf = postal_code.cep_city(cfg.get("cep"), data_files.read_json(settings.FLYERS, {}) or {})
        try:
            r = requests.call_ai_task(usage.task_ai("sites"), site_instructions(missing, city or "", uf or ""), usage_info="busca")
        except settings.SearchError as e:
            settings.log(f"sites das lojas: {e}")
            r = None
        if isinstance(r, dict):
            resp = {int(x["n"]): x.get("site") for x in r.get("lojas") or [] if isinstance(x, dict) and str(x.get("n", "")).isdigit()}
            for i, l in enumerate(missing, 1):
                u = resp.get(i)
                cache[text.norm(l["nome"])] = {"site": u if text.url_ok(u) and names.site_store(u) else None, "em": dates.now(), "via": "ia"}
            changed = True
            settings.log("sites das lojas pela IA: " + ", ".join(f"{l['nome']} → {cache[text.norm(l['nome'])]['site'] or 'sem site'}" for l in missing))
    if changed:
        data_files.write_json(AI_SITES, cache)
    return {k: v["site"] for k, v in cache.items() if isinstance(v, dict) and v.get("site")}


def left_to_ask(stores, cfg):
    """De quantas lojas sem site ainda vai faltar procurar o site depois desta vez, com a chave do Brave ou a IA: elas vão na frente na próxima."""
    if not brave_key() and not options.is_ai_enabled(cfg):
        return 0
    cache = data_files.read_json(AI_SITES, {}) or {}
    return max(0, sum(1 for l in stores if text.norm(l["nome"]) not in cache) - SITES_A_TURN)


def without_site(l, name, city, cfg):
    """A loja não tem site por nenhum caminho (informado, mapa, rede conhecida)?"""
    manual = next((a["site"] for a in ((cfg.get("lojas") or {}).get("adicionar") or [])
                   if isinstance(a, dict) and text.url_ok(a.get("site")) and names.same_store(text.clipped_text(a.get("nome"), 60).split(",")[0], name)), None)
    return not (manual or names.site_store(l.get("site")) or stores_direct.network_site(name, city))


def mark_sources(categories):
    """Põe em cada loja o resultado do último teste de preço (guardado à parte, sobrevive às buscas)."""
    sources = data_files.read_json(price_test.PROBE_FILE, {}) or {}
    for c in categories:
        if not isinstance(c, dict):
            continue
        name_list = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        by_cat = sources.get(c.get("id")) or {}
        if c.get("id") == "online":
            c["fontes_mkt"] = {k[4:]: v for k, v in by_cat.items() if k.startswith("mkt:") and isinstance(v, dict)}
        for l in c.get("lojas") or []:
            st = by_cat.get(text.norm(name_list.get(l.get("rede")) or ""))
            if st and st.get("como") == "instagram_novo" and l.get("instagram"):  # a busca já leu o post
                until = l.get("instagram_ate")
                st = dict(st, como="instagram", passos=["✓ Encarte do Instagram lido pela IA" + (f", vale até {datetime.fromisoformat(until).strftime('%d/%m')}." if until else ".")])
            elif st and st.get("como") == "folheto_novo" and l.get("folheto"):
                until = l.get("folheto_ate")
                st = dict(st, como="folheto", passos=["✓ Folheto da semana lido pela IA" + (f", vale até {datetime.fromisoformat(until).strftime('%d/%m')}." if until else ".")])
            if st:
                l["preco_fonte"] = st
                if st.get("site_url") and not names.site_store(l.get("site")):  # site achado pela IA: a loja passa a mostrar
                    l["site"] = st["site_url"]

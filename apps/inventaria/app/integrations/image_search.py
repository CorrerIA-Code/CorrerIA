"""As chaves de busca pela internet: código de barras, Google Vision e SerpApi."""
import base64
import http.client
import json
import os
import re
import urllib.request

from ai import photo_items
from data import files, tables
from helpers import text_inventaria as text
from integrations import web_pages
from services import market_price, news
import settings
from integrations import barcodes
from shared import api_versions, home_country, key_domains, mercado_livre_condition, monthly_quota
from shared.text import fold_symbols_words
import contextlib


def read_secrets() -> dict:
    d = files.read_json_ok(settings.SECRETS_FILE, {})  # Estragado, vale vazio
    return d if isinstance(d, dict) else {}


def write_secrets(d: dict) -> None:
    files.write_json_atomic(settings.SECRETS_FILE, d)
    with contextlib.suppress(OSError):
        os.chmod(settings.SECRETS_FILE, 0o600)


def _current_month() -> str:
    return news.news_today().isoformat()[:7]


def _current_day() -> str:
    return news.news_today().isoformat()[:10]


def si5_key() -> str | None:
    s = read_secrets().get("si5")
    return str(s.get("key") or "").strip() or None if isinstance(s, dict) else None


def si5_quota() -> dict | None:
    """As consultas de hoje, com o limite que a SI5 disse na última resposta: {usadas, limite, restam}; None antes de ela dizer."""
    d = (files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}).get("si5")
    limit = d.get("limite") if isinstance(d, dict) else None
    if type(limit) is not int or limit <= 0:
        return None
    left = min(limit, max(0, int(d.get("restam") or 0))) if d.get("dia") == _current_day() else limit
    return {"usadas": limit - left, "limite": limit, "restam": left}


def _si5_ended() -> bool:
    """A SI5 já recusou hoje por falta de consultas?"""
    d = (files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}).get("si5")
    return isinstance(d, dict) and d.get("dia") == _current_day() and d.get("acabou") is True


def _si5_keep_quota(limit: int | None, left: int | None, ended: bool) -> None:
    """Guarda o que a resposta disse; sem o limite nela, fica o de antes."""
    with settings.APIS_LOCK:
        everything = files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}
        limit = limit or (everything["si5"].get("limite") if isinstance(everything.get("si5"), dict) else None)
        if left is None:
            return
        everything["si5"] = {"dia": _current_day(), "limite": limit, "restam": left, **({"acabou": True} if ended else {})}
        files.write_json_atomic(settings.APIS_CACHE_FILE, everything)


def si5_status() -> dict:
    has = bool(si5_key())
    quota = si5_quota() if has else None
    return dict({"tem_chave": has}, **({"cota": quota} if quota else {}))


def si5_query(ean: str) -> dict | None:
    key = si5_key()
    if not key:
        return None
    if _si5_ended():
        return None
    return barcodes.query_si5(ean, key, quota=_si5_keep_quota)


def testar_si5() -> dict:
    key = si5_key()
    if not key:
        return {"ok": False, "msg": "Falta a chave da SI5 Global."}
    try:
        found = barcodes.query_si5("7891000100103", key, timeout=10, quota=_si5_keep_quota)
    except barcodes.SI5Error as e:
        return {"ok": False, "msg": e.msg}
    c = si5_quota()
    ex = f" ({found['nome']})" if isinstance(found, dict) and found.get("nome") else ""
    if not c:
        return {"ok": True, "msg": f"Pronta{ex}."}
    return {"ok": True, "msg": f"Pronta{ex}: {c['usadas']} de {c['limite']} consultas usadas hoje (restam {c['restam']}).", "cota": c}


VISION_ENDED = "As fotos do Google Cloud Vision chegaram ao limite do mês. Voltam no dia 1º."


def vision_key() -> str | None:
    v = read_secrets().get("vision")
    return str(v.get("key") or "").strip() or None if isinstance(v, dict) else None


def vision_quota() -> dict:
    """As fotos do mês: {usadas, limite, restam, padrao, gratis, proprio?}. O Google cobra por leitura, e cada foto usa duas (as páginas parecidas e as marcas),
    mas cada uma tem as suas grátis: uma foto gasta uma de cada."""
    d = (files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}).get("vision")
    used = int(d.get("usadas") or 0) if isinstance(d, dict) and d.get("mes") == _current_month() else 0
    v = read_secrets().get("vision")
    return tables.LIMITS.quota(used, v.get("limite") if isinstance(v, dict) else None)


def _vision_count() -> None:
    month = _current_month()
    with settings.APIS_LOCK:
        everything = files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}
        current = everything.get("vision") if isinstance(everything.get("vision"), dict) and everything["vision"].get("mes") == month else {"mes": month, "usadas": 0}
        current["usadas"] = int(current.get("usadas") or 0) + 1
        everything["vision"] = current
        files.write_json_atomic(settings.APIS_CACHE_FILE, everything)


def vision_status() -> dict:
    has = bool(vision_key())
    return {"tem_chave": has, **({"cota": vision_quota()} if has else {})}


def vision_analyze(img_bytes: bytes) -> dict:
    key = vision_key()
    if not key:
        raise settings.ApiError(400, "Falta a chave do Google Cloud Vision em Mais › Configurações › Integrações.")
    if not vision_quota()["restam"]:
        raise settings.ApiError(429, VISION_ENDED)
    body = {
        "requests": [{
            "image": {"content": base64.b64encode(img_bytes).decode("ascii")},
            "features": [{"type": "WEB_DETECTION", "maxResults": 8}, {"type": "LOGO_DETECTION", "maxResults": 3}],
        }]
    }
    api = api_versions.address("vision", settings.VISION_API)
    url = api + ("&" if "?" in api else "?") + urllib.parse.urlencode({"key": key})
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "InventarIA"})
    try:
        with key_domains.open_with_key("google", req, timeout=25) as r:
            d = json.loads(r.read(3_000_000).decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            msg = str(((json.loads(e.read(20000).decode("utf-8") or "{}") or {}).get("error") or {}).get("message") or "")[:140]
        except Exception:  # noqa: BLE001
            msg = ""
        settings.log.info("Google Cloud Vision: %s %s", e.code, msg)  # O texto deles, em inglês, só no Registro
        if e.code in (400, 401, 403):
            raise settings.ApiError(502, "O Google recusou a chave do Vision. Confira a chave e se a API Cloud Vision está ligada no Google Cloud.") from e
        if e.code == 429:
            raise settings.ApiError(429, "Acabou o limite do Google Cloud Vision por agora. Tente mais tarde.") from e
        raise settings.ApiError(502, "O Google Cloud Vision falhou. Tente de novo mais tarde.") from e
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log.info("Google Cloud Vision: sem resposta (%s)", e)
        raise settings.ApiError(502, "O Google Cloud Vision não respondeu. Tente de novo.") from e
    _vision_count()
    resps = d.get("responses") if isinstance(d, dict) else None
    r0 = resps[0] if isinstance(resps, list) and resps and isinstance(resps[0], dict) else {}
    if isinstance(r0.get("error"), dict):
        settings.log.info("Google Cloud Vision: %s", str(r0["error"].get("message") or "")[:140])
        raise settings.ApiError(502, "O Google Cloud Vision não conseguiu ler esta foto. Tente outra.")
    return r0


def vision_clues(img_bytes: bytes) -> str:
    """Extrai pistas curtas (logos e páginas parecidas) do Cloud Vision para enriquecer o prompt da IA."""
    r0 = vision_analyze(img_bytes)
    wd = r0.get("webDetection") if isinstance(r0.get("webDetection"), dict) else {}
    logos = [str(x.get("description") or "").strip() for x in (r0.get("logoAnnotations") or []) if isinstance(x, dict) and x.get("description")]
    pages = [re.sub(r"<[^>]+>", "", str(x.get("pageTitle") or "")).strip()[:80] for x in (wd.get("pagesWithMatchingImages") or []) if isinstance(x, dict) and x.get("pageTitle")]
    parts = []
    if logos:
        parts.append("logos: " + ", ".join(dict.fromkeys(logos[:2])))
    if pages:
        parts.append("páginas parecidas: " + "; ".join(dict.fromkeys(pages[:2])))
    return " · ".join(parts)


def vision_identify(img_bytes: bytes, is_cons: bool = False, is_an_asset: bool = False) -> dict | None:
    r0 = vision_analyze(img_bytes)
    wd = r0.get("webDetection") if isinstance(r0.get("webDetection"), dict) else {}
    logos = [str(x.get("description") or "").strip() for x in (r0.get("logoAnnotations") or []) if isinstance(x, dict) and x.get("description")]
    guesses = [str(x.get("label") or "").strip() for x in (wd.get("bestGuessLabels") or []) if isinstance(x, dict) and x.get("label")]
    ents = [str(x.get("description") or "").strip() for x in (wd.get("webEntities") or []) if isinstance(x, dict) and x.get("description") and float(x.get("score") or 0) >= 0.4]
    pages = [str(x.get("pageTitle") or "").strip() for x in (wd.get("pagesWithMatchingImages") or []) if isinstance(x, dict) and x.get("pageTitle")]
    name = (guesses[0] if guesses else (ents[0] if ents else (logos[0] if logos else ""))).strip()
    if not name:
        return None
    if logos and logos[0].lower() not in name.lower():
        name = f"{logos[0]} {name}"
    parts = []
    if logos:
        parts.append("Marca provável: " + ", ".join(dict.fromkeys(logos[:2])))
    extras = [e for e in ents if e.lower() not in name.lower()][:4]
    if extras:
        parts.append("Relacionados: " + ", ".join(extras))
    if pages:
        parts.append("Páginas parecidas: " + "; ".join(re.sub(r"<[^>]+>", "", p)[:80] for p in pages[:2]))
    summary = " · ".join(parts) or f"Identificado pelo Google Cloud Vision como {name}."
    return photo_items.identify_clean({"name": name[:200], "brand": logos[0][:60] if logos else "", "model": "", "details": summary[:1200], "resumo": summary[:1200], "cat": "", "value": 0}, is_cons, is_an_asset)


# JPEG 1x1 válido para testar a chave do Google Cloud Vision
_TEST_JPG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/"
    "wAALCAABAAEBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAACf/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AVN//2Q=="
)


def testar_vision() -> dict:
    try:
        vision_analyze(_TEST_JPG)
    except settings.ApiError as e:
        return {"ok": False, "msg": e.msg}
    c = vision_quota()
    return {"ok": True, "msg": f"Pronta: {c['usadas']} de {c['limite']} fotos usadas neste mês (restam {c['restam']}).", "cota": c}


def serpapi_conf() -> dict:
    s = read_secrets().get("serpapi")
    return s if isinstance(s, dict) else {}


def serpapi_key() -> str | None:
    return str(serpapi_conf().get("key") or "").strip() or None


def serpapi_photos_on() -> bool:
    return bool(serpapi_key()) and serpapi_conf().get("fotos") is not False


def serpapi_grocery_on() -> bool:
    return bool(serpapi_key()) and serpapi_conf().get("mercado") is not False


def serpapi_status() -> dict:
    s = serpapi_conf()
    has = bool(str(s.get("key") or "").strip())
    quota = monthly_quota.this_month((files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}).get("serpapi_conta"), _current_day()) if has else None
    out = {"tem_chave": has, "fotos": s.get("fotos") is not False, "mercado": s.get("mercado") is not False}
    if isinstance(quota, dict) and quota.get("mes"):
        out["cota"] = quota
    return out


def serpapi_ask(url: str, params: dict) -> dict:
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params),
                                 headers={"Accept": "application/json", "User-Agent": "InventarIA"})
    try:
        with key_domains.open_with_key("serpapi", req, timeout=25) as r:
            d = json.loads(r.read(4_000_000).decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise settings.ApiError(502, "O SerpApi recusou a chave. Confira em serpapi.com.") from e
        if e.code == 429:
            raise settings.ApiError(429, "Acabou o limite de buscas do SerpApi por agora. Tente de novo mais tarde.") from e
        settings.log.info("SerpApi: erro %s", e.code)
        raise settings.ApiError(502, "O SerpApi falhou. Tente de novo mais tarde.") from e
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log.info("SerpApi: sem resposta (%s)", e)
        raise settings.ApiError(502, "O SerpApi não respondeu. Tente de novo.") from e
    d = d if isinstance(d, dict) else {}
    error = str(d.get("error") or "").strip()
    if error:
        lo = error.lower()
        if "api key" in lo:
            raise settings.ApiError(502, "O SerpApi recusou a chave. Confira em serpapi.com.")
        if "run out" in lo or "exceeded" in lo or "limit" in lo:
            raise settings.ApiError(429, "Acabou o limite de buscas do SerpApi por agora. Tente de novo mais tarde.")
        if "hasn't returned any results" in lo or "no results" in lo:
            raise settings.ApiError(404, "Nenhum preço encontrado para este item. Tente com a marca e o modelo no nome.")
        settings.log.warning("SerpApi recusou a consulta: %s", error[:160])
        raise settings.ApiError(502, "O SerpApi não conseguiu fazer esta busca. Tente de novo mais tarde.")
    return d


def serpapi_account() -> dict:
    key = serpapi_key()
    if not key:
        raise settings.ApiError(400, "Falta a chave do SerpApi em Mais › Configurações › Integrações.")
    d = serpapi_ask(settings.SERPAPI_ACCOUNT, {"api_key": key})
    def _i(v):
        try:
            return int(v) if v is not None else None
        except (TypeError, ValueError):
            return None
    remain = _i(d.get("total_searches_left"))
    if remain is None:
        remain = _i(d.get("plan_searches_left"))
    month = _i(d.get("searches_per_month"))
    used = _i(d.get("this_month_usage"))
    if used is None and month is not None and remain is not None:
        used = max(0, month - remain)
    quota = {"usadas": used, "restam": remain, "mes": month, "renova": monthly_quota.renewal(d.get("plan_renewal_date"), _current_day())}
    if month:
        with settings.APIS_LOCK:
            everything = files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}
            everything["serpapi_conta"] = quota
            files.write_json_atomic(settings.APIS_CACHE_FILE, everything)
    return quota


def serpapi_search(params: dict) -> dict:
    key = serpapi_key()
    if not key:
        raise settings.ApiError(400, "Falta a chave do SerpApi em Mais › Configurações › Integrações.")
    try:
        d = serpapi_ask(settings.SERPAPI_API, dict(params, api_key=key))
    except settings.ApiError as e:
        if e.status == 404:  # A busca que não achou nada também conta no plano
            _serpapi_counted()
        raise
    _serpapi_counted()
    return d


def _serpapi_counted():
    with settings.APIS_LOCK:
        everything = files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}
        account = monthly_quota.this_month(everything.get("serpapi_conta"), _current_day())
        if isinstance(account, dict) and account.get("mes"):
            everything["serpapi_conta"] = account
            account["usadas"] = int(account.get("usadas") or 0) + 1
            if account.get("restam") is not None:
                account["restam"] = max(0, int(account["restam"]) - 1)
            files.write_json_atomic(settings.APIS_CACHE_FILE, everything)


def testar_serpapi() -> dict:
    try:
        c = serpapi_account()
    except settings.ApiError as e:
        return {"ok": False, "msg": e.msg}
    used, remain, month = c.get("usadas"), c.get("restam"), c.get("mes")
    if remain is not None and month:
        if remain <= 0:
            return {"ok": False, "msg": f"A chave vale, mas acabaram as buscas deste mês ({used or month} de {month}).", "cota": c}
        return {"ok": True, "msg": f"Pronta: {used or 0} de {month} buscas usadas neste mês (restam {remain}).", "cota": c}
    return {"ok": True, "msg": "Pronta: a chave do SerpApi foi aceita."}


def _google_of_home() -> dict:
    """O Google do país da casa, para o SerpApi: o código do Reino Unido, lá, é uk."""
    here = home_country.code().lower().replace("gb", "uk")
    return {"gl": here, "hl": "pt", **({"google_domain": "google.com.br"} if here == "br" else {})}


def serpapi_find_images(name: str, details: str = "") -> dict:
    q = " ".join(f"{name} {details}".split())[:100]
    d = serpapi_search({"engine": "google_images", **_google_of_home(), "q": q})
    pairs = []
    for x in (d.get("images_results") or [])[:16]:
        if not isinstance(x, dict):
            continue
        u = web_pages._fix_url(x.get("original") or x.get("thumbnail"))
        page = web_pages._fix_url(x.get("link")) or ""
        if u:
            pairs.append((u, page))
    if not pairs:
        raise settings.ApiError(404, "O SerpApi não achou fotos desse produto. Tente buscar só pela marca e o modelo.")
    return {"pages": [], "images": [], "pairs": pairs, "product": None}


_SERP_ACCESSORIES = frozenset({
    "capa", "capinha", "pelicula", "suporte", "base", "cabo", "fonte", "carregador",
    "controle", "peca", "reposicao", "bateria", "estojo", "case", "adaptador", "acessorio",
    "peliculas", "capas", "suportes", "cabos", "alca", "correia", "pulseira", "kit",
})
_SERP_BROKEN = frozenset({"defeito", "sucata", "quebrado", "quebrada", "queimado", "queimada", "pecas"})  # O usado que não funciona
# A peça solta de um aparelho. A palavra também aparece no aparelho inteiro («notebook tela 15,6», «placa de vídeo»): o anúncio com ela só sai da
# conta quando custa bem menos que os outros (_serp_without_parts)
_SERP_PARTS = frozenset({
    "placa", "tela", "display", "frontal", "barramento", "tcon", "carcaca", "tampa", "visor", "lente", "modulo", "flex", "conector", "dobradica",
    "teclado", "motor", "mandril", "gatilho", "botao", "resistencia", "mangueira", "filtro", "cooler", "caixa", "manual",
})
_SERP_STOP = frozenset({
    "de", "da", "do", "das", "dos", "para", "com", "sem", "em", "na", "no", "e", "ou", "a", "o",
    "branco", "branca", "preto", "preta", "cinza", "prata", "azul", "vermelho", "verde", "rosa", "dourado",
})


def _serp_tokens(s: str) -> list[str]:
    return [t for t in fold_symbols_words(s).split() if len(t) >= 2 and t not in _SERP_STOP]


# o Mercado Livre, pelo SerpApi. O anúncio não diz se é usado: cada condição é uma busca, e a etiqueta é a dela
ML_CONDITIONS = mercado_livre_condition.Conditions(settings.ML_CONDITION_FILE, lambda params: serpapi_search({"engine": "mercado_libre", **params}))


ML_NOT_SEPARATED = "O Mercado Livre ficou de fora: hoje ele não separou os usados dos novos."


def _ml_link(x: dict) -> str:
    """O endereço do anúncio no Mercado Livre. O de propaganda (click1…) vira o da página do produto; sem o código dele, ""."""
    u = web_pages._fix_url(x.get("link")) or ""
    host = (urllib.parse.urlsplit(u).hostname or "").lower()
    if (host == "mercadolivre.com.br" or host.endswith(".mercadolivre.com.br")) and not host.startswith("click"):
        return u
    pid = str(x.get("product_id") or "").strip().upper()
    return f"https://www.mercadolivre.com.br/p/{pid}" if re.fullmatch(r"MLB[A-Z]?\d{5,20}", pid) else ""


def _serp_term(it: dict) -> str:
    brand, model = str(it.get("brand") or "").strip(), str(it.get("model") or "").strip()
    return (" ".join(f"{brand} {model}".split()) if brand and model else str(it.get("name") or "").strip())[:100]


def _serp_what(title: str) -> set[str]:
    """As palavras que dizem o que está à venda. O que vem depois do «com» ou do «+» vai junto com o aparelho («parafusadeira
    com carregador e bateria»), e o que vem depois do «sem» nem isso."""
    return set(re.split(r" (?:com|c|sem|mais|inclui|acompanha) ", fold_symbols_words(str(title or "").replace(" + ", " com ")), maxsplit=1)[0].split())


def _serp_ads(item_list, search_term: str, where: str, used=None, name: str = "") -> list[dict]:
    """Os anúncios que servem para o preço, de uma busca do SerpApi. onde: a loja da busca (no Google Shopping, a loja é a do
    anúncio). usado: a condição que a busca pediu; sem ela, o que o anúncio diz. nome: o do item, que pode ser ele mesmo um
    acessório («Controle DualSense», buscado pela marca e o modelo)."""
    target = _serp_tokens(search_term)
    # códigos alfanuméricos de modelo (ex: L530E, SF100, 2024, S24) pesam forte na relevância
    codes = [t for t in target if any(c.isdigit() for c in t) and len(t) >= 3]
    my_one = set(target) | _serp_what(name)  # acessório, peça e quebrado, quando o próprio item não é
    out = []
    for x in item_list if isinstance(item_list, list) else []:
        if not isinstance(x, dict):
            continue
        price = x.get("extracted_price") if x.get("extracted_price") is not None else x.get("price")
        if isinstance(price, dict):  # o Mercado Livre: {raw, extracted, currency}
            price = price.get("extracted") if price.get("currency") in (None, "R$", "BRL") else None
        price = market_price._market_num(price)
        title = " ".join(str(x.get("title") or "").split())[:160]
        norm = fold_symbols_words(title)
        what = _serp_what(title) - my_one
        if not price or what & _SERP_ACCESSORIES or (set(norm.split()) - my_one) & _SERP_BROKEN:
            continue
        if where == "Mercado Livre":
            url = _ml_link(x)
            if not url:  # propaganda, sem o anúncio
                continue
        else:
            url = web_pages._fix_url(x.get("product_link") or x.get("link_clean") or x.get("link"))
        out.append({
            "preco": price, "url": url, "titulo": title, "onde": where,
            "loja": (" ".join(str(x.get("source") or "").split())[:80] or where) if where == "Google Shopping" else where,
            # quanto do nome do produto está no título do anúncio
            "acerto": sum(t in norm for t in target) / len(target) if target else 1.0,
            "codigo": not codes or any(c in norm for c in codes),
            "peca": bool(what & _SERP_PARTS),
            "usado": used if used is not None else bool(x.get("second_hand_condition")) or any(
                k in norm for k in ("usado", "usada", "seminovo", "seminova", "semi novo", "semi nova", "recondicionado", "recondicionada", "vitrine", "open box")),
        })
    return out


def _serp_middle(base: list[dict]) -> float:
    """A mediana de uma lista em ordem de preço: com um número par, a média dos dois do meio."""
    return (base[(len(base) - 1) // 2]["preco"] + base[len(base) // 2]["preco"]) / 2


def _serp_without_parts(item_list: list[dict]) -> list[dict]:
    """Sem os anúncios de peça, quando os outros custam mais que o dobro."""
    item_list = sorted(item_list, key=lambda a: a["preco"])
    spare_parts, integers = [a for a in item_list if a["peca"]], [a for a in item_list if not a["peca"]]
    return integers if spare_parts and integers and _serp_middle(integers) > 2 * _serp_middle(spare_parts) else item_list


def _serp_range(item_list: list[dict]) -> tuple[list[dict], float]:
    """Os anúncios em ordem de preço, sem os muito baratos e os muito caros (IQR e a faixa em volta da mediana), e a mediana.
    O corte não deixa um anúncio sozinho decidir o preço."""
    base = sorted(item_list, key=lambda a: a["preco"])
    n = len(base)
    med = _serp_middle(base)
    lo, hi = med * 0.45, med * 1.85
    if n >= 4:
        q1, q3 = base[n // 4]["preco"], base[(3 * n) // 4]["preco"]
        iqr = max(q3 - q1, med * 0.2)
        lo, hi = max(lo, q1 - 1.5 * iqr), min(hi, q3 + 1.5 * iqr)
    inside = [a for a in base if lo <= a["preco"] <= hi]
    base = inside if len(inside) > 1 else base
    return base, round(_serp_middle(base), 2)


def serpapi_find_grocery(it: dict) -> dict:
    """O preço de usado de um item pelos anúncios: o Google Shopping e os usados do Mercado Livre; com menos de dois anúncios, também
    os novos do Mercado Livre e, por fim, a Amazon (cada busca conta no plano do SerpApi). Sempre do Brasil: o preço vem na moeda do país pedido, e o InventarIA só conta em reais."""
    search_term = _serp_term(it)
    ads, mixed = [], False
    for n, (params, field, where, used) in enumerate((
            ({"engine": "google_shopping", "google_domain": "google.com.br", "gl": "br", "hl": "pt", "q": search_term}, "shopping_results", "Google Shopping", None),
            (mercado_livre_condition.USED, "organic_results", "Mercado Livre", True),
            (mercado_livre_condition.NEW, "organic_results", "Mercado Livre", False),
            ({"engine": "amazon", "amazon_domain": "amazon.com.br", "language": "pt_BR", "k": search_term}, "organic_results", "Amazon", None))):
        if n > 1 and len(ads) > 1:
            break
        try:
            item_list = (serpapi_search(params) if isinstance(params, dict) else ML_CONDITIONS.ask(params, search_term)).get(field)
        except mercado_livre_condition.NotSeparated:
            mixed = True
            continue
        except settings.ApiError as e:
            if e.status == 404:  # nada nesta loja: as outras ainda podem ter
                continue
            if ads:  # o limite acabou ou a loja não respondeu: o preço sai do que já veio
                break
            raise
        seen_items = {(fold_symbols_words(a["titulo"]), a["preco"]) for a in ads}  # o mesmo anúncio nas duas buscas conta uma vez
        ads += [a for a in _serp_ads(item_list, search_term, where, used, it.get("name")) if (fold_symbols_words(a["titulo"]), a["preco"]) not in seen_items]
    if not ads:
        raise settings.ApiError(404, "Não achei anúncios desse produto no SerpApi. Ponha a marca e o modelo e tente de novo." + (f" {ML_NOT_SEPARATED}" if mixed else ""))

    # prioriza anúncios cujo título bate de verdade com o produto (evita modelos diferentes e acessórios)
    strong = [a for a in ads if a["acerto"] >= 0.6 and a["codigo"]]
    average_list = [a for a in ads if a["acerto"] >= 0.5]
    chosen = strong if len(strong) >= 2 else (average_list if len(average_list) >= 2 else ads)
    used_items, new_ones = _serp_without_parts([a for a in chosen if a["usado"]]), _serp_without_parts([a for a in chosen if not a["usado"]])
    if new_ones:  # A menos de um quinto do preço de um novo, é uma peça ou a caixa vazia
        floor = _serp_range(new_ones)[1] / 5
        used_items = [a for a in used_items if a["preco"] >= floor]
    by_used = len(used_items) >= 2 or not new_ones  # um usado só não faz o preço, a não ser que não haja mais nada
    base, middle = _serp_range(used_items if by_used else new_ones)
    price_values = [a["preco"] for a in base]
    factor = 1 if by_used else 0.70  # só com os novos, a estimativa: 70% do preço de um novo

    def brl(v: float) -> str:  # o espaço que não quebra: o «R$» nunca fica sozinho no fim da linha
        return f"R$\u00a0{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

    def between(ps: list[float]) -> str:
        return f"entre {brl(min(ps))} e {brl(max(ps))}" if min(ps) != max(ps) else f"por {brl(ps[0])}"

    stores = [a["onde"] for a in base]
    from_where = text.list_e(("da " if o == "Amazon" else "do ") + o for o in sorted(set(stores), key=lambda o: (-stores.count(o), o)))
    how_many = f"{len(base)} {'anúncio' if len(base) == 1 else 'anúncios'} {from_where}"
    if by_used:
        summary = f"Preço de usado em {how_many}, {between(price_values)}."
        if new_ones:
            summary += f" Um novo sai {between([a['preco'] for a in _serp_range(new_ones)[0]])}."
    else:
        summary = f"Estimativa: 70% do preço de um novo, em {how_many}, {between(price_values)}."
    if mixed:
        summary += " " + ML_NOT_SEPARATED
    # as fontes: os anúncios mais perto do meio e um da outra condição, cada um com a sua etiqueta
    other_items = new_ones if by_used else used_items
    near = sorted((a for a in base if a["url"]), key=lambda a: abs(a["preco"] - middle))
    sources = near[:3 if other_items else 4] + [a for a in other_items if a["url"]][:1]
    new_item = round(_serp_range(new_ones)[1], 2) if new_ones else None  # O preço de um novo, para o Consertar ou trocar
    return market_price.market_clean({"produto": search_term, "preco_novo": new_item, "preco_medio": round(middle * factor, 2), "preco_min": round(min(price_values) * factor, 2), "preco_max": round(max(price_values) * factor, 2),
                       "resumo": summary, "fontes": [{**a, "cond": "usado" if a["usado"] else "novo"} for a in sources]})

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
from shared import mercado_livre_condition
import contextlib


def segredos_ler() -> dict:
    d = files.read_json_ok(settings.SEGREDOS_FILE, {})  # Estragado, vale vazio
    return d if isinstance(d, dict) else {}


def segredos_gravar(d: dict) -> None:
    files.write_json_atomic(settings.SEGREDOS_FILE, d)
    with contextlib.suppress(OSError):
        os.chmod(settings.SEGREDOS_FILE, 0o600)


def _mes_atual() -> str:
    return news.news_today().isoformat()[:7]


def _dia_atual() -> str:
    return news.news_today().isoformat()[:10]


def si5_chave() -> str | None:
    s = segredos_ler().get("si5")
    return str(s.get("key") or "").strip() or None if isinstance(s, dict) else None


def si5_cota() -> dict | None:
    """As consultas de hoje, com o limite que a SI5 disse na última resposta: {usadas, limite, restam}; None antes de ela dizer."""
    d = (files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}).get("si5")
    limit = d.get("limite") if isinstance(d, dict) else None
    if type(limit) is not int or limit <= 0:
        return None
    left = min(limit, max(0, int(d.get("restam") or 0))) if d.get("dia") == _dia_atual() else limit
    return {"usadas": limit - left, "limite": limit, "restam": left}


def _si5_ended() -> bool:
    """A SI5 já recusou hoje por falta de consultas?"""
    d = (files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}).get("si5")
    return isinstance(d, dict) and d.get("dia") == _dia_atual() and d.get("acabou") is True


def _si5_keep_quota(limit: int | None, left: int | None, ended: bool) -> None:
    """Guarda o que a resposta disse; sem o limite nela, fica o de antes."""
    with settings.APIS_LOCK:
        tudo = files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}
        limit = limit or (tudo["si5"].get("limite") if isinstance(tudo.get("si5"), dict) else None)
        if left is None:
            return
        tudo["si5"] = {"dia": _dia_atual(), "limite": limit, "restam": left, **({"acabou": True} if ended else {})}
        files.write_json_atomic(settings.APIS_CACHE_FILE, tudo)


def si5_estado() -> dict:
    tem = bool(si5_chave())
    cota = si5_cota() if tem else None
    return dict({"tem_chave": tem}, **({"cota": cota} if cota else {}))


def si5_consultar(ean: str) -> dict | None:
    chave = si5_chave()
    if not chave:
        return None
    if _si5_ended():
        return None
    return barcodes.consultar_si5(ean, chave, base_url=settings.SI5_API, quota=_si5_keep_quota)


def testar_si5() -> dict:
    chave = si5_chave()
    if not chave:
        return {"ok": False, "msg": "Falta a chave da SI5 Global."}
    try:
        achado = barcodes.consultar_si5("7891000100103", chave, base_url=settings.SI5_API, timeout=10, quota=_si5_keep_quota)
    except barcodes.SI5Error as e:
        return {"ok": False, "msg": e.msg}
    c = si5_cota()
    ex = f" ({achado['nome']})" if isinstance(achado, dict) and achado.get("nome") else ""
    if not c:
        return {"ok": True, "msg": f"Pronta{ex}."}
    return {"ok": True, "msg": f"Pronta{ex}: {c['usadas']} de {c['limite']} consultas usadas hoje (restam {c['restam']}).", "cota": c}


VISION_ENDED = "As fotos do Google Cloud Vision chegaram ao limite do mês. Voltam no dia 1º."


def vision_chave() -> str | None:
    v = segredos_ler().get("vision")
    return str(v.get("key") or "").strip() or None if isinstance(v, dict) else None


def vision_cota() -> dict:
    """As fotos do mês: {usadas, limite, restam, padrao, gratis, proprio?}. O Google cobra por leitura, e cada foto usa duas (as páginas parecidas e as marcas),
    mas cada uma tem as suas grátis: uma foto gasta uma de cada."""
    d = (files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}).get("vision")
    usadas = int(d.get("usadas") or 0) if isinstance(d, dict) and d.get("mes") == _mes_atual() else 0
    v = segredos_ler().get("vision")
    return tables.LIMITS.quota(usadas, v.get("limite") if isinstance(v, dict) else None)


def _vision_contar() -> None:
    mes = _mes_atual()
    with settings.APIS_LOCK:
        tudo = files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}
        atual = tudo.get("vision") if isinstance(tudo.get("vision"), dict) and tudo["vision"].get("mes") == mes else {"mes": mes, "usadas": 0}
        atual["usadas"] = int(atual.get("usadas") or 0) + 1
        tudo["vision"] = atual
        files.write_json_atomic(settings.APIS_CACHE_FILE, tudo)


def vision_estado() -> dict:
    tem = bool(vision_chave())
    return {"tem_chave": tem, **({"cota": vision_cota()} if tem else {})}


def vision_analisar(img_bytes: bytes) -> dict:
    chave = vision_chave()
    if not chave:
        raise settings.ApiError(400, "Falta a chave do Google Cloud Vision em Mais › Configurações › Integrações.")
    if not vision_cota()["restam"]:
        raise settings.ApiError(429, VISION_ENDED)
    corpo = {
        "requests": [{
            "image": {"content": base64.b64encode(img_bytes).decode("ascii")},
            "features": [{"type": "WEB_DETECTION", "maxResults": 8}, {"type": "LOGO_DETECTION", "maxResults": 3}],
        }]
    }
    url = settings.VISION_API + ("&" if "?" in settings.VISION_API else "?") + urllib.parse.urlencode({"key": chave})
    req = urllib.request.Request(url, data=json.dumps(corpo).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "InventarIA"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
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
    _vision_contar()
    resps = d.get("responses") if isinstance(d, dict) else None
    r0 = resps[0] if isinstance(resps, list) and resps and isinstance(resps[0], dict) else {}
    if isinstance(r0.get("error"), dict):
        settings.log.info("Google Cloud Vision: %s", str(r0["error"].get("message") or "")[:140])
        raise settings.ApiError(502, "O Google Cloud Vision não conseguiu ler esta foto. Tente outra.")
    return r0


def vision_pistas(img_bytes: bytes) -> str:
    """Extrai pistas curtas (logos e páginas parecidas) do Cloud Vision para enriquecer o prompt da IA."""
    r0 = vision_analisar(img_bytes)
    wd = r0.get("webDetection") if isinstance(r0.get("webDetection"), dict) else {}
    logos = [str(x.get("description") or "").strip() for x in (r0.get("logoAnnotations") or []) if isinstance(x, dict) and x.get("description")]
    pages = [re.sub(r"<[^>]+>", "", str(x.get("pageTitle") or "")).strip()[:80] for x in (wd.get("pagesWithMatchingImages") or []) if isinstance(x, dict) and x.get("pageTitle")]
    partes = []
    if logos:
        partes.append("logos: " + ", ".join(dict.fromkeys(logos[:2])))
    if pages:
        partes.append("páginas parecidas: " + "; ".join(dict.fromkeys(pages[:2])))
    return " · ".join(partes)


def vision_identificar(img_bytes: bytes, eh_cons: bool = False, eh_bem: bool = False) -> dict | None:
    r0 = vision_analisar(img_bytes)
    wd = r0.get("webDetection") if isinstance(r0.get("webDetection"), dict) else {}
    logos = [str(x.get("description") or "").strip() for x in (r0.get("logoAnnotations") or []) if isinstance(x, dict) and x.get("description")]
    guesses = [str(x.get("label") or "").strip() for x in (wd.get("bestGuessLabels") or []) if isinstance(x, dict) and x.get("label")]
    ents = [str(x.get("description") or "").strip() for x in (wd.get("webEntities") or []) if isinstance(x, dict) and x.get("description") and float(x.get("score") or 0) >= 0.4]
    pages = [str(x.get("pageTitle") or "").strip() for x in (wd.get("pagesWithMatchingImages") or []) if isinstance(x, dict) and x.get("pageTitle")]
    nome = (guesses[0] if guesses else (ents[0] if ents else (logos[0] if logos else ""))).strip()
    if not nome:
        return None
    if logos and logos[0].lower() not in nome.lower():
        nome = f"{logos[0]} {nome}"
    partes = []
    if logos:
        partes.append("Marca provável: " + ", ".join(dict.fromkeys(logos[:2])))
    extras = [e for e in ents if e.lower() not in nome.lower()][:4]
    if extras:
        partes.append("Relacionados: " + ", ".join(extras))
    if pages:
        partes.append("Páginas parecidas: " + "; ".join(re.sub(r"<[^>]+>", "", p)[:80] for p in pages[:2]))
    resumo = " · ".join(partes) or f"Identificado pelo Google Cloud Vision como {nome}."
    return photo_items.identificar_clean({"name": nome[:200], "brand": logos[0][:60] if logos else "", "model": "", "details": resumo[:1200], "resumo": resumo[:1200], "cat": "", "value": 0}, eh_cons, eh_bem)


# JPEG 1x1 válido para testar a chave do Google Cloud Vision
_TEST_JPG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/"
    "wAALCAABAAEBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAACf/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AVN//2Q=="
)


def testar_vision() -> dict:
    try:
        vision_analisar(_TEST_JPG)
    except settings.ApiError as e:
        return {"ok": False, "msg": e.msg}
    c = vision_cota()
    return {"ok": True, "msg": f"Pronta: {c['usadas']} de {c['limite']} fotos usadas neste mês (restam {c['restam']}).", "cota": c}


def serpapi_conf() -> dict:
    s = segredos_ler().get("serpapi")
    return s if isinstance(s, dict) else {}


def serpapi_chave() -> str | None:
    return str(serpapi_conf().get("key") or "").strip() or None


def serpapi_fotos_on() -> bool:
    return bool(serpapi_chave()) and serpapi_conf().get("fotos") is not False


def serpapi_mercado_on() -> bool:
    return bool(serpapi_chave()) and serpapi_conf().get("mercado") is not False


def serpapi_estado() -> dict:
    s = serpapi_conf()
    tem = bool(str(s.get("key") or "").strip())
    cota = (files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}).get("serpapi_conta") if tem else None
    out = {"tem_chave": tem, "fotos": s.get("fotos") is not False, "mercado": s.get("mercado") is not False}
    if isinstance(cota, dict) and cota.get("mes"):
        out["cota"] = cota
    return out


def serpapi_pede(url: str, params: dict) -> dict:
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params),
                                 headers={"Accept": "application/json", "User-Agent": "InventarIA"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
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
    erro = str(d.get("error") or "").strip()
    if erro:
        lo = erro.lower()
        if "api key" in lo:
            raise settings.ApiError(502, "O SerpApi recusou a chave. Confira em serpapi.com.")
        if "run out" in lo or "exceeded" in lo or "limit" in lo:
            raise settings.ApiError(429, "Acabou o limite de buscas do SerpApi por agora. Tente de novo mais tarde.")
        if "hasn't returned any results" in lo or "no results" in lo:
            raise settings.ApiError(404, "Nenhum preço encontrado para este item. Tente com a marca e o modelo no nome.")
        settings.log.warning("SerpApi recusou a consulta: %s", erro[:160])
        raise settings.ApiError(502, "O SerpApi não conseguiu fazer esta busca. Tente de novo mais tarde.")
    return d


def serpapi_conta() -> dict:
    chave = serpapi_chave()
    if not chave:
        raise settings.ApiError(400, "Falta a chave do SerpApi em Mais › Configurações › Integrações.")
    d = serpapi_pede(settings.SERPAPI_CONTA, {"api_key": chave})
    def _i(v):
        try:
            return int(v) if v is not None else None
        except (TypeError, ValueError):
            return None
    restam = _i(d.get("total_searches_left"))
    if restam is None:
        restam = _i(d.get("plan_searches_left"))
    mes = _i(d.get("searches_per_month"))
    usadas = _i(d.get("this_month_usage"))
    if usadas is None and mes is not None and restam is not None:
        usadas = max(0, mes - restam)
    cota = {"usadas": usadas, "restam": restam, "mes": mes}
    if mes:
        with settings.APIS_LOCK:
            tudo = files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}
            tudo["serpapi_conta"] = cota
            files.write_json_atomic(settings.APIS_CACHE_FILE, tudo)
    return cota


def serpapi_busca(params: dict) -> dict:
    chave = serpapi_chave()
    if not chave:
        raise settings.ApiError(400, "Falta a chave do SerpApi em Mais › Configurações › Integrações.")
    try:
        d = serpapi_pede(settings.SERPAPI_API, dict(params, api_key=chave))
    except settings.ApiError as e:
        if e.status == 404:  # A busca que não achou nada também conta no plano
            _serpapi_contou()
        raise
    _serpapi_contou()
    return d


def _serpapi_contou():
    with settings.APIS_LOCK:
        tudo = files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}
        conta = tudo.get("serpapi_conta")
        if isinstance(conta, dict) and conta.get("mes"):
            conta["usadas"] = int(conta.get("usadas") or 0) + 1
            if conta.get("restam") is not None:
                conta["restam"] = max(0, int(conta["restam"]) - 1)
            files.write_json_atomic(settings.APIS_CACHE_FILE, tudo)


def testar_serpapi() -> dict:
    try:
        c = serpapi_conta()
    except settings.ApiError as e:
        return {"ok": False, "msg": e.msg}
    usadas, restam, mes = c.get("usadas"), c.get("restam"), c.get("mes")
    if restam is not None and mes:
        if restam <= 0:
            return {"ok": False, "msg": f"A chave vale, mas acabaram as buscas deste mês ({usadas or mes} de {mes}).", "cota": c}
        return {"ok": True, "msg": f"Pronta: {usadas or 0} de {mes} buscas usadas neste mês (restam {restam}).", "cota": c}
    return {"ok": True, "msg": "Pronta: a chave do SerpApi foi aceita."}


def serpapi_find_images(name: str, details: str = "") -> dict:
    q = " ".join(f"{name} {details}".split())[:100]
    d = serpapi_busca({"engine": "google_images", "google_domain": "google.com.br", "gl": "br", "hl": "pt", "q": q})
    pares = []
    for x in (d.get("images_results") or [])[:16]:
        if not isinstance(x, dict):
            continue
        u = web_pages._fix_url(x.get("original") or x.get("thumbnail"))
        page = web_pages._fix_url(x.get("link")) or ""
        if u:
            pares.append((u, page))
    if not pares:
        raise settings.ApiError(404, "O SerpApi não achou fotos desse produto. Tente buscar só pela marca e o modelo.")
    return {"pages": [], "images": [], "pairs": pares, "product": None}


_SERP_ACESSORIOS = frozenset({
    "capa", "capinha", "pelicula", "suporte", "base", "cabo", "fonte", "carregador",
    "controle", "peca", "reposicao", "bateria", "estojo", "case", "adaptador", "acessorio",
    "peliculas", "capas", "suportes", "cabos", "alca", "correia", "pulseira", "kit",
})
_SERP_QUEBRADOS = frozenset({"defeito", "sucata", "quebrado", "quebrada", "queimado", "queimada", "pecas"})  # O usado que não funciona
# A peça solta de um aparelho. A palavra também aparece no aparelho inteiro («notebook tela 15,6», «placa de vídeo»): o anúncio com ela só sai da
# conta quando custa bem menos que os outros (_serp_sem_pecas)
_SERP_PECAS = frozenset({
    "placa", "tela", "display", "frontal", "barramento", "tcon", "carcaca", "tampa", "visor", "lente", "modulo", "flex", "conector", "dobradica",
    "teclado", "motor", "mandril", "gatilho", "botao", "resistencia", "mangueira", "filtro", "cooler", "caixa", "manual",
})
_SERP_STOP = frozenset({
    "de", "da", "do", "das", "dos", "para", "com", "sem", "em", "na", "no", "e", "ou", "a", "o",
    "branco", "branca", "preto", "preta", "cinza", "prata", "azul", "vermelho", "verde", "rosa", "dourado",
})


def _serp_norm(s: str) -> str:
    import unicodedata
    txt = unicodedata.normalize("NFKD", str(s or "").lower())
    txt = "".join(c for c in txt if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", txt).strip()


def _serp_tokens(s: str) -> list[str]:
    return [t for t in _serp_norm(s).split() if len(t) >= 2 and t not in _SERP_STOP]


# o Mercado Livre, pelo SerpApi. O anúncio não diz se é usado: cada condição é uma busca, e a etiqueta é a dela
ML_CONDITIONS = mercado_livre_condition.Conditions(settings.ML_CONDITION_FILE, lambda params: serpapi_busca({"engine": "mercado_libre", **params}))


ML_NOT_SEPARATED = "O Mercado Livre ficou de fora: hoje ele não separou os usados dos novos."


def _ml_link(x: dict) -> str:
    """O endereço do anúncio no Mercado Livre. O de propaganda (click1…) vira o da página do produto; sem o código dele, ""."""
    u = web_pages._fix_url(x.get("link")) or ""
    host = (urllib.parse.urlsplit(u).hostname or "").lower()
    if (host == "mercadolivre.com.br" or host.endswith(".mercadolivre.com.br")) and not host.startswith("click"):
        return u
    pid = str(x.get("product_id") or "").strip().upper()
    return f"https://www.mercadolivre.com.br/p/{pid}" if re.fullmatch(r"MLB[A-Z]?\d{5,20}", pid) else ""


def _serp_termo(it: dict) -> str:
    marca, modelo = str(it.get("brand") or "").strip(), str(it.get("model") or "").strip()
    return (" ".join(f"{marca} {modelo}".split()) if marca and modelo else str(it.get("name") or "").strip())[:100]


def _serp_oque(titulo: str) -> set[str]:
    """As palavras que dizem o que está à venda. O que vem depois do «com» ou do «+» vai junto com o aparelho («parafusadeira
    com carregador e bateria»), e o que vem depois do «sem» nem isso."""
    return set(re.split(r" (?:com|c|sem|mais|inclui|acompanha) ", _serp_norm(str(titulo or "").replace(" + ", " com ")), maxsplit=1)[0].split())


def _serp_anuncios(lista, termo: str, onde: str, usado=None, nome: str = "") -> list[dict]:
    """Os anúncios que servem para o preço, de uma busca do SerpApi. onde: a loja da busca (no Google Shopping, a loja é a do
    anúncio). usado: a condição que a busca pediu; sem ela, o que o anúncio diz. nome: o do item, que pode ser ele mesmo um
    acessório («Controle DualSense», buscado pela marca e o modelo)."""
    alvo = _serp_tokens(termo)
    # códigos alfanuméricos de modelo (ex: L530E, SF100, 2024, S24) pesam forte na relevância
    codigos = [t for t in alvo if any(c.isdigit() for c in t) and len(t) >= 3]
    meu = set(alvo) | _serp_oque(nome)  # acessório, peça e quebrado, quando o próprio item não é
    out = []
    for x in lista if isinstance(lista, list) else []:
        if not isinstance(x, dict):
            continue
        preco = x.get("extracted_price") if x.get("extracted_price") is not None else x.get("price")
        if isinstance(preco, dict):  # o Mercado Livre: {raw, extracted, currency}
            preco = preco.get("extracted") if preco.get("currency") in (None, "R$", "BRL") else None
        preco = market_price._merc_num(preco)
        titulo = " ".join(str(x.get("title") or "").split())[:160]
        norm = _serp_norm(titulo)
        oque = _serp_oque(titulo) - meu
        if not preco or oque & _SERP_ACESSORIOS or (set(norm.split()) - meu) & _SERP_QUEBRADOS:
            continue
        if onde == "Mercado Livre":
            url = _ml_link(x)
            if not url:  # propaganda, sem o anúncio
                continue
        else:
            url = web_pages._fix_url(x.get("product_link") or x.get("link_clean") or x.get("link"))
        out.append({
            "preco": preco, "url": url, "titulo": titulo, "onde": onde,
            "loja": (" ".join(str(x.get("source") or "").split())[:80] or onde) if onde == "Google Shopping" else onde,
            # quanto do nome do produto está no título do anúncio
            "acerto": sum(t in norm for t in alvo) / len(alvo) if alvo else 1.0,
            "codigo": not codigos or any(c in norm for c in codigos),
            "peca": bool(oque & _SERP_PECAS),
            "usado": usado if usado is not None else bool(x.get("second_hand_condition")) or any(
                k in norm for k in ("usado", "usada", "seminovo", "seminova", "semi novo", "semi nova", "recondicionado", "recondicionada", "vitrine", "open box")),
        })
    return out


def _serp_meio(base: list[dict]) -> float:
    """A mediana de uma lista em ordem de preço: com um número par, a média dos dois do meio."""
    return (base[(len(base) - 1) // 2]["preco"] + base[len(base) // 2]["preco"]) / 2


def _serp_sem_pecas(lista: list[dict]) -> list[dict]:
    """Sem os anúncios de peça, quando os outros custam mais que o dobro."""
    lista = sorted(lista, key=lambda a: a["preco"])
    pecas, inteiros = [a for a in lista if a["peca"]], [a for a in lista if not a["peca"]]
    return inteiros if pecas and inteiros and _serp_meio(inteiros) > 2 * _serp_meio(pecas) else lista


def _serp_faixa(lista: list[dict]) -> tuple[list[dict], float]:
    """Os anúncios em ordem de preço, sem os muito baratos e os muito caros (IQR e a faixa em volta da mediana), e a mediana.
    O corte não deixa um anúncio sozinho decidir o preço."""
    base = sorted(lista, key=lambda a: a["preco"])
    n = len(base)
    med = _serp_meio(base)
    lo, hi = med * 0.45, med * 1.85
    if n >= 4:
        q1, q3 = base[n // 4]["preco"], base[(3 * n) // 4]["preco"]
        iqr = max(q3 - q1, med * 0.2)
        lo, hi = max(lo, q1 - 1.5 * iqr), min(hi, q3 + 1.5 * iqr)
    dentro = [a for a in base if lo <= a["preco"] <= hi]
    base = dentro if len(dentro) > 1 else base
    return base, round(_serp_meio(base), 2)


def serpapi_find_merc(it: dict) -> dict:
    """O preço de usado de um item pelos anúncios: o Google Shopping e os usados do Mercado Livre; com menos de dois anúncios, também
    os novos do Mercado Livre e, por fim, a Amazon (cada busca conta no plano do SerpApi)."""
    termo = _serp_termo(it)
    anuncios, mixed = [], False
    for n, (params, campo, onde, usado) in enumerate((
            ({"engine": "google_shopping", "google_domain": "google.com.br", "gl": "br", "hl": "pt", "q": termo}, "shopping_results", "Google Shopping", None),
            (mercado_livre_condition.USED, "organic_results", "Mercado Livre", True),
            (mercado_livre_condition.NEW, "organic_results", "Mercado Livre", False),
            ({"engine": "amazon", "amazon_domain": "amazon.com.br", "language": "pt_BR", "k": termo}, "organic_results", "Amazon", None))):
        if n > 1 and len(anuncios) > 1:
            break
        try:
            lista = (serpapi_busca(params) if isinstance(params, dict) else ML_CONDITIONS.ask(params, termo)).get(campo)
        except mercado_livre_condition.NotSeparated:
            mixed = True
            continue
        except settings.ApiError as e:
            if e.status == 404:  # nada nesta loja: as outras ainda podem ter
                continue
            if anuncios:  # o limite acabou ou a loja não respondeu: o preço sai do que já veio
                break
            raise
        vistos = {(_serp_norm(a["titulo"]), a["preco"]) for a in anuncios}  # o mesmo anúncio nas duas buscas conta uma vez
        anuncios += [a for a in _serp_anuncios(lista, termo, onde, usado, it.get("name")) if (_serp_norm(a["titulo"]), a["preco"]) not in vistos]
    if not anuncios:
        raise settings.ApiError(404, "Não achei anúncios desse produto no SerpApi. Ponha a marca e o modelo e tente de novo." + (f" {ML_NOT_SEPARATED}" if mixed else ""))

    # prioriza anúncios cujo título bate de verdade com o produto (evita modelos diferentes e acessórios)
    fortes = [a for a in anuncios if a["acerto"] >= 0.6 and a["codigo"]]
    medios = [a for a in anuncios if a["acerto"] >= 0.5]
    escolhidos = fortes if len(fortes) >= 2 else (medios if len(medios) >= 2 else anuncios)
    usados, novos = _serp_sem_pecas([a for a in escolhidos if a["usado"]]), _serp_sem_pecas([a for a in escolhidos if not a["usado"]])
    if novos:  # A menos de um quinto do preço de um novo, é uma peça ou a caixa vazia
        piso = _serp_faixa(novos)[1] / 5
        usados = [a for a in usados if a["preco"] >= piso]
    por_usados = len(usados) >= 2 or not novos  # um usado só não faz o preço, a não ser que não haja mais nada
    base, meio = _serp_faixa(usados if por_usados else novos)
    precos = [a["preco"] for a in base]
    fator = 1 if por_usados else 0.70  # só com os novos, a estimativa: 70% do preço de um novo

    def brl(v: float) -> str:  # o espaço que não quebra: o «R$» nunca fica sozinho no fim da linha
        return f"R$\u00a0{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

    def entre(ps: list[float]) -> str:
        return f"entre {brl(min(ps))} e {brl(max(ps))}" if min(ps) != max(ps) else f"por {brl(ps[0])}"

    lojas = [a["onde"] for a in base]
    de_onde = text.lista_e(("da " if o == "Amazon" else "do ") + o for o in sorted(set(lojas), key=lambda o: (-lojas.count(o), o)))
    quantos = f"{len(base)} {'anúncio' if len(base) == 1 else 'anúncios'} {de_onde}"
    if por_usados:
        resumo = f"Preço de usado em {quantos}, {entre(precos)}."
        if novos:
            resumo += f" Um novo sai {entre([a['preco'] for a in _serp_faixa(novos)[0]])}."
    else:
        resumo = f"Estimativa: 70% do preço de um novo, em {quantos}, {entre(precos)}."
    if mixed:
        resumo += " " + ML_NOT_SEPARATED
    # as fontes: os anúncios mais perto do meio e um da outra condição, cada um com a sua etiqueta
    outros = novos if por_usados else usados
    perto = sorted((a for a in base if a["url"]), key=lambda a: abs(a["preco"] - meio))
    fontes = perto[:3 if outros else 4] + [a for a in outros if a["url"]][:1]
    novo = round(_serp_faixa(novos)[1], 2) if novos else None  # O preço de um novo, para o Consertar ou trocar
    return market_price.merc_clean({"produto": termo, "preco_novo": novo, "preco_medio": round(meio * fator, 2), "preco_min": round(min(precos) * fator, 2), "preco_max": round(max(precos) * fator, 2),
                       "resumo": resumo, "fontes": [{**a, "cond": "usado" if a["usado"] else "novo"} for a in fontes]})

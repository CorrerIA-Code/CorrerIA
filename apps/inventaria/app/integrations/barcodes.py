"""O que é o produto, pelo código de barras: SI5 Global e as bases abertas (Open Food, Beauty, Products e Pet Food Facts), com o que já
foi achado guardado por 150 dias."""
from concurrent.futures import ThreadPoolExecutor
import contextlib
import functools
import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

from data import tables
from shared import key_domains, open_facts, safe_files
from shared.nfce import valid_ean

FACTS = open_facts.OpenFacts("InventarIA", lambda: tables.address(open_facts.ADDRESS), tables.barcode_limit)
FIELDS = "product_name,product_name_pt,brands,quantity,categories_tags,image_front_url,image_url"
# A NFC-e não traz foto; as bases abertas e a SI5 Global trazem o endereço de uma, pelo código de barras. Só https, até 400 letras.
IMG_URL_RE = re.compile(r"^https://[^\s\"'<>]{8,392}$")


def image_url(v) -> str:
    u = str(v or "").strip()
    return u if IMG_URL_RE.match(u) else ""


SI5_API = os.environ.get("INV_SI5_API", "")  # só para testes, no lugar do endereço da tabela
# O achado fica 150 dias, e cada uso do mesmo EAN conta os 150 dias de novo (_renew)
EAN_CACHE_TTL = 150 * 86400
EAN_CACHE_MISS_TTL = 86400  # 1 dia para não achados (evita travar por timeout pontual)
EAN_LOCK = threading.Lock()
AT_ONCE = 40  # quantos códigos se perguntam de uma vez; os outros ficam para o próximo Identificar


class SI5Error(Exception):
    def __init__(self, status: int, msg: str):
        super().__init__(msg)
        self.status = status
        self.msg = msg


# ---------- Identificação por EAN/GTIN (SI5 Global + Open Food/Beauty/Products/Pet Facts) ----------
def _off_category(tags, source):
    if source == "Open Beauty Facts":
        return "c-higiene"
    if source == "Open Pet Food Facts":
        return "c-pets"
    t = " ".join(str(x).lower() for x in (tags or []))
    if any(k in t for k in ("clean", "deterg", "limp", "laundry", "dish")):
        return "c-limpeza"
    if any(k in t for k in ("hygiene", "soap", "shampoo", "tooth", "cosmet", "body-care")):
        return "c-higiene"
    if any(k in t for k in ("pet", "dog", "cat-food")):
        return "c-pets"
    if any(k in t for k in ("supplement", "vitamin", "medicine", "pharma")):
        return "c-farmacia"
    return "c-despensa"


def _si5_category(cat, name=""):
    t = f"{cat or ''} {name or ''}".lower()
    if any(k in t for k in ("limpez", "deterg", "desinf", "amaciant", "sabão em pó", "sabao em po", "alvejant")):
        return "c-limpeza"
    if any(k in t for k in ("higien", "cosmet", "cosmét", "perfum", "shampoo", "xampu", "sabonet", "dental", "fralda")):
        return "c-higiene"
    if any(k in t for k in ("pet", "ração", "racao", "cães", "caes", "gatos", "animal")):
        return "c-pets"
    if any(k in t for k in ("farm", "medicam", "suplement", "vitamin", "saúde", "saude")):
        return "c-farmacia"
    return "c-despensa"


SI5_SHORT_WAIT = 600


def _si5_quota(headers):
    """(limite, restam) do dia, pelos cabeçalhos da resposta; None no que não veio (https://global.si5.com.br/openapi.json)."""
    values = [str((headers.get(name) if headers else "") or "") for name in ("X-RateLimit-Limit", "X-RateLimit-Remaining")]
    return tuple(int(v) if re.fullmatch(r"\d{1,7}", v) else None for v in values)


def query_si5(ean, token, open_=None, timeout=5, base_url=None, quota=None):
    """Consulta um código EAN/GTIN na API SI5 Global (Bearer token).
    Devolve {nome, marca, quantidade, categoria, ncm, imagem_url, fonte} ou None (404).
    Levanta SI5Error em erro de autenticação, cota ou conexão. quota: quem guarda o (limite, restam, acabou) que a resposta traz."""
    code_id = valid_ean(ean)
    tok = str(token or "").strip()
    if not code_id or not tok:
        return None
    base = (base_url or SI5_API or tables.address(open_facts.SI5)).rstrip("/")
    url = f"{base}/produtos/{code_id}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {tok}",
            "Accept": "application/json",
            "User-Agent": "InventarIA-HA/1.0",
        },
    )
    fn = open_ or functools.partial(key_domains.open_with_key, "si5")
    try:
        with fn(req, timeout=timeout) as r:
            datum = json.loads(r.read(2_000_000).decode("utf-8", "replace") or "{}")
            if quota:
                quota(*_si5_quota(getattr(r, "headers", None)), False)
    except urllib.error.HTTPError as e:
        if e.code == 404:  # o que ela não tem não gasta consulta
            return None
        wait = str((e.headers.get("Retry-After") if e.headers else "") or "")
        if quota and e.code == 429 and not (wait.isdigit() and int(wait) <= SI5_SHORT_WAIT):  # pedidos rápidos demais passam em segundos; o dia, só à meia-noite
            quota(_si5_quota(e.headers)[0], 0, True)
        if e.code in (401, 403):
            raise SI5Error(e.code, "A SI5 Global recusou a chave. Confira em global.si5.com.br.") from e
        if e.code == 429:
            raise SI5Error(429, "O limite diário da SI5 Global foi atingido.") from e
        raise SI5Error(e.code, "A SI5 Global falhou. Tente de novo mais tarde.") from e
    except (urllib.error.URLError, http.client.HTTPException, OSError, TimeoutError) as e:
        raise SI5Error(502, "Não consegui falar com a SI5 Global agora.") from e
    except ValueError as e:
        raise SI5Error(502, "A SI5 Global devolveu uma resposta inválida.") from e
    if isinstance(datum.get("data"), dict):
        datum = datum["data"]
    if not isinstance(datum, dict):
        return None
    name = " ".join(str(datum.get("produto") or datum.get("descricao") or datum.get("nome") or "").split())
    brand = " ".join(str(datum.get("marca") or "").split())[:60]
    if not name:
        return None
    if brand and brand.lower() not in name.lower():
        name = f"{name} {brand}"
    name = name[:140]
    return {
        "nome": name,
        "marca": brand,
        "quantidade": "",
        "categoria": _si5_category(datum.get("categoria"), name),
        "ncm": re.sub(r"\D", "", str(datum.get("ncm") or ""))[:12],
        "imagem_url": image_url(datum.get("imagem_url") or datum.get("imagem")),
        "fonte": "SI5 Global",
    }


def _build_ean_name(prod):
    name = " ".join(str(prod.get("product_name_pt") or prod.get("product_name") or "").split())
    brand = " ".join(str(prod.get("brands") or "").split(",")[0].split())
    qty_count = " ".join(str(prod.get("quantity") or "").split())
    if not name:
        return ""
    low = name.lower()
    parts = [name]
    if brand and brand.lower() not in low:
        parts.append(brand)
    if qty_count and qty_count.lower().replace(" ", "") not in low.replace(" ", ""):
        parts.append(qty_count)
    return " ".join(parts)[:140]


def query_ean(ean, open_=None, timeout=6, si5_fn=None):
    """Consulta um código EAN/GTIN: tenta primeiro as bases abertas ilimitadas (Open Food/Beauty/Products/Pet Facts)
    e só consome a cota diária da SI5 Global nos produtos não encontrados.
    Devolve {nome, marca, quantidade, categoria, fonte} ou None (nenhuma tem). NoAnswer: as bases abertas não disseram, e a SI5 também não achou."""
    code_id = valid_ean(ean)
    if not code_id:
        return None
    no_response = None
    try:
        prod = FACTS.read(code_id, FIELDS, opener=open_, timeout=timeout)
    except open_facts.NoAnswer as e:
        prod, no_response = {}, e
    name = _build_ean_name(prod)
    if name:
        source = open_facts.base_name(prod)
        return {
            "nome": name,
            "marca": " ".join(str(prod.get("brands") or "").split(",")[0].split())[:60],
            "quantidade": " ".join(str(prod.get("quantity") or "").split())[:40],
            "categoria": _off_category(prod.get("categories_tags"), source),
            "imagem_url": image_url(prod.get("image_front_url") or prod.get("image_url")),
            "fonte": source,
        }
    if callable(si5_fn):
        try:
            found = si5_fn(code_id)
            if isinstance(found, dict) and found.get("nome"):
                return found
        except Exception:  # noqa: BLE001
            pass
    if no_response:
        raise no_response
    return None


def _read_cache(file):
    if not file:
        return {}
    return safe_files.read_dict(file)


def _write_cache(file, d):
    if not file:
        return
    with contextlib.suppress(OSError):
        os.makedirs(os.path.dirname(file), exist_ok=True)
        # limita cache a 2000 EANs mais recentes
        if len(d) > 2000:
            sorted_ = sorted(d.items(), key=lambda kv: float((kv[1] or {}).get("em") or 0), reverse=True)
            d = dict(sorted_[:2000])
        tmp = f"{file}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, file)


def _renew(cache_file, codes, now):
    """Conta o prazo de novo para os EANs achados que vieram da base local (o «em» vira agora)."""
    if not cache_file or not codes:
        return
    with EAN_LOCK:
        cache = _read_cache(cache_file)
        changed = False
        for code_id in codes:
            reg = cache.get(code_id)
            if isinstance(reg, dict) and reg.get("info") is not None:
                reg["em"] = round(now)
                changed = True
        if changed:
            _write_cache(cache_file, cache)


def fetch_ean_cached(ean, cache_file=None, open_=None, timeout=6, si5_fn=None):
    """Consulta um único EAN usando o cache local (ean_cache.json) primeiro; se não estiver válido no cache,
    busca nas bases Open Facts e na SI5 Global (se configurada) e salva o resultado no cache."""
    code_id = valid_ean(ean)
    if not code_id:
        return None
    now = time.time()
    uses_si5 = callable(si5_fn)
    with EAN_LOCK:
        cache = _read_cache(cache_file)
    reg = cache.get(code_id)
    if isinstance(reg, dict):
        ttl = EAN_CACHE_TTL if reg.get("info") is not None else EAN_CACHE_MISS_TTL
        if now - float(reg.get("em") or 0) < ttl and (reg.get("info") is not None or not uses_si5 or reg.get("si5")):
            _renew(cache_file, [code_id], now)
            return reg.get("info")
    try:
        info = query_ean(code_id, open_=open_, timeout=timeout, si5_fn=si5_fn)
    except open_facts.NoAnswer:  # não se sabe: nada a guardar
        return None
    with EAN_LOCK:
        cache = _read_cache(cache_file)
        cache[code_id] = {"em": round(now), "info": info, **({"si5": True} if uses_si5 else {})}
        _write_cache(cache_file, cache)
    return info


def apply_ean_cache(items, cache_file=None):
    """Aplica nos itens apenas o que já existe na base local de EAN (sem fazer nenhuma consulta externa).
    Devolve quantos itens foram preenchidos pela base local."""
    if not cache_file or not items:
        return 0
    now = time.time()
    with EAN_LOCK:
        cache = _read_cache(cache_file)
    findings = 0
    used_items = []
    for it in items:
        if not isinstance(it, dict) or it.get("ean_achado") or it.get("ia_achado"):
            continue
        code_id = valid_ean(it.get("ean") or it.get("codigo"))
        if not code_id:
            continue
        it["ean"] = code_id
        reg = cache.get(code_id)
        info = reg.get("info") if isinstance(reg, dict) and now - float(reg.get("em") or 0) < EAN_CACHE_TTL else None
        if isinstance(info, dict) and info.get("nome"):
            it["nome"] = info["nome"]
            it["ean_achado"] = True
            it["ean_fonte"] = info.get("fonte") or "Open Food Facts"
            if info.get("marca"):
                it["marca"] = info["marca"]
            if info.get("categoria") and it.get("destino") != "item":
                it["cat"] = info["categoria"]
            _photo_and_ncm(it, info)
            findings += 1
            used_items.append(code_id)
    _renew(cache_file, used_items, now)
    return findings


def enrich_by_ean(items, cache_file=None, open_=None, timeout=6, si5_fn=None, faltaram=None):
    """Completa o nome completo dos itens que possuem EAN válido usando SI5 Global (se configurada) e Open Facts (com cache).
    Devolve quantos itens foram identificados pelo EAN. faltaram: a lista que ganha os códigos que não deu para perguntar agora."""
    now = time.time()
    uses_si5 = callable(si5_fn)
    with EAN_LOCK:
        cache = _read_cache(cache_file)
    still_missing, used_items = [], []
    for it in items or []:
        code_id = valid_ean(it.get("ean") or it.get("codigo"))
        if not code_id:
            continue
        it["ean"] = code_id
        reg = cache.get(code_id)
        if isinstance(reg, dict):
            ttl = EAN_CACHE_TTL if reg.get("info") is not None else EAN_CACHE_MISS_TTL
            if now - float(reg.get("em") or 0) < ttl and (reg.get("info") is not None or not uses_si5 or reg.get("si5")):
                if reg.get("info") is not None and code_id not in used_items:
                    used_items.append(code_id)
                continue
        if code_id not in still_missing:
            still_missing.append(code_id)

    _renew(cache_file, used_items, now)
    new_ones = {}
    if faltaram is not None:
        faltaram += still_missing[AT_ONCE:]
    if still_missing:
        with ThreadPoolExecutor(max_workers=min(3, len(still_missing))) as pool:
            futs = {pool.submit(query_ean, code_id, open_, timeout, si5_fn): code_id for code_id in still_missing[:AT_ONCE]}
            for fut, code_id in futs.items():
                try:
                    new_ones[code_id] = fut.result()
                except open_facts.NoAnswer:  # não se sabe: fica para a próxima vez
                    if faltaram is not None:
                        faltaram.append(code_id)
                except Exception:  # noqa: BLE001
                    new_ones[code_id] = None
        with EAN_LOCK:
            cache = _read_cache(cache_file)
            for code_id, info in new_ones.items():
                cache[code_id] = {"em": round(now), "info": info, **({"si5": True} if uses_si5 else {})}
            _write_cache(cache_file, cache)

    findings = 0
    for it in items or []:
        code_id = it.get("ean") or ""
        reg = cache.get(code_id) if code_id else None
        info = reg.get("info") if isinstance(reg, dict) else None
        if isinstance(info, dict) and info.get("nome"):
            it["nome"] = info["nome"]
            it["ean_achado"] = True
            it["ean_fonte"] = info.get("fonte") or "Open Food Facts"
            if info.get("marca"):
                it["marca"] = info["marca"]
            if info.get("categoria") and it.get("destino") != "item":
                it["cat"] = info["categoria"]
            _photo_and_ncm(it, info)
            findings += 1
    return findings


def _photo_and_ncm(it, info):
    """O produto achado pelo código de barras tem foto (a tela mostra e o Adicionar guarda) e, na SI5, o NCM."""
    if image_url(info.get("imagem_url")):
        it["foto"] = True
    if not it.get("ncm") and re.sub(r"\D", "", str(info.get("ncm") or "")):
        it["ncm"] = re.sub(r"\D", "", str(info["ncm"]))[:8]


def ean_photo(ean, cache_file=None) -> str:
    """O endereço da foto do produto guardado na base local do código de barras ('' sem ela)."""
    code_id = valid_ean(ean)
    if not code_id or not cache_file:
        return ""
    with EAN_LOCK:
        reg = _read_cache(cache_file).get(code_id)
    info = reg.get("info") if isinstance(reg, dict) else None
    return image_url(info.get("imagem_url")) if isinstance(info, dict) else ""

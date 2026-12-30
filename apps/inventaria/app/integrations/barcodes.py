"""O que é o produto, pelo código de barras: SI5 Global e as bases abertas (Open Food, Beauty, Products e Pet Food Facts), com o que já
foi achado guardado por 150 dias."""
from concurrent.futures import ThreadPoolExecutor
import contextlib
import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

from data import tables
from shared import open_facts
from shared.nfce import ean_valido

FACTS = open_facts.OpenFacts("InventarIA", lambda: tables.address(open_facts.ADDRESS), tables.barcode_limit)
FIELDS = "product_name,product_name_pt,brands,quantity,categories_tags,image_front_url,image_url"
# A NFC-e não traz foto; as bases abertas e a SI5 Global trazem o endereço de uma, pelo código de barras. Só https, até 400 letras.
IMG_URL_RE = re.compile(r"^https://[^\s\"'<>]{8,392}$")


def imagem_url(v) -> str:
    u = str(v or "").strip()
    return u if IMG_URL_RE.match(u) else ""


SI5_API = os.environ.get("INV_SI5_API", "")  # só para testes, no lugar do endereço da tabela
# O achado fica 150 dias, e cada uso do mesmo EAN conta os 150 dias de novo (_renovar)
EAN_CACHE_TTL = 150 * 86400
EAN_CACHE_MISS_TTL = 86400  # 1 dia para não achados (evita travar por timeout pontual)
EAN_LOCK = threading.Lock()


class SI5Error(Exception):
    def __init__(self, status: int, msg: str):
        super().__init__(msg)
        self.status = status
        self.msg = msg


# ---------- Identificação por EAN/GTIN (SI5 Global + Open Food/Beauty/Products/Pet Facts) ----------
def _categoria_off(tags, fonte):
    if fonte == "Open Beauty Facts":
        return "c-higiene"
    if fonte == "Open Pet Food Facts":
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


def _categoria_si5(cat, nome=""):
    t = f"{cat or ''} {nome or ''}".lower()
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


def consultar_si5(ean, token, abrir=None, timeout=5, base_url=None, quota=None):
    """Consulta um código EAN/GTIN na API SI5 Global (Bearer token).
    Devolve {nome, marca, quantidade, categoria, ncm, imagem_url, fonte} ou None (404).
    Levanta SI5Error em erro de autenticação, cota ou conexão. quota: quem guarda o (limite, restam, acabou) que a resposta traz."""
    cod = ean_valido(ean)
    tok = str(token or "").strip()
    if not cod or not tok:
        return None
    base = (base_url or SI5_API or tables.address(open_facts.SI5)).rstrip("/")
    url = f"{base}/produtos/{cod}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {tok}",
            "Accept": "application/json",
            "User-Agent": "InventarIA-HA/1.0",
        },
    )
    fn = abrir or urllib.request.urlopen
    try:
        with fn(req, timeout=timeout) as r:
            dado = json.loads(r.read(2_000_000).decode("utf-8", "replace") or "{}")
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
    if isinstance(dado.get("data"), dict):
        dado = dado["data"]
    if not isinstance(dado, dict):
        return None
    nome = " ".join(str(dado.get("produto") or dado.get("descricao") or dado.get("nome") or "").split())
    marca = " ".join(str(dado.get("marca") or "").split())[:60]
    if not nome:
        return None
    if marca and marca.lower() not in nome.lower():
        nome = f"{nome} {marca}"
    nome = nome[:140]
    return {
        "nome": nome,
        "marca": marca,
        "quantidade": "",
        "categoria": _categoria_si5(dado.get("categoria"), nome),
        "ncm": re.sub(r"\D", "", str(dado.get("ncm") or ""))[:12],
        "imagem_url": imagem_url(dado.get("imagem_url") or dado.get("imagem")),
        "fonte": "SI5 Global",
    }


def _montar_nome_ean(prod):
    nome = " ".join(str(prod.get("product_name_pt") or prod.get("product_name") or "").split())
    marca = " ".join(str(prod.get("brands") or "").split(",")[0].split())
    qtd = " ".join(str(prod.get("quantity") or "").split())
    if not nome:
        return ""
    baixo = nome.lower()
    partes = [nome]
    if marca and marca.lower() not in baixo:
        partes.append(marca)
    if qtd and qtd.lower().replace(" ", "") not in baixo.replace(" ", ""):
        partes.append(qtd)
    return " ".join(partes)[:140]


def consultar_ean(ean, abrir=None, timeout=6, si5_fn=None):
    """Consulta um código EAN/GTIN: tenta primeiro as bases abertas ilimitadas (Open Food/Beauty/Products/Pet Facts)
    e só consome a cota diária da SI5 Global nos produtos não encontrados.
    Devolve {nome, marca, quantidade, categoria, fonte} ou None (nenhuma tem). NoAnswer: as bases abertas não disseram, e a SI5 também não achou."""
    cod = ean_valido(ean)
    if not cod:
        return None
    sem_resposta = None
    try:
        prod = FACTS.read(cod, FIELDS, opener=abrir, timeout=timeout)
    except open_facts.NoAnswer as e:
        prod, sem_resposta = {}, e
    nome = _montar_nome_ean(prod)
    if nome:
        fonte = open_facts.base_name(prod)
        return {
            "nome": nome,
            "marca": " ".join(str(prod.get("brands") or "").split(",")[0].split())[:60],
            "quantidade": " ".join(str(prod.get("quantity") or "").split())[:40],
            "categoria": _categoria_off(prod.get("categories_tags"), fonte),
            "imagem_url": imagem_url(prod.get("image_front_url") or prod.get("image_url")),
            "fonte": fonte,
        }
    if callable(si5_fn):
        try:
            achado = si5_fn(cod)
            if isinstance(achado, dict) and achado.get("nome"):
                return achado
        except Exception:  # noqa: BLE001
            pass
    if sem_resposta:
        raise sem_resposta
    return None


def _ler_cache(arq):
    if not arq:
        return {}
    try:
        with open(arq, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _gravar_cache(arq, d):
    if not arq:
        return
    with contextlib.suppress(OSError):
        os.makedirs(os.path.dirname(arq), exist_ok=True)
        # limita cache a 2000 EANs mais recentes
        if len(d) > 2000:
            ordenado = sorted(d.items(), key=lambda kv: float((kv[1] or {}).get("em") or 0), reverse=True)
            d = dict(ordenado[:2000])
        tmp = f"{arq}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, arq)


def _renovar(cache_arq, cods, agora):
    """Conta o prazo de novo para os EANs achados que vieram da base local (o «em» vira agora)."""
    if not cache_arq or not cods:
        return
    with EAN_LOCK:
        cache = _ler_cache(cache_arq)
        mudou = False
        for cod in cods:
            reg = cache.get(cod)
            if isinstance(reg, dict) and reg.get("info") is not None:
                reg["em"] = round(agora)
                mudou = True
        if mudou:
            _gravar_cache(cache_arq, cache)


def buscar_ean_com_cache(ean, cache_arq=None, abrir=None, timeout=6, si5_fn=None):
    """Consulta um único EAN usando o cache local (ean_cache.json) primeiro; se não estiver válido no cache,
    busca nas bases Open Facts e na SI5 Global (se configurada) e salva o resultado no cache."""
    cod = ean_valido(ean)
    if not cod:
        return None
    agora = time.time()
    usa_si5 = callable(si5_fn)
    with EAN_LOCK:
        cache = _ler_cache(cache_arq)
    reg = cache.get(cod)
    if isinstance(reg, dict):
        ttl = EAN_CACHE_TTL if reg.get("info") is not None else EAN_CACHE_MISS_TTL
        if agora - float(reg.get("em") or 0) < ttl and (reg.get("info") is not None or not usa_si5 or reg.get("si5")):
            _renovar(cache_arq, [cod], agora)
            return reg.get("info")
    try:
        info = consultar_ean(cod, abrir=abrir, timeout=timeout, si5_fn=si5_fn)
    except open_facts.NoAnswer:  # não se sabe: nada a guardar
        return None
    with EAN_LOCK:
        cache = _ler_cache(cache_arq)
        cache[cod] = {"em": round(agora), "info": info, **({"si5": True} if usa_si5 else {})}
        _gravar_cache(cache_arq, cache)
    return info


def aplicar_cache_ean(itens, cache_arq=None):
    """Aplica nos itens apenas o que já existe na base local de EAN (sem fazer nenhuma consulta externa).
    Devolve quantos itens foram preenchidos pela base local."""
    if not cache_arq or not itens:
        return 0
    agora = time.time()
    with EAN_LOCK:
        cache = _ler_cache(cache_arq)
    achados = 0
    usados = []
    for it in itens:
        if not isinstance(it, dict) or it.get("ean_achado") or it.get("ia_achado"):
            continue
        cod = ean_valido(it.get("ean") or it.get("codigo"))
        if not cod:
            continue
        it["ean"] = cod
        reg = cache.get(cod)
        info = reg.get("info") if isinstance(reg, dict) and agora - float(reg.get("em") or 0) < EAN_CACHE_TTL else None
        if isinstance(info, dict) and info.get("nome"):
            it["nome"] = info["nome"]
            it["ean_achado"] = True
            it["ean_fonte"] = info.get("fonte") or "Open Food Facts"
            if info.get("marca"):
                it["marca"] = info["marca"]
            if info.get("categoria") and it.get("destino") != "item":
                it["cat"] = info["categoria"]
            _foto_e_ncm(it, info)
            achados += 1
            usados.append(cod)
    _renovar(cache_arq, usados, agora)
    return achados


def enriquecer_por_ean(itens, cache_arq=None, abrir=None, timeout=6, si5_fn=None, faltaram=None):
    """Completa o nome completo dos itens que possuem EAN válido usando SI5 Global (se configurada) e Open Facts (com cache).
    Devolve quantos itens foram identificados pelo EAN. faltaram: a lista que ganha os códigos que não deu para perguntar agora."""
    agora = time.time()
    usa_si5 = callable(si5_fn)
    with EAN_LOCK:
        cache = _ler_cache(cache_arq)
    faltam, usados = [], []
    for it in itens or []:
        cod = ean_valido(it.get("ean") or it.get("codigo"))
        if not cod:
            continue
        it["ean"] = cod
        reg = cache.get(cod)
        if isinstance(reg, dict):
            ttl = EAN_CACHE_TTL if reg.get("info") is not None else EAN_CACHE_MISS_TTL
            if agora - float(reg.get("em") or 0) < ttl and (reg.get("info") is not None or not usa_si5 or reg.get("si5")):
                if reg.get("info") is not None and cod not in usados:
                    usados.append(cod)
                continue
        if cod not in faltam:
            faltam.append(cod)

    _renovar(cache_arq, usados, agora)
    novos = {}
    if faltam:
        with ThreadPoolExecutor(max_workers=min(3, len(faltam))) as pool:
            futs = {pool.submit(consultar_ean, cod, abrir, timeout, si5_fn): cod for cod in faltam[:40]}
            for fut, cod in futs.items():
                try:
                    novos[cod] = fut.result()
                except open_facts.NoAnswer:  # não se sabe: fica para a próxima vez
                    if faltaram is not None:
                        faltaram.append(cod)
                except Exception:  # noqa: BLE001
                    novos[cod] = None
        with EAN_LOCK:
            cache = _ler_cache(cache_arq)
            for cod, info in novos.items():
                cache[cod] = {"em": round(agora), "info": info, **({"si5": True} if usa_si5 else {})}
            _gravar_cache(cache_arq, cache)

    achados = 0
    for it in itens or []:
        cod = it.get("ean") or ""
        reg = cache.get(cod) if cod else None
        info = reg.get("info") if isinstance(reg, dict) else None
        if isinstance(info, dict) and info.get("nome"):
            it["nome"] = info["nome"]
            it["ean_achado"] = True
            it["ean_fonte"] = info.get("fonte") or "Open Food Facts"
            if info.get("marca"):
                it["marca"] = info["marca"]
            if info.get("categoria") and it.get("destino") != "item":
                it["cat"] = info["categoria"]
            _foto_e_ncm(it, info)
            achados += 1
    return achados


def _foto_e_ncm(it, info):
    """O produto achado pelo código de barras tem foto (a tela mostra e o Adicionar guarda) e, na SI5, o NCM."""
    if imagem_url(info.get("imagem_url")):
        it["foto"] = True
    if not it.get("ncm") and re.sub(r"\D", "", str(info.get("ncm") or "")):
        it["ncm"] = re.sub(r"\D", "", str(info["ncm"]))[:8]


def foto_do_ean(ean, cache_arq=None) -> str:
    """O endereço da foto do produto guardado na base local do código de barras ('' sem ela)."""
    cod = ean_valido(ean)
    if not cod or not cache_arq:
        return ""
    with EAN_LOCK:
        reg = _ler_cache(cache_arq).get(cod)
    info = reg.get("info") if isinstance(reg, dict) else None
    return imagem_url(info.get("imagem_url")) if isinstance(info, dict) else ""

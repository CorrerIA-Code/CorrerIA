"""A busca com fonte: as respostas de hoje, com as páginas de onde vieram. A chave fica no CorrerIA (share/correria/central.json, sem
segredo; o pedido vai a ele com a chave do correria.json daqui). O central.json lista em buscar.ia as IAs que buscam, e o pedido pode
levar "ia"; sem a lista (um CorrerIA antigo), só o Gemini, sem o "ia".

Daqui só saem a marca, o modelo e a categoria do item: nunca o nome, os detalhes, o cômodo, o valor, quem cadastrou, o número de série, o
IMEI ou o telefone (pergunta recebe só os três; limpo tira o que parece um deles). A resposta fica 30 dias por marca e modelo em
/data/busca.json, junto das conferências de recall (recall_new)."""
from __future__ import annotations

import contextlib
import http.client
import json
import re
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timedelta

CACHE_DAYS = 30
CACHE_MAX = 400
ROUTE_RE = re.compile(r"/api/[A-Za-z0-9/_-]{1,80}")
AIS = ("correria.claude", "correria.gemini", "correria.chatgpt")  # As IAs da busca com fonte (o buscar.ia do central.json)
NAMES = {"correria.claude": "Claude", "correria.gemini": "Gemini", "correria.chatgpt": "ChatGPT"}
# a central desligada no CorrerIA (o 403 de lá) ou sem a busca no central.json: o que fazer, com o caminho da tela de lá
ENABLE_IN_CORRERIA = "No CorrerIA, ligue Dividir com os outros módulos em Configurações › Integrações › Chaves para os módulos."
# o que nunca sai daqui, nem guardado na marca ou no modelo: 7 dígitos ou mais (série, IMEI, telefone) e as palavras deles
LONG_NUM = re.compile(r"\d(?:[\s.\-/]?\d){6,}")
FORBIDDEN_WORD = re.compile(r"\b(?:imei|n[uú]mero de s[eé]rie|serial|s/?n|tel(?:efone)?|cpf|cnpj)\b", re.I)


class Err(Exception):
    """Um erro para a tela (status e a frase); espera: os segundos que o CorrerIA pediu (429)."""

    def __init__(self, status: int, msg: str, waits: int | None = None):
        super().__init__(msg)
        self.status, self.msg, self.waits = status, msg, waits


def cleaned(v, n: int = 60) -> str:
    """A marca ou o modelo, numa linha; "" quando parece um número de série, um IMEI ou um telefone."""
    t = " ".join(str(v or "").split())[:n]
    return "" if LONG_NUM.search(t) or FORBIDDEN_WORD.search(t) else t


def forbidden(v) -> bool:
    """O texto escrito tem cara de número de série, IMEI ou telefone (a marca e o modelo recusam)."""
    t = " ".join(str(v or "").split())
    return bool(t) and not cleaned(t, 10_000)


def fold(t) -> str:
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9]+", t))


def key_of(brand, model) -> str:
    """A chave do cache: a mesma marca e o mesmo modelo, sem acento, maiúscula nem pontuação."""
    m = fold(model).replace(" ", "")  # AB-123, AB 123 e AB123 são o mesmo modelo
    return f"{fold(brand)}|{m}" if m else ""


def question(brand, model, category, stashes: str = "") -> tuple[str, str]:
    """(a pergunta, as instruções): só a marca, o modelo e a categoria do item."""
    brand, model, category = cleaned(brand), cleaned(model), cleaned(category, 40)
    p = f"Marca: {brand or 'não informada'}\nModelo: {model}\nCategoria: {category or 'não informada'}"
    instr = "\n".join(x for x in [
        stashes,
        "Procure na web, com a busca do Google, o manual oficial deste produto e se há recall dele no Brasil.",
        ("- Manual: prefira o PDF no site do fabricante; senão, a página oficial de suporte ou de downloads do modelo. "
        "Nunca um site de terceiros que cobra ou pede cadastro."),
        ("- Recall: os avisos de recall da Senacon (Ministério da Justiça, consumidor.gov.br e o portal de recalls), dos "
        "Procons e do site do fabricante no Brasil. Só conta o recall deste modelo (ou de um lote dele)."),
        "Responda só com um JSON, sem texto antes ou depois:",
        '{"resumo": "", "manual": {"url": "", "titulo": ""}, "recall": {"ha": false, "resumo": "", "url": ""}}',
        "- resumo: até 3 frases curtas em português do Brasil, para quem tem o produto em casa.",
        "- manual.url: o endereço do manual que você abriu na busca (vazio se não achou). manual.titulo: o nome do arquivo ou da página.",
        ("- recall.ha: true só com um aviso de recall deste modelo no Brasil; recall.resumo: o defeito e o que fazer; "
        "recall.url: o aviso."),
        "Não invente endereços: só os que apareceram na busca.",
    ] if x)
    return p, instr


def read_json(text) -> dict | None:
    """O primeiro objeto JSON do texto (com ou sem a cerca ```json)."""
    t = str(text or "")
    i = t.find("{")
    while i >= 0:
        with contextlib.suppress(ValueError):
            v, _ = json.JSONDecoder(strict=False).raw_decode(t[i:])
            if isinstance(v, dict):
                return v
        i = t.find("{", i + 1)
    return None


def _url(v) -> str:
    u = str(v or "").strip()
    return u if re.fullmatch(r"https?://[^\s<>\"']{4,600}", u) else ""


def _txt(v, n) -> str:
    return " ".join(str(v or "").split())[:n]


def site_of(url: str) -> str:
    m = re.match(r"https?://(?:www\.)?([^/:?#]+)", url or "")
    return m.group(1) if m else ""


def response(text, data=None, sources=None) -> dict:
    """A resposta para a tela, sempre do mesmo jeito: {resumo, manual: {url, titulo} | None, recall: {ha: True | False |
    None, resumo, url}, fontes: [{titulo, url}]}. ha None: a resposta não disse."""
    d = data if isinstance(data, dict) else read_json(text) or {}
    man = d.get("manual") if isinstance(d.get("manual"), dict) else {}
    rec = d.get("recall") if isinstance(d.get("recall"), dict) else {}
    mu = _url(man.get("url"))
    ru = _url(rec.get("url"))
    ha = rec.get("ha") if isinstance(rec.get("ha"), bool) else None
    summary = _txt(d.get("resumo"), 600) or ("" if d else _txt(text, 600))
    seen_items, fs = set(), []
    for f in (sources if isinstance(sources, list) else []):
        if not isinstance(f, dict):
            continue
        u = _url(f.get("url") or f.get("uri"))
        if u and u not in seen_items:
            seen_items.add(u)
            fs.append({"titulo": _txt(f.get("titulo") or f.get("title"), 120) or site_of(u), "url": u})
        if len(fs) >= 8:
            break
    return {"resumo": summary,
            "manual": {"url": mu, "titulo": _txt(man.get("titulo"), 160) or site_of(mu)} if mu else None,
            "recall": {"ha": ha, "resumo": _txt(rec.get("resumo"), 400) if ha else "", "url": ru if ha else ""},
            "fontes": fs}


def links(r: dict) -> set[str]:
    """Os endereços que a resposta trouxe (o manual, o recall e as fontes): só um deles pode ser guardado no item."""
    out = {f["url"] for f in r.get("fontes") or [] if isinstance(f, dict) and f.get("url")}
    for k in ("manual", "recall"):
        if isinstance(r.get(k), dict) and r[k].get("url"):
            out.add(r[k]["url"])
    return out


# ---------------------------------------------------------------- a central do CorrerIA
def central(file: str) -> dict | None:
    """O central.json do CorrerIA, quando ele oferece a busca ({urls, rota, modelo, ia?}); senão None. ia: as IAs que podem buscar (só os
    ids de IAS, sem repetir); sem ela, só o Gemini."""
    try:
        with open(file, encoding="utf-8") as f:
            info = json.load(f)
    except (OSError, ValueError):
        return None
    b = info.get("buscar") if isinstance(info, dict) else None
    if not isinstance(b, dict):
        return None
    route = str(b.get("rota") or "")
    urls = [str(u).rstrip("/") for u in (info.get("url"), info.get("ip_url")) if isinstance(u, str) and re.match(r"https?://\S+$", u)]
    if not ROUTE_RE.fullmatch(route) or not urls:
        return None
    ais = list(dict.fromkeys(x for x in b["ia"] if x in AIS)) if isinstance(b.get("ia"), list) else []
    return {"urls": urls, "rota": route, "modelo": _txt(b.get("modelo"), 60), **({"ia": ais} if ais else {})}


def default_ai(info: dict | None) -> str:
    """A IA que a central usa quando o pedido vai sem o "ia" (o contrato): o Gemini, quando ele pode buscar (e sempre no
    CorrerIA antigo); senão, a primeira da lista."""
    item_list = (info or {}).get("ia") or []
    return "correria.gemini" if not item_list or "correria.gemini" in item_list else item_list[0]


NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _central_error(e: urllib.error.HTTPError, ia: str = "correria.gemini") -> Err:
    try:
        body = json.loads(e.read(20_000) or b"{}")
    except (ValueError, OSError):
        body = {}
    body = body if isinstance(body, dict) else {}
    if e.code == 401:
        return Err(502, "O CorrerIA não reconheceu o InventarIA: desligue e ligue de novo o Usar com o CorrerIA, em Integrações.")
    if e.code == 403:
        return Err(409, ENABLE_IN_CORRERIA)
    if e.code == 429:
        try:
            waits = max(1, min(3600, int(body.get("espera") or 60)))
        except (TypeError, ValueError):
            waits = 60
        return Err(429, f"O CorrerIA pediu um tempo: tente de novo em {waits} segundos.", waits)
    if e.code == 503:  # A IA que buscava (o Claude ou o Gemini)
        who = "o Google" if ia == "correria.gemini" else "o " + NAMES.get(ia, "CorrerIA")
        return Err(503, f"O CorrerIA está sem a chave do {NAMES.get(ia, 'Gemini')}, ou {who} não respondeu. Tente de novo mais tarde.")
    return Err(502, str(body.get("erro") or f"O CorrerIA respondeu {e.code}.")[:200])


def via_central(info: dict, key: str, qst: str, instr: str, timeout: float = 90, ia: str | None = None) -> dict:
    """POST <url><rota> (depois o ip_url), com a chave do correria.json: {texto, dados?, fontes, modelo}. ia: a escolhida, só com o
    buscar.ia do central.json (sem ela, a central usa o default_ai)."""
    body = json.dumps({"pergunta": qst, "instrucoes": instr, "formato": "json", **({"ia": ia} if ia else {})}, ensure_ascii=False).encode()
    for base in info["urls"]:
        req = urllib.request.Request(base + info["rota"], data=body, method="POST", headers={
            "Authorization": "Bearer " + key, "X-App": "inventario", "Content-Type": "application/json"})
        try:
            with NO_PROXY.open(req, timeout=timeout) as r:
                out = json.loads(r.read(2_000_000))
        except urllib.error.HTTPError as e:
            error = _central_error(e, ia or default_ai(info))
            e.close()
            raise error from None
        except urllib.error.URLError:
            continue  # não chegou: o outro endereço pode dar
        except (OSError, http.client.HTTPException, ValueError):
            raise Err(504, "O CorrerIA não respondeu a tempo. Tente de novo.") from None
        if not isinstance(out, dict):
            raise Err(502, "O CorrerIA mandou uma resposta estranha.")
        return {"texto": str(out.get("texto") or ""), "dados": out.get("dados"), "fontes": out.get("fontes") or [],
                "modelo": _txt(out.get("modelo"), 60)}
    raise Err(502, "O CorrerIA não respondeu. Confira se ele está ligado.")


# ---------------------------------------------------------------- o cache e as conferências do mês
def _when(v) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(v))
    except (TypeError, ValueError):
        return None
    return d.replace(tzinfo=None)


def do_cache(state: dict, key: str, now: datetime, days: float = CACHE_DAYS) -> dict | None:
    """A resposta guardada desta marca e modelo, se tem menos de 30 dias (ou de `dias`) ({em, r, fonte})."""
    e = (state.get("cache") or {}).get(key) if isinstance(state, dict) else None
    q = _when(e.get("em")) if isinstance(e, dict) else None
    if not q or now.replace(tzinfo=None) - q > timedelta(days=days) or not isinstance(e.get("r"), dict):
        return None
    return e


def stash(state: dict, key: str, r: dict, source: str, now: datetime, ia: str = "") -> dict:
    """A resposta de uma marca e modelo, com a hora; ia: quem buscou (a ficha diz se foi o Claude ou o Gemini)."""
    cache = state.setdefault("cache", {})
    cache[key] = {"em": now.isoformat(timespec="seconds"), "r": r, "fonte": source, **({"ia": ia} if ia in AIS else {})}
    for stale in sorted(cache, key=lambda k: str((cache[k] or {}).get("em") or ""))[:-CACHE_MAX]:
        del cache[stale]
    return cache[key]


PARTS = {"manual": None, "recall": {}}  # As partes de uma resposta e o que fica no lugar de uma apagada


def clean_part(e, so: str) -> None:
    """O Limpar de uma aba (Manuais ou Recalls) apaga só essa parte da resposta e marca o limpo (o item volta para
    os que faltam; a ficha busca de novo)."""
    if isinstance(e, dict) and isinstance(e.get("r"), dict) and so in PARTS:
        e["r"][so] = PARTS[so]
        e["limpo"] = sorted(set(e.get("limpo") or []) | {so})


def missing(state: dict, key: str, now: datetime) -> bool:
    """Sem resposta guardada (ou velha), ou com uma parte apagada pelo Limpar."""
    e = do_cache(state, key, now)
    return e is None or bool(e.get("limpo"))


def to_check(items, state: dict, now: datetime, n: int, days: float = CACHE_DAYS) -> list:
    """Os itens (um por marca e modelo) cuja resposta guardada passou de 30 dias (ou de `dias`, o A cada da conferência de recall), ou que nunca
    foram conferidos, o mais antigo primeiro: até n."""
    seen_items, queue = set(), []
    for it in items:
        k = key_of(it.get("brand"), it.get("model"))
        if not k or k in seen_items:
            continue
        seen_items.add(k)
        if do_cache(state, k, now, days) is None:
            e = (state.get("cache") or {}).get(k)
            queue.append((str((e or {}).get("em") or ""), it))
    queue.sort(key=lambda x: x[0])
    return [it for _, it in queue[:max(0, n)]]


def recalls(items, state: dict) -> dict:
    """Os itens com um recall aberto na última resposta da marca e do modelo deles: {n, nomes}."""
    cache = state.get("cache") or {}
    names = [str(it.get("name") or "") for it in items
             if ((((cache.get(key_of(it.get("brand"), it.get("model"))) or {}).get("r") or {}).get("recall")) or {}).get("ha") is True]
    return {"n": len(names), "nomes": names}


# ---------------------------------------------------------------- O aviso de um recall novo
def subscription(rec) -> str:
    """O mesmo recall: pelo endereço do aviso; sem ele, pelo resumo (sem acento, maiúscula nem pontuação). "" sem recall."""
    if not isinstance(rec, dict) or rec.get("ha") is not True:
        return ""
    return _url(rec.get("url")) or fold(rec.get("resumo"))[:160] or "recall"


def recall_new(state: dict, key: str, before, r: dict) -> str:
    """A assinatura do recall da resposta r quando ele é novo desde a última conferência: não estava na resposta de antes
    desta marca e modelo e nenhuma conferência o viu (recalls_vistos, os 10 últimos de cada um). Senão, "". Marca como visto:
    o mesmo recall nunca avisa duas vezes."""
    sig = subscription((r or {}).get("recall"))
    if not sig:
        return ""
    all_items = state.setdefault("recalls_vistos", {})
    seen_items = all_items.get(key) if isinstance(all_items.get(key), list) else []
    stale = subscription(((before or {}).get("r") or {}).get("recall")) if isinstance(before, dict) else ""
    new_item = sig != stale and sig not in seen_items
    if sig not in seen_items:
        seen_items.append(sig)
    all_items[key] = seen_items[-10:]
    return sig if new_item else ""

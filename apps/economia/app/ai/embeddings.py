"""Os vetores de sentido (embeddings), para comparar nomes de produto pelo sentido, não pelas letras. Dois caminhos, o mesmo resultado
({"modelo", "dim", "vetores"}):

- pelo CorrerIA: share/correria/central.json diz o endereço (`url`, de reserva `ip_url`) e a rota; o app manda a chave que já grava no
share/<app>/correria.json;
- pela chave do Gemini (batchEmbedContents), só para a calibragem à mão (tests/llm/embeddings.py, com a chave numa variável).

Quem chama guarda os vetores (Cache) e decide o que fazer quando dá erro (a comparação pelas letras)."""
import base64
import hashlib
import json
import math
import os
import struct
import threading
import urllib.error
import urllib.request
import contextlib

from shared import api_versions, key_domains

DIM = 768
KIND, TAKES_TASK, TASK_TEXT = "SEMANTIC_SIMILARITY", "gemini-embedding-001", "task: sentence similarity | query: "  # só esse modelo aceita o tipo à parte; nos outros, vai no texto
BATCH = 100  # os textos por pedido, no CorrerIA que ainda não diz quantos cabem (o de agora diz, no limites do central.json)
MAX_TEXT = 2000
GEMINI = "https://generativelanguage.googleapis.com/{v}"  # a versão vem da tabela (shared/api_versions.py); SENTIDO_GEMINI no ambiente troca (os testes)
_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # a central fica dentro do Home Assistant


class SemanticError(Exception):
    """codigo: o HTTP (401, 403, 429, 503…) ou None (sem conexão); espera: os segundos para tentar de novo (429)."""

    def __init__(self, msg, code=None, waits=None):
        super().__init__(msg)
        self.code, self.waits = code, waits


def clean_text(t):
    return " ".join(str(t or "").split())[:MAX_TEXT]


def cache_key(model, dim, text):
    """sha256 do modelo, da dimensão e do texto normalizado (minúsculas, espaços simples)."""
    return hashlib.sha256(f"{model}\n{dim}\n{clean_text(text).lower()}".encode("utf-8")).hexdigest()


def unit_price(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def cosine(a, b):
    """Os vetores já unitários (Cache.poe guarda assim): o produto escalar."""
    return sum(x * y for x, y in zip(a, b))


def _waits(e, default_value=30):
    try:
        d = json.loads(e.read(20000).decode("utf-8") or "{}")
    except (OSError, ValueError):
        d = {}
    try:
        s = float((d if isinstance(d, dict) else {}).get("espera") or e.headers.get("Retry-After") or default_value)
    except (TypeError, ValueError):
        s = default_value
    return max(1.0, min(s, 3600.0)), d if isinstance(d, dict) else {}


def via_gemini(texts, key, model, dim=DIM, timeout=20):
    """A chave do Gemini (só a calibragem à mão, tests/llm/embeddings.py): um batchEmbedContents (até LOTE textos).
    → (modelo, [vetores])."""
    one = (lambda t: {"content": {"parts": [{"text": t}]}, "taskType": KIND}) if model == TAKES_TASK else (lambda t: {"content": {"parts": [{"text": TASK_TEXT + t}]}})
    body = {"requests": [{"model": f"models/{model}", **one(clean_text(t)), "outputDimensionality": dim} for t in texts[:BATCH]]}
    base = api_versions.address("gemini", os.environ.get("SENTIDO_GEMINI") or GEMINI)
    req = urllib.request.Request(f"{base}/models/{model}:batchEmbedContents", data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with key_domains.open_with_key("google", req, timeout=timeout) as r:
            d = json.loads(r.read(20_000_000).decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise SemanticError("O Gemini pediu para esperar (limite da chave).", 429, _waits(e)[0]) from e
        if e.code in (400, 401, 403):
            raise SemanticError(f"O Gemini recusou a chave ({e.code}). Confira a chave no Google AI Studio.", e.code) from e
        raise SemanticError(f"O Gemini respondeu com erro {e.code}.", e.code) from e
    except (OSError, ValueError) as e:
        raise SemanticError("Sem conexão com o Gemini.") from e
    vs = [x.get("values") for x in (d.get("embeddings") or []) if isinstance(x, dict)]
    if len(vs) != len(body["requests"]) or not all(isinstance(v, list) and v for v in vs):
        raise SemanticError("O Gemini respondeu sem os vetores.")
    return model, vs


def via_correria(texts, central, key, app, timeout=20):
    """A central do CorrerIA: POST <url><rota> (de reserva o ip_url) com a chave do app. → (modelo, [vetores])."""
    emb = (central or {}).get("embeddings") if isinstance(central, dict) else None
    if not isinstance(emb, dict) or not str(emb.get("rota") or "").startswith("/"):
        raise SemanticError("O CorrerIA ainda não tem a chave do Gemini.", 503)
    body = json.dumps({"textos": [clean_text(t) for t in texts], "tipo": KIND}).encode("utf-8")
    last = SemanticError("Sem conexão com o CorrerIA.")
    for base in (central.get("url"), central.get("ip_url")):
        if not str(base or "").startswith(("http://", "https://")):
            continue
        req = urllib.request.Request(str(base).rstrip("/") + emb["rota"], data=body, method="POST",
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + str(key), "X-App": app})
        try:
            with _NO_PROXY.open(req, timeout=timeout) as r:
                d = json.loads(r.read(20_000_000).decode("utf-8") or "{}")
        except urllib.error.HTTPError as e:
            waits, d = _waits(e)
            if e.code in (401, 403):
                raise SemanticError("O CorrerIA recusou o pedido: a chave não confere ou a opção Dividir com os outros módulos está desligada lá.", e.code) from e
            if e.code == 429:
                raise SemanticError("O CorrerIA pediu para esperar.", 429, waits) from e
            raise SemanticError(str(d.get("erro") or f"O CorrerIA respondeu com erro {e.code}."), e.code) from e
        except (OSError, ValueError):
            continue
        vs = d.get("vetores") if isinstance(d, dict) else None
        if not isinstance(vs, list) or len(vs) != len(texts) or not all(isinstance(v, list) and v for v in vs):
            raise SemanticError("O CorrerIA respondeu sem os vetores.")
        return str(d.get("modelo") or emb.get("modelo") or ""), vs
    raise last


class Cache:
    """Os vetores já pedidos, em /data (600): {"versao": 1, "v": {sha256: base64 de float16}}, os mais novos no fim
    (MAX entradas). Cada nome é pedido uma vez por modelo e dimensão."""
    MAX = 4000

    def __init__(self, file):
        self.file, self.lock, self.d = file, threading.Lock(), None

    def _read(self):
        if self.d is None:
            try:
                with open(self.file, encoding="utf-8") as f:
                    d = json.load(f)
                self.d = d["v"] if isinstance(d, dict) and isinstance(d.get("v"), dict) else {}
            except (OSError, ValueError):
                self.d = {}
        return self.d

    def grab(self, model, dim, text):
        b = self._read().get(cache_key(model, dim, text))
        if not b:
            return None
        try:
            raw = base64.b64decode(b, validate=True)
            return list(struct.unpack(f"<{len(raw) // 2}e", raw)) or None
        except (ValueError, struct.error):
            return None

    def put(self, model, dim, pairs):
        with self.lock:
            d = self._read()
            for text, v in pairs:
                k = cache_key(model, dim, text)
                d.pop(k, None)
                d[k] = base64.b64encode(struct.pack(f"<{len(v)}e", *unit_price(v))).decode("ascii")
            for k in list(d)[:-self.MAX]:
                del d[k]
            tmp = self.file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"versao": 1, "v": d}, f)
            with contextlib.suppress(OSError):
                os.chmod(tmp, 0o600)
            os.replace(tmp, self.file)


def batch_of(central):
    """Quantos textos cabem num pedido, pelo que o CorrerIA diz no central.json."""
    limits = central.get("limites") if isinstance(central, dict) else None
    n = limits.get("textos_por_pedido") if isinstance(limits, dict) else None
    return n if type(n) is int and n > 0 else BATCH


def vectors(texts, ask_for, cache, model, dim=DIM, again=True, size=BATCH):
    """{texto: vetor unitário} de todos os textos: os do cache e, os que faltam, por pedir(lote) → (modelo, vetores), de
    LOTE em LOTE. modelo: o que o caminho usa (o do CorrerIA vem na resposta; muda a chave do cache). Erro: SemanticError.
    A resposta veio de outro modelo: começa de novo com ele, porque os vetores de dois modelos não se comparam."""
    uniques = list(dict.fromkeys(clean_text(t) for t in texts if clean_text(t)))
    out, still_missing = {}, []
    for t in uniques:
        v = cache.grab(model, dim, t)
        (out.__setitem__(t, v) if v else still_missing.append(t))
    for i in range(0, len(still_missing), size):
        batch = still_missing[i:i + size]
        mod, vs = ask_for(batch)
        cache.put(mod, dim, list(zip(batch, vs)))
        if mod != model and again:
            return vectors(texts, ask_for, cache, mod, dim, again=False, size=size)
        for t, v in zip(batch, vs):
            out[t] = unit_price(v)
    return out

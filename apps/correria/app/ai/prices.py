"""Os preços do models.dev (aberto, licença MIT, sem chave): a reserva da tabela oficial (official_prices.py), lida uma vez por dia e só quando a tabela não tem
o modelo de uma chave da casa ou não é lida há mais de 7 dias.

O que serve fica em /data/precos_ia.json, fora do backup (a casa lê de novo): {em, precos: {modelo: {preco: [entrada, saída, cache lido, cache
gravado], grande?: [a partir de tantos tokens de entrada, os quatro]}}}, em US$ por milhão de tokens. Daqui os preços vão para o LATEST do
provider_apis.py, que escolhe entre eles e a tabela oficial. Sem internet ou com uma resposta estranha, ficam os da última leitura.

O preço da busca na internet e o da fala por minuto não vêm de lá, e os do OpenRouter vêm dele. O gasto já somado não muda."""
import http.client
import json
import os
import threading
import time
import urllib.error
import urllib.request
import zlib
from datetime import date, datetime

from ai import central
from ai import official_prices
from ai import provider_apis as P
from ai.official_prices import price_number
from shared import internet, safe_files

URL = os.environ.get("CORRERIA_MODELS_DEV") or "https://models.dev/api.json"  # os testes trocam por um de mentira
SOURCES = {"anthropic": ("claude", "claude-"), "google": ("gemini", "gemini-"), "openai": ("chatgpt", "gpt-")}
READ_EVERY = 24 * 3600
MAX_BYTES = 20 * 1024 * 1024  # o arquivo aberto; em dezembro de 2026 tinha 7,5 MB, e 0,8 MB comprimido
MAX_JUMP = 20       # de um dia para o outro, nenhum preço sobe nem cai mais do que tantas vezes


class BadAnswer(Exception):
    """O models.dev respondeu, mas não com a lista de preços."""


def _row(cost, cached_apart):
    """(entrada, saída, cache lido, cache gravado) de um cost do models.dev, ou None. No Gemini, o cache vem dentro da entrada e é cobrado como
    ela (o _four do official_prices.py)."""
    entry, out = price_number(cost.get("input")), price_number(cost.get("output"))
    if not entry or out is None:
        return None
    if not cached_apart:
        return entry, out, 0.0, 0.0
    read, write = price_number(cost.get("cache_read", entry)), price_number(cost.get("cache_write", entry))
    return None if read is None or write is None else (entry, out, read, write)


def _size(tier):
    kind = tier.get("tier") if isinstance(tier, dict) and isinstance(tier.get("tier"), dict) else {}
    size = kind.get("size")
    return size if kind.get("type") == "context" and isinstance(size, int) and not isinstance(size, bool) and size > 0 else None


def read_model(cost, cached_apart):
    """{preco, grande?} de um modelo, ou None se algum número não serve."""
    row = _row(cost, cached_apart) if isinstance(cost, dict) else None
    if not row:
        return None
    tiers = sorted((t for t in cost.get("tiers") or [] if _size(t)), key=_size)
    big = _row(tiers[0], cached_apart) if tiers else None
    if tiers and not big:
        return None
    return {"preco": list(row), **({"grande": [_size(tiers[0]), list(big)]} if big else {})}


def is_jump(before, now):
    """Algum dos preços mudou mais de MAX_JUMP vezes, para cima ou para baixo?"""
    return any(a > 0 and not a / MAX_JUMP <= b <= a * MAX_JUMP for a, b in zip(before, now))


def parse(raw, before):
    """({modelo: {preco, grande?}} do que serve, [o que ficou de fora e por quê]) da resposta inteira. before(modelo): o preço de antes."""
    try:
        data = json.loads(raw)
    except ValueError:
        raise BadAnswer("a resposta não abre") from None
    good, refused = {}, []
    for source, (prov, start) in SOURCES.items():
        models = data.get(source, {}).get("models") if isinstance(data, dict) and isinstance(data.get(source), dict) else None
        for i, m in sorted(models.items(), key=lambda x: len(x[0])) if isinstance(models, dict) else ():
            name = P.without_date(i)
            if not i.startswith(start) or name in good or not isinstance(m, dict) or not m.get("cost"):
                continue
            found = read_model(m["cost"], prov != "gemini")
            old = before(name)
            if not found or old and is_jump(old, found["preco"]) or found.get("grande") and is_jump(found["preco"], found["grande"][1]):
                refused.append(name)
            else:
                good[name] = found
    if not good:
        raise BadAnswer("a resposta veio sem nenhum preço que sirva")
    return good, refused


def download():
    """O api.json inteiro, com limite do que chega e do que abre."""
    req = urllib.request.Request(URL, headers={"Accept-Encoding": "gzip", "User-Agent": "CorrerIA"})
    with internet.open_(req, timeout=30) as r:
        raw, zipped = r.read(MAX_BYTES + 1), str(r.headers.get("Content-Encoding") or "").lower() == "gzip"
    if zipped:
        try:
            raw = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(raw, MAX_BYTES + 1)
        except zlib.error:
            raise BadAnswer("a resposta comprimida não abre") from None
    if len(raw) > MAX_BYTES:
        raise BadAnswer("a resposta é grande demais")
    return raw


def is_needed(companies, models):
    """Falta à tabela oficial alguma coisa que a casa usa? companies: as que têm chave; models: os ids que o campo Modelo delas mostra."""
    today = date.today()
    return any(official_prices.is_stale(company, today) for company in companies) or any(not official_prices.model_price(P.without_date(m), today) for m in models)


class Prices:
    def __init__(self, path, log=print, now=time.time):
        self.path, self.log, self.now = path, log, now
        self.lock, self.read_at, self.asked_at = threading.Lock(), None, None
        self._use(safe_files.read_dict(path))

    def _use(self, saved):
        """Os preços guardados passam a valer; o que estragou no arquivo fica de fora."""
        latest = {}
        for name, x in saved["precos"].items() if isinstance(saved.get("precos"), dict) else ():
            row, big = x.get("preco") if isinstance(x, dict) else None, x.get("grande") if isinstance(x, dict) else None
            good = lambda v: isinstance(v, list) and len(v) == 4 and all(price_number(n) is not None for n in v)  # noqa: E731
            if good(row) and (big is None or isinstance(big, list) and len(big) == 2 and isinstance(big[0], int) and good(big[1])):
                latest[name] = (tuple(row), (big[0], tuple(big[1])) if big else None)
        try:
            self.read_at = datetime.fromisoformat(saved["em"]) if latest else None
        except (KeyError, TypeError, ValueError):
            latest, self.read_at = {}, None
        P.LATEST.clear()
        P.LATEST.update(latest)
        P.LATEST_DAY["day"] = self.day()

    def _is_due(self):
        last = self.asked_at if self.asked_at is not None else self.read_at.timestamp() if self.read_at else None
        return last is None or not 0 <= self.now() - last < READ_EVERY

    def refresh(self):
        """Lê de novo, no máximo uma vez por dia. Sem internet, tenta na hora seguinte; com uma resposta estranha, só no outro dia. Nos dois,
        fica o de antes."""
        with self.lock:
            if not self._is_due():
                return
            try:
                raw = download()
            except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
                self.log(f"Preços das IAs: o models.dev não respondeu ({e}); ficam os de antes.")
                return
            except BadAnswer as e:
                self.asked_at = self.now()
                self.log(f"Preços das IAs: {e}; ficam os de antes.")
                return
            self.asked_at = self.now()
            try:
                good, refused = parse(raw, P.price)
            except BadAnswer as e:
                self.log(f"Preços das IAs: {e}; ficam os de antes.")
                return
            if refused:
                self.log(f"Preços das IAs: preço estranho de {', '.join(refused)}; fica o de antes.")
            kept = {k: {"preco": list(row), **({"grande": [big[0], list(big[1])]} if big else {})} for k, (row, big) in P.LATEST.items()}
            saved = {"em": datetime.fromtimestamp(self.now()).astimezone().isoformat(timespec="seconds"), "precos": {**kept, **good}}
            self._use(saved)
            try:
                central._write_json(self.path, saved)
            except OSError as e:
                self.log(f"Preços das IAs: não consegui guardar: {e}")

    def day(self):
        """O dia da última leitura do models.dev (2026-12-29); "" sem nenhuma."""
        return self.read_at.date().isoformat() if self.read_at else ""

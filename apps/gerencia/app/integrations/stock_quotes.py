"""As cotações da B3 pela brapi: o preço de uma ação, fundo imobiliário, ETF ou BDR pelo código (PETR4, MXRF11). A chave é a de cada casa e
vai no cabeçalho Authorization, nunca no endereço. O plano grátis traz um ativo por consulta, e quantas consultas ele dá quem diz é a própria brapi, no
cabeçalho de cada resposta. Quem guarda tudo e decide quando atualizar é o quotes.py."""
import http.client
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timedelta

BASE = os.environ.get("GERENCIA_BRAPI", "https://brapi.dev/api")
TICKER_RE = re.compile(r"^(?=.*[A-Z])[A-Z0-9]{4,8}$")
MAX_TICKERS = 40
SHORT_WINDOW = 3600  # segundos: uma janela curta é a trava por minuto de quem está sem chave, e não a cota do plano
KINDS = ("acoes", "fii")  # Os tipos de investimento com código na bolsa


class Err(Exception):
    """O que deu errado, numa frase para a tela. fatal: não adianta tentar os outros papéis (a chave, o limite, sem internet)."""

    def __init__(self, text, fatal=False):
        super().__init__(text)
        self.fatal = fatal


def clean_ticker(v):
    """O código como a bolsa escreve (PETR4); "" se não parece um código. O fracionário (PETR4F) é o mesmo papel."""
    t = re.sub(r"[^A-Z0-9]", "", str(v or "").upper())
    if re.match(r"^[A-Z]{4}[0-9]{1,2}F$", t):
        t = t[:-1]
    return t if TICKER_RE.match(t) else ""


def quantity(v):
    """A quantidade de cotas ou ações (0 se não é um número que valha)."""
    if isinstance(v, bool):
        return 0.0
    try:
        n = float(str(v).replace(",", ".")) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        return 0.0
    return round(n, 6) if 0 < n < 1e9 else 0.0


def read_quota(headers, now=None):
    """O que a brapi diz da cota do plano em cada resposta (RateLimit-Limit, -Remaining e -Reset): {limite, restam, renova}; {} quando ela não diz."""
    now = now or datetime.now()

    def number(name):
        m = re.match(r"\s*(\d{1,12})\b", str(headers.get(name) or ""))
        return int(m[1]) if m else None
    limit, left, reset = (number(f"RateLimit-{x}") for x in ("Limit", "Remaining", "Reset"))
    if not limit or left is None or left > limit:
        return {}
    if reset is not None:
        reset = reset - now.timestamp() if 1e9 < reset < 1e11 else reset  # em segundos a partir de agora ou o próprio dia
        if not 0 <= reset <= 400 * 86400:
            reset = None
        elif reset <= SHORT_WINDOW and limit < 500:
            return {}
    return {"limite": limit, "restam": left, "renova": (now + timedelta(seconds=reset)).isoformat(timespec="seconds") if reset is not None else ""}


def _over(quota):
    """O 429: a cota acabou, ou a brapi só pediu um tempo entre duas consultas."""
    if quota.get("restam"):
        return "A brapi pediu um tempo entre as consultas. O GerencIA tenta de novo mais tarde."
    day = quota.get("renova", "")[:10].split("-")
    return "O limite de consultas da brapi acabou." + (f" Volta em {day[2]}/{day[1]}." if len(day) == 3 else "")


def quote(ticker, token, timeout=15, base=None, quota=None):
    """{preco, em, nome} do papel agora. Erro diz o que houve. quota: um dicionário que recebe o que a brapi disser da cota."""
    quota = {} if quota is None else quota
    t = clean_ticker(ticker)
    if not t:
        raise Err(f"{ticker} não parece um código da bolsa (como PETR4 ou MXRF11).")
    req = urllib.request.Request(f"{base or BASE}/quote/{t}", headers={"Authorization": f"Bearer {token}", "Accept": "application/json", "User-Agent": "GerencIA"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            quota.update(read_quota(r.headers))
            d = json.loads(r.read(200000).decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        quota.update(read_quota(e.headers))
        if e.code in (401, 403):
            raise Err("A brapi recusou a chave.", fatal=True) from None
        if e.code == 404:
            raise Err(f"{t} não foi encontrado na B3.") from None
        if e.code == 429:
            raise Err(_over(quota), fatal=True) from None
        raise Err(f"A brapi respondeu com erro ({e.code}).") from None
    except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException):
        raise Err("Sem resposta da brapi.", fatal=True) from None
    res = d.get("results") if isinstance(d, dict) else None
    r0 = res[0] if isinstance(res, list) and res and isinstance(res[0], dict) else {}
    p = r0.get("regularMarketPrice")
    if isinstance(p, bool) or not isinstance(p, (int, float)) or not 0 < p < 1e7:
        raise Err(f"A brapi não trouxe o preço de {t}.")
    return {"preco": round(float(p), 4), "em": str(r0.get("regularMarketTime") or "")[:19], "nome": str(r0.get("longName") or r0.get("shortName") or "")[:80]}


def papers(d):
    """Os investimentos com código e quantidade: [(investimento, código, quantidade)], até MAX_TICKERS códigos diferentes."""
    out, seen_items = [], set()
    for i in d.get("investimentos", []):
        t, q = clean_ticker(i.get("ticker")), quantity(i.get("qtd"))
        if not t or not q:
            continue
        if t not in seen_items and len(seen_items) >= MAX_TICKERS:
            continue
        seen_items.add(t)
        out.append((i, t, q))
    return out


def apply(d, price_values, today):
    """Põe o valor de hoje (quantidade × preço) em cada investimento com código cujo preço veio. Devolve quantos mudaram."""
    n = 0
    for i, t, q in papers(d):
        c = price_values.get(t)
        if not c:
            continue
        value = round(q * c["preco"], 2)
        new_one = {"preco": c["preco"], "em": c.get("em") or ""}
        if abs((i.get("valor") or 0) - value) >= 0.005 or i.get("data_valor") != today or i.get("cotacao") != new_one:
            i.update(valor=value, data_valor=today, cotacao=new_one, ticker=t, qtd=q)
            n += 1
    return n

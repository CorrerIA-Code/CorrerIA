"""O câmbio do Banco Central: a PTAX de venda do dólar, do euro e da libra, pelos dados abertos (Olinda, sem chave). Quem guarda a cotação
do dia e decide quando buscar é o quotes.py. A PTAX é a taxa de referência: a compra no cartão ou na conta global sai um pouco diferente
(a cotação do banco, o spread e o IOF), então a conversão daqui é uma estimativa, e o texto diz isso."""
import contextlib
import http.client
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

from data import tables

BASE = os.environ.get("GERENCIA_PTAX", "")  # só para testes, no lugar do da tabela
CURRENCIES = {"USD": ("Dólar", "US$"), "EUR": ("Euro", "€"), "GBP": ("Libra", "£")}
NICKNAMES = {"dolar": "USD", "dolares": "USD", "us$": "USD", "usd": "USD", "euro": "EUR", "euros": "EUR", "eur": "EUR", "€": "EUR",
            "libra": "GBP", "libras": "GBP", "gbp": "GBP", "£": "GBP", "real": "BRL", "reais": "BRL", "brl": "BRL", "r$": "BRL"}
DAYS = 10  # a janela pedida: cobre fim de semana e feriado emendado


class Err(Exception):
    pass


def currency(v):
    """USD, EUR, GBP ou BRL pelo código ou pelo nome (dólar, euros, libra); "" se não é uma delas."""
    t = str(v or "").strip().lower().replace("ó", "o")
    return NICKNAMES.get(t, "")


def from_answer(d):
    """(venda, AAAA-MM-DD) do boletim mais recente de uma resposta da PTAX (cada dia tem até cinco; o último é o fechamento)."""
    rows = d.get("value") if isinstance(d, dict) else None
    best = None
    for x in rows if isinstance(rows, list) else []:
        if not isinstance(x, dict):
            continue
        v, q = x.get("cotacaoVenda"), str(x.get("dataHoraCotacao") or "")
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v < 1000 or len(q) < 10:
            continue
        if best is None or q > best[1]:
            best = (round(float(v), 4), q)
    if not best:
        raise Err("O Banco Central não trouxe a cotação.")
    return best[0], best[1][:10]


def ptax(code_id, today=None, timeout=15, base=None):
    """(venda, data) da PTAX mais recente da moeda (USD, EUR ou GBP)."""
    if code_id not in CURRENCIES:
        raise Err(f"Moeda desconhecida: {code_id}.")
    end = today or date.today()
    ini = end - timedelta(days=DAYS)
    q = urllib.parse.urlencode({"@moeda": f"'{code_id}'", "@dataInicial": f"'{ini:%m-%d-%Y}'", "@dataFinalCotacao": f"'{end:%m-%d-%Y}'",
                                "$format": "json", "$select": "cotacaoVenda,dataHoraCotacao,tipoBoletim"}, safe="@$'")
    url = f"{base or BASE or tables.address('bcb_ptax')}/CotacaoMoedaPeriodo(moeda=@moeda,dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)?{q}"
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "GerencIA/1.0 (Home Assistant)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read(400000).decode("utf-8", "replace"))
    except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException):
        raise Err("Sem resposta do Banco Central.") from None
    return from_answer(d)


def every_one(today=None, base=None):
    """{USD: {valor, data},...} das que responderam (pode vir vazio)."""
    out = {}
    for code_id in CURRENCIES:
        with contextlib.suppress(Err):
            v, dt = ptax(code_id, today, base=base)
            out[code_id] = {"valor": v, "data": dt}
    return out


def in_brl(value, code_id, currencies):
    """O valor em reais pela PTAX guardada, ou None sem a cotação."""
    c = (currencies or {}).get(code_id) or {}
    return round(float(value) * c["valor"], 2) if c.get("valor") else None

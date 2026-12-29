"""Os preços oficiais do Claude, do Gemini e do ChatGPT: a tabela que o robô lê das páginas deles todo dia (shared/tables/ai-prices.json), na cópia que veio com
o módulo ou na mais nova que o data/tables.py baixou. O provider_apis.py faz a conta com ela; o prices.py, com o models.dev, cobre o que falta."""
import json
import math
import os
import re
import urllib.parse
from datetime import date, timedelta

COMPANIES = {"claude": "claude-", "gemini": "gemini-", "chatgpt": "gpt-"}
HOSTS = {"platform.claude.com", "claude.com", "ai.google.dev", "aistudio.google.com", "developers.openai.com", "openai.com"}
MODEL = re.compile(r"(?:claude|gemini|gpt)-[a-z0-9.-]{1,60}")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
MAX_PRICE = 2000.0  # US$ por milhão de tokens: acima disso, é erro de quem digitou
MAX_ROWS, MAX_MODELS = 12, 500
STALE_DAYS = 7  # sem uma leitura nova há mais tempo, o models.dev passa na frente


def price_number(value):
    """O número de um preço; None: texto, negativo, infinito ou alto demais."""
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and 0 <= value <= MAX_PRICE else None


def _check_day(value):
    if not isinstance(value, str) or not DAY.fullmatch(value):
        raise ValueError(f"preços das IAs: a data {value!r}")
    date.fromisoformat(value)


def _check_rows(rows, check):
    if not isinstance(rows, list) or not 0 < len(rows) <= MAX_ROWS or not all(isinstance(row, dict) for row in rows):
        raise ValueError("preços das IAs: as linhas")
    for row in rows:
        _check_day(row.get("desde"))
        check(row)
    starts = [row["desde"] for row in rows]
    if starts != sorted(set(starts)):
        raise ValueError("preços das IAs: a ordem das datas")


def _check_prices(row):
    if not price_number(row.get("entrada")) or price_number(row.get("saida")) is None:
        raise ValueError("preços das IAs: a entrada ou a saída")
    if any(row.get(field) is not None and price_number(row[field]) is None for field in ("cache_lido", "cache_gravado")):
        raise ValueError("preços das IAs: o cache")


def _check_model(row):
    _check_prices(row)
    big = row.get("grande")
    if big is not None:
        if not isinstance(big, dict) or type(big.get("acima")) is not int or not 1000 <= big["acima"] <= 100_000_000:
            raise ValueError("preços das IAs: a faixa de pedido grande")
        _check_prices(big)


def _check_extra(row):
    if not price_number(row.get("preco")):
        raise ValueError("preços das IAs: a busca ou a fala")


def check_table(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro."""
    companies, models = (data.get("empresas"), data.get("modelos")) if isinstance(data, dict) else (None, None)
    if not isinstance(companies, dict) or not set(COMPANIES) <= set(companies) or not all(isinstance(x, dict) for x in companies.values()):
        raise ValueError("preços das IAs: falta uma empresa")
    if not isinstance(models, dict) or not 0 < len(models) <= MAX_MODELS:
        raise ValueError("preços das IAs: os modelos")
    for company in COMPANIES:
        info = companies[company]
        _check_day(info.get("lido"))
        link = urllib.parse.urlsplit(info["fonte"]) if isinstance(info.get("fonte"), str) else None
        if info["lido"] > (date.today() + timedelta(days=2)).isoformat() or not link or link.scheme != "https" or link.hostname not in HOSTS:
            raise ValueError(f"preços das IAs: a leitura de {company}")
        for kind in ("busca", "fala") if company == "chatgpt" else ("busca",):
            _check_rows(info.get(kind), _check_extra)
    for model, rows in models.items():
        if not MODEL.fullmatch(model):
            raise ValueError("preços das IAs: o nome de um modelo")
        _check_rows(rows, _check_model)


def _bundled():
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", "ai-prices.json"), encoding="utf-8") as f:
        return json.load(f)["data"]


_table = _bundled()


def use_table(data):
    """A tabela que vale daqui para a frente, já conferida."""
    global _table
    _table = data


def current():
    return _table


def _in_effect(rows, day):
    """A linha que vale no dia: a de maior desde que já chegou; antes da primeira, a primeira."""
    started = [row for row in rows if row["desde"] <= day.isoformat()]
    return started[-1] if started else rows[0]


def _four(row, model):
    """(entrada, saída, cache lido, cache gravado). No Gemini, o cache vem dentro da entrada e é cobrado como ela, uma estimativa por cima."""
    if model.startswith(COMPANIES["gemini"]):
        return float(row["entrada"]), float(row["saida"]), 0.0, 0.0
    return tuple(float(row[field] if row.get(field) is not None else row["entrada"]) for field in ("entrada", "saida", "cache_lido", "cache_gravado"))


def model_price(model, day):
    """(os quatro preços, (acima de quantos tokens de entrada, os quatro do pedido grande) ou None) do modelo neste dia; None: a tabela não tem."""
    rows = _table["modelos"].get(model)
    if not rows:
        return None
    row = _in_effect(rows, day)
    big = row.get("grande")
    return _four(row, model), (big["acima"], _four(big, model)) if big else None


def extra_price(company, kind, day):
    """kind: busca (US$ por mil buscas na internet) ou fala (US$ por minuto de áudio)."""
    return float(_in_effect(_table["empresas"][company][kind], day)["preco"])


def read_on(company):
    """O dia em que o robô leu a página da empresa (2026-12-29)."""
    return _table["empresas"][company]["lido"]


def is_stale(company, day):
    return read_on(company) < (day - timedelta(days=STALE_DAYS)).isoformat()

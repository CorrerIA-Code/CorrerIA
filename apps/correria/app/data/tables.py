"""As tabelas que mudam por fora (shared/live_tables.py): os preços oficiais das IAs (só com uma chave que gasta); a cidade de cada aeroporto, os limites do ar e da terra,
os endereços dos serviços e o limite de buscas do YouTube. O cartão Tabelas de Configurações › Dados mostra o dia e a fonte de cada uma."""
import json
import os
import re

import settings
from ai import official_prices
from board import catalog
from shared import google_limits
from shared.live_tables import LiveTables, check_addresses

AI_PRICES, AIRPORTS, LIMITS, ADDRESSES = "ai-prices", "airports", "home-limits", "service-addresses"
NAMES = {"claude": "Preços do Claude", "gemini": "Preços do Gemini", "chatgpt": "Preços do ChatGPT"}  # O nome de cada uma para a pessoa
OTHER_NAMES = {AIRPORTS: "Cidades dos aeroportos", LIMITS: "Limites do ar e da terra", google_limits.TABLE: google_limits.TITLE}
CODE_RE = re.compile(r"[A-Z]{3}")
# O domínio de cada endereço usado aqui. O do Telegram leva o token do bot junto: nunca pode ser outro
DOMAINS = {"nasa_photo": "nasa.gov", "telegram": "telegram.org", "telegram_chat": "t.me"}


def check_airports(data):
    """{sigla: cidade}, de um aeroporto a uns milhares."""
    if not isinstance(data, dict) or not 1 <= len(data) <= 20000:
        raise ValueError("os aeroportos não valem")
    if not all(CODE_RE.fullmatch(code) and isinstance(city, str) and 1 <= len(city) <= 60 and city.isprintable() for code, city in data.items()):
        raise ValueError("um aeroporto não vale")


def check_services(data):
    """Os endereços usados aqui, cada um no domínio dele. Um que a tabela não tem não reprova os outros: vale o que veio com o módulo (o address)."""
    check_addresses(data, {name: domain for name, domain in DOMAINS.items() if not isinstance(data, dict) or name in data})


def check_limits(data):
    """Todos os limites do catalog.LIMITES, cada um no intervalo dele."""
    if not isinstance(data, dict):
        raise ValueError("os limites não valem")
    for fields in catalog.LIMITES.values():
        catalog.check_limits({key: data.get(key) for key in fields})


_BUNDLED, _SAVED = os.path.join(os.path.dirname(settings.WWW), "tables"), os.path.join(settings.DATA_DIR, "tabelas")
TABLES = LiveTables({AI_PRICES: official_prices.check_table}, _BUNDLED, _SAVED, settings.log, changed=lambda name: official_prices.use_table(TABLES.data(name)))
OTHERS = LiveTables({AIRPORTS: check_airports, LIMITS: check_limits, google_limits.TABLE: google_limits.check_table, ADDRESSES: check_services}, _BUNDLED, _SAVED, settings.log)
official_prices.use_table(TABLES.data(AI_PRICES))


def airport_city(code):
    """A cidade do aeroporto, pela sigla; vazio quando ele não está na tabela."""
    return OTHERS.data(AIRPORTS).get(code, "")


def address(name):
    """O endereço de um serviço de fora que a pessoa não escolhe."""
    known = OTHERS.data(ADDRESSES)
    if name not in known:
        with open(os.path.join(_BUNDLED, f"{ADDRESSES}.json"), encoding="utf-8") as f:
            known = json.load(f)["data"]
    return known[name]


def limits(own=None):
    """Os limites que valem num quadro: os da tabela, com os da pessoa por cima."""
    return {**OTHERS.data(LIMITS), **(own or {})}


def for_boards():
    """Para a janela do quadro: {quadro: [{k, nome, valor}]}, com o número da tabela."""
    values = limits()
    return {board: [{"k": k, "nome": f[0], "valor": values[k]} for k, f in fields.items()] for board, fields in catalog.LIMITES.items()}


def for_screen():
    companies = TABLES.data(AI_PRICES)["empresas"]
    companies_rows = [{"nome": name, "conferida": companies[company]["lido"], "fonte": companies[company]["fonte"]} for company, name in NAMES.items()]
    return [*companies_rows, *OTHERS.list(OTHER_NAMES)[:-1], google_limits.row_for_screen(OTHERS.table(google_limits.TABLE), "videos")]


def searches(used, own):
    """As buscas do dia no YouTube: {usadas, limite, restam, padrao, gratis, proprio?}."""
    return google_limits.quota(OTHERS.data(google_limits.TABLE), used, own, "videos")


def _prices():
    """Só os preços: o dia da leitura anda todo dia, e isso não é tabela nova."""
    data = TABLES.data(AI_PRICES)
    return data["modelos"], {company: {k: v for k, v in info.items() if k != "lido"} for company, info in data["empresas"].items()}


def refresh_now():
    """O Atualizar agora: {changed: os nomes do que mudou, failed: quantas não vieram, tables}."""
    before, searches_before = _prices(), searches(0, None)
    failed, others = TABLES.refresh(force=True)["failed"], OTHERS.refresh(force=True)
    # o robô relê o limite do Google toda semana: com o mesmo número, não é tabela nova
    changed = [OTHER_NAMES[name] for name in others["changed"] if name in OTHER_NAMES and (name != google_limits.TABLE or searches(0, None) != searches_before)]
    return {"changed": (["Preços das IAs"] if _prices() != before else []) + changed, "failed": len(failed) + len(others["failed"]), "tables": for_screen()}

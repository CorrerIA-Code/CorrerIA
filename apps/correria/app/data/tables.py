"""As tabelas que mudam por fora (shared/live_tables.py): os preços oficiais das IAs (só com uma chave que gasta); a cidade de cada aeroporto, os limites do ar e da terra e
os endereços dos serviços. O cartão Tabelas de Configurações › Dados mostra o dia e a fonte de cada uma."""
import os
import re

import settings
from ai import official_prices
from board import catalog
from shared.live_tables import LiveTables, check_addresses

AI_PRICES, AIRPORTS, LIMITS, ADDRESSES = "ai-prices", "airports", "home-limits", "service-addresses"
NAMES = {"claude": "Preços do Claude", "gemini": "Preços do Gemini", "chatgpt": "Preços do ChatGPT"}  # O nome de cada uma para a pessoa
OTHER_NAMES = {AIRPORTS: "Cidades dos aeroportos", LIMITS: "Limites do ar e da terra"}
CODE_RE = re.compile(r"[A-Z]{3}")


def check_airports(data):
    """{sigla: cidade}, de um aeroporto a uns milhares."""
    if not isinstance(data, dict) or not 1 <= len(data) <= 20000:
        raise ValueError("os aeroportos não valem")
    if not all(CODE_RE.fullmatch(code) and isinstance(city, str) and 1 <= len(city) <= 60 and city.isprintable() for code, city in data.items()):
        raise ValueError("um aeroporto não vale")


def check_limits(data):
    """Todos os limites do catalog.LIMITES, cada um no intervalo dele."""
    if not isinstance(data, dict):
        raise ValueError("os limites não valem")
    for fields in catalog.LIMITES.values():
        catalog.check_limits({key: data.get(key) for key in fields})


_BUNDLED, _SAVED = os.path.join(os.path.dirname(settings.WWW), "tables"), os.path.join(settings.DATA_DIR, "tabelas")
TABLES = LiveTables({AI_PRICES: official_prices.check_table}, _BUNDLED, _SAVED, settings.log, changed=lambda name: official_prices.use_table(TABLES.data(name)))
OTHERS = LiveTables({AIRPORTS: check_airports, LIMITS: check_limits, ADDRESSES: lambda data: check_addresses(data, {"nasa_photo": "nasa.gov"})}, _BUNDLED, _SAVED, settings.log)
official_prices.use_table(TABLES.data(AI_PRICES))


def airport_city(code):
    """A cidade do aeroporto, pela sigla; vazio quando ele não está na tabela."""
    return OTHERS.data(AIRPORTS).get(code, "")


def address(name):
    """O endereço de um serviço de fora que a pessoa não escolhe."""
    return OTHERS.data(ADDRESSES)[name]


def limits(own=None):
    """Os limites que valem num quadro: os da tabela, com os da pessoa por cima."""
    return {**OTHERS.data(LIMITS), **(own or {})}


def for_boards():
    """Para a janela do quadro: {quadro: [{k, nome, valor}]}, com o número da tabela."""
    values = limits()
    return {board: [{"k": k, "nome": f[0], "valor": values[k]} for k, f in fields.items()] for board, fields in catalog.LIMITES.items()}


def for_screen():
    companies = TABLES.data(AI_PRICES)["empresas"]
    return [{"nome": name, "conferida": companies[company]["lido"], "fonte": companies[company]["fonte"]} for company, name in NAMES.items()] + OTHERS.list(OTHER_NAMES)


def _prices():
    """Só os preços: o dia da leitura anda todo dia, e isso não é tabela nova."""
    data = TABLES.data(AI_PRICES)
    return data["modelos"], {company: {k: v for k, v in info.items() if k != "lido"} for company, info in data["empresas"].items()}


def refresh_now():
    """O Atualizar agora: {changed: os nomes do que mudou, failed: quantas não vieram, tables}."""
    before = _prices()
    failed, others = TABLES.refresh(force=True)["failed"], OTHERS.refresh(force=True)
    changed = (["Preços das IAs"] if _prices() != before else []) + [OTHER_NAMES[name] for name in others["changed"] if name in OTHER_NAMES]
    return {"changed": changed, "failed": len(failed) + len(others["failed"]), "tables": for_screen()}

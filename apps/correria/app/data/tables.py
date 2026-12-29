"""As tabelas que mudam por fora (shared/live_tables.py): os preços oficiais das IAs, uma vez por dia. O cartão Tabelas de Configurações › Dados mostra o dia e a
página de cada empresa."""
import os

import settings
from ai import official_prices
from shared.live_tables import LiveTables

AI_PRICES = "ai-prices"
NAMES = {"claude": "Preços do Claude", "gemini": "Preços do Gemini", "chatgpt": "Preços do ChatGPT"}  # O nome de cada uma para a pessoa
EVERY_DAY = 23 * 3600  # o robô lê uma vez por dia

TABLES = LiveTables({AI_PRICES: official_prices.check_table}, os.path.join(os.path.dirname(settings.WWW), "tables"), os.path.join(settings.DATA_DIR, "tabelas"), settings.log,
                    changed=lambda name: official_prices.use_table(TABLES.data(name)), every=EVERY_DAY)
official_prices.use_table(TABLES.data(AI_PRICES))


def for_screen():
    companies = TABLES.data(AI_PRICES)["empresas"]
    return [{"nome": name, "conferida": companies[company]["lido"], "fonte": companies[company]["fonte"]} for company, name in NAMES.items()]


def _prices():
    """Só os preços: o dia da leitura anda todo dia, e isso não é tabela nova."""
    data = TABLES.data(AI_PRICES)
    return data["modelos"], {company: {k: v for k, v in info.items() if k != "lido"} for company, info in data["empresas"].items()}


def refresh_now():
    """O Atualizar agora: {changed: os nomes do que mudou de preço, failed: quantas não vieram, tables}."""
    before = _prices()
    failed = TABLES.refresh(force=True)["failed"]
    return {"changed": ["Preços das IAs"] if _prices() != before else [], "failed": len(failed), "tables": for_screen()}

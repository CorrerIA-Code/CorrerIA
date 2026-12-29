"""As tabelas que mudam por fora (shared/live_tables.py): os endereços do IsThereAnyDeal, da CheapShark e dos jogos grátis da Epic, uma vez por dia."""
import os
import time

import settings
from shared.live_tables import LiveTables, check_addresses

ADDRESSES = "service-addresses"
DOMAINS = {"itad": "isthereanydeal.com", "cheapshark": "cheapshark.com", "epic_free_games": "epicgames.com"}

TABLES = LiveTables({ADDRESSES: lambda data: check_addresses(data, DOMAINS)}, os.path.join(settings.AQUI, "tables"), os.path.join(settings.DATA_DIR, "tabelas"), settings.log)


def address(name):
    return TABLES.data(ADDRESSES)[name]


def loop():
    """De hora em hora, o LiveTables vê se passou um dia."""
    time.sleep(60)
    while True:
        try:
            TABLES.refresh()
        except Exception as e:  # noqa: BLE001
            settings.log("Tabelas:", type(e).__name__)
        time.sleep(3600)

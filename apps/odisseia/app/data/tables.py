"""As tabelas que mudam por fora (shared/live_tables.py), uma vez por dia: o limite de buscas do Google Books e os endereços do IsThereAnyDeal, da CheapShark e dos jogos
grátis da Epic."""
import os

import settings
from shared.google_limits import OnlyTable
from shared.live_tables import check_addresses

ADDRESSES = "service-addresses"
DOMAINS = {"itad": "isthereanydeal.com", "cheapshark": "cheapshark.com", "epic_free_games": "epicgames.com"}

LIMITS = OnlyTable(os.path.join(settings.AQUI, "tables"), os.path.join(settings.DATA_DIR, "tabelas"), settings.log, "livros", others={ADDRESSES: lambda data: check_addresses(data, DOMAINS)})
TABLES = LIMITS.tables


def address(name):
    return TABLES.data(ADDRESSES)[name]

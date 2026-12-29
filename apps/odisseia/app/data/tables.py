"""As tabelas que mudam por fora (shared/live_tables.py), uma vez por dia: o limite de buscas do Google Books; os endereços do IsThereAnyDeal, da CheapShark e dos jogos
grátis da Epic; o código e as versões com que o Kindle entra na conta da Amazon; e os códigos dos aplicativos das lojas de jogos."""
import os

import settings
from integrations import store_codes
from shared import amazon_app
from shared.google_limits import OnlyTable
from shared.live_tables import check_addresses

ADDRESSES, AMAZON, STORES = "service-addresses", "amazon-app", "store-codes"
TITLES = {AMAZON: "Entrada na Amazon, para o Kindle", STORES: "Entrada nas lojas de jogos"}
DOMAINS = {"itad": "isthereanydeal.com", "cheapshark": "cheapshark.com", "epic_free_games": "epicgames.com"}

LIMITS = OnlyTable(os.path.join(settings.AQUI, "tables"), os.path.join(settings.DATA_DIR, "tabelas"), settings.log, "livros",
                   others={ADDRESSES: lambda data: check_addresses(data, DOMAINS), AMAZON: amazon_app.check_table, STORES: store_codes.check_table}, titles=TITLES)
TABLES = LIMITS.tables


def address(name):
    return TABLES.data(ADDRESSES)[name]


def amazon():
    """O código e as versões com que o Kindle entra na conta (shared/python/amazon_app.py)."""
    return TABLES.data(AMAZON)


def store(name):
    """Os códigos de uma loja de jogos (integrations/store_codes.py)."""
    return TABLES.data(STORES)[name]

"""As tabelas que mudam por fora (shared/live_tables.py), uma vez por dia: o limite de buscas do Google Books e o de consultas da OMDb; os endereços do IsThereAnyDeal, da CheapShark, da Steam, da
GamerPower e dos jogos grátis da Epic; o código e as versões com que o Kindle entra na conta da Amazon; os códigos dos aplicativos das lojas de jogos; as faixas da
classificação indicativa; e os streamings do Brasil."""
import os

import settings
from integrations import gamerpower, igdb, store_codes, streaming_services
from services import age_rating
from shared import ai_errors, amazon_app, api_versions, outside_pages, sensor_lists
from shared.google_limits import TITLE as GOOGLE, OnlyTable
from shared.live_tables import check_addresses

ADDRESSES, AMAZON, STORES = "service-addresses", "amazon-app", "store-codes"
TITLES = {AMAZON: "Entrada na Amazon, para o Kindle", STORES: "Entrada nas lojas de jogos", age_rating.TABLE: age_rating.TITLE, streaming_services.TABLE: "Streamings do Brasil", gamerpower.TABLE: "Lojas dos jogos grátis"}
OMDB = "Limite da OMDb"
OF_KINDS = {TITLES[AMAZON]: ("livro",), GOOGLE: ("livro",), TITLES[STORES]: ("jogo",), TITLES[gamerpower.TABLE]: ("jogo",), OMDB: ("filme", "serie"), age_rating.TITLE: ("filme", "serie"),
            TITLES[streaming_services.TABLE]: ("filme", "serie")}  # de que tipo é cada linha do cartão
# O da Steam leva a chave da pessoa junto: nunca pode ser outro
DOMAINS = {"itad": "isthereanydeal.com", "cheapshark": "cheapshark.com", "epic_free_games": "epicgames.com", "steam": "steampowered.com", "gamerpower": "gamerpower.com",
           "brasilapi": "brasilapi.com.br"}
PAGES = {"prime_history": "github.com"}  # as que a tela só abre


def check_services(data):
    check_addresses(data, DOMAINS)
    outside_pages.check_pages(data, PAGES)


# o que o Xbox dá num pedido, e entre que valores o número faz sentido
XBOX_FITS = {"jogos_por_pedido": (50, 100_000), "horas_por_pedido": (10, 5_000)}


# quantos itens pedir em cada página: a loja que baixa o teto dela recusa o pedido maior, e a leitura para
PER_PAGE = {"igdb": (10, 5_000), "playstation_jogos": (10, 1_000), "playstation_compras": (5, 1_000), "ea": (10, 1_000)}


def check_limits(data):
    sensor_lists.check_limits(data)
    pages = data.get("por_pagina")
    for name, (low, high) in PER_PAGE.items():
        if not isinstance(pages, dict) or type(pages.get(name)) is not int or not low <= pages[name] <= high:
            raise ValueError(f"o limite por_pagina.{name}")
    xbox = data.get("xbox")
    for name, (low, high) in XBOX_FITS.items():
        if not isinstance(xbox, dict) or type(xbox.get(name)) is not int or not low <= xbox[name] <= high:
            raise ValueError(f"o limite xbox.{name}")


LIMITS = OnlyTable(os.path.join(settings.HERE, "tables"), os.path.join(settings.DATA_DIR, "tabelas"), settings.log, "livros", more={OMDB: ("omdb",)},
                   others={ADDRESSES: check_services, sensor_lists.TABLE: check_limits, gamerpower.TABLE: gamerpower.check_table, api_versions.TABLE: api_versions.check_table, AMAZON: amazon_app.check_table, STORES: store_codes.check_table, ai_errors.TABLE: ai_errors.check_table, age_rating.TABLE: age_rating.check_table,
                           streaming_services.TABLE: streaming_services.check_table}, titles=TITLES,
                   uses={gamerpower.TABLE: gamerpower.use_table, api_versions.TABLE: api_versions.use_table, streaming_services.TABLE: streaming_services.use_table, ai_errors.TABLE: ai_errors.use_table, sensor_lists.TABLE: igdb.use_limits})
TABLES = LIMITS.tables


def _of_the_house(name, kinds):
    return any(kinds.get(k) for k in OF_KINDS[name]) if name in OF_KINDS else True


def for_screen(kinds):
    """As linhas do cartão Tabelas, sem as de um tipo desligado em Mais › Opções. kinds: {tipo: ligado}. A tabela continua em dia, para quando ele voltar."""
    return [row for row in LIMITS.for_screen() if _of_the_house(row["nome"], kinds)]


def refresh_now(kinds):
    done = LIMITS.refresh_now()
    return {**done, "changed": [name for name in done["changed"] if _of_the_house(name, kinds)], "tables": [row for row in done["tables"] if _of_the_house(row["nome"], kinds)]}


def address(name):
    return TABLES.data(ADDRESSES)[name]


def pages():
    """As páginas de fora que a tela abre; vazia, a que saiu do ar."""
    return {name: address(name) for name in PAGES}


def age_bands(titles):
    """As faixas da idade indicada que o filtro oferece: as da tabela e as que os títulos têm."""
    return age_rating.bands(TABLES.data(age_rating.TABLE), titles)


def amazon():
    """O código e as versões com que o Kindle entra na conta (shared/python/amazon_app.py)."""
    return TABLES.data(AMAZON)


def limit(service, name):
    """O que um serviço aceita num pedido (a service-limits)."""
    return TABLES.data(sensor_lists.TABLE)[service][name]


def per_page(name):
    """Quantos itens pedir em cada página de um serviço."""
    return limit("por_pagina", name)


def store(name):
    """Os códigos de uma loja de jogos (integrations/store_codes.py)."""
    return TABLES.data(STORES)[name]

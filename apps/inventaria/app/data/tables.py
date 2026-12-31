"""As tabelas que mudam por fora (shared/live_tables.py), uma vez por dia: os prazos do Código de Defesa do Consumidor, a consulta da nota em cada estado, os códigos de pagamento da nota, os códigos fiscais dos produtos, os dois endereços da Tabela FIPE, as bases de código de barras com o limite por minuto delas e o limite de fotos por mês do Google Cloud Vision
(shared/google_limits.py)."""
import os

import settings
from services import product_codes
from shared import ai_errors, api_versions, open_facts, payment_codes, receipt_portals, sensor_lists
from shared.google_limits import OnlyTable
from shared.live_tables import check_addresses

LAW, ADDRESSES = "consumer-law", "service-addresses"
DOMAINS = {"fipe": "brasilapi.com.br", "brasilapi": "brasilapi.com.br", "fipe_spare": "parallelum.com.br", open_facts.ADDRESS: open_facts.DOMAIN, open_facts.SI5: open_facts.SI5_DOMAIN,
           "gemini_redirect": "google.com"}  # por onde o Gemini manda cada página que achou
MAX_DAYS = 3650


def check_law(data):
    """Os prazos, em dias: o de desistir da compra e os de reclamar de um produto durável e de um não durável."""
    if not isinstance(data, dict) or not all(type(data.get(field)) is int and 1 <= data[field] <= MAX_DAYS for field in ("desistir", "reclamar_duravel", "reclamar_nao_duravel")):
        raise ValueError("os prazos do Código do Consumidor não valem")


def check_service_limits(data):
    """O que daqui usa a service-limits: as bases abertas de produto e o tamanho de um sensor."""
    open_facts.check_limits(data)
    sensor_lists.check_limits(data)


LIMITS = OnlyTable(os.path.join(os.path.dirname(os.path.abspath(settings.__file__)), "tables"), os.path.join(settings.DATA_DIR, "tabelas"), settings.log.info, "fotos",
                   others={LAW: check_law, api_versions.TABLE: api_versions.check_table, receipt_portals.TABLE: receipt_portals.check_table, payment_codes.TABLE: payment_codes.check_table, product_codes.TABLE: product_codes.check_table, ai_errors.TABLE: ai_errors.check_table, ADDRESSES: lambda data: check_addresses(data, DOMAINS), open_facts.LIMITS: check_service_limits},
                    titles={LAW: "Prazos do Código do Consumidor", receipt_portals.TABLE: receipt_portals.TITLE, payment_codes.TABLE: payment_codes.TITLE, product_codes.TABLE: product_codes.TITLE},
                   uses={api_versions.TABLE: api_versions.use_table, receipt_portals.TABLE: receipt_portals.use_table, payment_codes.TABLE: payment_codes.use_table, product_codes.TABLE: product_codes.use_table, ai_errors.TABLE: ai_errors.use_table})


def address(name):
    """O endereço de um serviço de fora que a pessoa não escolhe."""
    return LIMITS.tables.data(ADDRESSES)[name]


def barcode_limit():
    """As leituras por minuto que as bases abertas de código de barras dão a cada casa."""
    return LIMITS.tables.data(open_facts.LIMITS)["open_facts"]["por_minuto"]


def law():
    """{desistir, reclamar_duravel, reclamar_nao_duravel}, em dias."""
    return LIMITS.tables.data(LAW)

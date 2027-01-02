"""Os preços em dia sem ninguém pedir: de madrugada, a cada tantos dias, a busca que não gasta nada de ninguém."""
import random
import time

from data import config, files as data_files
from helpers import dates, money
from search import queue
from services import shopping_list
import settings

PRICE_DAYS = 3
NIGHT = (180, 360)  # das 3h às 6h, em minutos: cada casa na sua hora, para os sites não receberem todas de uma vez
MINUTE = random.randrange(*NIGHT)  # noqa: S311  (não é segredo)
TRIED = {"dia": ""}


def every(cfg):
    """De quantos em quantos dias; 0 é Nunca. O que não diz nada é o de início."""
    v = (cfg or {}).get("busca_cada")
    if v is None or isinstance(v, bool):
        return PRICE_DAYS
    try:
        v = int(v)
    except (TypeError, ValueError):
        return PRICE_DAYS
    return v if 0 <= v <= money.EVERY_LIMIT else PRICE_DAYS


def is_time(cfg, last, now_=None):
    """Passou o prazo e é a hora dela; o aparelho que fica desligado de noite busca um dia depois, a qualquer hora."""
    days = every(cfg)
    if not days or not (cfg or {}).get("cep"):
        return False
    now_, at = now_ or time.time(), dates._when(last)
    passed = (now_ - at) / 86400 if at is not None else days
    if passed < days - 0.5:  # a das 4h de anteontem já conta os dias inteiros
        return False
    return MINUTE <= dates.house_minute(now_) < NIGHT[1] or at is not None and passed >= days + 1


def prices_on_the_spot(now_=None):
    """No relógio: uma tentativa por dia."""
    cfg, today = config.load_config(), dates.today_br()
    if TRIED["dia"] == today or not shopping_list.list_names(cfg) or queue._is_busy():
        return None
    if not is_time(cfg, (data_files.read_json(settings.OFFERS, {}) or {}).get("gerado_em"), now_):
        return None
    TRIED["dia"] = today
    settings.log("busca sozinha: os preços da lista")
    return queue.request_search("sozinha")

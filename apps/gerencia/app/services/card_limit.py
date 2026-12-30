"""O uso do limite dos cartões."""
import threading
from datetime import date

from services import charts_gerencia as charts
from data import store
import settings

# o log do uso do limite dos cartões (no banco): um ponto por mês, regravado pela rotina quando muda
_USAGE_LOCK = threading.Lock()


def read_usage():
    try:
        u = store.DATABASE.read("cartoes_uso")
        return u if isinstance(u, dict) else {}
    except (OSError, ValueError):
        return {}


def record_card_usage(d, today=None):
    """O uso do limite de hoje no mês (o último e o maior); só grava quando muda. Nunca atrapalha quem chamou."""
    try:
        with _USAGE_LOCK:
            usage = read_usage()
            if charts.record_usage(usage, charts.data(d, today or date.today()), today or date.today()):
                store.DATABASE.write("cartoes_uso", usage)
                return True
    except Exception as e:  # noqa: BLE001
        settings.log("Uso do limite:", e)
    return False

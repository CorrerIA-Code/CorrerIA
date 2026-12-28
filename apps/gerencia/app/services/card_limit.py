"""O uso do limite dos cartões."""
import threading
from datetime import date

from services import graficos_gerencia as graficos
from data import store
import settings

# o log do uso do limite dos cartões (no banco): um ponto por mês, regravado pela rotina quando muda
_TRAVA_USO = threading.Lock()


def uso_ler():
    try:
        u = store.BANCO.ler("cartoes_uso")
        return u if isinstance(u, dict) else {}
    except (OSError, ValueError):
        return {}


def uso_registrar(d, hoje=None):
    """O uso do limite de hoje no mês (o último e o maior); só grava quando muda. Nunca atrapalha quem chamou."""
    try:
        with _TRAVA_USO:
            uso = uso_ler()
            if graficos.registrar_uso(uso, graficos.dados(d, hoje or date.today()), hoje or date.today()):
                store.BANCO.gravar("cartoes_uso", uso)
                return True
    except Exception as e:  # noqa: BLE001
        settings.log("Uso do limite:", e)
    return False

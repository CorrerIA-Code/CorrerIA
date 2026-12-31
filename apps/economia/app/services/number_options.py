"""Os números das Configurações do EconomIA que cada casa escolhe. O shared/house_numbers.py diz como se guardam."""
from datetime import datetime, timedelta

from data import config, documents
from shared import google_limits, house_numbers, kept_copies

NUMBERS = {**kept_copies.NUMBERS, **kept_copies.HISTORY_NUMBERS, **kept_copies.VOICE_NUMBERS, **google_limits.NUMBERS}


_LAST = {"options": (None, {})}  # (o carimbo do banco, as opções): a tela pede de 45 em 45 segundos


def _options():
    """As opções da casa, sem reler o config quando o banco é o mesmo da última vez."""
    stamp, last = documents.DATABASE.stamp(), _LAST["options"]
    if stamp is None or stamp != last[0]:
        last = _LAST["options"] = (stamp, config.load_config().get("opcoes"))
    return last[1]


def number(key):
    return house_numbers.get(NUMBERS, _options(), key)


google_limits.use_percent(lambda: number("google_pct"))


def history_since(today):
    """O primeiro dia do histórico que ainda fica ("": fica para sempre)."""
    keep = number("historico_dias")
    return (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=keep)).strftime("%Y-%m-%d") if keep else ""

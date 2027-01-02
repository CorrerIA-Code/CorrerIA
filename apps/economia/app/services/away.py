"""A casa viajou: a Reposição e o Para repor esperam a volta. Quem anota é a pessoa, ou os Dias fora do CronologIA; a conta é a do days_away.py."""
from datetime import datetime, timedelta

from data import config
from helpers import dates
from integrations import inventory
from services.days_away import KEPT_TRIPS, periods
import settings
import state

LONGEST = 365
OF_CRONOLOGIA = "cronologia"


def put(cfg, start, end, source=None):
    """Anota um período no lugar dos que ainda não acabaram, da mesma origem. end None: a casa já voltou."""
    today = dates.today_br()
    kept = []
    for p in periods(cfg):
        if p.get("origem") != source or p["ate"] <= today:
            kept.append(p)
        elif p["de"] < today:  # voltou antes: conta só o que já passou
            kept.append(dict(p, ate=today))
    if start and end:
        kept = [p for p in kept if not (p.get("origem") == source and p["de"] == start)]
        kept.append({"de": start, "ate": end, **({"origem": source} if source else {})})
    cfg["repor"] = {**(cfg.get("repor") if isinstance(cfg.get("repor"), dict) else {}), "fora": sorted(kept, key=lambda p: p["de"])[-KEPT_TRIPS:]}


def valid(start, end):
    """Um período que dá para anotar: volta depois de sair, de hoje em diante, no máximo um ano fora."""
    if not (dates.data_ok(start) and dates.data_ok(end)) or not start < end or end <= dates.today_br():
        return False
    return datetime.strptime(end, "%Y-%m-%d") - datetime.strptime(start, "%Y-%m-%d") <= timedelta(days=LONGEST)


def follow_cronologia():
    """No relógio: os Dias fora do CronologIA pausam a Reposição sozinhos, e a volta antes do dia também."""
    told = (inventory._integration_of(OF_CRONOLOGIA) or {}).get("fora", False)
    if told is False:  # o CronologIA de antes não diz
        return
    there = told if isinstance(told, dict) and valid(told.get("de"), told.get("ate")) else {}
    with state.cfg_lock:
        cfg = config.load_config()
        today = dates.today_br()
        mine = next((p for p in periods(cfg) if p.get("origem") == OF_CRONOLOGIA and p["ate"] > today), {})
        if (mine.get("de"), mine.get("ate")) == (there.get("de"), there.get("ate")):
            return
        put(cfg, there.get("de"), there.get("ate"), OF_CRONOLOGIA)
        config.write_config(cfg, by="os Dias fora do CronologIA")
    settings.log("Reposição: " + ("pausada pelos Dias fora do CronologIA" if there else "de volta, pelos Dias fora do CronologIA"))

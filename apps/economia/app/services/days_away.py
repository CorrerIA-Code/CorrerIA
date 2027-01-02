"""Os dias em que a casa ficou fora não contam: nada se gasta. A mesma conta do web/helpers/away.js (o tests/test_away.py compara as duas)."""
from datetime import datetime

from helpers import dates

KEPT_TRIPS = 12
_HOUSE = {"fora": []}  # os períodos da casa, da última configuração lida: quem conta o dia de um item não tem a configuração na mão


def periods(cfg):
    """[{de, ate, origem?}] que valem, na ordem: sai em «de» e volta em «ate»."""
    kept = (cfg.get("repor") or {}).get("fora") if isinstance(cfg.get("repor"), dict) else None
    found = [p for p in kept if isinstance(p, dict) and dates.data_ok(p.get("de")) and dates.data_ok(p.get("ate")) and p["de"] < p["ate"]] if isinstance(kept, list) else []
    return sorted(found, key=lambda p: p["de"])[-KEPT_TRIPS:]


def remember_away(cfg):
    _HOUSE["fora"] = periods(cfg)


def away_now(cfg, today=None):
    """O período em que a casa está fora hoje, ou None."""
    today = today or dates.today_br()
    return next((p for p in periods(cfg) if p["de"] <= today < p["ate"]), None)


def lived(since, until):
    """Quantos dias a casa viveu entre duas datas, sem os dias fora."""
    def days(a, b):
        return (datetime.strptime(b, "%Y-%m-%d") - datetime.strptime(a, "%Y-%m-%d")).days
    return days(since, until) - sum(days(max(p["de"], since), min(p["ate"], until)) for p in _HOUSE["fora"] if max(p["de"], since) < min(p["ate"], until))


def pushed(since, until):
    """O dia em que acaba o que conta desde «since» e acabaria em «until»: um dia a mais por dia fora."""
    end = datetime.strptime(until, "%Y-%m-%d")
    for p in _HOUSE["fora"]:
        start = max(p["de"], since)
        if start < p["ate"] and start < end.strftime("%Y-%m-%d"):
            end += datetime.strptime(p["ate"], "%Y-%m-%d") - datetime.strptime(start, "%Y-%m-%d")
    return end.strftime("%Y-%m-%d")

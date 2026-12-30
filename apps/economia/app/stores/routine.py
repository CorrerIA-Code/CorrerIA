"""Encontrar lojas sozinho, a cada tantos dias."""
import threading
from datetime import datetime, timedelta, timezone

from services import phone_notices
from data import config, export, files as data_files
from helpers import dates, money, text_economia as text
from search import queue
from services import notices
import settings
from stores import find, map as map_mod, price_test

STORES_WAIT_H = 6             # o mapa que não respondeu: tenta de novo depois disso
ROUTINE = {"ben_dia": "", "ben_rodando": False, "lojas_rodando": False, "lojas_falhou": None}


def _each(cfg, key):
    v = (cfg or {}).get(key)
    try:
        v = 0 if isinstance(v, bool) else int(v or 0)
    except (TypeError, ValueError):
        return 0
    return v if 0 <= v <= money.EVERY_LIMIT else 0


def each_store(cfg):
    """De quantos em quantos dias o app encontra as lojas sozinho (0: Nunca, o de início; o botão Encontrar lojas)."""
    return _each(cfg, "lojas_cada")


def _stale(at, days, now_):
    q = dates._when(at)
    return q is None or now_.timestamp() - q >= days * 86400


def tracked_store_names(cfg, of=None):
    """Os nomes das lojas com endereço que a casa acompanha (as que o mapa acha; sem as online)."""
    info, is_tracking = export.followed_networks(cfg, (data_files.read_json(settings.OFFERS, {}) or {}) if of is None else of)
    return {i["nome"] for rid, i in info.items() if i["cat"] != "online" and i["loja"] and is_tracking(rid)}


def stores_on_the_spot(now_=None):
    """No laço do servidor: com o Encontrar lojas a cada, lê o mapa de novo quando o guardado passou do prazo (numa thread,
    fora de uma busca e do teste das lojas). O mapa que não respondeu espera STORES_WAIT_H horas. Devolve a thread."""
    cfg = config.load_config()
    days = each_store(cfg)
    now_ = now_ or datetime.now(timezone.utc)
    if not days or ROUTINE["lojas_rodando"] or queue._is_busy() or price_test.PROBE["rodando"]:
        return None
    if ROUTINE["lojas_falhou"] and now_ - ROUTINE["lojas_falhou"] < timedelta(hours=STORES_WAIT_H):
        return None
    if not _stale((data_files.read_json(map_mod.MAP_STORES, {}) or {}).get("em"), days, now_):
        return None
    ROUTINE["lojas_rodando"] = True
    t = threading.Thread(target=run_stores_routine, args=(now_,), daemon=True)
    t.start()
    return t


def run_stores_routine(now_=None):
    """O Encontrar lojas sozinho (o refresh_map_stores do botão); as lojas que a casa passou a acompanhar vão para o aviso."""
    try:
        before = tracked_store_names(config.load_config())
        r = find.refresh_map_stores({})
        if not r.get("ok"):
            ROUTINE["lojas_falhou"] = now_ or datetime.now(timezone.utc)
            settings.log(f"Encontrar lojas sozinho: {r.get('msg')}")
            return []
        ROUTINE["lojas_falhou"] = None
        cfg = config.load_config()
        new_list = sorted(tracked_store_names(cfg) - before, key=text.norm)
        if new_list:
            notices.notify(cfg, "lojas", phone_notices.stores_text(new_list), "economia-lojas", "Lojas novas")
        return new_list
    finally:
        ROUTINE["lojas_rodando"] = False

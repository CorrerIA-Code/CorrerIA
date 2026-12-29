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

LOJAS_ESPERA_H = 6             # o mapa que não respondeu: tenta de novo depois disso
ROTINA = {"ben_dia": "", "ben_rodando": False, "lojas_rodando": False, "lojas_falhou": None}


def _cada(cfg, chave):
    v = (cfg or {}).get(chave)
    try:
        v = 0 if isinstance(v, bool) else int(v or 0)
    except (TypeError, ValueError):
        return 0
    return v if 0 <= v <= money.CADA_MAX else 0


def lojas_cada(cfg):
    """De quantos em quantos dias o app encontra as lojas sozinho (0: Nunca, o de início; o botão Encontrar lojas)."""
    return _cada(cfg, "lojas_cada")


def _velho(em, dias, agora_):
    q = dates._quando(em)
    return q is None or agora_.timestamp() - q >= dias * 86400


def lojas_acompanhadas_nomes(cfg, of=None):
    """Os nomes das lojas com endereço que a casa acompanha (as que o mapa acha; sem as online)."""
    info, acompanha = export.redes_acompanhadas(cfg, (data_files.ler_json(settings.OFERTAS, {}) or {}) if of is None else of)
    return {i["nome"] for rid, i in info.items() if i["cat"] != "online" and i["loja"] and acompanha(rid)}


def lojas_na_hora(agora_=None):
    """No laço do servidor: com o Encontrar lojas a cada, lê o mapa de novo quando o guardado passou do prazo (numa thread,
    fora de uma busca e do teste das lojas). O mapa que não respondeu espera LOJAS_ESPERA_H horas. Devolve a thread."""
    cfg = config.ler_config()
    dias = lojas_cada(cfg)
    agora_ = agora_ or datetime.now(timezone.utc)
    if not dias or ROTINA["lojas_rodando"] or queue._ocupada() or price_test.SONDA["rodando"]:
        return None
    if ROTINA["lojas_falhou"] and agora_ - ROTINA["lojas_falhou"] < timedelta(hours=LOJAS_ESPERA_H):
        return None
    if not _velho((data_files.ler_json(map_mod.LOJAS_MAPA, {}) or {}).get("em"), dias, agora_):
        return None
    ROTINA["lojas_rodando"] = True
    t = threading.Thread(target=lojas_rodar, args=(agora_,), daemon=True)
    t.start()
    return t


def lojas_rodar(agora_=None):
    """O Encontrar lojas sozinho (o atualizar_lojas_mapa do botão); as lojas que a casa passou a acompanhar vão para o aviso."""
    try:
        antes = lojas_acompanhadas_nomes(config.ler_config())
        r = find.atualizar_lojas_mapa({})
        if not r.get("ok"):
            ROTINA["lojas_falhou"] = agora_ or datetime.now(timezone.utc)
            settings.log(f"Encontrar lojas sozinho: {r.get('msg')}")
            return []
        ROTINA["lojas_falhou"] = None
        cfg = config.ler_config()
        novas = sorted(lojas_acompanhadas_nomes(cfg) - antes, key=text.norm)
        if novas:
            notices.avisar(cfg, "lojas", phone_notices.texto_lojas(novas), "economia-lojas", "Lojas novas")
        return novas
    finally:
        ROTINA["lojas_rodando"] = False

"""Os streamings que existem no Brasil, da própria fonte: a lista de serviços do TMDB, uma vez por semana, com a chave da casa. A lista de lá mistura as lojas que só alugam e
vendem e os canais vendidos dentro de outro serviço: o serviço que o OdisseIA não conhece só entra quando o TMDB tem um título dele por assinatura. Sem a chave, ou enquanto o
TMDB não responde, vale a tabela (integrations/streaming_services.py)."""
import json
import os
import re
from datetime import datetime, timedelta

from integrations import catalogs
from integrations import streaming_services as ST
from integrations import tmdb as T
from services import stores
import settings

FILE = os.path.join(settings.DATA_DIR, "streamings_brasil.json")
EVERY, AGAIN, CHECK_LASTS = timedelta(days=7), timedelta(hours=6), timedelta(days=60)
MAX_CHECKS = 12  # quantos desconhecidos conferir por vez: cada um são até dois pedidos ao TMDB; o resto fica para daqui a 6 horas
CHANNEL = re.compile(r"\bchannel\b", re.I)


def read():
    """{em, tentou, nomes, conferidos: {id: [se é por assinatura, o dia]}}"""
    try:
        with open(FILE, encoding="utf-8") as f:
            saved = json.load(f)
    except (OSError, ValueError):
        saved = {}
    saved = saved if isinstance(saved, dict) else {}
    names = [n for n in saved.get("nomes") if isinstance(n, str) and 0 < len(n) <= 60] if isinstance(saved.get("nomes"), list) else []
    checked = {k: v for k, v in saved["conferidos"].items() if isinstance(v, list) and len(v) == 2 and isinstance(v[0], bool)} if isinstance(saved.get("conferidos"), dict) else {}
    return {"em": str(saved.get("em") or ""), "tentou": str(saved.get("tentou") or ""), "nomes": names, "conferidos": checked}


def _is_due(saved, now):
    def older(key, span):
        when = stores._quando_iso(saved[key])
        return not when or now - when >= span
    return older("em", EVERY) and older("tentou", AGAIN)


def refresh(now=None):
    """Lê a lista do TMDB se passou uma semana. Devolve se os streamings oferecidos mudaram."""
    now, saved = now or datetime.now(), read()
    if not catalogs.chave_tmdb():
        ST.use_source([])
        return False
    if not _is_due(saved, now):
        return False
    client, checked = catalogs.cliente(), {k: v for k, v in saved["conferidos"].items() if (stores._quando_iso(v[1]) or datetime.min) >= now - CHECK_LASTS}
    saved["tentou"] = now.isoformat(timespec="seconds")
    try:
        services, asked, unread = client.provedores(), 0, False
        for service in services:
            key = str(service["id"])
            if ST.recognize(service["nome"]) or CHANNEL.search(service["nome"]) or key in checked:
                continue
            if asked >= MAX_CHECKS:
                unread = True
                break
            asked += 1
            checked[key] = [client.por_assinatura(service["id"]), saved["tentou"]]
    except T.ErroTMDB as e:
        settings.log("Streamings do Brasil: vale a lista de antes:", e)
        stores._gravar_json(FILE, dict(saved, conferidos=checked))
        return False
    names = [ST.recognize(s["nome"]) or s["nome"] for s in services if not CHANNEL.search(s["nome"]) and (ST.recognize(s["nome"]) or checked.get(str(s["id"]), [False])[0])]
    before = ST.known()
    stores._gravar_json(FILE, {"em": "" if unread else saved["tentou"], "tentou": saved["tentou"], "nomes": list(dict.fromkeys(names)), "conferidos": checked})
    ST.use_source(names)
    return ST.known() != before


ST.use_source(read()["nomes"])

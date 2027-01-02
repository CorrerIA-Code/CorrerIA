"""Os avisos no celular."""
import os
import threading
import time
from datetime import datetime, timedelta

from shared.late_call import after
from shared import people_colors

from services import phone_notices
from data import config, files as data_files
from helpers import dates, text_economia as text
from integrations import home_assistant
from services import price_drop
import settings
from stores import benefits, routine
from shared import safe_files, ws_ha

NOTICES = phone_notices.Notices(lambda method, full_path, body=None: home_assistant.ha_api(method, full_path, body, timeout=15),
                       lambda command: ws_ha.ask(settings.HA_WS, home_assistant.ha_token(), command), after(settings, "log"))


# As lojas e os benefícios novos que nenhum celular recebeu ({lojas ou ben: {linha: o dia em que apareceu}}): o Home Assistant fora do ar na hora
# do aviso. O relógio (clock.py) tenta de novo por PENDING_DAYS dias
PENDING = os.path.join(settings.DATA, "avisos_pendentes.json")
PENDING_DAYS, RETRY_SECONDS = 3, 600
FOUND = {"lojas": (phone_notices.stores_text, "economia-lojas", "Lojas novas"), "ben": (phone_notices.benefits_text, "economia-beneficios", "Benefícios dos clubes")}
_LAST_TRY = {"at": None}


def _who_gets(cfg, k):
    """Os person.* que recebem o aviso de `k`: ninguém com a chave dele desligada ou fora do Home Assistant."""
    is_on = (cfg or {}).get(k + "_aviso") is True and home_assistant.ha_token()
    return {x for x in cfg.get(k + "_para") or [] if isinstance(x, str)} if is_on else set()


def notify_found(k, new_rows=()):
    """O aviso de `k` (lojas ou ben) com as linhas novas e as que ficaram para trás. O que nenhum celular recebeu espera a próxima volta."""
    cfg, today = config.load_config(), dates.today_br()
    oldest = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=PENDING_DAYS)).date().isoformat()
    write, group, channel = FOUND[k]
    with safe_files.lock(PENDING):
        pending = data_files.read_json(PENDING, {}) or {}
        rows = {**{r: day for r, day in (pending.get(k) or {}).items() if day > oldest}, **dict.fromkeys(new_rows, today)} if _who_gets(cfg, k) else {}
        if rows and notify(cfg, k, write(list(rows)), group, channel):
            rows = {}
        if rows != (pending.get(k) or {}):
            data_files.write_json(PENDING, {**{x: v for x, v in pending.items() if x != k}, **({k: rows} if rows else {})})


def notify_pending():
    """No laço do servidor: tenta de novo, de RETRY_SECONDS em RETRY_SECONDS, o aviso que nenhum celular recebeu."""
    pending = data_files.read_json(PENDING, {}) or {}
    if not pending or _LAST_TRY["at"] is not None and time.monotonic() - _LAST_TRY["at"] < RETRY_SECONDS:
        return
    _LAST_TRY["at"] = time.monotonic()
    for k in FOUND:
        if pending.get(k):
            notify_found(k)


def notify(cfg, k, message, group, channel, full_path="/mais/lojas", without=""):
    """O aviso de `k` (lojas, ben, baixou ou mercado) para os celulares de quem foi escolhido, com a chave dele ligada; devolve quantos
    o Home Assistant aceitou. O toque abre Mais › Lojas ou o `caminho`. without: o nome de quem já sabe."""
    to = _who_gets(cfg, k)
    if not to:
        return 0
    try:
        targets = [c for p in NOTICES.people_list() if p["id"] in to and not (without and text.norm(p["nome"]) == text.norm(without)) for c in p["celulares"]]
    except Exception as e:  # noqa: BLE001  (o Home Assistant fora: o aviso fica para a próxima)
        settings.log(f"Aviso no celular: {e}")
        return 0
    return NOTICES.submit(targets, message, group, group=group, channel=channel, full_path=full_path) if targets else 0


def tell_answers(cfg, answers):
    """Quem só pede fica sabendo: «Entrou na lista: chocolate» ou «Hoje não: chocolate», no celular dela. Sem esperar por isso."""
    if not answers or not home_assistant.ha_token():
        return

    def tell():
        try:
            people = NOTICES.people_list()
        except Exception as e:  # noqa: BLE001  (o Home Assistant fora: a lista já mostra a resposta)
            return settings.log(f"Aviso no celular: {e}")
        for who in {by for by, _, _ in answers}:
            phones = [c for p in people if text.norm(p["nome"]) == text.norm(who) for c in p["celulares"]]
            said = [("Entrou na lista: " if put else "Hoje não: ") + name for by, name, put in answers if by == who]
            if phones:
                NOTICES.submit(phones, {"title": "EconomIA: o seu pedido", "message": "\n".join(said)}, "economia_pedido", full_path="/")
        return None
    threading.Thread(target=tell, daemon=True).start()


def notice_people(user_id=None):
    """Quem pode receber o aviso: [{"id", "nome", "celular": tem celular, "eu": é quem está usando o app}]."""
    if not home_assistant.ha_token():
        raise settings.SearchError("Fora do Home Assistant não dá para avisar no celular.")
    colors = people_colors.read(settings.CRONOLOGIA_FILE)  # A cor de cada pessoa, a da CronologIA achada pelo nome; sem achar, sem cor
    return [dict({"id": p["id"], "nome": p["nome"], "celular": bool(p["celulares"]), "eu": bool(user_id) and p["user_id"] == user_id},
                 **({"cor": c} if (c := people_colors.color_of(p["nome"], colors)) else {})) for p in NOTICES.people_list(force=True)]


def testar_aviso(user_id, kind="lojas"):
    """Testar no meu celular: o aviso de agora nos celulares de quem está usando o app, com as lojas, o último clube achado ou
    os itens abaixo da média (ou um exemplo)."""
    if not home_assistant.ha_token():
        raise settings.SearchError("Fora do Home Assistant não dá para avisar no celular.")
    me = next((p for p in NOTICES.people_list(force=True) if user_id and p["user_id"] == user_id), None)
    if not me:
        raise settings.SearchError("Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).")
    if not me["celulares"]:
        raise settings.SearchError("Nenhum celular ligado a você.")
    full_path = "/mais/lojas"
    if kind == "baixou":
        message = phone_notices.dropped_text([price_drop.price_drop_row(x) for x in price_drop.below_average(config.load_config())[0][:3]]
                                    or [price_drop.price_drop_row({"produto": "Café 500 g", "preco": 18.9, "loja": "Mercado Exemplo", "pct": 12})])
        group, channel, full_path = price_drop.DROPPED_NOTICE
    elif kind == "mercado":
        message, full_path = {"title": "EconomIA: alguém está no Mercado Exemplo", "message": "Falta alguma coisa? Ponha na lista agora: aparece lá."}, "/agora"
        group, channel = "economia-no-mercado", "Alguém no mercado"
    elif kind == "beneficios":
        clubs = [v for v in (data_files.read_json(benefits.CLUBS_FILE, {}) or {}).values() if isinstance(v, dict) and v.get("clube") and v.get("loja")]
        last = max(clubs, key=lambda v: v.get("em") or "", default=None)
        message = phone_notices.benefits_text([f"{last['loja']}: {last['clube']}" if last else "Mercado Exemplo: Clube Exemplo"])
        group, channel = "economia-beneficios", "Benefícios dos clubes"
    else:
        message = phone_notices.stores_text(sorted(routine.tracked_store_names(config.load_config()), key=text.norm)[:2] or ["Mercado Exemplo"])
        group, channel = "economia-lojas", "Lojas novas"
    message["message"] = "Exemplo:\n" + message["message"]
    if not NOTICES.submit(me["celulares"], message, group + "-teste", group=group, channel=channel, full_path=full_path):
        raise settings.SearchError("O aviso não chegou ao celular.")
    return {"enviados": len(me["celulares"])}

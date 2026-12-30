"""As Alexas: entrar, falar e o alarme."""
import base64
import json
import re
from datetime import datetime, timedelta

from integrations import echo_devices
from integrations import apps
from ai import chat_apps
import context
from services import config
import settings

# ---------- As Alexas sem o Home Assistant (alexa.py e echo_devices.py) ----------
def public_address():
    """O endereço da casa na internet que está em uso, ou "" (sem o conector nem o WhatsApp ligados, ninguém de fora chega aqui)."""
    c = config.load_config()
    return (c["endereco_mcp"] if c["mcp"] or c["tunel"] else "") or (c["endereco"] if config.wa_enabled(c) else "")


def _alexa_use(app_id, name, args):
    """Uma ferramenta de um app, inteira, como o próprio CorrerIA; LookupError sem o app."""
    with apps.of_home():
        a = next((a for a in context.APPS.item_list() if a["app"] == app_id and a.get("ferramentas")), None)
    if not a:
        raise LookupError(app_id)
    return context.APPS.use(a, name, args, {"nome": "Alexa"}, "CorrerIA", timeout=20, maximum=None)


def _alexa_shopping(text):
    """[(o item, se já foi comprado)] do economia_lista; ValueError numa resposta que não é a lista."""
    t = chat_apps.purchases(text, datetime.now().date(), lambda *a: True)
    items = [(re.sub(r"^\d+ × ", "", i["nome"]), i["feito"]) for g in t["grupos"] for i in g["itens"]]
    if not items and "está vazia" not in text:
        raise ValueError("não é a lista")
    return items


ALEXA = echo_devices.Home(settings.DATA_DIR, lambda: {"compras": config.load_config()["alexa_compras"], "tarefas": config.load_config()["alexa_tarefas"]}, _alexa_use, public_address, _alexa_shopping, settings.log)


def alexa_post(p, c):
    """O que a tela pede às Alexas; entrar, sair e escolher as listas, só quem administra (LOCAL_ADMIN_ONLY)."""
    ids = c.get("onde")
    if ids is not None and (not isinstance(ids, list) or len(ids) > 60 or not all(isinstance(i, str) for i in ids)):
        raise ValueError("Escolha uma Alexa.")
    if p == "/api/alexa/comecar":
        return {"url": ALEXA.account.inbound_address()}
    if p == "/api/alexa/entrar":
        ALEXA.account.enter(str(c.get("endereco") or "")[:4000])
        return {"alexa": ALEXA.summary()}
    if p == "/api/alexa/sair":
        r = ALEXA.account.leave()
        config.save_config({"alexa_compras": False, "alexa_tarefas": ""})
        return {"alexa": ALEXA.summary(), **r}
    if p == "/api/alexa/listas":
        try:
            r = json.loads(_alexa_use("resolvia", "resumo", {}))
        except LookupError:
            return {"listas": []}
        return {"listas": [{"id": x["id"], "nome": x["nome"]} for x in r["listas"]]}
    if p == "/api/alexa/mandar":
        return {"dito": ALEXA.say(str(c.get("texto") or ""), ids, c.get("sino") is True)}
    if p == "/api/alexa/audio":
        try:
            pcm = base64.b64decode(str(c.get("pcm") or ""), validate=True)
        except ValueError:
            raise ValueError("Pedido inválido.") from None
        return {"dito": ALEXA.written(pcm, ids)}
    if p == "/api/alexa/alarme":
        return {"dito": alexa_alarm(ids[0] if ids else "", c.get("hora"), c.get("dias") or []), **ALEXA.screen()}
    if p == "/api/alexa/apagar-alarme":
        ALEXA.account.delete_notice(str(c.get("id") or ""))
        return ALEXA.screen()
    return None


def alexa_alarm(where, time, days, day=""):
    """Cria o alarme na próxima vez dessa hora (ou no dia dito) e devolve a frase."""
    if not where:
        raise ValueError("Escolha uma Alexa.")
    if not isinstance(days, list) or any(isinstance(d, bool) or d not in range(7) for d in days):
        raise ValueError("Escolha o dia e a hora do alarme.")
    h, m = echo_devices.time_of(time)
    now = datetime.now()
    try:
        q = (datetime.strptime(day, "%Y-%m-%d") if day else now).replace(hour=h, minute=m, second=0, microsecond=0)
    except ValueError:
        raise ValueError("O dia do alarme: AAAA-MM-DD.") from None
    if not day and not days and q <= now:
        q += timedelta(days=1)
    ALEXA.account.create_alarm(where, q, days)
    return f"Alarme às {h:02d}:{m:02d}" + (", " + echo_devices.when({"repete": sorted(set(days)), "quando": None, "hora": ""}) if days else f", {q:%d/%m}") + f", em {echo_devices.merge(ALEXA.names([where]))}"

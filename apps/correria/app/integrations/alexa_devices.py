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
def endereco_publico():
    """O endereço da casa na internet que está em uso, ou "" (sem o conector nem o WhatsApp ligados, ninguém de fora chega aqui)."""
    c = config.ler_config()
    return (c["endereco_mcp"] if c["mcp"] or c["tunel"] else "") or (c["endereco"] if config.wa_ligado(c) else "")


def _alexa_usar(app_id, nome, args):
    """Uma ferramenta de um app, inteira, como o próprio CorrerIA; LookupError sem o app."""
    with apps.da_casa():
        a = next((a for a in context.APPS.lista() if a["app"] == app_id and a.get("ferramentas")), None)
    if not a:
        raise LookupError(app_id)
    return context.APPS.usar(a, nome, args, {"nome": "Alexa"}, "CorrerIA", timeout=20, maximo=None)


def _alexa_compras(texto):
    """[(o item, se já foi comprado)] do economia_lista; ValueError numa resposta que não é a lista."""
    t = chat_apps.compras(texto, datetime.now().date(), lambda *a: True)
    itens = [(re.sub(r"^\d+ × ", "", i["nome"]), i["feito"]) for g in t["grupos"] for i in g["itens"]]
    if not itens and "está vazia" not in texto:
        raise ValueError("não é a lista")
    return itens


ALEXA = echo_devices.Casa(settings.DATA_DIR, lambda: {"compras": config.ler_config()["alexa_compras"], "tarefas": config.ler_config()["alexa_tarefas"]}, _alexa_usar, endereco_publico, _alexa_compras, settings.log)


def alexa_post(p, c):
    """O que a tela pede às Alexas; entrar, sair e escolher as listas, só quem administra (SO_ADMIN_DAQUI)."""
    ids = c.get("onde")
    if ids is not None and (not isinstance(ids, list) or len(ids) > 60 or not all(isinstance(i, str) for i in ids)):
        raise ValueError("Escolha uma Alexa.")
    if p == "/api/alexa/comecar":
        return {"url": ALEXA.conta.endereco_de_entrada()}
    if p == "/api/alexa/entrar":
        ALEXA.conta.entrar(str(c.get("endereco") or "")[:4000])
        return {"alexa": ALEXA.resumo()}
    if p == "/api/alexa/sair":
        r = ALEXA.conta.sair()
        config.salvar_config({"alexa_compras": False, "alexa_tarefas": ""})
        return {"alexa": ALEXA.resumo(), **r}
    if p == "/api/alexa/listas":
        try:
            r = json.loads(_alexa_usar("resolvia", "resumo", {}))
        except LookupError:
            return {"listas": []}
        return {"listas": [{"id": x["id"], "nome": x["nome"]} for x in r["listas"]]}
    if p == "/api/alexa/mandar":
        return {"dito": ALEXA.dizer(str(c.get("texto") or ""), ids, c.get("sino") is True)}
    if p == "/api/alexa/audio":
        try:
            pcm = base64.b64decode(str(c.get("pcm") or ""), validate=True)
        except ValueError:
            raise ValueError("Pedido inválido.") from None
        return {"dito": ALEXA.gravado(pcm, ids)}
    if p == "/api/alexa/alarme":
        return {"dito": alexa_alarme(ids[0] if ids else "", c.get("hora"), c.get("dias") or []), **ALEXA.tela()}
    if p == "/api/alexa/apagar-alarme":
        ALEXA.conta.apagar_aviso(str(c.get("id") or ""))
        return ALEXA.tela()
    return None


def alexa_alarme(onde, hora, dias, dia=""):
    """Cria o alarme na próxima vez dessa hora (ou no dia dito) e devolve a frase."""
    if not onde:
        raise ValueError("Escolha uma Alexa.")
    if not isinstance(dias, list) or any(isinstance(d, bool) or d not in range(7) for d in dias):
        raise ValueError("Escolha o dia e a hora do alarme.")
    h, m = echo_devices.hora_de(hora)
    agora = datetime.now()
    try:
        q = (datetime.strptime(dia, "%Y-%m-%d") if dia else agora).replace(hour=h, minute=m, second=0, microsecond=0)
    except ValueError:
        raise ValueError("O dia do alarme: AAAA-MM-DD.") from None
    if not dia and not dias and q <= agora:
        q += timedelta(days=1)
    ALEXA.conta.criar_alarme(onde, q, dias)
    return f"Alarme às {h:02d}:{m:02d}" + (", " + echo_devices.quando({"repete": sorted(set(dias)), "quando": None, "hora": ""}) if dias else f", {q:%d/%m}") + f", em {echo_devices.junta(ALEXA.nomes([onde]))}"

"""Pedidos ao Home Assistant, as pessoas e as IAs dele."""
import http.client
import json
import re
import time
import urllib.request

from integrations import apps
from integrations import house_assist
from integrations import house_states
from ai import ai_correria as ia
from integrations import whatsapp
from ai import home_ai
import context
from data import store
from services import config, number_options
import settings

# ---------------------------------------------------------------- pessoas da casa (Home Assistant)

_cached_people = {"t": 0.0, "v": None}


def ha_get(full_path, timeout=10):
    req = urllib.request.Request(settings.HA_API + full_path, headers={"Authorization": f"Bearer {settings.TOKEN}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


STATES = house_states.StateList(lambda timeout: ha_get("/states", timeout))


# A tela do app que ainda não gravou a `tela` no correria.json (não foi aberto desde que atualizou): o Supervisor diz o endereço dela (o
# `ingress_url` do addons/<slug>/info), e a janela abre aqui em vez de levar ao app. Guardado 10 minutos (sem resposta, 1 minuto).
_sup_screens = {}


def supervisor_screen(dashboard):
    """A tela do app pelo Supervisor (/api/hassio_ingress/<token>), pelo painel /app/<slug>; "" sem ela."""
    m = re.fullmatch(r"/app/([a-z0-9_]+)", str(dashboard or ""))
    if not settings.TOKEN or not m:
        return ""
    slug, now = m.group(1), time.time()
    v = _sup_screens.get(slug)
    if v and now < v[1]:
        return v[0]
    screen = ""
    try:
        req = urllib.request.Request(f"{settings.SUPERVISOR}/addons/{slug}/info", headers={"Authorization": f"Bearer {settings.TOKEN}"})
        with urllib.request.urlopen(req, timeout=4) as r:
            d = json.loads(r.read())
        data = d.get("data") if isinstance(d, dict) and isinstance(d.get("data"), dict) else {}
        screen = apps.screen_of({"tela": data.get("ingress_url")})
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log(f"Não consegui ver a tela do {slug} no Supervisor:", e)
    _sup_screens[slug] = (screen, now + (600 if screen else 60))
    return screen


def add_with_screen():
    """O menu do Adicionar (APPS.adicionar), com a tela do Supervisor no app ligado que ainda não disse a dele."""
    out = context.APPS.add()
    for a in out:
        if a["ligado"] and not a["tela"] and a["painel"]:
            a["tela"] = supervisor_screen(a["painel"])
    return out


def ha_people():
    """As pessoas do Home Assistant: [{id, nome, usuario}] (usuario: o login dela no Home Assistant, para a conversa da
    tela). Fora dele (no computador), Ana e Beto de exemplo."""
    if not settings.TOKEN:
        return [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana"}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto"}] if settings.DEV else []
    if _cached_people["v"] is not None and time.time() - _cached_people["t"] < 60:
        return _cached_people["v"]
    try:
        states, at = STATES.read(60)
        v = sorted(({"id": s["entity_id"], "nome": (s.get("attributes") or {}).get("friendly_name") or s["entity_id"][7:],
                     "usuario": str((s.get("attributes") or {}).get("user_id") or "")}
                    for s in states if isinstance(s, dict) and str(s.get("entity_id", "")).startswith("person.")), key=lambda p: p["nome"].lower())
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log("Não consegui ver as pessoas do Home Assistant:", e)
        return _cached_people["v"] or []
    _cached_people.update(t=at, v=v)
    return v


_ais_cache = {"t": 0.0, "v": None}


def ha_ais():
    """As IAs do Home Assistant que fazem tarefas (as entidades ai_task.*): [{id, nome}]. Fora dele, duas de exemplo."""
    if not settings.TOKEN:
        return [{"id": "ai_task.ia_de_exemplo", "nome": "IA de exemplo", "imagens": True}, {"id": "ai_task.outra_ia", "nome": "Outra IA", "imagens": False}] if settings.DEV else []
    if _ais_cache["v"] is not None and time.time() - _ais_cache["t"] < 60:
        return _ais_cache["v"]
    try:
        states, at = STATES.read(60)
        # Imagens, as que leem foto e PDF (o recurso de anexos da tarefa de IA, o 2 do supported_features)
        v = sorted(({"id": s["entity_id"], "nome": (s.get("attributes") or {}).get("friendly_name") or s["entity_id"][8:],
                     "imagens": bool(int((s.get("attributes") or {}).get("supported_features") or 0) & 2)}
                    for s in states if isinstance(s, dict) and str(s.get("entity_id", "")).startswith("ai_task.")),
                   key=lambda x: x["nome"].lower())
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log("Não consegui ver as IAs do Home Assistant:", e)
        return _ais_cache["v"] or []
    _ais_cache.update(t=at, v=v)
    return v


def forget_ais():
    """O Verificar de novo: as IAs do Home Assistant são pedidas agora."""
    STATES.forget()
    _ais_cache.update(t=0.0, v=None)


def ai_name(c=None, ent=None):
    """O nome da IA que conversa (ou de ent): a escolhida ou, na padrão, a única que existe (com mais de uma, não dá para
    saber qual)."""
    c = c or config.load_config()
    item_list = ha_ais()
    ent = c["ia_entidade"] if ent is None else ent
    if ent:
        return next((x["nome"] for x in item_list if x["id"] == ent), ent)
    return item_list[0]["nome"] if len(item_list) == 1 else ""


def person_of_number(number, c=None):
    """Quem é esse número (só as pessoas com número cadastrado conversam): {id, nome} ou None."""
    c = c or config.load_config()
    pid = next((k for k, v in c["pessoas"].items() if whatsapp.same_number(v, number)), None)
    return person_by_id(pid) if pid else None


def person_by_id(pid):
    """{id, nome} desta pessoa; quem saiu da casa fica com o nome tirado do id."""
    name = next((p["nome"] for p in ha_people() if p["id"] == pid), None) or pid[7:].replace("_", " ").title()
    return {"id": pid, "nome": name}


# ---------------------------------------------------------------- a IA do Home Assistant com as ferramentas dos apps

def _is_command(full_path):
    """O pedido pode mudar um aparelho: um serviço (o que só devolve uma resposta, como a previsão do tempo, não) ou uma frase para o Assist."""
    return full_path.startswith("/conversation/") or full_path.startswith("/services/") and "return_response" not in full_path


def ha_post(full_path, body, timeout=20):
    req = urllib.request.Request(settings.HA_API + full_path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {settings.TOKEN}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=number_options.patience(timeout) if full_path.startswith(("/services/ai_task/", "/services/conversation/")) else timeout) as r:
            return json.loads(r.read() or b"{}")
    finally:
        if _is_command(full_path):  # também o que não respondeu: ele pode ter feito
            STATES.forget()


def count_usage(*a, **k):
    """Uma chamada à IA do Home Assistant, no Uso da IA. Sem lugar no disco para guardar a conta, a resposta, que já veio, segue para quem pediu
    (como a do Claude e a do Gemini, no record_direct)."""
    try:
        store.USAGE.record(*a, **k)
    except OSError as e:
        settings.log("Uso da IA: não consegui guardar a conta:", e)


def ha_error(e):
    """O erro de uma chamada à IA do Home Assistant (o ai_task.generate_data): (a frase para a pessoa, o que o Home
    Assistant ou o provedor disse, para o registro e o Uso da IA)."""
    if isinstance(e, ia.AiError):
        return str(e), e.technical
    if isinstance(e, urllib.error.HTTPError):  # o Home Assistant respondeu: quem falhou foi a IA dele
        try:
            msg = json.loads(e.read() or b"{}").get("message")
        except (ValueError, AttributeError, http.client.HTTPException, OSError):  # também a recusa que chega cortada
            msg = None
        msg = str(msg or "")  # na frase entra só o que a IA disse; o que o Home Assistant respondeu fica no registro
        return home_ai.NO_AI if _ais_cache["v"] == [] else apps.ai_sentence(msg), msg or f"O Home Assistant respondeu {e.code}."
    return house_assist.NO_ANSWER, f"Não consegui falar com o Home Assistant ({getattr(e, 'reason', e)})."


def ha_text(full_path, body, timeout=15):
    """Um POST ao Home Assistant que responde texto (o /api/template)."""
    req = urllib.request.Request(settings.HA_API + full_path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {settings.TOKEN}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def by_model(model, of_states):
    """A resposta de um modelo; no site do CorrerIA, que não tem modelos (404), a mesma coisa tirada dos estados."""
    try:
        return ha_text("/template", {"template": model})
    except urllib.error.HTTPError as e:
        e.close()
        if e.code != 404:
            raise
        return of_states([s for s in ha_get("/states") or [] if isinstance(s, dict)])

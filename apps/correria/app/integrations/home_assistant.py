"""Pedidos ao Home Assistant, as pessoas e as IAs dele."""
import http.client
import json
import re
import time
import urllib.request

from integrations import apps
from integrations import house_assist
from ai import ai_correria as ia
from integrations import whatsapp
from ai import home_ai
import context
from data import store
from services import config
import settings

# ---------------------------------------------------------------- pessoas da casa (Home Assistant)

_pessoas_cache = {"t": 0.0, "v": None}


def ha_get(caminho, timeout=10):
    req = urllib.request.Request(settings.HA_API + caminho, headers={"Authorization": f"Bearer {settings.TOKEN}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


# A tela do app que ainda não gravou a `tela` no correria.json (não foi aberto desde que atualizou): o Supervisor diz o endereço dela (o
# `ingress_url` do addons/<slug>/info), e a janela abre aqui em vez de levar ao app. Guardado 10 minutos (sem resposta, 1 minuto).
_telas_sup = {}


def tela_supervisor(painel):
    """A tela do app pelo Supervisor (/api/hassio_ingress/<token>), pelo painel /app/<slug>; "" sem ela."""
    m = re.fullmatch(r"/app/([a-z0-9_]+)", str(painel or ""))
    if not settings.TOKEN or not m:
        return ""
    slug, agora = m.group(1), time.time()
    v = _telas_sup.get(slug)
    if v and agora < v[1]:
        return v[0]
    tela = ""
    try:
        req = urllib.request.Request(f"{settings.SUPERVISOR}/addons/{slug}/info", headers={"Authorization": f"Bearer {settings.TOKEN}"})
        with urllib.request.urlopen(req, timeout=4) as r:
            d = json.loads(r.read())
        dados = d.get("data") if isinstance(d, dict) and isinstance(d.get("data"), dict) else {}
        tela = apps.tela_de({"tela": dados.get("ingress_url")})
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log(f"Não consegui ver a tela do {slug} no Supervisor:", e)
    _telas_sup[slug] = (tela, agora + (600 if tela else 60))
    return tela


def adicionar_com_tela():
    """O menu do Adicionar (APPS.adicionar), com a tela do Supervisor no app ligado que ainda não disse a dele."""
    out = context.APPS.adicionar()
    for a in out:
        if a["ligado"] and not a["tela"] and a["painel"]:
            a["tela"] = tela_supervisor(a["painel"])
    return out


def pessoas_ha():
    """As pessoas do Home Assistant: [{id, nome, usuario}] (usuario: o login dela no Home Assistant, para a conversa da
    tela). Fora dele (no computador), Ana e Beto de exemplo."""
    if not settings.TOKEN:
        return [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana"}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto"}] if settings.DEV else []
    if _pessoas_cache["v"] is not None and time.time() - _pessoas_cache["t"] < 60:
        return _pessoas_cache["v"]
    try:
        estados = ha_get("/states")
        v = sorted(({"id": s["entity_id"], "nome": (s.get("attributes") or {}).get("friendly_name") or s["entity_id"][7:],
                     "usuario": str((s.get("attributes") or {}).get("user_id") or "")}
                    for s in estados if isinstance(s, dict) and str(s.get("entity_id", "")).startswith("person.")), key=lambda p: p["nome"].lower())
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log("Não consegui ver as pessoas do Home Assistant:", e)
        return _pessoas_cache["v"] or []
    _pessoas_cache.update(t=time.time(), v=v)
    return v


_ias_cache = {"t": 0.0, "v": None}


def ias_ha():
    """As IAs do Home Assistant que fazem tarefas (as entidades ai_task.*): [{id, nome}]. Fora dele, duas de exemplo."""
    if not settings.TOKEN:
        return [{"id": "ai_task.ia_de_exemplo", "nome": "IA de exemplo", "imagens": True}, {"id": "ai_task.outra_ia", "nome": "Outra IA", "imagens": False}] if settings.DEV else []
    if _ias_cache["v"] is not None and time.time() - _ias_cache["t"] < 60:
        return _ias_cache["v"]
    try:
        # Imagens, as que leem foto e PDF (o recurso de anexos da tarefa de IA, o 2 do supported_features)
        v = sorted(({"id": s["entity_id"], "nome": (s.get("attributes") or {}).get("friendly_name") or s["entity_id"][8:],
                     "imagens": bool(int((s.get("attributes") or {}).get("supported_features") or 0) & 2)}
                    for s in ha_get("/states") if isinstance(s, dict) and str(s.get("entity_id", "")).startswith("ai_task.")),
                   key=lambda x: x["nome"].lower())
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log("Não consegui ver as IAs do Home Assistant:", e)
        return _ias_cache["v"] or []
    _ias_cache.update(t=time.time(), v=v)
    return v


def nome_da_ia(c=None, ent=None):
    """O nome da IA que conversa (ou de ent): a escolhida ou, na padrão, a única que existe (com mais de uma, não dá para
    saber qual)."""
    c = c or config.ler_config()
    lista = ias_ha()
    ent = c["ia_entidade"] if ent is None else ent
    if ent:
        return next((x["nome"] for x in lista if x["id"] == ent), ent)
    return lista[0]["nome"] if len(lista) == 1 else ""


def pessoa_do_numero(numero, c=None):
    """Quem é esse número (só as pessoas com número cadastrado conversam): {id, nome} ou None."""
    c = c or config.ler_config()
    pid = next((k for k, v in c["pessoas"].items() if whatsapp.mesmo_numero(v, numero)), None)
    return person_by_id(pid) if pid else None


def person_by_id(pid):
    """{id, nome} desta pessoa; quem saiu da casa fica com o nome tirado do id."""
    nome = next((p["nome"] for p in pessoas_ha() if p["id"] == pid), None) or pid[7:].replace("_", " ").title()
    return {"id": pid, "nome": nome}


# ---------------------------------------------------------------- a IA do Home Assistant com as ferramentas dos apps

def ha_post(caminho, corpo, timeout=20):
    req = urllib.request.Request(settings.HA_API + caminho, data=json.dumps(corpo).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {settings.TOKEN}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"{}")


def contar_uso(*a, **k):
    """Uma chamada à IA do Home Assistant, no Uso da IA. Sem lugar no disco para guardar a conta, a resposta, que já veio, segue para quem pediu
    (como a do Claude e a do Gemini, no registrar_direta)."""
    try:
        store.USO.registrar(*a, **k)
    except OSError as e:
        settings.log("Uso da IA: não consegui guardar a conta:", e)


def erro_ha(e):
    """O erro de uma chamada à IA do Home Assistant (o ai_task.generate_data): (a frase para a pessoa, o que o Home
    Assistant ou o provedor disse, para o registro e o Uso da IA)."""
    if isinstance(e, ia.ErroIA):
        return str(e), e.tecnico
    if isinstance(e, urllib.error.HTTPError):  # o Home Assistant respondeu: quem falhou foi a IA dele
        try:
            msg = json.loads(e.read() or b"{}").get("message")
        except (ValueError, AttributeError, http.client.HTTPException, OSError):  # também a recusa que chega cortada
            msg = None
        msg = str(msg or f"O Home Assistant respondeu {e.code}.")
        return home_ai.SEM_IA if _ias_cache["v"] == [] else apps.frase_da_ia(msg), msg
    return house_assist.NAO_RESPONDEU, f"Não consegui falar com o Home Assistant ({getattr(e, 'reason', e)})."


def ha_texto(caminho, corpo, timeout=15):
    """Um POST ao Home Assistant que responde texto (o /api/template)."""
    req = urllib.request.Request(settings.HA_API + caminho, data=json.dumps(corpo).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {settings.TOKEN}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def pelo_modelo(modelo, dos_estados):
    """A resposta de um modelo; no site do CorrerIA, que não tem modelos (404), a mesma coisa tirada dos estados."""
    try:
        return ha_texto("/template", {"template": modelo})
    except urllib.error.HTTPError as e:
        e.close()
        if e.code != 404:
            raise
        return dos_estados([s for s in ha_get("/states") or [] if isinstance(s, dict)])

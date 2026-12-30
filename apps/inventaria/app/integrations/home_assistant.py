"""Pedidos ao Home Assistant e os comandos pelo WebSocket."""
import http.client
import json
import os
import re
import urllib.request

from reports import room_label
from data import restore
import settings
from shared import ws_ha
import contextlib


def ha_request(method: str, path: str, body=None, timeout=20):
    if not settings.SUPERVISOR_TOKEN:
        raise settings.ApiError(503, restore.NO_API)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(settings.HA_API + path, data=data, method=method, headers={
        "Authorization": f"Bearer {settings.SUPERVISOR_TOKEN}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:4000]
        with contextlib.suppress(ValueError, AttributeError):
            detail = json.loads(detail).get("message", detail)
        err = settings.technical_error(502, settings.HA_REFUSED, f"{e.code}: {detail}")
        err.said = str(detail)
        if not (method == "GET" and e.code == 404):  # o sensor que ainda não existe: a conferência pergunta à toa
            settings.log.info("Home Assistant: %s %s: %s", method, path.split("?")[0], err.technical)
        raise err from None
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as e:
        settings.log.info("sem resposta do Home Assistant: %s", e)
        raise settings.technical_error(504, settings.HA_MUTE, e, took_long=isinstance(e, TimeoutError) or "timed out" in str(e)) from None
HA_WS = os.environ.get("INV_HA_WS") or re.sub(r"^http", "ws", settings.HA_API).rsplit("/api", 1)[0] + "/websocket"


def ha_ws(command: dict, timeout=10.0):
    """Um comando pela API de WebSocket do Home Assistant (a lista dos assistentes de voz só existe por ela)."""
    try:
        return ws_ha.ask(HA_WS, settings.SUPERVISOR_TOKEN, command, timeout)
    except ws_ha.WsError as e:
        error = settings.ApiError(502, str(e))
        error.refused = e.refused
        raise error from None


def ha_addresses(here: str = "") -> list:
    """os endereços do Home Assistant que o QR Code da etiqueta pode abrir, o melhor primeiro: os de
     Configurações › Sistema › Rede e o de por onde a pessoa abriu o app (aqui). [{url, casa: só abre na rede da casa}]"""
    try:
        conf = ha_request("GET", "/config", timeout=8)
    except settings.ApiError:  # sem resposta: fica o de por onde a pessoa entrou
        conf = None
    conf = conf if isinstance(conf, dict) else {}
    return room_label.addresses(conf.get("external_url"), here, conf.get("internal_url"))

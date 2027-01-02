"""Pedidos ao Home Assistant."""
import json
import os
import urllib.request

from integrations import web
import settings

# ---------- API do Home Assistant ----------
def ha_token():
    """Chave do Supervisor. O s6-overlay da imagem base limpa o ambiente, então também lê o arquivo dele."""
    for k in ("SUPERVISOR_TOKEN", "HASSIO_TOKEN"):
        if os.environ.get(k):
            return os.environ[k]
    for folder in ("/run/s6/container_environment", "/var/run/s6/container_environment"):
        for k in ("SUPERVISOR_TOKEN", "HASSIO_TOKEN"):
            try:
                with open(os.path.join(folder, k), encoding="utf-8") as f:
                    t = f.read().strip()
            except OSError:
                continue
            if t:
                return t
    return None


_HA_FAILED = {"motivo": None}


def _ha_failed(sentence, reason):
    """O erro do ha_api: a frase da tela, e o motivo no Registro uma vez enquanto for o mesmo (a lista do Home Assistant tenta a
    cada minuto)."""
    if _HA_FAILED["motivo"] != reason:
        _HA_FAILED["motivo"] = reason
        settings.log(f"Home Assistant: {reason}")
    return settings.SearchError(sentence)


def ha_api(method, full_path, body=None, timeout=30):
    token = ha_token()
    if not token:
        raise settings.SearchError(settings.NO_HA_ACCESS)
    req = urllib.request.Request(settings.HA_API + full_path, method=method,
                                 data=json.dumps(body).encode("utf-8") if body is not None else None,
                                 headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            text = web._read_it(r).decode("utf-8")
        _HA_FAILED["motivo"] = None
        return json.loads(text) if text else None
    except urllib.error.HTTPError as e:
        raise _ha_failed(settings.HA_REFUSED, f"{method} {full_path}: erro {e.code}") from e
    except OSError as e:  # sem conexão, ou ele demorou demais
        raise _ha_failed(settings.HA_MUTE, f"{method} {full_path}: {e}") from e


def ha_lists():
    states = ha_api("GET", "/states") or []
    return sorted(({"id": e["entity_id"], "nome": (e.get("attributes") or {}).get("friendly_name") or e["entity_id"]}
                   for e in states if isinstance(e, dict) and str(e.get("entity_id", "")).startswith("todo.")),
                  key=lambda x: x["nome"].lower())


def items_ha(entity):
    r = ha_api("POST", "/services/todo/get_items?return_response=true",
               {"entity_id": entity, "status": ["needs_action", "completed"]}) or {}
    of_list = (r.get("service_response") or {}).get(entity)
    if not isinstance(of_list, dict):  # a lista que não abriu não é uma lista vazia: tudo sairia daqui
        raise settings.SearchError("A lista do Home Assistant não respondeu. O EconomIA tenta de novo em 1 minuto.")
    return of_list.get("items") or []

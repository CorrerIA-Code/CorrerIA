"""Pedidos ao Home Assistant."""
import json
import os
import urllib.request

from integrations import web
import settings

# ---------- API do Home Assistant ----------
def token_ha():
    """Chave do Supervisor. O s6-overlay da imagem base limpa o ambiente, então também lê o arquivo dele."""
    for k in ("SUPERVISOR_TOKEN", "HASSIO_TOKEN"):
        if os.environ.get(k):
            return os.environ[k]
    for pasta in ("/run/s6/container_environment", "/var/run/s6/container_environment"):
        for k in ("SUPERVISOR_TOKEN", "HASSIO_TOKEN"):
            try:
                with open(os.path.join(pasta, k), encoding="utf-8") as f:
                    t = f.read().strip()
            except OSError:
                continue
            if t:
                return t
    return None


_HA_FALHOU = {"motivo": None}


def _ha_falhou(frase, motivo):
    """O erro do ha_api: a frase da tela, e o motivo no Registro uma vez enquanto for o mesmo (a lista do Home Assistant tenta a
    cada minuto)."""
    if _HA_FALHOU["motivo"] != motivo:
        _HA_FALHOU["motivo"] = motivo
        settings.log(f"Home Assistant: {motivo}")
    return settings.ErroBusca(frase)


def ha_api(metodo, caminho, corpo=None, timeout=30):
    token = token_ha()
    if not token:
        raise settings.ErroBusca(settings.SEM_ACESSO_HA)
    req = urllib.request.Request(settings.HA_API + caminho, method=metodo,
                                 data=json.dumps(corpo).encode("utf-8") if corpo is not None else None,
                                 headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            texto = web._le(r).decode("utf-8")
        _HA_FALHOU["motivo"] = None
        return json.loads(texto) if texto else None
    except urllib.error.HTTPError as e:
        raise _ha_falhou(settings.HA_RECUSOU, f"{metodo} {caminho}: erro {e.code}") from e
    except OSError as e:  # sem conexão, ou ele demorou demais
        raise _ha_falhou(settings.HA_MUDO, f"{metodo} {caminho}: {e}") from e


def listas_ha():
    estados = ha_api("GET", "/states") or []
    return sorted(({"id": e["entity_id"], "nome": (e.get("attributes") or {}).get("friendly_name") or e["entity_id"]}
                   for e in estados if isinstance(e, dict) and str(e.get("entity_id", "")).startswith("todo.")),
                  key=lambda x: x["nome"].lower())


def itens_ha(entidade):
    r = ha_api("POST", "/services/todo/get_items?return_response=true",
               {"entity_id": entidade, "status": ["needs_action", "completed"]}) or {}
    return ((r.get("service_response") or {}).get(entidade) or {}).get("items") or []

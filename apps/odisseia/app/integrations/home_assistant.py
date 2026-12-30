"""Pedidos ao Home Assistant e as pessoas da casa."""
import http.client
import json
import time
import urllib.request

from ai import ai_odisseia as IA
from shared import people_colors
from services import title_rules as R
import settings

# ---------------------------------------------------------------- as pessoas da casa

_people = {"v": None, "t": 0, "falhou": 0}
PEOPLE_WAIT = 5  # segundos


def ha_get(full_path, timeout=10):
    req = urllib.request.Request(settings.HA_API + full_path, headers={"Authorization": f"Bearer {settings.TOKEN}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def people_list():
    """As pessoas do Home Assistant: [{id, nome, usuario}]. Fora dele, Ana e Beto de exemplo (no computador)."""
    if not settings.TOKEN:
        return [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana"}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto"}] if settings.DEV else []
    if _people["v"] is not None and time.time() - _people["t"] < 60:
        return _people["v"]
    if 0 <= time.time() - _people.get("falhou", 0) < 60:  # Acabou de falhar: a tela abre sem esperar de novo
        return _people["v"] or []
    try:
        v = sorted(({"id": s["entity_id"], "nome": (s.get("attributes") or {}).get("friendly_name") or s["entity_id"][7:],
                     "usuario": str((s.get("attributes") or {}).get("user_id") or ""), "em_casa": s.get("state") == "home"}
                    for s in ha_get("/states", PEOPLE_WAIT) if str(s.get("entity_id", "")).startswith("person.")), key=lambda p: R.strip_accent(p["nome"]))
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError, TypeError, KeyError) as e:
        settings.log("Pessoas do Home Assistant:", e)
        _people["falhou"] = time.time()
        return _people["v"] or []
    _people.update(v=v, t=time.time(), falhou=0)
    return v


def me(user_id):
    return next((p["id"] for p in people_list() if user_id and p["usuario"] == user_id), "")


def screen_people():
    """As pessoas para a tela, [{id, nome, cor?}]. A `cor` é a da CronologIA, achada pelo nome (people_colors.py, o mesmo nos outros apps); sem achar,
    sem `cor` (a tela usa a da ordem da casa)."""
    colors = people_colors.read(settings.CRONOLOGIA_FILE)
    return [dict({"id": p["id"], "nome": p["nome"]}, **({"cor": c} if (c := people_colors.color_of(p["nome"], colors)) else {}),
                 **({"em_casa": True} if p.get("em_casa") else {})) for p in people_list()]  # Quem está em casa (O que ver hoje)


def ha_post(full_path, body, timeout=180):
    req = urllib.request.Request(settings.HA_API + full_path, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Authorization": f"Bearer {settings.TOKEN}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        said = e.read().decode("utf-8", "replace")[:4000]
        raise HAError(f"O Home Assistant respondeu {e.code}: {said[:400]}", said) from None
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        raise HAError(f"Não consegui falar com o Home Assistant ({e}).") from None


HA_MUTE = "O Home Assistant não respondeu. Espere um pouco e tente de novo."


class HAError(IA.AiError):
    """A pessoa lê o que fazer; a resposta do Home Assistant (em inglês) fica no detalhe, para o Registro. said: só o que ele respondeu, sem a nossa frase (num
    pedido à IA, quem recusou foi ela); None quando ele não respondeu."""
    def __init__(self, detail, said=None):
        super().__init__(HA_MUTE)
        self.detail, self.said = detail, said

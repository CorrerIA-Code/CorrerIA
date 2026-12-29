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

_pessoas = {"v": None, "t": 0, "falhou": 0}
PESSOAS_ESPERA = 5  # segundos


def ha_get(caminho, timeout=10):
    req = urllib.request.Request(settings.HA_API + caminho, headers={"Authorization": f"Bearer {settings.TOKEN}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def pessoas():
    """As pessoas do Home Assistant: [{id, nome, usuario}]. Fora dele, Ana e Beto de exemplo (no computador)."""
    if not settings.TOKEN:
        return [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana"}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto"}] if settings.DEV else []
    if _pessoas["v"] is not None and time.time() - _pessoas["t"] < 60:
        return _pessoas["v"]
    if 0 <= time.time() - _pessoas.get("falhou", 0) < 60:  # Acabou de falhar: a tela abre sem esperar de novo
        return _pessoas["v"] or []
    try:
        v = sorted(({"id": s["entity_id"], "nome": (s.get("attributes") or {}).get("friendly_name") or s["entity_id"][7:],
                     "usuario": str((s.get("attributes") or {}).get("user_id") or ""), "em_casa": s.get("state") == "home"}
                    for s in ha_get("/states", PESSOAS_ESPERA) if str(s.get("entity_id", "")).startswith("person.")), key=lambda p: R.sem_acento(p["nome"]))
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError, TypeError, KeyError) as e:
        settings.log("Pessoas do Home Assistant:", e)
        _pessoas["falhou"] = time.time()
        return _pessoas["v"] or []
    _pessoas.update(v=v, t=time.time(), falhou=0)
    return v


def eu(usuario):
    return next((p["id"] for p in pessoas() if usuario and p["usuario"] == usuario), "")


def pessoas_tela():
    """As pessoas para a tela, [{id, nome, cor?}]. A `cor` é a da CronologIA, achada pelo nome (people_colors.py, o mesmo nos outros apps); sem achar,
    sem `cor` (a tela usa a da ordem da casa)."""
    cores = people_colors.ler(settings.CRONOLOGIA_ARQ)
    return [dict({"id": p["id"], "nome": p["nome"]}, **({"cor": c} if (c := people_colors.cor_de(p["nome"], cores)) else {}),
                 **({"em_casa": True} if p.get("em_casa") else {})) for p in pessoas()]  # Quem está em casa (O que ver hoje)


def ha_post(caminho, corpo, timeout=180):
    req = urllib.request.Request(settings.HA_API + caminho, data=json.dumps(corpo).encode("utf-8"), method="POST",
                                 headers={"Authorization": f"Bearer {settings.TOKEN}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        raise ErroDoHA(f"O Home Assistant respondeu {e.code}: {e.read().decode('utf-8', 'replace')[:400]}", da_ia=True) from None
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        raise ErroDoHA(f"Não consegui falar com o Home Assistant ({e}).") from None


HA_MUDO = "O Home Assistant não respondeu. Espere um pouco e tente de novo."


class ErroDoHA(IA.ErroIA):
    """A pessoa lê o que fazer; a resposta do Home Assistant (em inglês) fica no detalhe, para o Registro."""
    def __init__(self, detalhe, da_ia=False):
        super().__init__(HA_MUDO)
        self.detalhe, self.da_ia = detalhe, da_ia  # da_ia: ele respondeu; num pedido à IA, quem recusou foi ela

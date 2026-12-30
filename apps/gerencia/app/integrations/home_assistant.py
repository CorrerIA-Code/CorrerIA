"""Pedidos ao Home Assistant, e o que ele respondeu numa frase."""
import http.client
import json
import urllib.request

import settings
from shared import ai_errors
import contextlib

# ---------------------------------------------------------------- leitura por IA (ação ai_task.generate_data do HA)

class HaError(Exception):
    """O erro do Home Assistant (ou da IA dele) numa frase para a pessoa; technical: o texto dele como veio, em inglês e com códigos, só para o
    Registro e o Uso da IA. is_muted: ele não respondeu (parado, reiniciando, sem rede). said: só o que ele disse ao recusar, sem a nossa frase; None quando
    o erro é nosso ou ele não chegou a responder."""

    def __init__(self, msg="", technical="", is_muted=False, said=None):
        super().__init__(msg)
        self.technical, self.is_muted, self.said = str(technical or msg), is_muted, said


# as frases da família (as mesmas nos 8 apps)
HA_MUTE = "O Home Assistant não respondeu. Espere um pouco e tente de novo."
AI_MUTE = ai_errors.NO_ANSWER


def ha_request(method, path, body=None, timeout=20):
    if not settings.TOKEN:
        raise HaError("O GerencIA não tem acesso à API do Home Assistant.")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(settings.HA_API + path, data=data, method=method, headers={
        "Authorization": f"Bearer {settings.TOKEN}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        det = e.read().decode("utf-8", "replace")[:600]
        with contextlib.suppress(ValueError, AttributeError):
            det = json.loads(det).get("message", det)
        raise HaError(f"O Home Assistant recusou o pedido: {det}", said=str(det)) from None
    except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as e:  # HTTPException: veio cortada no meio
        took_long = isinstance(e, TimeoutError) or "timed out" in str(e)
        technical = f"O Home Assistant não respondeu em {timeout} s." if took_long else f"Sem resposta do Home Assistant ({e})."
        settings.log("Home Assistant:", method, path.split("?")[0], technical)
        raise HaError(HA_MUTE, technical, is_muted=not took_long) from None

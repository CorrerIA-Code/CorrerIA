"""Pedidos ao Home Assistant, e o que ele respondeu numa frase."""
import http.client
import json
import urllib.request

import settings
import contextlib

# ---------------------------------------------------------------- leitura por IA (ação ai_task.generate_data do HA)

class ErroHA(Exception):
    """O erro do Home Assistant (ou da IA dele) numa frase para a pessoa; tecnico: o texto dele como veio, em inglês e com códigos, só para o
    Registro e o Uso da IA. mudo: ele não respondeu (parado, reiniciando, sem rede)."""

    def __init__(self, msg="", tecnico="", mudo=False):
        super().__init__(msg)
        self.tecnico, self.mudo = str(tecnico or msg), mudo


# as frases da família (as mesmas nos 8 apps)
HA_MUDO = "O Home Assistant não respondeu. Espere um pouco e tente de novo."
IA_MUDA = "A IA não respondeu. Tente de novo."
IA_COTA = "A IA chegou ao limite de uso por agora. Tente de novo mais tarde."


def ha_request(method, path, body=None, timeout=20):
    if not settings.TOKEN:
        raise ErroHA("O GerencIA não tem acesso à API do Home Assistant.")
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
        raise ErroHA(f"O Home Assistant recusou o pedido: {det}") from None
    except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as e:  # HTTPException: veio cortada no meio
        demorou = isinstance(e, TimeoutError) or "timed out" in str(e)
        tecnico = f"O Home Assistant não respondeu em {timeout} s." if demorou else f"Sem resposta do Home Assistant ({e})."
        settings.log("Home Assistant:", method, path.split("?")[0], tecnico)
        raise ErroHA(HA_MUDO, tecnico, mudo=not demorou) from None

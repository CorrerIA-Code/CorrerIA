"""O Chrome virtual do CorrerIA."""
import http.client
import json
import re
import urllib.request

from data import files
from integrations import apps as integrations_apps
import settings

# O cupom fiscal (NFC-e / NF-e) pelo Chrome virtual do CorrerIA ou por XML/HTML
def correria_chrome_info() -> dict | None:
    """Lê share/correria/chrome.json: url interna, ip_url, tela (/api/hassio_ingress/...), o estado do Chrome virtual e o venda."""
    if not integrations_apps.correria_enabled():
        return None
    d = files.read_json_ok(settings.CORRERIA_CHROME_FILE)
    if not isinstance(d, dict) or not (d.get("url") or d.get("ip_url")):
        return None
    return d


CORRERIA_MUTED = "O CorrerIA não respondeu. Abra o CorrerIA e tente de novo."
EXPENSE_WITHOUT_CORRERIA = "O CorrerIA não respondeu. Abra o CorrerIA e lance de novo."
DOUBT_EXPENSE = "O GerencIA não respondeu a tempo. Confira lá se o gasto entrou antes de lançar de novo."
EXPENSE_AGAIN = "O GerencIA não respondeu a tempo. Lance de novo: o gasto não entra repetido."  # Com o número da compra
PURCHASE_ID = re.compile(r"nf-[0-9a-f]{16}")


def correria_chrome_call(method: str, route: str, body: dict | None = None, timeout: int = 20) -> dict:
    """Chama /api/central/chrome/* e /api/central/gerencia/* no CorrerIA, com a chave da integração. Um pedido que chegou lá e ficou sem
    resposta não vai de novo pelo outro endereço: o gasto da nota entraria duas vezes no GerencIA. O erro técnico vai só para o Registro."""
    info = correria_chrome_info()
    if not info:
        raise settings.ApiError(409, "Ligue a integração com o CorrerIA (Configurações › Integrações) e atualize o CorrerIA para usar o Chrome virtual. Você ainda pode importar o XML ou HTML aqui.")
    key = integrations_apps.CORRERIA.key()
    if not key:
        raise settings.ApiError(409, "A chave da integração com o CorrerIA não está pronta. Desligue e ligue o CorrerIA em Configurações › Integrações.")
    payload = json.dumps(body or {}, ensure_ascii=False).encode("utf-8") if method == "POST" else None
    headers = {"X-App": "inventario", "Authorization": f"Bearer {key}"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    last_error = None
    for base in [x for x in (info.get("url"), info.get("ip_url")) if isinstance(x, str) and x.startswith(("http://", "https://"))]:
        url = base.rstrip("/") + route
        req = urllib.request.Request(url, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace") or "{}")
        except urllib.error.HTTPError as e:
            try:
                err_d = json.loads(e.read().decode("utf-8", "replace") or "{}")
                msg = str(err_d.get("erro") or "")
            except ValueError:
                msg = ""
            if not msg:
                settings.log.warning("CorrerIA: respondeu %s em %s", e.code, route)
            raise settings.ApiError(e.code if 400 <= e.code < 500 else 502, msg or "O CorrerIA recusou o pedido. Tente de novo.") from None
        except urllib.error.URLError as e:
            last_error = getattr(e, "reason", None) or e  # não chegou a mandar (o nome não resolve, a conexão não abre)
        except (OSError, http.client.HTTPException, ValueError) as e:
            last_error = e
            if method == "POST":
                settings.log.warning("CorrerIA: sem resposta em %s (%s)", route, type(e).__name__)
                raise settings.technical_error(504, CORRERIA_MUTED, e, took_long=True) from None
    settings.log.warning("CorrerIA: não atendeu em %s (%s)", route, last_error)
    raise settings.technical_error(503, CORRERIA_MUTED, last_error or "sem endereço")

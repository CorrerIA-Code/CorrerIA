"""O Chrome virtual do CorrerIA."""
import http.client
import json
import re
import urllib.request

from data import files
from integrations import apps as integrations_apps
import settings

# ---------------------------------------------------------------------------
# 1.196.0: Cupom fiscal (NFC-e / NF-e) pelo Chrome virtual do CorrerIA ou XML/HTML + EAN (Open Food Facts) + IA
def correria_chrome_info() -> dict | None:
    """Lê share/correria/chrome.json (url interna, ip_url, tela /api/hassio_ingress/... o estado do Chrome virtual e o venda)."""
    if not integrations_apps.correria_enabled():
        return None
    d = files.read_json_ok(settings.CHROME_CORRERIA_ARQ)
    if not isinstance(d, dict) or not (d.get("url") or d.get("ip_url")):
        return None
    return d


CORRERIA_MUDO = "O CorrerIA não respondeu. Abra o CorrerIA e tente de novo."
GASTO_SEM_CORRERIA = "O CorrerIA não respondeu. Abra o CorrerIA e lance de novo."
GASTO_DUVIDA = "O GerencIA não respondeu a tempo. Confira lá se o gasto entrou antes de lançar de novo."
GASTO_DE_NOVO = "O GerencIA não respondeu a tempo. Lance de novo: o gasto não entra repetido."  # Com o número da compra
COMPRA_ID = re.compile(r"nf-[0-9a-f]{16}")


def correria_chrome_chamar(metodo: str, rota: str, corpo: dict | None = None, timeout: int = 20) -> dict:
    """Chama /api/central/chrome/* e /api/central/gerencia/* no CorrerIA pela rede interna, com a chave da integração. Um pedido que chegou lá e
    ficou sem resposta não vai de novo pelo outro endereço (o gasto da nota entrava duas vezes no GerencIA); o erro técnico vai só para o
    Registro."""
    info = correria_chrome_info()
    if not info:
        raise settings.ApiError(409, "Ligue a integração com o CorrerIA (Configurações › Integrações) e atualize o CorrerIA para usar o Chrome virtual. Você ainda pode importar o XML ou HTML aqui.")
    chave = integrations_apps.CORRERIA.chave()
    if not chave:
        raise settings.ApiError(409, "A chave da integração com o CorrerIA não está pronta. Desligue e ligue o CorrerIA em Configurações › Integrações.")
    payload = json.dumps(corpo or {}, ensure_ascii=False).encode("utf-8") if metodo == "POST" else None
    headers = {"X-App": "inventario", "Authorization": f"Bearer {chave}"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    ultimo_erro = None
    for base in [x for x in (info.get("url"), info.get("ip_url")) if isinstance(x, str) and x.startswith(("http://", "https://"))]:
        url = base.rstrip("/") + rota
        req = urllib.request.Request(url, data=payload, headers=headers, method=metodo)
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
                settings.log.warning("CorrerIA: respondeu %s em %s", e.code, rota)
            raise settings.ApiError(e.code if 400 <= e.code < 500 else 502, msg or "O CorrerIA recusou o pedido. Tente de novo.") from None
        except urllib.error.URLError as e:
            ultimo_erro = getattr(e, "reason", None) or e  # não chegou a mandar (o nome não resolve, a conexão não abre)
        except (OSError, http.client.HTTPException, ValueError) as e:
            ultimo_erro = e
            if metodo == "POST":
                settings.log.warning("CorrerIA: sem resposta em %s (%s)", rota, type(e).__name__)
                raise settings.erro_tecnico(504, CORRERIA_MUDO, e, demorou=True) from None
    settings.log.warning("CorrerIA: não atendeu em %s (%s)", rota, ultimo_erro)
    raise settings.erro_tecnico(503, CORRERIA_MUDO, ultimo_erro or "sem endereço")

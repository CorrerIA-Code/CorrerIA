"""O PacoteVício (https://pacotevicio.dev), que diz onde está uma encomenda pelo código dela. As transportadoras, e o que cada uma pede, são as do catálogo deles.

Só três coisas saem daqui: a chave da casa, o código e, quando a transportadora pede, o CPF de quem recebe. Nada disso vai para o
registro. A resposta é de fora: tem limite de tamanho e de tempo, e o que ela diz é dado, nunca uma ordem.

No plano grátis, a resposta começa com um evento que não é da transportadora («Rastreio fornecido por PacoteVicio.dev»). As regras deles
proíbem tirar, esconder ou mudar esse evento onde o rastreio aparece."""
import http.client
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from data import tables
from shared import internet

API = os.environ.get("CORRERIA_PACOTEVICIO_API", "")  # só para testes, no lugar do da tabela
SITE = "https://pacotevicio.dev"
CREDIT = "Rastreio fornecido por PacoteVicio.dev"  # onde não cabe o histórico: o quadro, o aviso no celular
KEY_RE = re.compile(r"pv1_[A-Za-z0-9_-]{16,200}")
DOCUMENT = "X-Tracking-Document"  # o cabeçalho do CPF; o catálogo diz quem o exige
COURIER_RE = re.compile(r"[a-z0-9_-]{2,30}")
TIMEOUT = 35  # lá, a espera pela transportadora vai até 30 segundos
MAX_BODY = 1024 * 1024
BY_STATUS = {401: "invalid_api_key", 403: "subscription_inactive", 404: "tracking_not_found", 429: "rate_limit_exceeded"}  # um código de erro que não se conhece
QUOTA_RE = re.compile(r'"(\w+)"((?:\s*;\s*\w+=\d+)+)')


class TrackingError(Exception):
    """code: o error.code deles, ou offline; wait: os segundos que pediram para esperar; quota: como no track; shipments: os códigos de
    cada remessa, quando um código vale por várias."""

    def __init__(self, code, wait=0, quota=None, courier="", shipments=()):
        super().__init__(code)
        self.code, self.wait, self.quota, self.courier, self.shipments = code, wait, quota, courier, list(shipments)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # a chave não vai atrás de um desvio
        return None


# As peças do internet.abridor (nada da rede de casa, a conexão nos IPs conferidos), com o desvio recusado no lugar do conferido
_open = urllib.request.build_opener(internet._SoWeb, internet._Http, internet._Https, _NoRedirect).open


def _read(response):
    """O corpo, até o limite de tamanho e com um prazo para ele inteiro: um servidor que pinga um byte por vez não segura o app."""
    until, parts, size = time.monotonic() + TIMEOUT, [], 0
    while part := response.read1(65536):
        parts.append(part)
        size += len(part)
        if size > MAX_BODY or time.monotonic() > until:
            raise ValueError("resposta grande ou lenta demais")
    data = json.loads(b"".join(parts))
    if not isinstance(data, dict):
        raise ValueError("resposta fora do formato")
    return data


def quota_of(headers):
    """{limite, resta, segundos (até recomeçar)} da cota do mês, pelos cabeçalhos; None sem ela."""
    read = lambda name: {k: dict((p.split("=")[0].strip(), int(p.split("=")[1])) for p in v.strip(" ;").split(";")) for k, v in QUOTA_RE.findall(str(headers.get(name) or ""))}
    left, policy = read("RateLimit").get("quota") or {}, read("RateLimit-Policy").get("quota") or {}
    if "r" not in left:
        return None
    return {"limite": max(policy.get("q", 0), left["r"]), "resta": left["r"], "segundos": left.get("t") or 86400}


def _failure(error):
    try:
        body = _read(error)
    except (OSError, http.client.HTTPException, ValueError):  # uma página de erro no lugar do JSON: vale o status
        body = {}
    said = body.get("error") if isinstance(body.get("error"), dict) else {}
    wait = str(error.headers.get("Retry-After") or "")
    code = str(said.get("code") or "") or BY_STATUS.get(error.code) or ("service_unavailable" if error.code >= 500 or error.code < 400 else "invalid_request")
    shipments = said.get("shipments") if isinstance(said.get("shipments"), list) else []
    courier = str(said.get("courier") or "")
    return TrackingError(code[:60], min(int(wait), 86400) if wait.isdigit() else 0, quota_of(error.headers), courier if COURIER_RE.fullmatch(courier) else "",
                         [str(s)[:40] for s in shipments[:10]])


def _get(path, key, document=""):
    headers = {"X-API-Key": key, "User-Agent": "CorrerIA", "Accept": "application/json", **({DOCUMENT: document} if document else {})}
    try:
        with _open(urllib.request.Request((API or tables.address("pacotevicio")) + path, headers=headers), timeout=TIMEOUT) as r:
            return _read(r), quota_of(r.headers)
    except urllib.error.HTTPError as e:
        with e:
            raise _failure(e) from None
    except (OSError, http.client.HTTPException, ValueError):
        raise TrackingError("offline") from None


def couriers(key):
    """({código: nome} das transportadoras, [as que pedem o CPF], a cota ou None). Não conta na cota: é por aqui que se testa a chave."""
    data, quota = _get("/couriers", key)
    listed = data.get("data") if isinstance(data.get("data"), list) else []
    known = [c for c in listed if isinstance(c, dict) and COURIER_RE.fullmatch(str(c.get("id") or ""))]
    asks = [c["id"] for c in known if DOCUMENT.lower() in [str(h).lower() for h in (c.get("required_headers") if isinstance(c.get("required_headers"), list) else [])]]
    return {c["id"]: " ".join(str(c.get("name") or c["id"]).split())[:40] for c in known}, asks, quota


def track(key, code, courier="", document=""):
    """(a resposta, a cota ou None). Sem a transportadora, o PacoteVício a descobre pelo código."""
    return _get("/track/" + (f"{courier}/" if courier else "") + urllib.parse.quote(code, safe=""), key, document)

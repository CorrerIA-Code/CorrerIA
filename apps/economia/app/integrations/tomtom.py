"""O lugar de um endereço e o caminho de carro com o trânsito, pelo TomTom (chave grátis, sem cartão), sem precisar do Google. O plano grátis dá 20.000
consultas por mês de cada um (docs.tomtom.com/pricing), e passar disso pode suspender a conta: o app para nas 18.000. Os termos (11.4) não deixam guardar
as respostas: cada lugar e cada caminho se pergunta de novo. Pedem também o crédito, © TomTom (cláusula 17). O endereço do pedido leva a chave: nunca vai
para um erro nem para o registro."""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from integrations import keys, quotas, web
import settings
from shared import internet

API = os.environ.get("OFERTAS_TOMTOM", "https://api.tomtom.com")
MONTHLY_LIMIT = 18000
PLACE, ROUTE = "tomtom_lugar", "tomtom_rota"  # as duas contas no cotas_api.json
MIN_CONFIDENCE = 0.6  # abaixo disto, o endereço achado é outro
PAUSE = 3600
CREDIT = "© TomTom"
REFUSED = "O TomTom recusou a chave. Confira se ela foi copiada inteira e se ainda está ativa no site deles."
FULL = "As consultas grátis do TomTom deste mês acabaram. Elas voltam no dia 1º."
SLOW_DOWN = "O TomTom pediu um tempo. Tente de novo em alguns minutos."
SILENT = "O TomTom não respondeu. Tente de novo."
NOT_FOUND = "O TomTom não achou este endereço. Escreva o Local com a rua, o número e a cidade."
NO_ROAD = "O TomTom não achou um caminho de carro até este lugar."
_STATE = {"refused_at": 0.0, "error": None}


class NotFound(settings.ErroBusca):
    """O lugar ou o caminho não existe para o TomTom: outro serviço pode achar."""


def key():
    return str((keys.segredos().get("tomtom") or {}).get("key") or "").strip() or None


def keep_key(secrets, sent):
    """A chave que veio da tela: a nova entra; None apaga; sem chave no meio, fica a de antes."""
    new = re.sub(r"\s", "", str((sent or {}).get("key") or ""))[:120]
    if new:
        secrets["tomtom"] = {"key": new}
    elif not sent:
        secrets.pop("tomtom", None)
    forget_refusal()


def forget_refusal():
    _STATE.update(refused_at=0.0, error=None)


def error():
    """A frase da chave recusada, para a linha na tela; None quando está tudo certo."""
    return _STATE["error"] if key() else None


def _ask(service, path, params):
    if time.time() - _STATE["refused_at"] < PAUSE:
        raise settings.ErroBusca(REFUSED)
    if (quotas.cota_ler(service) or {}).get("restam") == 0:
        raise settings.ErroBusca(FULL)
    url = f"{API}{path}?{urllib.parse.urlencode(dict(params, key=key()))}"
    try:
        with internet.abridor().open(urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "EconomIA"}), timeout=20) as r:
            answer = json.loads(web._le(r, 5_000_000).decode("utf-8"))
    except urllib.error.HTTPError as e:
        e.close()
        if e.code == 400:  # um ponto longe de qualquer rua, ou sem caminho
            quotas.cota_contar(service, limite=MONTHLY_LIMIT)
            raise NotFound(NO_ROAD if service == ROUTE else NOT_FOUND) from None
        if e.code in (401, 403):
            _STATE.update(refused_at=time.time(), error=REFUSED)
            raise settings.ErroBusca(REFUSED) from None
        raise settings.ErroBusca(SLOW_DOWN if e.code == 429 else SILENT) from None
    except (OSError, ValueError):
        raise settings.ErroBusca(SILENT) from None
    quotas.cota_contar(service, limite=MONTHLY_LIMIT)
    _STATE["error"] = None
    return answer if isinstance(answer, dict) else {}


def find_place(text, near):
    """{nome, endereco, lat, lon} do endereço escrito, o mais perto da casa."""
    answer = _ask(PLACE, f"/search/2/geocode/{urllib.parse.quote(text, safe='')}.json", {"countrySet": "BR", "language": "pt-BR", "limit": 1, "lat": round(near[0], 5), "lon": round(near[1], 5)})
    place = next(iter(answer.get("results") or []), None) or {}
    position, address = place.get("position") or {}, place.get("address") or {}
    confidence = (place.get("matchConfidence") or {}).get("score")
    if not isinstance(position.get("lat"), (int, float)) or not isinstance(position.get("lon"), (int, float)) or (isinstance(confidence, (int, float)) and confidence < MIN_CONFIDENCE):
        raise NotFound(NOT_FOUND)
    full = str(address.get("freeformAddress") or "")
    street = " ".join(x for x in (address.get("streetName"), address.get("streetNumber")) if x)
    return {"nome": (street or full)[:80], "endereco": full[:160], "lat": round(float(position["lat"]), 6), "lon": round(float(position["lon"]), 6)}


def _points(points):
    return ":".join(f"{lat:.6f},{lon:.6f}" for lat, lon in points)


def drive(points, leave_at=None, best_order=False):
    """{meters, seconds, seconds_free, order}: de carro pelos pontos (lat, lon), com o trânsito de agora ou o da hora de sair (segundos do relógio)."""
    params = {"travelMode": "car", "traffic": "true", "computeTravelTimeFor": "all"}
    if leave_at:
        params["departAt"] = datetime.fromtimestamp(leave_at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if best_order:
        params.update(computeBestOrder="true", routeRepresentation="none")
    answer = _ask(ROUTE, f"/routing/1/calculateRoute/{_points(points)}/json", params)
    summary = (next(iter(answer.get("routes") or []), None) or {}).get("summary") or {}
    if not isinstance(summary.get("travelTimeInSeconds"), (int, float)):
        raise NotFound(NO_ROAD)
    seconds, free = int(summary["travelTimeInSeconds"]), summary.get("noTrafficTravelTimeInSeconds")
    stops = answer.get("optimizedWaypoints") or []
    order = [w["providedIndex"] for w in sorted((w for w in stops if isinstance(w, dict) and {"providedIndex", "optimizedIndex"} <= set(w)), key=lambda w: w["optimizedIndex"])]
    return {"meters": int(summary.get("lengthInMeters") or 0), "seconds": seconds, "seconds_free": int(free) if isinstance(free, (int, float)) else seconds, "order": order}


def status():
    """Para a linha das Integrações."""
    quota = lambda s: quotas.cota_ler(s) or {"usadas": 0, "limite": MONTHLY_LIMIT, "restam": MONTHLY_LIMIT}  # noqa: E731
    return {"tem_chave": bool(key()), **({"cota": quota(ROUTE), "lugares": quota(PLACE)} if key() else {}), **keys.recusa_da_chave("tomtom")}


def test_key(home):
    """O Salvar e testar: um caminho curto a partir de casa (perto de 2 km ao norte)."""
    if not key():
        return {"ok": False, "msg": "Falta a chave do TomTom."}
    forget_refusal()
    try:
        drive([home, (home[0] + 0.02, home[1])])
    except NotFound:
        pass  # a chave valeu: só não há rua ali
    except settings.ErroBusca as e:
        return {"ok": False, "msg": str(e)}
    return {"ok": True, "msg": "Pronta: o tempo de carro vem do TomTom, com o trânsito.", "cota": status()["cota"]}

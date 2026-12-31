"""O lugar de um endereço e o caminho de carro com o trânsito, pelo TomTom (chave grátis, sem cartão), sem precisar do Google. O plano grátis dá um
número de consultas por mês de cada um, e passar dele pode suspender a conta: o app para antes (o google_quota.py). Os termos não deixam guardar
as respostas: cada lugar e cada caminho se pergunta de novo. Pedem também o crédito, © TomTom (cláusula 17). Na API nova a chave vai no cabeçalho; na de antes, no endereço do pedido: nunca vai
para um erro nem para o registro.

Cada pedido vai primeiro à API nova (a Orbis). Se ela não aceita a chave (uma chave antiga pode não ter o produto novo ligado) ou não responde, a de antes
responde na mesma hora, e a nova só é tentada de novo no dia seguinte. A melhor ordem das paradas só existe na de antes."""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from integrations import google_quota, keys, web
from helpers import text_economia as text_mod
import settings
from shared import api_versions, home_country, internet, key_domains

API = os.environ.get("OFERTAS_TOMTOM", "https://api.tomtom.com")
PLACE, ROUTE = "tomtom_lugares", "tomtom_rotas"  # as duas contas do google_quota.py
MIN_CONFIDENCE = 0.6  # na API de antes: abaixo disto, o endereço achado é outro
PAUSE, DAY = 3600, 24 * 3600
NO_WAY = {"NO_ROUTE_FOUND", "MAP_MATCHING_FAILURE"}  # os erros da API nova que querem dizer que não há caminho de carro
CREDIT = "© TomTom"
REFUSED = "O TomTom recusou a chave. Confira se ela foi copiada inteira e se está ativa no site deles."
SLOW_DOWN = "O TomTom pediu um tempo. Tente de novo em alguns minutos."
SILENT = "O TomTom não respondeu. Tente de novo."
NOT_FOUND = "O TomTom não achou este endereço. Escreva o Local com a rua, o número e a cidade."
NO_ROAD = "O TomTom não achou um caminho de carro até este lugar."
OPENER = urllib.request.build_opener(internet.NoRedirect)  # o pedido leva a chave: ela não segue um desvio para outro endereço
_STATE = {"refused_at": 0.0, "error": None}
_OLD_UNTIL = {}  # {conta: até quando a API de antes vai na frente}
STREET_KINDS = {"rua", "avenida", "travessa", "praca", "rodovia", "estrada", "alameda", "largo", "via", "viela", "ladeira", "beco", "av", "r", "tv", "rod", "estr", "al"}
SMALL_WORDS = {"de", "da", "do", "das", "dos", "e"}
# o que se escreve depois da rua e não diz em que lugar ela fica
NOT_A_PLACE = {"brasil", "casa", "apto", "apartamento", "bloco", "sala", "andar", "loja", "numero", "cep", "lote", "quadra", "fundos", "terreo"}
# uma rua escrita: o tipo no começo de um pedaço, com o nome depois («Campo Largo» é cidade, e «- AL» é o estado)
STREET = re.compile(r"^(?:" + "|".join(sorted(STREET_KINDS)) + r") \w")


class NotFound(settings.SearchError):
    """O lugar ou o caminho não existe para o TomTom: outro serviço pode achar."""


def key():
    return str((keys.secret_keys().get("tomtom") or {}).get("key") or "").strip() or None


def keep_key(secrets, sent):
    """A chave que veio da tela: a nova entra; None apaga; sem chave no meio, fica a de antes."""
    new = re.sub(r"\s", "", str((sent or {}).get("key") or ""))[:120]
    if new:
        secrets["tomtom"] = {"key": new}
    elif not sent:
        secrets.pop("tomtom", None)
    forget_refusal()


class _Refused(settings.SearchError):
    """Uma das duas APIs não aceitou a chave: a outra ainda pode aceitar."""


def forget_refusal():
    _STATE.update(refused_at=0.0, error=None)
    _OLD_UNTIL.clear()


def error():
    """A frase da chave recusada, para a linha na tela; None quando está tudo certo."""
    return _STATE["error"] if key() else None


def _send(service, request, new=False):
    """A resposta do TomTom, contada na conta do mês. Os erros não levam o endereço, que na API de antes tem a chave."""
    try:
        key_domains.to("tomtom", request.full_url)
        with OPENER.open(request, timeout=20) as r:
            answer = json.loads(web._read_it(r, 5_000_000).decode("utf-8"))
    except urllib.error.HTTPError as e:
        code = e.code
        try:
            detail = json.loads(web._read_it(e, 100_000).decode("utf-8", "replace")) if code == 400 else {}
        except (OSError, ValueError):
            detail = {}
        finally:
            e.close()
        why = detail.get("detailedError") if isinstance(detail, dict) else None
        if code == 400 and (not new or isinstance(why, dict) and why.get("code") in NO_WAY):
            google_quota.count(service)  # um ponto longe de qualquer rua, ou sem caminho
            raise NotFound(NO_ROAD if service == ROUTE else NOT_FOUND) from None
        if code in (401, 403):
            raise _Refused(REFUSED) from None
        raise settings.SearchError(SLOW_DOWN if code == 429 else SILENT) from None
    except (OSError, ValueError):
        raise settings.SearchError(SILENT) from None
    google_quota.count(service)
    _STATE["error"] = None
    return answer if isinstance(answer, dict) else {}


def _ask_new(service, path, version, fields, params=None, body=None):
    """A API nova: a chave e os campos pedidos vão nos cabeçalhos."""
    url = f"{API}/maps/orbis{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    headers = {"Accept": "application/json", "User-Agent": "EconomIA", "TomTom-Api-Key": key(), "TomTom-Api-Version": api_versions.version(version), "Attributes": fields,
               "Accept-Language": "pt-BR", **({"Content-Type": "application/json"} if body else {})}
    return _send(service, urllib.request.Request(url, data=json.dumps(body).encode() if body else None, headers=headers), new=True)


def _ask_old(service, path, params):
    url = f"{API}{path}?{urllib.parse.urlencode(dict(params, key=key()))}"
    return _send(service, urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "EconomIA"}))


def _either(service, new, old, old_first=False):
    """O que a API nova responde ou, sem ela, o da de antes. A chave só é dada como recusada quando nenhuma das duas a aceita."""
    if time.time() - _STATE["refused_at"] < PAUSE:
        raise settings.SearchError(REFUSED)
    google_quota.check(service)
    old_first = old_first or time.time() < _OLD_UNTIL.get(service, 0)
    failures = []
    for ask in (old, new) if old_first else (new, old):
        try:
            return ask()
        except NotFound:
            raise
        except settings.SearchError as e:
            failures.append(e)
            if ask is new:
                _OLD_UNTIL[service] = time.time() + DAY
                settings.log(f"TomTom: a API nova {'não aceitou a chave' if isinstance(e, _Refused) else 'não respondeu'} ({service}); a de antes responde por um dia")
    if all(isinstance(e, _Refused) for e in failures):
        _STATE.update(refused_at=time.time(), error=REFUSED)
    raise settings.SearchError(str(next((e for e in failures if not isinstance(e, _Refused)), failures[0])))


def _words(text):
    return set(re.findall(r"[a-z0-9]+", text_mod.norm(text))) - STREET_KINDS - SMALL_WORDS


def _is_the_one(asked, address):
    """O endereço achado é o pedido? A API nova não diz a certeza: a rua tem de ser a escrita, e um dos lugares escritos depois dela, também. Pediram uma rua e
    só veio o bairro ou a cidade: não é."""
    written, street = _words(asked), _words(address.get("street") or "")
    names = _words(" ".join(str(address.get(k) or "") for k in ("municipality", "municipalitySubdivision", "municipalitySecondarySubdivision", "neighborhood", "countrySubdivision", "postalName")))
    if not street:
        return not any(STREET.search(text_mod.norm(part)) for part in re.split(r"[,;(]|\s[-–]\s", asked)) and bool(names & written)
    places = {w for part in re.split(r"[,;]| [-–] ", asked)[1:] for w in _words(part) if len(w) > 2 and not w.isdigit()} - NOT_A_PLACE - street
    return len(street & written) * 2 >= len(street) and (not places or bool(places & names))


def find_place(text, near):
    """{nome, endereco, lat, lon} do endereço escrito, o mais perto da casa."""
    return _either(PLACE, lambda: _place_new(text, near), lambda: _place_old(text, near))


def _place_new(text, near):
    answer = _ask_new(PLACE, "/places/geocode", "tomtom_orbis_geocode", "results(type, title, position, address)",
                      {"query": text, "countryCodesIso2": home_country.code(), "maxResults": 1, "position": f"{near[1]:.5f},{near[0]:.5f}"})
    place = next(iter(answer.get("results") or []), None) or {}
    spot, address = (place.get("position") or {}).get("coordinates"), place.get("address") or {}
    if not isinstance(spot, list) or len(spot) < 2 or not all(isinstance(x, (int, float)) for x in spot[:2]) or not _is_the_one(text, address):
        raise NotFound(NOT_FOUND)
    full = str(place.get("title") or "")
    street = " ".join(str(x) for x in (address.get("street"), address.get("houseNumber")) if x)
    return {"nome": (street or full)[:80], "endereco": full[:160], "lat": round(float(spot[1]), 6), "lon": round(float(spot[0]), 6)}


def _place_old(text, near):
    answer = _ask_old(PLACE, f"/search/{api_versions.version('tomtom_search')}/geocode/{urllib.parse.quote(text, safe='')}.json", {"countrySet": home_country.code(), "language": "pt-BR", "limit": 1, "lat": round(near[0], 5), "lon": round(near[1], 5)})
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
    """{meters, seconds, seconds_free, order}: de carro pelos pontos (lat, lon), com o trânsito de agora ou o da hora de sair (segundos do relógio). A melhor ordem só a API
    de antes sabe; sem ela, o caminho sai na ordem em que os pontos vieram."""
    return _either(ROUTE, lambda: _drive_new(points, leave_at), lambda: _drive_old(points, leave_at, best_order), old_first=best_order)


def _departure(leave_at):
    return datetime.fromtimestamp(leave_at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _drive_new(points, leave_at):
    spots = [[round(lon, 6), round(lat, 6)] for lat, lon in points]
    places = {"origin": {"type": "Point", "coordinates": spots[0]}, "destination": {"type": "Point", "coordinates": spots[-1]}}
    if spots[1:-1]:
        places["waypoints"] = {"type": "MultiPoint", "coordinates": spots[1:-1]}
    body = {"routePlanningLocations": places, "travelMode": "car", "traffic": "live", **({"departureDateTime": _departure(leave_at)} if leave_at else {})}
    answer = _ask_new(ROUTE, "/routing/routes/calculate", "tomtom_orbis_routing", "routes(summary)", body=body)
    summary = (next(iter(answer.get("routes") or []), None) or {}).get("summary") or {}
    if not isinstance(summary.get("travelDurationInSeconds"), (int, float)):
        raise NotFound(NO_ROAD)
    seconds, late = int(summary["travelDurationInSeconds"]), summary.get("trafficDelayDurationInSeconds")
    return {"meters": int(summary.get("lengthInMeters") or 0), "seconds": seconds, "seconds_free": max(0, seconds - int(late)) if isinstance(late, (int, float)) else seconds, "order": []}


def _drive_old(points, leave_at, best_order):
    params = {"travelMode": "car", "traffic": "true", "computeTravelTimeFor": "all"}
    if leave_at:
        params["departAt"] = _departure(leave_at)
    if best_order:
        params.update(computeBestOrder="true", routeRepresentation="none")
    answer = _ask_old(ROUTE, f"/routing/{api_versions.version('tomtom_routing')}/calculateRoute/{_points(points)}/json", params)
    summary = (next(iter(answer.get("routes") or []), None) or {}).get("summary") or {}
    if not isinstance(summary.get("travelTimeInSeconds"), (int, float)):
        raise NotFound(NO_ROAD)
    seconds, free = int(summary["travelTimeInSeconds"]), summary.get("noTrafficTravelTimeInSeconds")
    stops = answer.get("optimizedWaypoints") or []
    order = [w["providedIndex"] for w in sorted((w for w in stops if isinstance(w, dict) and {"providedIndex", "optimizedIndex"} <= set(w)), key=lambda w: w["optimizedIndex"])]
    return {"meters": int(summary.get("lengthInMeters") or 0), "seconds": seconds, "seconds_free": int(free) if isinstance(free, (int, float)) else seconds, "order": order}


def status():
    """Para a linha das Integrações."""
    return {"tem_chave": bool(key()), **({"cota": google_quota.state(ROUTE), "limites": google_quota.for_screen(google_quota.TOMTOM)} if key() else {}), **keys.key_refusal("tomtom")}


def test_key(home):
    """O Salvar e testar: um caminho curto a partir de casa (perto de 2 km ao norte)."""
    if not key():
        return {"ok": False, "msg": "Falta a chave do TomTom."}
    forget_refusal()
    try:
        drive([home, (home[0] + 0.02, home[1])])
    except NotFound:
        pass  # a chave valeu: só não há rua ali
    except settings.SearchError as e:
        return {"ok": False, "msg": str(e)}
    return {"ok": True, "msg": "Pronta: o tempo de carro vem do TomTom, com o trânsito.", "cota": google_quota.state(ROUTE), "limites": google_quota.for_screen(google_quota.TOMTOM)}

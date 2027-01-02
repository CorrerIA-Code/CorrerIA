"""O caminho de carro, pelo TomTom ou pelo Google, e a Hora de sair."""
import hashlib
import json
import math
import os
import time
import urllib.request
from datetime import datetime, timezone

from data import export, files as data_files
from helpers import dates, text_economia as text
from integrations import google_quota, quotas, tomtom, web
from services import official_tables, restock
import settings
from shared import api_versions, home_country, key_domains
from stores import map as map_mod, names
from assistant import schema

# Com a chave do TomTom, a Hora de sair e a ordem do Roteiro são dele, sem o Google; com as duas chaves, o Google entra no que faltar. O TomTom não
# deixa guardar as respostas: a distância até cada loja, que fica 30 dias, é só do Google.
# De carro, pelo Routes do Google (a mesma chave do Google Places): a distância e o tempo da casa a cada loja (computeRouteMatrix) e a ordem
# das lojas do Roteiro (computeRoutes com optimizeWaypointOrder). Cada loja é pedida uma vez a cada 30 dias; a casa entra só como um resumo
# (sha256) no arquivo, nunca no registro. Sem a chave ou com o Routes desligado, a linha reta.
ROUTES_MATRIX = os.environ.get("OFERTAS_ROTAS_MATRIZ", "https://routes.googleapis.com/distanceMatrix/{v}:computeRouteMatrix")  # a versão vem da tabela (shared/api_versions.py)
ROUTES_ROUTE = os.environ.get("OFERTAS_ROTAS_ROTA", "https://routes.googleapis.com/directions/{v}:computeRoutes")
ROUTES_FILE = os.path.join(settings.DATA, "rotas.json")  # {"casa": resumo, "lojas": {rede: {m, s, em, ate: o lugar da loja, resumido}}, "roteiros": {chave: {...}}} (600)
ROUTES_DAYS = 30
ROUTES_REFUSAL = ("O Google recusou o Routes: ative também a Routes API e inclua na restrição da chave do Google Places. "
                "As distâncias ficam em linha reta.")
ROUTES_PAUSE = 3600  # depois de uma recusa, uma hora sem pedir (o Salvar e testar do Google Places pede de novo)
_ROUTE_LIST = {"erro": None, "recusou": 0.0}


def _home_summary(c):
    return hashlib.sha256(f"{c[0]:.5f},{c[1]:.5f}".encode()).hexdigest()[:16]


def _routes_read(c):
    d = data_files.read_json(ROUTES_FILE, {}) or {}
    if not isinstance(d, dict) or d.get("casa") != _home_summary(c):  # outra casa: tudo de novo
        d = {"casa": _home_summary(c)}
    for k in ("lojas", "roteiros"):
        if not isinstance(d.get(k), dict):
            d[k] = {}
    return d


def _fresh_routes(x):
    at = str((x or {}).get("em") or "") if isinstance(x, dict) else ""
    if not dates.data_ok(at):
        return False
    return (datetime.strptime(dates.today_br(), "%Y-%m-%d") - datetime.strptime(at, "%Y-%m-%d")).days < ROUTES_DAYS


def _at(place):
    """O lugar de uma loja, também só resumido: as coordenadas dela diriam onde fica a casa."""
    return hashlib.sha256(f"{place[0]:.4f},{place[1]:.4f}".encode()).hexdigest()[:16]


def _still_there(x, place):
    """A distância guardada é até onde a loja está agora? A de antes, que não diz até onde é, vale até vencer."""
    return not x.get("ate") or x["ate"] == _at(place)


def _seconds(v):
    try:
        return int(float(str(v or "0").rstrip("s")))
    except ValueError:
        return 0


def _routes_post(url, body, key, fields):
    """POST ao Routes; no limite do mês, recusa antes de pedir; a recusa do Google (401, 403) vira o ROUTES_REFUSAL e pausa os pedidos por uma hora; o resto, outro
    SearchError."""
    kind, amount = ("distancias", len(body["destinations"])) if url == ROUTES_MATRIX else ("rotas", 1)
    google_quota.check(kind, amount)
    if time.time() - _ROUTE_LIST["recusou"] < ROUTES_PAUSE:
        raise settings.SearchError(ROUTES_REFUSAL)
    req = urllib.request.Request(api_versions.address("google_routes", url), data=json.dumps(body).encode("utf-8"), method="POST", headers={
        "Content-Type": "application/json", "X-Goog-Api-Key": key, "X-Goog-FieldMask": fields})
    try:
        with key_domains.open_with_key("google", req, timeout=20) as r:
            d = json.loads(web._read_it(r, 5_000_000).decode("utf-8") or "null")
        google_quota.count(kind, amount)
        return d
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            _ROUTE_LIST["erro"], _ROUTE_LIST["recusou"] = ROUTES_REFUSAL, time.time()
            raise settings.SearchError(ROUTES_REFUSAL) from e
        raise settings.SearchError(settings.with_reason("O Routes do Google não respondeu. As distâncias ficam em linha reta.", f"erro {e.code}")) from e
    except (OSError, ValueError) as e:
        raise settings.SearchError("Sem conexão com o Routes do Google. As distâncias ficam em linha reta.") from e


def _stores_with_place(cfg, of):
    """{rede: (lat, lon)} das lojas físicas acompanhadas com o lugar no mapa (a última de cada rede, como na página)."""
    _, is_tracking = export.followed_networks(cfg, of)
    out = {}
    for c in (of or {}).get("categorias") or []:
        if not isinstance(c, dict) or c.get("id") == "online":
            continue
        for l in c.get("lojas") or []:
            r = l.get("rede") if isinstance(l, dict) else None
            if r and is_tracking(r) and isinstance(l.get("lat"), (int, float)) and isinstance(l.get("lon"), (int, float)):
                out[r] = (float(l["lat"]), float(l["lon"]))
    return out


def _point(la, lo):
    return {"location": {"latLng": {"latitude": la, "longitude": lo}}}


def tem_rotas():
    """Alguém dá o caminho de carro: o TomTom ou o Google."""
    return bool(tomtom.key() or map_mod.google_key())


def erro_das_rotas():
    """A linha na tela quando a chave que responde foi recusada; None quando está tudo certo."""
    return tomtom.error() if tomtom.key() else _ROUTE_LIST["erro"] if map_mod.google_key() else None


def store_routes(cfg, of):
    """{rede: {"km", "min"}} de carro, da casa a cada loja acompanhada (só a ida): o que tem menos de 30 dias e, o que falta,
    por um computeRouteMatrix. Sem a chave do Google ou sem a casa: {}."""
    ch = map_mod.google_key()
    places = _stores_with_place(cfg, of) if ch else {}
    if not places:
        return {}
    try:
        c = map_mod.home(cfg)
    except Exception:  # noqa: BLE001  (sem a zona Casa)
        return {}
    d = _routes_read(c)
    # o que não couber no pedido ou no limite do mês fica em linha reta, e vai no próximo
    fits = min(official_tables.google_fits("distancias"), google_quota.state("distancias")["restam"])
    still_missing = [r for r in places if not _fresh_routes(d["lojas"].get(r)) or not _still_there(d["lojas"][r], places[r])][:fits]
    if still_missing:
        body = {"origins": [{"waypoint": _point(*c)}], "destinations": [{"waypoint": _point(*places[r])} for r in still_missing], "travelMode": "DRIVE"}
        try:
            els = _routes_post(ROUTES_MATRIX, body, ch, "originIndex,destinationIndex,distanceMeters,duration,condition")
            for e in els if isinstance(els, list) else []:
                i = e.get("destinationIndex", 0) if isinstance(e, dict) else None  # o 0 pode vir sem o campo
                if isinstance(i, int) and 0 <= i < len(still_missing):  # sem rota de carro: guardada assim, para não pedir de novo
                    r = still_missing[i]
                    d["lojas"][r] = {"em": dates.today_br(), "ate": _at(places[r]), **(
                        {"m": int(e.get("distanceMeters") or 0), "s": _seconds(e.get("duration"))} if e.get("condition") == "ROUTE_EXISTS" else {"m": 0, "s": 0, "sem": True})}
            data_files.write_json(ROUTES_FILE, d, mode=0o600)
            _ROUTE_LIST["erro"] = None
        except settings.SearchError as e:  # a recusa fica no _ROUTE_LIST["erro"] (a linha na tela); o resto, só no registro
            settings.log(f"Routes: {e}")
    return {r: {"km": round(x["m"] / 1000, 1), "min": max(1, round(x["s"] / 60))} for r, x in d["lojas"].items()
            if r in places and _fresh_routes(x) and _still_there(x, places[r]) and not x.get("sem")}


def _roteiro_tomtom(c, stops):
    """{"ordem": [índices], "m", "s"} da casa pelas paradas e de volta, ou None."""
    if not tomtom.key():
        return None
    try:
        r = tomtom.drive([c, *stops, c], best_order=len(stops) > 1)
    except settings.SearchError as e:
        settings.log(f"TomTom: {e}")
        return None
    return {"ordem": r["order"] or list(range(len(stops))), "m": r["meters"], "s": r["seconds"]}


def _roteiro_google(c, stops):
    if not map_mod.google_key():
        return None
    body = {"origin": _point(*c), "destination": _point(*c), "intermediates": [_point(*p) for p in stops],
             "travelMode": "DRIVE", "optimizeWaypointOrder": len(stops) > 1}
    try:
        j = _routes_post(ROUTES_ROUTE, body, map_mod.google_key(), "routes.distanceMeters,routes.duration,routes.optimizedIntermediateWaypointIndex")
    except settings.SearchError as e:
        settings.log(f"Routes: {e}")
        return None
    rt = ((j or {}).get("routes") or [None])[0] if isinstance(j, dict) else None
    if not isinstance(rt, dict) or not rt.get("distanceMeters"):
        return None
    _ROUTE_LIST["erro"] = None
    return {"ordem": rt.get("optimizedIntermediateWaypointIndex") or list(range(len(stops))), "m": int(rt["distanceMeters"]), "s": _seconds(rt.get("duration"))}


def _na_ordem(ids, indices):
    order = [ids[i] for i in indices if isinstance(i, int) and 0 <= i < len(ids)]
    return order if sorted(order) == sorted(ids) else list(ids)


def _roteiro_pronto(ids, r):
    return {"ordem": _na_ordem(ids, r["ordem"]), "km": round(r["m"] / 1000, 1), "min": max(1, round(r["s"] / 60))}


def itinerary_route(cfg, of, ids):
    """{"ordem": [rede], "km", "min", "credito"?}: da casa pelas lojas e de volta, na melhor ordem (computeRoutes com
    optimizeWaypointOrder, guardado por 30 dias, ou o computeBestOrder do TomTom, sempre de agora); None sem dar (sem a chave, sem o lugar das lojas ou com
    a chave recusada)."""
    places = _stores_with_place(cfg, of) if tem_rotas() else {}
    ids = [r for r in dict.fromkeys(ids or []) if r in places][:official_tables.google_fits("rotas")]
    if not ids:
        return None
    try:
        c = map_mod.home(cfg)
    except Exception:  # noqa: BLE001
        return None
    stops = [places[r] for r in ids]
    do_tomtom = _roteiro_tomtom(c, stops)
    if do_tomtom:
        return dict(_roteiro_pronto(ids, do_tomtom), credito=tomtom.CREDIT)
    d = _routes_read(c)
    k = "|".join(sorted(ids))
    x = d["roteiros"].get(k)
    at = [_at(places[i]) for i in sorted(ids)]
    if not _fresh_routes(x) or x.get("ate", at) != at:
        r = _roteiro_google(c, stops)
        if not r:
            return None
        x = {"ordem": _na_ordem(ids, r["ordem"]), "m": r["m"], "s": r["s"], "em": dates.today_br(), "ate": at}
        d["roteiros"][k] = x
        for stale in list(d["roteiros"])[:-40]:
            del d["roteiros"][stale]
        data_files.write_json(ROUTES_FILE, d, mode=0o600)
    return _roteiro_pronto(x["ordem"], dict(x, ordem=range(len(x["ordem"]))))


# A Hora de sair do CronologIA. Ele manda só o Local de um compromisso; daqui sai o lugar achado (Text Search) e o tempo de carro da casa
# até ele, com o trânsito (computeRoutes, TRAFFIC_AWARE). Quem conta e para antes de o Google cobrar é o google_quota.py.
PLACES_FILE = os.path.join(settings.DATA, "lugares.json")  # {local: {nome, endereco, lat, lon, em}}, por 30 dias (600)
MAX_PLACES = 200
LEAVE_WHERE = "Mais › Configurações › Integrações › Mais fontes de preço › TomTom › Hora de sair do CronologIA"
LEAVE_FULL = "As consultas do Google chegaram ao limite do mês. A Hora de sair volta no dia 1º."


def leave_enabled(cfg):
    return restock.restock_enabled(cfg, "sair") and tem_rotas()


def location_place(local, near):
    """O que o Google acha para o Local de um compromisso: {nome, endereco, lat, lon}, o mais perto do jeito que está escrito."""
    k = text.norm(local)
    if len(k) < 3:
        raise schema.ToolError("Mande o local.")
    d = data_files.read_json(PLACES_FILE, {}) or {}
    d = d if isinstance(d, dict) else {}
    if _fresh_routes(d.get(k)):
        return d[k]
    found = dict(_lugar_google(local, near), em=dates.today_br())
    d = {x: v for x, v in d.items() if _fresh_routes(v)}
    d[k] = found
    for stale in sorted(d, key=lambda x: d[x]["em"])[:-MAX_PLACES]:
        del d[stale]
    data_files.write_json(PLACES_FILE, d, mode=0o600)
    return found


def _lugar_google(local, near):
    body = {"textQuery": local, "pageSize": 1, "languageCode": "pt-BR", "regionCode": home_country.code(),
             "locationBias": {"circle": {"center": {"latitude": near[0], "longitude": near[1]}, "radius": 50000.0}}}
    pl = next(iter(map_mod.google_post(map_mod.GOOGLE_TEXT, body, map_mod.google_key(), "places.id,places.displayName,places.formattedAddress,places.location").get("places") or []), {})
    loc = pl.get("location") or {}
    if loc.get("latitude") is None or loc.get("longitude") is None:
        raise schema.ToolError("O Google não achou este lugar. Escreva o Local com a rua, o número e a cidade.")
    return {"nome": text.clipped_text((pl.get("displayName") or {}).get("text"), 80), "endereco": text.clipped_text(pl.get("formattedAddress"), 160),
            "lat": round(float(loc["latitude"]), 6), "lon": round(float(loc["longitude"]), 6)}


def time_to_leave(datum):
    """{local, sair_em?, so_lugar?} -> {lugar, endereco, lat, lon} e, sem o so_lugar, {minutos, sem_transito, km}. O sair_em (segundos do
    relógio) é quando a pessoa deve sair: vem o trânsito previsto para aquela hora. Com as duas chaves, o Google entra no que o TomTom não deu."""
    try:
        c = map_mod.home()
    except Exception as e:  # noqa: BLE001
        settings.log(f"hora de sair: sem a localização da casa ({type(e).__name__})")
        raise schema.ToolError("O Home Assistant não disse onde fica a casa. Confira em Configurações › Áreas, etiquetas e zonas › Zonas.") from e
    if tomtom.key():
        try:
            return _sair_pelo_tomtom(datum, c)
        except settings.SearchError as e:
            if not map_mod.google_key():
                raise schema.ToolError(str(e)) from e
            settings.log(f"hora de sair: {e} Vai pelo Google.")
    return _sair_pelo_google(datum, c)


def _do_lugar(datum, c, find):
    local = text.clipped_text(datum.get("local"), 200) or ""
    if len(text.norm(local)) < 3:
        raise schema.ToolError("Mande o local.")
    place = find(local, c)
    return {"lugar": place["nome"], "endereco": place["endereco"], "lat": place["lat"], "lon": place["lon"]}


def _sair_quando(datum):
    """A hora de sair, se é entre daqui a pouco e um dia; None: agora."""
    at = datum.get("sair_em")
    return at if isinstance(at, (int, float)) and not isinstance(at, bool) and time.time() + 60 < at < time.time() + 86400 else None


def _minutos(seconds):
    return max(1, math.ceil(seconds / 60))


def _sair_pelo_tomtom(datum, c):
    out = dict(_do_lugar(datum, c, tomtom.find_place), credito=tomtom.CREDIT)
    if datum.get("so_lugar") is True:
        return out
    r = tomtom.drive([c, (out["lat"], out["lon"])], leave_at=_sair_quando(datum))
    return dict(out, minutos=_minutos(r["seconds"]), sem_transito=_minutos(r["seconds_free"]), km=round(r["meters"] / 1000, 1))


def _sair_pelo_google(datum, c):
    try:
        out = _do_lugar(datum, c, location_place)
        if datum.get("so_lugar") is True:
            return out
        body = {"origin": _point(*c), "destination": _point(out["lat"], out["lon"]), "travelMode": "DRIVE", "routingPreference": "TRAFFIC_AWARE"}
        at = _sair_quando(datum)
        if at:
            body["departureTime"] = datetime.fromtimestamp(at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        j = _routes_post(ROUTES_ROUTE, body, map_mod.google_key(), "routes.duration,routes.staticDuration,routes.distanceMeters")
    except google_quota.LimitReached as e:
        raise schema.ToolError(LEAVE_FULL) from e
    except settings.SearchError as e:
        raise schema.ToolError("O Google recusou o Routes. No EconomIA, abra o Google Places e veja como ativar a Routes API." if str(e) == ROUTES_REFUSAL
                             else "O Google não respondeu. Tente de novo.") from e
    except OSError as e:
        raise schema.ToolError("Sem conexão com o Google. Tente de novo.") from e
    r = next(iter((j or {}).get("routes") or []), None)
    if not r:
        raise schema.ToolError("O Google não achou um caminho de carro até este lugar.")
    return dict(out, minutos=_minutos(_seconds(r.get("duration"))), sem_transito=_minutos(_seconds(r.get("staticDuration"))),
                km=round(int(r.get("distanceMeters") or 0) / 1000, 1))


def _test_routes(c, store, key):
    """No Salvar e testar do Google Places, um pedido ao Routes, da casa à farmácia achada. Só diz algo quando o
    Routes respondeu ou recusou (sem conexão ou outro erro: nada, como antes)."""
    if not isinstance(store.get("lat"), (int, float)) or not isinstance(store.get("lon"), (int, float)):
        return ""
    _ROUTE_LIST["recusou"] = 0.0
    body = {"origins": [{"waypoint": _point(*c)}], "destinations": [{"waypoint": _point(store["lat"], store["lon"])}], "travelMode": "DRIVE"}
    try:
        els = _routes_post(ROUTES_MATRIX, body, key, "originIndex,destinationIndex,distanceMeters,duration,condition")
    except settings.SearchError as e:
        return " O Routes recusou: ative também a Routes API e inclua na restrição da chave, para os km de carro." if str(e) == ROUTES_REFUSAL else ""
    e = els[0] if isinstance(els, list) and els and isinstance(els[0], dict) else {}
    if e.get("condition") != "ROUTE_EXISTS":
        return ""
    _ROUTE_LIST["erro"] = None
    return f" De carro até ela, pelo Routes: {names._km_txt(round(int(e.get('distanceMeters') or 0) / 1000, 1))} km, {names._min_txt(max(1, round(_seconds(e.get('duration')) / 60)))}."


def testar_tomtom():
    try:
        return tomtom.test_key(map_mod.home())
    except Exception as e:  # noqa: BLE001 (sem a zona Casa)
        return {"ok": False, "msg": settings.with_reason("Falta dizer onde fica a casa: sem isso, o EconomIA não testa a chave.", f"TomTom: {type(e).__name__}")}


def testar_google():
    g = map_mod.google_key()
    if not g:
        return {"ok": False, "msg": "Falta a chave do Google."}
    try:
        lat, lon = map_mod.home()
        r = map_mod.google_stores(lat, lon, 1000, ["farmacias"], g)
    except settings.SearchError as e:
        return {"ok": False, "msg": str(e)}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "msg": settings.with_reason(settings.NO_TESTING, f"Google Places: {e}")}
    if not r:
        return dict({"ok": True, "msg": "O Google aceitou a chave, mas não achou farmácias a 1 km da sua casa.", "limites": google_quota.for_screen()}, **({"cota": c} if (c := quotas.read_quota("google")) else {}))
    r.sort(key=lambda x: x["distancia_km"])
    msg = f"Pronta: {len(r)} {'farmácia' if len(r) == 1 else 'farmácias'} a até 1 km, a mais perto é {r[0]['nome']} ({str(r[0]['distancia_km']).replace('.', ',')} km)." + _test_routes((lat, lon), r[0], g)
    c = quotas.read_quota("google")
    return dict({"ok": True, "msg": msg, "limites": google_quota.for_screen()}, **({"cota": c} if c else {}))

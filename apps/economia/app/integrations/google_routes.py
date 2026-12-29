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
from integrations import quotas, tomtom, web
from services import restock
import settings
from stores import map as map_mod, names
from assistant import schema

# Com a chave do TomTom, a Hora de sair e a ordem do Roteiro são dele, sem o Google; com as duas chaves, o Google entra no que faltar. O TomTom não
# deixa guardar as respostas: a distância até cada loja, que fica 30 dias, é só do Google.
# De carro, pelo Routes do Google (a mesma chave do Google Places): a distância e o tempo da casa a cada loja (computeRouteMatrix) e a ordem
# das lojas do Roteiro (computeRoutes com optimizeWaypointOrder). Cada loja é pedida uma vez a cada 30 dias; a casa entra só como um resumo
# (sha256) no arquivo, nunca no registro. Sem a chave ou com o Routes desligado, a linha reta.
ROTAS_MATRIZ = os.environ.get("OFERTAS_ROTAS_MATRIZ", "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix")
ROTAS_ROTA = os.environ.get("OFERTAS_ROTAS_ROTA", "https://routes.googleapis.com/directions/v2:computeRoutes")
ROTAS_ARQ = os.path.join(settings.DATA, "rotas.json")  # {"casa": resumo, "lojas": {rede: {m, s, em}}, "roteiros": {chave: {...}}} (600)
ROTAS_DIAS = 30
ROTAS_RECUSA = ("O Google recusou o Routes: ative também a Routes API e inclua na restrição da chave do Google Places. "
                "As distâncias ficam em linha reta.")
ROTAS_PAUSA = 3600  # depois de uma recusa, uma hora sem pedir (o Salvar e testar do Google Places pede de novo)
_ROTAS = {"erro": None, "recusou": 0.0}


def _casa_resumo(c):
    return hashlib.sha256(f"{c[0]:.5f},{c[1]:.5f}".encode()).hexdigest()[:16]


def _rotas_ler(c):
    d = data_files.ler_json(ROTAS_ARQ, {}) or {}
    if not isinstance(d, dict) or d.get("casa") != _casa_resumo(c):  # outra casa: tudo de novo
        d = {"casa": _casa_resumo(c)}
    for k in ("lojas", "roteiros"):
        if not isinstance(d.get(k), dict):
            d[k] = {}
    return d


def _rotas_fresco(x):
    em = str((x or {}).get("em") or "") if isinstance(x, dict) else ""
    if not dates.data_ok(em):
        return False
    return (datetime.strptime(dates.hoje_br(), "%Y-%m-%d") - datetime.strptime(em, "%Y-%m-%d")).days < ROTAS_DIAS


def _segundos(v):
    try:
        return int(float(str(v or "0").rstrip("s")))
    except ValueError:
        return 0


def _routes_post(url, corpo, chave, campos):
    """POST ao Routes; a recusa (401, 403) vira o ROTAS_RECUSA e pausa os pedidos por uma hora; o resto, outro ErroBusca."""
    if time.time() - _ROTAS["recusou"] < ROTAS_PAUSA:
        raise settings.ErroBusca(ROTAS_RECUSA)
    req = urllib.request.Request(url, data=json.dumps(corpo).encode("utf-8"), method="POST", headers={
        "Content-Type": "application/json", "X-Goog-Api-Key": chave, "X-Goog-FieldMask": campos})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(web._le(r, 5_000_000).decode("utf-8") or "null")
        quotas.cota_contar("google")
        return d
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            _ROTAS["erro"], _ROTAS["recusou"] = ROTAS_RECUSA, time.time()
            raise settings.ErroBusca(ROTAS_RECUSA) from e
        raise settings.ErroBusca(settings.com_motivo("O Routes do Google não respondeu. As distâncias ficam em linha reta.", f"erro {e.code}")) from e
    except (OSError, ValueError) as e:
        raise settings.ErroBusca("Sem conexão com o Routes do Google. As distâncias ficam em linha reta.") from e


def _lojas_com_lugar(cfg, of):
    """{rede: (lat, lon)} das lojas físicas acompanhadas com o lugar no mapa (a última de cada rede, como na página)."""
    _, acompanha = export.redes_acompanhadas(cfg, of)
    out = {}
    for c in (of or {}).get("categorias") or []:
        if not isinstance(c, dict) or c.get("id") == "online":
            continue
        for l in c.get("lojas") or []:
            r = l.get("rede") if isinstance(l, dict) else None
            if r and acompanha(r) and isinstance(l.get("lat"), (int, float)) and isinstance(l.get("lon"), (int, float)):
                out[r] = (float(l["lat"]), float(l["lon"]))
    return out


def _ponto(la, lo):
    return {"location": {"latLng": {"latitude": la, "longitude": lo}}}


def tem_rotas():
    """Alguém dá o caminho de carro: o TomTom ou o Google."""
    return bool(tomtom.key() or map_mod.google_chave())


def erro_das_rotas():
    """A linha na tela quando a chave que responde foi recusada; None quando está tudo certo."""
    return tomtom.error() if tomtom.key() else _ROTAS["erro"] if map_mod.google_chave() else None


def rotas_lojas(cfg, of):
    """{rede: {"km", "min"}} de carro, da casa a cada loja acompanhada (só a ida): o que tem menos de 30 dias e, o que falta,
    por um computeRouteMatrix. Sem a chave do Google ou sem a casa: {}."""
    ch = map_mod.google_chave()
    lugares = _lojas_com_lugar(cfg, of) if ch else {}
    if not lugares:
        return {}
    try:
        c = map_mod.casa(cfg)
    except Exception:  # noqa: BLE001  (sem a zona Casa)
        return {}
    d = _rotas_ler(c)
    faltam = [r for r in lugares if not _rotas_fresco(d["lojas"].get(r))][:50]
    if faltam:
        corpo = {"origins": [{"waypoint": _ponto(*c)}], "destinations": [{"waypoint": _ponto(*lugares[r])} for r in faltam], "travelMode": "DRIVE"}
        try:
            els = _routes_post(ROTAS_MATRIZ, corpo, ch, "originIndex,destinationIndex,distanceMeters,duration,condition")
            for e in els if isinstance(els, list) else []:
                i = e.get("destinationIndex", 0) if isinstance(e, dict) else None  # o 0 pode vir sem o campo
                if isinstance(i, int) and 0 <= i < len(faltam):  # sem rota de carro: guardada assim, para não pedir de novo
                    d["lojas"][faltam[i]] = ({"m": int(e.get("distanceMeters") or 0), "s": _segundos(e.get("duration")), "em": dates.hoje_br()}
                                             if e.get("condition") == "ROUTE_EXISTS" else {"m": 0, "s": 0, "em": dates.hoje_br(), "sem": True})
            data_files.gravar_json(ROTAS_ARQ, d, modo=0o600)
            _ROTAS["erro"] = None
        except settings.ErroBusca as e:  # a recusa fica no _ROTAS["erro"] (a linha na tela); o resto, só no registro
            settings.log(f"Routes: {e}")
    return {r: {"km": round(x["m"] / 1000, 1), "min": max(1, round(x["s"] / 60))} for r, x in d["lojas"].items()
            if r in lugares and _rotas_fresco(x) and not x.get("sem")}


def _roteiro_tomtom(c, paradas):
    """{"ordem": [índices], "m", "s"} da casa pelas paradas e de volta, ou None."""
    if not tomtom.key():
        return None
    try:
        r = tomtom.drive([c, *paradas, c], best_order=len(paradas) > 1)
    except settings.ErroBusca as e:
        settings.log(f"TomTom: {e}")
        return None
    return {"ordem": r["order"] or list(range(len(paradas))), "m": r["meters"], "s": r["seconds"]}


def _roteiro_google(c, paradas):
    if not map_mod.google_chave():
        return None
    corpo = {"origin": _ponto(*c), "destination": _ponto(*c), "intermediates": [_ponto(*p) for p in paradas],
             "travelMode": "DRIVE", "optimizeWaypointOrder": len(paradas) > 1}
    try:
        j = _routes_post(ROTAS_ROTA, corpo, map_mod.google_chave(), "routes.distanceMeters,routes.duration,routes.optimizedIntermediateWaypointIndex")
    except settings.ErroBusca as e:
        settings.log(f"Routes: {e}")
        return None
    rt = ((j or {}).get("routes") or [None])[0] if isinstance(j, dict) else None
    if not isinstance(rt, dict) or not rt.get("distanceMeters"):
        return None
    _ROTAS["erro"] = None
    return {"ordem": rt.get("optimizedIntermediateWaypointIndex") or list(range(len(paradas))), "m": int(rt["distanceMeters"]), "s": _segundos(rt.get("duration"))}


def _na_ordem(ids, indices):
    ordem = [ids[i] for i in indices if isinstance(i, int) and 0 <= i < len(ids)]
    return ordem if sorted(ordem) == sorted(ids) else list(ids)


def _roteiro_pronto(ids, r):
    return {"ordem": _na_ordem(ids, r["ordem"]), "km": round(r["m"] / 1000, 1), "min": max(1, round(r["s"] / 60))}


def rota_roteiro(cfg, of, ids):
    """{"ordem": [rede], "km", "min", "credito"?}: da casa pelas lojas e de volta, na melhor ordem (computeRoutes com
    optimizeWaypointOrder, guardado por 30 dias, ou o computeBestOrder do TomTom, sempre de agora); None sem dar (sem a chave, sem o lugar das lojas ou com
    a chave recusada)."""
    lugares = _lojas_com_lugar(cfg, of) if tem_rotas() else {}
    ids = [r for r in dict.fromkeys(ids or []) if r in lugares][:25]
    if not ids:
        return None
    try:
        c = map_mod.casa(cfg)
    except Exception:  # noqa: BLE001
        return None
    paradas = [lugares[r] for r in ids]
    do_tomtom = _roteiro_tomtom(c, paradas)
    if do_tomtom:
        return dict(_roteiro_pronto(ids, do_tomtom), credito=tomtom.CREDIT)
    d = _rotas_ler(c)
    k = "|".join(sorted(ids))
    x = d["roteiros"].get(k)
    if not _rotas_fresco(x):
        r = _roteiro_google(c, paradas)
        if not r:
            return None
        x = {"ordem": _na_ordem(ids, r["ordem"]), "m": r["m"], "s": r["s"], "em": dates.hoje_br()}
        d["roteiros"][k] = x
        for velho in list(d["roteiros"])[:-40]:
            del d["roteiros"][velho]
        data_files.gravar_json(ROTAS_ARQ, d, modo=0o600)
    return _roteiro_pronto(x["ordem"], dict(x, ordem=range(len(x["ordem"]))))


# A Hora de sair do CronologIA. Ele manda só o Local de um compromisso; daqui sai o lugar achado (Text Search) e o tempo de carro da casa
# até ele, com o trânsito (computeRoutes, TRAFFIC_AWARE). O Google dá 5.000 por mês de cada um sem cobrar: o app conta à parte e para nas
# 4.500.
LUGARES_ARQ = os.path.join(settings.DATA, "lugares.json")  # {local: {nome, endereco, lat, lon, em}}, por 30 dias (600)
LUGARES_MAX = 200
SAIR_LIMITE = 4500
SAIR_ONDE = "Mais › Configurações › Integrações › Mais fontes de preço › TomTom › Hora de sair do CronologIA"
SAIR_CHEIO = "As consultas grátis do Google deste mês acabaram. A Hora de sair volta no dia 1º."


def sair_ligado(cfg):
    return restock.repor_ligado(cfg, "sair") and tem_rotas()


def _sair_gasta(servico):
    """Conta uma consulta da Hora de sair; no limite do mês, recusa antes de pedir."""
    if (quotas.cota_ler(servico) or {}).get("restam") == 0:
        raise schema.ErroFerramenta(SAIR_CHEIO)
    quotas.cota_contar(servico, limite=SAIR_LIMITE)


def lugar_do_local(local, perto):
    """O que o Google acha para o Local de um compromisso: {nome, endereco, lat, lon}, o mais perto do jeito que está escrito."""
    k = text.norm(local)
    if len(k) < 3:
        raise schema.ErroFerramenta("Mande o local.")
    d = data_files.ler_json(LUGARES_ARQ, {}) or {}
    d = d if isinstance(d, dict) else {}
    if _rotas_fresco(d.get(k)):
        return d[k]
    achado = dict(_lugar_google(local, perto), em=dates.hoje_br())
    d = {x: v for x, v in d.items() if _rotas_fresco(v)}
    d[k] = achado
    for velho in sorted(d, key=lambda x: d[x]["em"])[:-LUGARES_MAX]:
        del d[velho]
    data_files.gravar_json(LUGARES_ARQ, d, modo=0o600)
    return achado


def _lugar_google(local, perto):
    _sair_gasta("google_lugar")
    corpo = {"textQuery": local, "pageSize": 1, "languageCode": "pt-BR", "regionCode": "BR",
             "locationBias": {"circle": {"center": {"latitude": perto[0], "longitude": perto[1]}, "radius": 50000.0}}}
    pl = next(iter(map_mod.google_post(map_mod.GOOGLE_TEXTO, corpo, map_mod.google_chave(), "places.id,places.displayName,places.formattedAddress,places.location").get("places") or []), {})
    loc = pl.get("location") or {}
    if loc.get("latitude") is None or loc.get("longitude") is None:
        raise schema.ErroFerramenta("O Google não achou este lugar. Escreva o Local com a rua, o número e a cidade.")
    return {"nome": text.texto((pl.get("displayName") or {}).get("text"), 80), "endereco": text.texto(pl.get("formattedAddress"), 160),
            "lat": round(float(loc["latitude"]), 6), "lon": round(float(loc["longitude"]), 6)}


def hora_de_sair(dado):
    """{local, sair_em?, so_lugar?} -> {lugar, endereco, lat, lon} e, sem o so_lugar, {minutos, sem_transito, km}. O sair_em (segundos do
    relógio) é quando a pessoa deve sair: vem o trânsito previsto para aquela hora. Com as duas chaves, o Google entra no que o TomTom não deu."""
    try:
        c = map_mod.casa()
    except Exception as e:  # noqa: BLE001
        settings.log(f"hora de sair: sem a localização da casa ({type(e).__name__})")
        raise schema.ErroFerramenta("O Home Assistant não disse onde fica a casa. Confira em Configurações › Áreas, etiquetas e zonas › Zonas.") from e
    if tomtom.key():
        try:
            return _sair_pelo_tomtom(dado, c)
        except settings.ErroBusca as e:
            if not map_mod.google_chave():
                raise schema.ErroFerramenta(str(e)) from e
            settings.log(f"hora de sair: {e} Vai pelo Google.")
    return _sair_pelo_google(dado, c)


def _do_lugar(dado, c, achar):
    local = text.texto(dado.get("local"), 200) or ""
    if len(text.norm(local)) < 3:
        raise schema.ErroFerramenta("Mande o local.")
    lugar = achar(local, c)
    return {"lugar": lugar["nome"], "endereco": lugar["endereco"], "lat": lugar["lat"], "lon": lugar["lon"]}


def _sair_quando(dado):
    """A hora de sair, se é entre daqui a pouco e um dia; None: agora."""
    em = dado.get("sair_em")
    return em if isinstance(em, (int, float)) and not isinstance(em, bool) and time.time() + 60 < em < time.time() + 86400 else None


def _minutos(segundos):
    return max(1, math.ceil(segundos / 60))


def _sair_pelo_tomtom(dado, c):
    out = dict(_do_lugar(dado, c, tomtom.find_place), credito=tomtom.CREDIT)
    if dado.get("so_lugar") is True:
        return out
    r = tomtom.drive([c, (out["lat"], out["lon"])], leave_at=_sair_quando(dado))
    return dict(out, minutos=_minutos(r["seconds"]), sem_transito=_minutos(r["seconds_free"]), km=round(r["meters"] / 1000, 1))


def _sair_pelo_google(dado, c):
    try:
        out = _do_lugar(dado, c, lugar_do_local)
        if dado.get("so_lugar") is True:
            return out
        _sair_gasta("google_transito")
        corpo = {"origin": _ponto(*c), "destination": _ponto(out["lat"], out["lon"]), "travelMode": "DRIVE", "routingPreference": "TRAFFIC_AWARE"}
        em = _sair_quando(dado)
        if em:
            corpo["departureTime"] = datetime.fromtimestamp(em, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        j = _routes_post(ROTAS_ROTA, corpo, map_mod.google_chave(), "routes.duration,routes.staticDuration,routes.distanceMeters")
    except settings.ErroBusca as e:
        raise schema.ErroFerramenta("O Google recusou o Routes. No EconomIA, abra o Google Places e veja como ativar a Routes API." if str(e) == ROTAS_RECUSA
                             else "O Google não respondeu. Tente de novo.") from e
    except OSError as e:
        raise schema.ErroFerramenta("Sem conexão com o Google. Tente de novo.") from e
    r = next(iter((j or {}).get("routes") or []), None)
    if not r:
        raise schema.ErroFerramenta("O Google não achou um caminho de carro até este lugar.")
    return dict(out, minutos=_minutos(_segundos(r.get("duration"))), sem_transito=_minutos(_segundos(r.get("staticDuration"))),
                km=round(int(r.get("distanceMeters") or 0) / 1000, 1))


def _testar_rotas(c, loja, chave):
    """No Salvar e testar do Google Places, um pedido ao Routes, da casa à farmácia achada. Só diz algo quando o
    Routes respondeu ou recusou (sem conexão ou outro erro: nada, como antes)."""
    if not isinstance(loja.get("lat"), (int, float)) or not isinstance(loja.get("lon"), (int, float)):
        return ""
    _ROTAS["recusou"] = 0.0
    corpo = {"origins": [{"waypoint": _ponto(*c)}], "destinations": [{"waypoint": _ponto(loja["lat"], loja["lon"])}], "travelMode": "DRIVE"}
    try:
        els = _routes_post(ROTAS_MATRIZ, corpo, chave, "originIndex,destinationIndex,distanceMeters,duration,condition")
    except settings.ErroBusca as e:
        return " O Routes recusou: ative também a Routes API e inclua na restrição da chave, para os km de carro." if str(e) == ROTAS_RECUSA else ""
    e = els[0] if isinstance(els, list) and els and isinstance(els[0], dict) else {}
    if e.get("condition") != "ROUTE_EXISTS":
        return ""
    _ROTAS["erro"] = None
    return f" De carro até ela, pelo Routes: {names._km_txt(round(int(e.get('distanceMeters') or 0) / 1000, 1))} km, {names._min_txt(max(1, round(_segundos(e.get('duration')) / 60)))}."


def testar_tomtom():
    try:
        return tomtom.test_key(map_mod.casa())
    except Exception as e:  # noqa: BLE001 (sem a zona Casa)
        return {"ok": False, "msg": settings.com_motivo("Falta dizer onde fica a casa: sem isso, o EconomIA não testa a chave.", f"TomTom: {type(e).__name__}")}


def testar_google():
    g = map_mod.google_chave()
    if not g:
        return {"ok": False, "msg": "Falta a chave do Google."}
    try:
        lat, lon = map_mod.casa()
        r = map_mod.google_lojas(lat, lon, 1000, ["farmacias"], g)
    except settings.ErroBusca as e:
        return {"ok": False, "msg": str(e)}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "msg": settings.com_motivo(settings.SEM_TESTAR, f"Google Places: {e}")}
    c = quotas.cota_ler("google")
    if not r:
        return dict({"ok": True, "msg": "O Google aceitou a chave, mas não achou farmácias a 1 km da sua casa."}, **({"cota": c} if c else {}))
    r.sort(key=lambda x: x["distancia_km"])
    msg = f"Pronta: {len(r)} farmácias a até 1 km, a mais perto é {r[0]['nome']} ({str(r[0]['distancia_km']).replace('.', ',')} km)." + _testar_rotas((lat, lon), r[0], g)
    c = quotas.cota_ler("google")
    return dict({"ok": True, "msg": msg}, **({"cota": c} if c else {}))

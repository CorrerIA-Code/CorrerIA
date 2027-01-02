"""Os mercados da região que entregam."""
import os
import re
from datetime import datetime, timedelta, timezone

from ai import search_prompts
from data import files as data_files
from helpers import dates, text_economia as text
from integrations import postal_code, web
import settings
from stores import direct as stores_direct, known_stores, map as map_mod, names

# Mercados da região que entregam: os do mapa entre o raio da casa e o raio de entrega (na aba Online de Mais › Lojas). O site de cada um
# diz se entrega no CEP (a consulta de entrega da VTEX); sem resposta, a loja aparece em Online sem preço, com o porquê, e a pessoa confirma
# (online.entrega_sim, pelo nome). Os que entregam, pelo site ou confirmados, entram na busca.
DELIVERY_KM, DELIVERY_MAX = (10, 15, 20, 30, 50), 200  # as prontas da tela; pelo Outro, qualquer uma até a maior
REGION_FILE = os.path.join(settings.DATA, "mercados_regiao.json")
SITES_A_TURN = 15  # os sites consultados numa busca; os outros vão na seguinte


def delivery_km(cfg):
    """O raio de entrega escolhido; sem escolha (ou menor que o da casa), 15 km ou o primeiro maior que o da casa."""
    try:
        radius = float(cfg.get("raio_km") or 2)
    except (TypeError, ValueError):
        radius = 2.0
    ok = [k for k in DELIVERY_KM if k > radius]
    v = (cfg.get("online") or {}).get("entrega_km")
    if isinstance(v, (int, float)) and not isinstance(v, bool) and radius < v <= DELIVERY_MAX:
        return v
    return 15 if 15 in ok else (ok[0] if ok else None)


def region_enabled(cfg):
    return search_prompts.delivery_enabled(cfg) and "online" in (cfg.get("categorias") or list(settings.CATEGORIES)) and bool(delivery_km(cfg))


def testa_entrega(site, cep):
    """Se o mercado entrega no CEP, pelo site: {atende: True | False | None, passos: [...]} (None: o site não diz)."""
    if not site:
        return {"atende": None, "passos": ["✗ Sem site no mapa: não dá para saber se entrega no seu CEP.", "Confirme se entrega."]}
    o = stores_direct.source_of(site)
    t = stores_direct.testa_site(o, cep)
    if t.get("erro"):
        return {"atende": None, "passos": [f"✗ O site {names.host_of(o)} {t['erro']}.", "Confirme se entrega."]}
    if not t.get("permite"):
        return {"atende": None, "passos": [f"✗ O site {names.host_of(o)} não deixa programas consultarem a entrega.", "Confirme se entrega."]}
    if not t.get("vtex"):
        return {"atende": None, "passos": [f"✗ O site {names.host_of(o)} não tem a consulta de entrega por CEP.", "Confirme se entrega."]}
    try:
        d = web.http_json(o + "/api/checkout/pub/regions?country=BRA&postalCode=" + re.sub(r"\D", "", str(cep or "")), timeout=15)
    except Exception as e:  # noqa: BLE001
        return {"atende": None, "passos": [settings.with_reason(f"✗ A consulta de entrega de {names.host_of(o)} não respondeu.", e), "Confirme se entrega."]}
    answers_call = bool(isinstance(d, list) and d and (d[0] or {}).get("sellers"))
    cep_txt = re.sub(r"\D", "", str(cep or ""))
    cep_txt = f"{cep_txt[:5]}-{cep_txt[5:]}" if len(cep_txt) == 8 else cep_txt
    return {"atende": answers_call, "passos": [f"✓ O site {names.host_of(o)} tem a consulta de entrega por CEP.",
                                         f"✓ Entrega no CEP {cep_txt}." if answers_call else f"✗ Não entrega no CEP {cep_txt}."]}


def region_groceries(cfg, force=False):
    """Os mercados do mapa entre o raio da casa e o de entrega, um por rede (a filial mais perto), com a entrega conferida
    pelo site. Guardado por 7 dias (e de novo quando muda a casa, o raio ou o CEP)."""
    if not region_enabled(cfg):
        return []
    try:
        lat, lon = map_mod.home(cfg)
    except Exception as e:  # noqa: BLE001
        settings.log(f"mercados da região: sem a localização da Casa ({e})")
        return []
    km = delivery_km(cfg)
    radius = float(cfg.get("raio_km") or 2)
    key = f"r1,{lat:.4f},{lon:.4f},{radius:g},{km},{re.sub(r'[^0-9]', '', str(cfg.get('cep') or ''))}"
    memo = data_files.read_json(REGION_FILE, {}) or {}
    week = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
    fresh = not force and memo.get("chave") == key and memo.get("em", "") >= week
    if fresh and memo.get("faltam"):  # numa cidade grande, o resto dos sites
        return _asks_delivery(cfg, key, km, memo.get("lojas") or [], memo["em"])
    if fresh:
        return memo.get("lojas") or []
    every_one, answered = [], False
    # primeiro os que têm marca ou site no mapa (leve, mesmo com a distância grande); depois todos os supermercados e atacados
    market = 'nwr["shop"~"^(supermarket|wholesale)$"]'
    for kinds in ([f'{market}["brand"]', f'{market}["website"]', f'{market}["contact:website"]'], [market]):
        try:
            every_one += map_mod.osm_stores(lat, lon, int(km * 1000), ["mercados"], kinds=kinds)
            answered = True
        except Exception as e:  # noqa: BLE001
            settings.log(f"mercados da região: OpenStreetMap sem resposta ({e})")
    g = map_mod.google_key()
    if g:  # o Nearby traz só os 20 mais perto (todos no raio da casa): aqui, os mais procurados até a distância
        try:
            every_one += map_mod.google_markets(lat, lon, int(km * 1000), g)
            answered = True
        except Exception as e:  # noqa: BLE001
            settings.log(f"mercados da região: {e}")
    if not answered:  # o mapa não respondeu: fica o que já se sabia
        return memo.get("lojas") or []
    try:
        city, _ = postal_code.cep_city(cfg.get("cep"), data_files.read_json(settings.FLYERS, {}) or {})
    except Exception:  # noqa: BLE001
        city = ""
    near = search_prompts.nearby_stores_cat(cfg)  # a rede que tem loja no raio já é buscada como loja do bairro
    out = []
    for l in sorted(every_one, key=lambda x: x["distancia_km"]):
        if not radius < l["distancia_km"] <= km or any(names.same_store(x["nome"], l["nome"]) for x in out) or search_prompts.store_category(l["nome"], near) != "online":
            continue
        site = l.get("site") if names.site_store(l.get("site")) else stores_direct.network_site(l["nome"], city or "")
        out.append({"nome": names.pretty_name(l["nome"]) if l["nome"] == l["nome"].upper() else l["nome"], "distancia_km": round(l["distancia_km"], 1),
                    "endereco": l.get("endereco"), "site": site, "lat": l.get("lat"), "lon": l.get("lon")})
    return _asks_delivery(cfg, key, km, out, dates.now())


def _asks_delivery(cfg, key, km, out, read_at):
    """Pergunta ao site de cada um se entrega no CEP, SITES_A_TURN por busca, os mais perto primeiro, e guarda. Quem ainda não foi perguntado aparece com o porquê."""
    asked = waiting = 0
    for l in out:
        if l.get("entrega") and not l["entrega"].get("espera"):
            continue
        if l["site"] and asked >= SITES_A_TURN:
            waiting += 1
            l["entrega"] = {"atende": None, "espera": True, "passos": ["✗ O site vai ser consultado na próxima busca.", "Confirme se entrega."], "em": dates.now()}
            continue
        asked += bool(l["site"])
        l["entrega"] = dict(testa_entrega(l["site"], cfg.get("cep")), em=dates.now())
    data_files.write_json(REGION_FILE, {"chave": key, "em": read_at, "km": km, "lojas": out, **({"faltam": waiting} if waiting else {})})
    settings.log(f"mercados da região até {km} km: " + (", ".join(f"{l['nome']} ({'entrega' if l['entrega']['atende'] else 'não entrega' if l['entrega']['atende'] is False else 'sem resposta'})" for l in out) or "nenhum"))
    return out


def stored_region(cfg):
    """Os mercados da região da última leitura (sem ir ao mapa), se ainda valem para a casa e o raio de agora."""
    if not region_enabled(cfg):
        return []
    memo = data_files.read_json(REGION_FILE, {}) or {}
    return [l for l in memo.get("lojas") or [] if isinstance(l, dict) and l.get("nome")] if memo.get("km") == delivery_km(cfg) else []


def delivery_confirmed(cfg, name):
    return any(names.same_store(n, name) for n in (cfg.get("online") or {}).get("entrega_sim") or [])


def apply_region(categories, cfg):
    """Os mercados da região em Online (regional), com a distância, o endereço e a entrega; os que já vieram da busca
    ganham a distância e a entrega."""
    region = stored_region(cfg)
    if not region:
        return
    on = next((c for c in categories if c.get("id") == "online"), None)
    if on is None:
        on = {"id": "online", "nome": settings.CATEGORIES["online"]["nome"], "singular": settings.CATEGORIES["online"]["singular"],
              "redes": [], "lojas": [], "cupons": [], "ofertas": [], "contas": []}
        categories.append(on)
    name_list = {r["id"]: r["nome"] for r in on.get("redes") or [] if isinstance(r, dict) and r.get("id")}
    house = known_stores.KnownStores(cfg, "online", on.get("redes") or [])
    for m in region:
        rid = next((k for k, n in name_list.items() if names.same_store(n, m["nome"])), None)
        if rid is None:
            rid, _ = house.find(stores_direct.direct_name(m["nome"]))
            name_list[rid] = m["nome"]
            on.setdefault("redes", []).append({"id": rid, "nome": m["nome"], "curto": m["nome"][:16]})
        l = next((x for x in on.get("lojas") or [] if x.get("rede") == rid), None)
        if l is None:
            l = {"rede": rid, "horario": "", "fontes": ["Mapa"]}
            on.setdefault("lojas", []).append(l)
        l.update({"regional": True, "distancia_km": m["distancia_km"], "endereco": l.get("endereco") or m.get("endereco"),
                  "entrega": m.get("entrega") or {"atende": None, "passos": []}})
        if m.get("site") and not text.url_ok(l.get("site")):
            l["site"] = m["site"]
        l.update({k: m[k] for k in ("lat", "lon") if m.get(k) is not None})
        if delivery_confirmed(cfg, m["nome"]):
            l["entrega"] = dict(l["entrega"], confirmada=True)

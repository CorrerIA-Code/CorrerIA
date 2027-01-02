"""O botão Encontrar lojas."""
import contextlib
import os
import threading
from datetime import datetime, timedelta, timezone

from data import config, files as data_files
from helpers import dates, money, text_economia as text
from integrations import google_quota, postal_code
from search import merge
import settings
from shared import home_country
from stores import direct as stores_direct, known_stores, map as map_mod, names, price_test, region, store_contact


MAP_IN_PROMPT = 25


def map_txt(cfg, cat_id):
    stores = (cfg.get("_mapa") or {}).get(cat_id) or []
    if not stores:
        return ""
    items = [f"{l['nome']}" + (f" ({l['endereco']})" if l.get("endereco") else "") + f", {str(l['distancia_km']).replace('.', ',')} km" for l in stores[:MAP_IN_PROMPT]]
    count = f"as {MAP_IN_PROMPT} mais perto, de {len(stores)}" if len(stores) > MAP_IN_PROMPT else "são estas que existem perto da casa"
    return (f"Lojas do raio, pelo mapa ({count}, com a distância certa): " + "; ".join(items) + ". "
            "Procure o preço dos itens da lista nessas lojas e use esses nomes. Em \"lojas\", não repita as do mapa: traga só outras do raio que achar.")


def apply_map(categories, map_data, cfg, mark_new=False):
    """Endereço e distância de verdade nas lojas (filial mais perto) e as lojas do mapa que a busca não trouxe."""
    for cid in map_data:
        if map_data[cid] and cid in settings.CATEGORIES and not any(c.get("id") == cid for c in categories):
            categories.append({"id": cid, "nome": settings.CATEGORIES[cid]["nome"], "singular": settings.CATEGORIES[cid]["singular"],
                               "redes": [], "lojas": [], "cupons": [], "ofertas": [], "contas": []})
    for cat in categories:
        stores_m = map_data.get(cat.get("id")) or []
        for r in cat.get("redes") or []:  # "DROGARIA DROGÃO EXEMPLÓPOLIS", registrada antes assim, vira "Drogaria Drogão Exemplópolis"
            if r.get("nome") and r["nome"] == r["nome"].upper():
                r["nome"] = names.pretty_name(r["nome"])
                r["curto"] = r["nome"][:16]
        name_list = names.names_by_id(cat)
        if cat.get("lojas"):  # registradas antes pelo mapa, mas de outra categoria (pet shop nas farmácias): saem
            cat["lojas"] = [l for l in cat["lojas"] if not (set(l.get("fontes") or []) <= {"Mapa"}
                                                            and not names.of_category(cat.get("id"), name_list.get(l.get("rede"), "")))]
        if not stores_m:
            continue
        used, house = set(), known_stores.KnownStores(cfg, cat["id"], cat.get("redes") or [])
        for l in cat.get("lojas") or []:
            m = next((x for x in stores_m if names.same_store(x["nome"], name_list.get(l["rede"], ""))
                      or names.same_place(x, l, x["nome"], name_list.get(l["rede"], ""))), None)
            if m:
                used.add(m["nome"])
                if m.get("fonte") == "Google" and not names.same_store(m["nome"], name_list.get(l["rede"], "")):  # nome com erro de digitação no mapa
                    for r in cat.get("redes") or []:
                        if r.get("id") == l["rede"]:
                            r["nome"], r["curto"] = m["nome"], m["nome"][:16]
                    name_list[l["rede"]] = m["nome"]
                l["distancia_km"], l["endereco"] = m["distancia_km"], m.get("endereco") or l.get("endereco")
                l["fontes"] = sorted(set(l.get("fontes") or []) | {"Mapa"})
                l.update({k: m[k] for k in ("lat", "lon", "place_id", "social") if m.get(k)})
                l.update({k: m.get(k) for k in store_contact.FIELDS if m.get(k) or l.get(k)})
                if not names.site_store(l.get("site")) and l.get("site"):
                    l["social"] = l.get("social") or names.social_store(l["site"])
                    l.pop("site", None)
                if m.get("site") and not text.url_ok(l.get("site")):
                    l["site"] = m["site"]
        for m in stores_m:
            if m["nome"] in used or any(names.same_store(m["nome"], n) for n in name_list.values()):
                continue
            rid, _ = house.find(stores_direct.direct_name(m["nome"]))
            if rid in name_list:
                continue
            name_list[rid] = m["nome"]
            cat.setdefault("redes", []).append({"id": rid, "nome": m["nome"], "curto": m["nome"][:16]})
            new_one = {"rede": rid, "distancia_km": m["distancia_km"], "horario": "", "endereco": m.get("endereco"), "fontes": ["Mapa"]}
            new_one.update({k: m[k] for k in ("lat", "lon", "place_id", "site", "social", *store_contact.FIELDS) if m.get(k)})
            if mark_new:
                new_one["nova"] = True  # registrada pelo Encontrar lojas: os preços vêm na próxima busca
            cat.setdefault("lojas", []).append(new_one)
        # a mesma loja registrada duas vezes (nome com erro de digitação ou com " - Exemplópolis"): fica a que tem mais fontes
        they_stay = []
        for l in sorted(cat.get("lojas") or [], key=lambda x: (set(x.get("fontes") or []) <= {"Mapa"}, x.get("distancia_km") or 99)):
            dup = next((f for f in they_stay if names.same_store(name_list.get(f["rede"], ""), name_list.get(l["rede"], "")) and f["rede"] != l["rede"]
                        and set(l.get("fontes") or []) <= {"Mapa"}
                        or names.same_place(f, l, name_list.get(f["rede"], ""), name_list.get(l["rede"], ""))), None)
            if dup is None:
                they_stay.append(l)
            elif not dup.get("site") and l.get("site"):
                dup["site"] = l["site"]
        cat["lojas"] = sorted(they_stay, key=lambda l: l["distancia_km"] if l.get("distancia_km") is not None else 99)


def refresh_map_stores(datum):
    """O botão Encontrar lojas: lê o mapa agora e registra as lojas do raio, sem buscar preços."""
    cfg = config.load_config()
    with contextlib.suppress(TypeError, ValueError):
        if datum.get("raio_km"):
            cfg = dict(cfg, raio_km=float(datum["raio_km"]))
    cats = [c for c in (datum.get("categorias") or cfg.get("categorias") or list(settings.CATEGORIES)) if c in names.OSM_KINDS]
    if not cats:
        return {"ok": False, "msg": "Marque farmácias, mercados ou pet shops."}
    try:
        map_mod.home(cfg)
    except Exception:  # noqa: BLE001
        return {"ok": False, "msg": "Não achei a localização da Casa no Home Assistant. Confira em Configurações › Sistema › Geral."}
    start = dates.now()
    map_data = map_mod.map_stores(cfg, cats, force=True)
    sources = map_mod.answered(map_mod.MAP_STORES, start)
    if not sources:
        return {"ok": False, "msg": "O mapa não respondeu agora. " + ("As lojas que você já tem continuam. " if any(map_data.values()) else "") + "Tente de novo em alguns minutos."}
    area = []
    try:
        area = region.region_groceries(cfg, force=True)
    except Exception as e:  # noqa: BLE001
        settings.log(f"mercados da região: {e}")
    if not any(map_data.values()):
        return {"ok": False, "msg": "O mapa não tem lojas nessa distância. Aumente a distância e tente de novo."}
    merge.blend_result([], cfg, map_data=map_data, new_stores=True)
    try:
        locate_unlocated(cfg)
    except Exception as e:  # noqa: BLE001
        settings.log(f"lojas sem localização: {e}")
    if not price_test.PROBE["rodando"]:
        threading.Thread(target=price_test.probe_stores, args=(cfg,), daemon=True).start()
    parts = [f"{len(v)} {settings.CATEGORIES[c]['nome'].lower()}" for c, v in map_data.items() if v]
    txt = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " e " + parts[-1]
    msg = f"Achei {txt} até {names._km_txt(money.home_radius(cfg))} km ({' e '.join(sources)})."
    if "OpenStreetMap" not in sources:
        msg += " O OpenStreetMap não respondeu: as lojas que só ele mostra continuam como estavam."
    if map_mod.google_key() and google_quota.stopped("lojas"):
        msg += " " + google_quota.stopped("lojas")
    if region.region_enabled(cfg) and not map_mod.answered(region.REGION_FILE, start):
        msg += " O mapa não respondeu sobre os mercados que entregam: continuam os de antes."
    elif region.region_enabled(cfg):  # E os mercados da região que entregam, até a distância de entrega
        yes = sum(1 for l in area if (l.get("entrega") or {}).get("atende"))
        msg += (f" Mercados que entregam, até {names._km_txt(region.delivery_km(cfg))} km: {len(area)}" + (f", {yes} confirmado{'s' if yes != 1 else ''} pelo site" if yes else "")
                + " (veja em Online)." if area else f" Nenhum mercado com site até {names._km_txt(region.delivery_km(cfg))} km.")
    return {"ok": True, "msg": msg, "lojas": {c: len(v) for c, v in map_data.items()}, "teste": True}


def refresh_region(datum):
    """Mais › Lojas, aba Online: ligar os mercados que entregam ou mudar a distância lê os mercados da região agora."""
    cfg = config.load_config()
    on = dict(cfg.get("online") or {})
    if datum.get("entrega_km") is not None:  # o entrega_km confere o número
        on["entrega_km"] = datum["entrega_km"]
    if isinstance(datum.get("mercados_entrega"), bool):
        on["mercados_entrega"] = datum["mercados_entrega"]
    cfg = dict(cfg, online=on)
    if not region.region_enabled(cfg):
        return {"ok": True, "msg": ""}
    try:
        map_mod.home(cfg)
    except Exception:  # noqa: BLE001
        return {"ok": False, "msg": "Não achei a localização da Casa no Home Assistant. Confira em Configurações › Sistema › Geral."}
    start = dates.now()
    stores = region.region_groceries(cfg, force=True)
    if not map_mod.answered(region.REGION_FILE, start):
        return {"ok": False, "msg": "O mapa não respondeu agora. " + ("Os mercados de antes continuam. " if stores else "") + "Tente de novo em alguns minutos."}
    merge.blend_result([], cfg)
    km = names._km_txt(region.delivery_km(cfg))
    if not stores:
        return {"ok": True, "msg": f"Nenhum mercado com site entre {names._km_txt(money.home_radius(cfg))} e {km} km."}
    yes = sum(1 for l in stores if (l.get("entrega") or {}).get("atende"))
    no = sum(1 for l in stores if (l.get("entrega") or {}).get("atende") is False)
    parts = [f"{yes} entrega{'m' if yes != 1 else ''} no seu CEP"] if yes else []
    if no:
        parts.append(f"{no} não")
    if len(stores) - yes - no:
        parts.append(f"{len(stores) - yes - no} sem resposta (confirme em Online)")
    return {"ok": True, "msg": f"{len(stores)} mercado{'s' if len(stores) != 1 else ''} até {km} km: " + ", ".join(parts) + "."}


def _region_logo():
    try:
        refresh_region({})
    except Exception as e:  # noqa: BLE001
        settings.log(f"mercados da região: {e}")


PLACES = os.path.join(settings.DATA, "locais.json")


def locate_unlocated(cfg, maximum=10):
    """Loja física sem localização (cadastrada à mão, ou que veio de um site): o Google diz onde fica a filial mais perto
    (nome parecido, até 20 km). Achada, ganha endereço e distância; senão continua sem localização, e conta como online.
    A resposta fica guardada por 30 dias, também o "não achei"."""
    key = map_mod.google_key()
    if not key:
        return 0
    try:
        lat, lon = map_mod.home(cfg)
    except Exception:  # noqa: BLE001
        return 0
    cache = data_files.read_json(PLACES, {}) or {}
    month = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(timespec="seconds")
    city = postal_code.home_city(cfg)
    found, queries = 0, 0
    with merge._blend_lock:
        of = data_files.read_json(settings.OFFERS, {}) or {}
        for c in of.get("categorias") or []:
            if not isinstance(c, dict) or c.get("id") not in ("mercados", "farmacias", "petshops"):
                continue
            name_list = names.names_by_id(c)
            for l in c.get("lojas") or []:
                if not isinstance(l, dict) or l.get("distancia_km") is not None or l.get("lat") is not None or l.get("place_id") or not name_list.get(l.get("rede")):
                    continue
                name = name_list[l["rede"]]
                g = cache.get(text.norm(name))
                if not g or g.get("em", "") < month:
                    if queries >= maximum:
                        continue
                    queries += 1
                    g = {"em": dates.now()}
                    try:
                        body = {"textQuery": f"{name} {city}".strip(), "maxResultCount": 5, "languageCode": "pt-BR", "regionCode": home_country.code(),
                                 "locationBias": {"circle": {"center": {"latitude": lat, "longitude": lon}, "radius": 20000.0}}}
                        d = map_mod.google_post(map_mod.GOOGLE_TEXT, body, key, "places.id,places.displayName,places.shortFormattedAddress,places.location,places.businessStatus")
                    except Exception as e:  # noqa: BLE001
                        settings.log(f"onde fica {name}: {e}")
                        continue
                    best = None
                    for pl in d.get("places") or []:
                        loc = pl.get("location") or {}
                        if loc.get("latitude") is None or pl.get("businessStatus") == "CLOSED_PERMANENTLY" \
                                or not names.same_store(name, (pl.get("displayName") or {}).get("text") or ""):
                            continue
                        km = names.km_between(lat, lon, loc["latitude"], loc["longitude"])
                        if km <= 20 and (not best or km < best["distancia_km"]):
                            best = {"distancia_km": km, "lat": round(float(loc["latitude"]), 6), "lon": round(float(loc["longitude"]), 6),
                                      "endereco": text.clipped_text(pl.get("shortFormattedAddress"), 90), "place_id": text.clipped_text(pl.get("id"), 200)}
                    g.update(best or {"nada": True})
                    cache[text.norm(name)] = g
                if g.get("nada") or g.get("lat") is None:
                    continue
                l.update({k: g[k] for k in ("distancia_km", "lat", "lon", "endereco", "place_id") if g.get(k) is not None})
                l["fontes"] = sorted(set(l.get("fontes") or []) | {"Mapa"})
                found += 1
        if found:
            data_files.write_json(settings.OFFERS, of)
    data_files.write_json(PLACES, cache)
    if queries or found:
        settings.log(f"lojas sem localização: {found} achada(s) no Google, {queries} consulta(s)")
    return found

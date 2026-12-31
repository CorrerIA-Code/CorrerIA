"""As lojas do raio, pelo mapa e pelo Google."""
import json
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone

from data import files as data_files
from helpers import dates, text_economia as text
from integrations import google_quota, home_assistant, keys, overpass, web
from services import official_tables
import settings
from shared import api_versions, home_country, key_domains
from stores import direct as stores_direct, names, store_list, turns

# As lojas do raio pelo mapa: a casa do Home Assistant + OpenStreetMap (e Google Places, com chave). A IA não tem mapa: ela acha as lojas
# que aparecem na busca e estima a distância. O mapa diz quais existem no raio, com endereço e distância de verdade (para rede, a filial
# mais perto), e a IA só procura os preços.
MAP_STORES = os.path.join(settings.DATA, "lojas_mapa.json")
GOOGLE_PLACES = os.environ.get("OFERTAS_GOOGLE_PLACES", "https://places.googleapis.com/{v}/places:searchNearby")  # a versão vem da tabela (shared/api_versions.py)
GOOGLE_TEXT = os.environ.get("OFERTAS_GOOGLE_TEXTO", "https://places.googleapis.com/{v}/places:searchText")
TEST_HOME = os.environ.get("OFERTAS_CASA")  # só para testes: "lat,lon" no lugar da zona Casa do HA
MARKET_SEARCHES = ("supermercado", "atacarejo")
GOOGLE_KINDS = {"farmacias": ["pharmacy", "drugstore"], "mercados": ["supermarket", "grocery_store"], "petshops": ["pet_store"]}


def home(cfg=None):
    """(lat, lon) da zona Casa do Home Assistant."""
    if TEST_HOME:
        a, b = TEST_HOME.split(",")
        return float(a), float(b)
    z = home_assistant.ha_api("GET", "/states/zone.home") or {}
    at = z.get("attributes") or {}
    return float(at["latitude"]), float(at["longitude"])


def google_key():
    return str((keys.secret_keys().get("google") or {}).get("key") or "").strip() or None


def osm_stores(lat, lon, radius_m, cats, kinds=None):
    """As lojas do OpenStreetMap no raio; tipos: os filtros do Overpass no lugar dos de OSM_KINDS (os mercados da região)."""
    circle = overpass.around(lat, lon, radius_m)
    parts = "".join(f"{t}{circle};" for t in (kinds or [t for c in cats for t in names.OSM_KINDS.get(c, [])]))
    out = []
    for e in overpass.ask(f"[out:json][timeout:25];({parts});out center tags;"):
        t = e.get("tags") or {}
        name = text.clipped_text(t.get("name") or t.get("brand"), 60)
        la, lo = e.get("lat") or (e.get("center") or {}).get("lat"), e.get("lon") or (e.get("center") or {}).get("lon")
        if not name or la is None or lo is None:
            continue
        cat = ("farmacias" if t.get("amenity") == "pharmacy" or t.get("shop") == "chemist"
               else "petshops" if t.get("shop") in ("pet", "agrarian") else "mercados")
        km = names.km_between(lat, lon, float(la), float(lo))
        if km * 1000 > radius_m or not names.of_category(cat, name):
            continue
        street = ", ".join(x for x in [t.get("addr:street"), t.get("addr:housenumber")] if x)
        neighborhood = t.get("addr:suburb") or t.get("addr:neighbourhood")
        out.append({"nome": name, "categoria": cat, "endereco": ", ".join(x for x in [street, neighborhood] if x) or None,
                    "distancia_km": km, "fonte": "OpenStreetMap",
                    "lat": round(float(la), 6), "lon": round(float(lo), 6),
                    "site": next((u for u in (t.get("website"), t.get("contact:website"), t.get("brand:website")) if names.site_store(u)), None),
                    "social": next((u for u in (t.get("website"), t.get("contact:website"), t.get("contact:instagram")) if names.social_store(u)), None)})
    return out


GOOGLE_MUTED = "O Google não respondeu. Tente de novo."


def google_stores(lat, lon, radius_m, cats, key):
    out = []
    for cat in cats:
        body = {"includedTypes": GOOGLE_KINDS.get(cat, []), "maxResultCount": official_tables.google_fits("lojas_perto"), "rankPreference": "DISTANCE", "languageCode": "pt-BR",
                 "locationRestriction": {"circle": {"center": {"latitude": lat, "longitude": lon}, "radius": float(radius_m)}}}
        if not body["includedTypes"]:
            continue
        req = urllib.request.Request(api_versions.address("google_places", GOOGLE_PLACES), data=json.dumps(body).encode(), method="POST", headers={
            "Content-Type": "application/json", "X-Goog-Api-Key": key,
            "X-Goog-FieldMask": "places.id,places.displayName,places.shortFormattedAddress,places.formattedAddress,places.location,places.businessStatus,places.websiteUri,places.primaryType"})
        google_quota.check("lojas")
        try:
            with key_domains.open_with_key("google", req, timeout=25) as r:
                d = json.loads(web._read_it(r, 4_000_000).decode("utf-8") or "{}")
            google_quota.count("lojas")
        except urllib.error.HTTPError as e:
            try:
                msg = (json.loads(web._read_it(e, 100_000).decode("utf-8") or "{}").get("error") or {}).get("message")
            except (ValueError, OSError):
                msg = None
            raise settings.SearchError(settings.with_reason(GOOGLE_MUTED if e.code >= 500 else "O Google recusou a chave. Confira em Mais › Configurações › Integrações › Mais fontes de preço.",
                                       f"{e.code}: {msg or ''}")) from e
        for pl in d.get("places") or []:
            if pl.get("businessStatus") == "CLOSED_PERMANENTLY":
                continue
            name = names.pretty_name((pl.get("displayName") or {}).get("text"))
            loc = pl.get("location") or {}
            if not name or loc.get("latitude") is None or not names.of_category(cat, name, pl.get("primaryType")):
                continue
            out.append({"nome": name, "categoria": cat, "endereco": text.clipped_text(pl.get("shortFormattedAddress") or pl.get("formattedAddress"), 90),
                        "distancia_km": names.km_between(lat, lon, loc["latitude"], loc["longitude"]), "fonte": "Google",
                        "lat": round(float(loc["latitude"]), 6), "lon": round(float(loc["longitude"]), 6), "place_id": text.clipped_text(pl.get("id"), 200),
                        "site": names.site_store(pl.get("websiteUri")), "social": names.social_store(pl.get("websiteUri"))})
    return out


GOOGLE_SEARCH = {"farmacias": ["farmácia", "drogaria"], "mercados": ["supermercado", "mercado", "atacadista"], "petshops": ["pet shop", "agropecuária"]}
AGRO = re.compile(r"\bagro|\bra[cç](?:ao|ão|oes|ões)\b", re.I)
# atacarejo (Fort, Atacadão, Assaí, Komprão) às vezes é só "wholesaler"/"warehouse_store" no Google, sem "supermarket"
CASH_AND_CARRY = re.compile(r"\batacad\w*|\batacarejo")  # e os que o nome não diz, da tabela das lojas
WHOLESALE_EXCLUDED = re.compile(r"\b(materia\w*|constru\w*|tintas?|embalage\w*|pisos?|ferrage\w*|roupas?|confec\w*|moda|calcados?|autope\w*|pecas|eletro\w*|"
                          r"moveis|papelaria|bebidas|aviamentos|tecidos|brinquedos|cosmeticos|utilidades)\b")
WHOLESALE_KINDS = {"wholesaler", "warehouse_store", "food_store", "discount_store"}


def google_post(url, body, key, fields, timeout=25):
    google_quota.check(google_quota.kind_of(fields))
    req = urllib.request.Request(api_versions.address("google_places", url), data=json.dumps(body).encode(), method="POST", headers={
        "Content-Type": "application/json", "X-Goog-Api-Key": key, "X-Goog-FieldMask": fields})
    try:
        with key_domains.open_with_key("google", req, timeout=timeout) as r:
            d = json.loads(web._read_it(r, 4_000_000).decode("utf-8") or "{}")
        google_quota.count(google_quota.kind_of(fields))
        return d
    except urllib.error.HTTPError as e:
        try:
            msg = (json.loads(web._read_it(e, 100_000).decode("utf-8") or "{}").get("error") or {}).get("message")
        except (ValueError, OSError):
            msg = None
        raise settings.SearchError(settings.with_reason(GOOGLE_MUTED if e.code >= 500 else "O Google recusou o pedido. Veja o motivo no Registro do EconomIA.", f"{e.code}: {msg or ''}")) from e


PLACE_FIELDS = ("places.id,places.displayName,places.shortFormattedAddress,places.formattedAddress,places.location,"
                "places.businessStatus,places.websiteUri,places.types,places.primaryType")


def _place_row(pl, cat, lat, lon, radius_m):
    """A loja de um lugar do Google, ou None: sem nome, fechada, longe ou de outro tipo."""
    loc, types = pl.get("location") or {}, set(pl.get("types") or [])
    name = names.pretty_name((pl.get("displayName") or {}).get("text"))
    if not name or loc.get("latitude") is None or pl.get("businessStatus") == "CLOSED_PERMANENTLY":
        return None
    km, kinds = names.km_between(lat, lon, loc["latitude"], loc["longitude"]), set(GOOGLE_KINDS.get(cat, []))
    agro = cat == "petshops" and AGRO.search(text.norm(name))
    wholesale = cat == "mercados" and (CASH_AND_CARRY.search(text.norm(name)) or store_list.WHOLESALERS & set(text.norm(name).split())) and not WHOLESALE_EXCLUDED.search(text.norm(name)) and WHOLESALE_KINDS & types
    if km * 1000 > radius_m or (kinds and not kinds & types and not agro and not wholesale) or not names.of_category(cat, name, pl.get("primaryType")):
        return None
    return {"nome": name, "categoria": cat, "endereco": text.clipped_text(pl.get("shortFormattedAddress") or pl.get("formattedAddress"), 90),
            "distancia_km": km, "fonte": "Google", "lat": round(float(loc["latitude"]), 6), "lon": round(float(loc["longitude"]), 6),
            "place_id": text.clipped_text(pl.get("id"), 200), "site": names.site_store(pl.get("websiteUri")), "social": names.social_store(pl.get("websiteUri"))}


def google_markets(lat, lon, radius_m, key):
    """Os mercados mais procurados até a distância, sem ser só os mais perto: um pedido por palavra."""
    around = {"circle": {"center": {"latitude": lat, "longitude": lon}, "radius": float(min(radius_m, 50000))}}
    found = []
    for q in MARKET_SEARCHES:
        d = google_post(GOOGLE_TEXT, {"textQuery": q, "pageSize": official_tables.google_fits("lojas_texto"), "languageCode": "pt-BR", "regionCode": home_country.code(), "locationBias": around}, key, PLACE_FIELDS)
        found += [row for row in (_place_row(pl, "mercados", lat, lon, radius_m) for pl in d.get("places") or []) if row]
    return found


def google_scan(lat, lon, radius_m, cats, key):
    """Text Search por "farmácia", "supermercado"…: todas as páginas que o Google dá por palavra, dentro do quadrado da casa.
    O Nearby para na primeira; aqui a busca continua página a página enquanto vierem lojas dentro da distância."""
    import math
    dla = radius_m / 111_000.0
    dlo = radius_m / (111_000.0 * max(0.2, math.cos(math.radians(lat))))
    box = {"rectangle": {"low": {"latitude": lat - dla, "longitude": lon - dlo}, "high": {"latitude": lat + dla, "longitude": lon + dlo}}}
    fields = PLACE_FIELDS + ",nextPageToken"
    out = []
    for cat in cats:
        for q in GOOGLE_SEARCH.get(cat, []):
            body = {"textQuery": q, "pageSize": official_tables.google_fits("lojas_texto"), "languageCode": "pt-BR", "regionCode": home_country.code(), "locationRestriction": box, "rankPreference": "DISTANCE"}
            for _ in range(official_tables.google_fits("lojas_texto", "paginas")):
                d = google_post(GOOGLE_TEXT, body, key, fields)
                inside = 0
                for pl in d.get("places") or []:
                    row = _place_row(pl, cat, lat, lon, radius_m)
                    if row:
                        inside += 1
                        out.append(row)
                if not d.get("nextPageToken") or not inside:
                    break
                body = dict(body, pageToken=d["nextPageToken"])
    return out


def google_site(name, lat, lon, key):
    """O site de uma loja pelo Google (Text Search), para as que o mapa trouxe sem site: {site, place_id} ou {}."""
    body = {"textQuery": name, "maxResultCount": 3, "languageCode": "pt-BR",
             "locationBias": {"circle": {"center": {"latitude": lat, "longitude": lon}, "radius": 500.0}}}
    req = urllib.request.Request(api_versions.address("google_places", GOOGLE_TEXT), data=json.dumps(body).encode(), method="POST", headers={
        "Content-Type": "application/json", "X-Goog-Api-Key": key,
        "X-Goog-FieldMask": "places.id,places.displayName,places.location,places.websiteUri"})
    google_quota.check("lojas")
    with key_domains.open_with_key("google", req, timeout=20) as r:
        d = json.loads(web._read_it(r, 2_000_000).decode("utf-8") or "{}")
    google_quota.count("lojas")
    for pl in d.get("places") or []:
        loc = pl.get("location") or {}
        if loc.get("latitude") is None or not names.same_store(name, (pl.get("displayName") or {}).get("text") or ""):
            continue
        if names.km_between(lat, lon, loc["latitude"], loc["longitude"]) <= 0.4:
            return {"site": names.site_store(pl.get("websiteUri")), "social": names.social_store(pl.get("websiteUri")), "place_id": text.clipped_text(pl.get("id"), 200)}
    return {}


def answered(path, since):
    """Quem respondeu na última leitura guardada em path, se ela é de since para cá; [] quando o mapa ficou mudo e valem as lojas de antes."""
    memo = data_files.read_json(path, {}) or {}
    return (memo.get("fontes") or ["OpenStreetMap"]) if memo.get("em", "") >= since else []


def silent_notice(cfg, cats, stores):
    """[o aviso da busca] quando faz mais de uma semana que o mapa não responde: as lojas perto de casa são as de antes, ou faltam."""
    week = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
    if not any(c in names.OSM_KINDS for c in cats) or answered(MAP_STORES, week):
        return []
    try:
        home(cfg)
    except Exception:  # noqa: BLE001
        return []  # sem saber onde é a casa, ninguém perguntou ao mapa
    return ["O mapa não respondeu. As lojas perto de casa continuam as de antes." if any(stores.values()) else "O mapa não respondeu: faltam as lojas perto de casa. Busque de novo mais tarde."]


SITES_A_TURN = 30  # perguntas ao Google por leitura do mapa: cada uma gasta a chave da casa


def _ask_sites(stores, sites, month, key):
    """O site das lojas que o mapa trouxe sem ele (o OpenStreetMap quase nunca traz), pelo Google. A resposta vale 30 dias, e fica em sites. Devolve
    quantas lojas faltou perguntar: elas vão na frente na próxima leitura."""
    rows = [(f"{names.store_key(l['nome'])}@{l['lat']:.3f},{l['lon']:.3f}", l) for l in stores
            if not l.get("site") and l.get("lat") is not None and not stores_direct.network_site(l["nome"])]
    for old in set(sites) - {k for k, _ in rows}:
        if sites[old].get("em", "") < month:
            del sites[old]
    stale = turns.longest_waiting([row for row in rows if (sites.get(row[0]) or {}).get("em", "") < month], lambda row: (sites.get(row[0]) or {}).get("em"))
    asked = 0
    for k, l in stale[:SITES_A_TURN]:
        try:
            sites[k] = dict(google_site(l["nome"], l["lat"], l["lon"], key), em=dates.now())
        except Exception as e:  # noqa: BLE001
            settings.log(f"mapa: site de {l['nome']} no Google: {e}")
            break
        asked += 1
    for k, l in rows:
        l.update({f: v for f, v in (sites.get(k) or {}).items() if f in ("site", "social", "place_id") and v and not l.get(f)})
    return len(stale) - asked


def map_stores(cfg, cats, force=False):
    """{categoria: [lojas]} do raio, da mais perto para a mais longe, uma por rede (a filial mais perto). Guardado por 7 dias."""
    cats = [c for c in cats if c in names.OSM_KINDS]
    if not cats:
        return {}
    try:
        lat, lon = home(cfg)
    except Exception as e:  # noqa: BLE001
        settings.log(f"mapa: sem a localização da Casa no Home Assistant ({e})")
        return {}
    try:
        radius_m = int(float(cfg.get("raio_km") or 2) * 1000)
    except (TypeError, ValueError):
        radius_m = 2000
    g = google_key()
    key = f"v6,{lat:.4f},{lon:.4f},{radius_m},{','.join(sorted(cats))},{'g' if g else 'o'}"
    memo = data_files.read_json(MAP_STORES, {}) or {}
    week = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
    if not force and memo.get("chave") == key and memo.get("em", "") >= week:
        return memo.get("lojas") or {}
    every_one, sources = [], []
    try:
        every_one += osm_stores(lat, lon, radius_m, cats)
        sources.append("OpenStreetMap")
    except Exception as e:  # noqa: BLE001
        settings.log(f"mapa: OpenStreetMap sem resposta ({e})")
        if memo.get("chave") == key:  # as que só ele tem continuam como estavam
            every_one += [l for rows in (memo.get("lojas") or {}).values() for l in rows if l.get("fonte") == "OpenStreetMap"]
    if g:
        try:
            every_one += google_stores(lat, lon, radius_m, cats, g)
            sources.append("Google")
        except Exception as e:  # noqa: BLE001
            settings.log(f"mapa: {e}")
        try:
            every_one += google_scan(lat, lon, radius_m, cats, g)
            if "Google" not in sources:
                sources.append("Google")
        except Exception as e:  # noqa: BLE001
            settings.log(f"mapa: busca por texto no Google: {e}")
    if not sources:
        return memo.get("lojas") or {}
    stores = {}
    for l in sorted(every_one, key=lambda x: (x["fonte"] != "Google", x["distancia_km"])):
        item_list = stores.setdefault(l["categoria"], [])
        is_equal = next((x for x in item_list if names.same_store(x["nome"], l["nome"]) or names.same_place(x, l, x["nome"], l["nome"])), None)
        if is_equal is None:
            item_list.append(l)
        else:
            for k in ("site", "social"):
                if not is_equal.get(k) and l.get(k):
                    is_equal[k] = l[k]
        if is_equal is not None and l["distancia_km"] < is_equal["distancia_km"] - 0.05:  # a filial mais perto da mesma rede
            is_equal.update({k: l.get(k) for k in ("endereco", "distancia_km", "lat", "lon", "place_id")})
    for c in stores:
        stores[c].sort(key=lambda x: x["distancia_km"])
    month = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(timespec="seconds")
    sites = {k: v for k, v in (memo.get("sites") or {}).items() if isinstance(v, dict)}
    left = _ask_sites([l for rows in stores.values() for l in rows], sites, month, g) if g else 0
    data_files.write_json(MAP_STORES, {"chave": key, "em": dates.now(), "fontes": sources, "lojas": stores, "sites": sites, "sem_site": left})
    settings.log("mapa: " + ", ".join(f"{len(v)} {settings.CATEGORIES[c]['nome'].lower()}" for c, v in stores.items()) + f" no raio ({' e '.join(sources)})")
    return stores

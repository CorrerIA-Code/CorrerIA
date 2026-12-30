"""As lojas do raio, pelo mapa e pelo Google."""
import json
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone

from data import files as data_files
from helpers import dates, text_economia as text
from integrations import google_quota, home_assistant, keys, overpass, web
import settings
from stores import direct as stores_direct, names

# As lojas do raio pelo mapa: a casa do Home Assistant + OpenStreetMap (e Google Places, com chave). A IA não tem mapa: ela acha as lojas
# que aparecem na busca e estima a distância. O mapa diz quais existem no raio, com endereço e distância de verdade (para rede, a filial
# mais perto), e a IA só procura os preços.
LOJAS_MAPA = os.path.join(settings.DATA, "lojas_mapa.json")
GOOGLE_PLACES = os.environ.get("OFERTAS_GOOGLE_PLACES", "https://places.googleapis.com/v1/places:searchNearby")
GOOGLE_TEXTO = os.environ.get("OFERTAS_GOOGLE_TEXTO", "https://places.googleapis.com/v1/places:searchText")
CASA_TESTE = os.environ.get("OFERTAS_CASA")  # só para testes: "lat,lon" no lugar da zona Casa do HA
MARKET_SEARCHES = ("supermercado", "atacarejo")
GOOGLE_TIPOS = {"farmacias": ["pharmacy", "drugstore"], "mercados": ["supermarket", "grocery_store"], "petshops": ["pet_store"]}


def casa(cfg=None):
    """(lat, lon) da zona Casa do Home Assistant."""
    if CASA_TESTE:
        a, b = CASA_TESTE.split(",")
        return float(a), float(b)
    z = home_assistant.ha_api("GET", "/states/zone.home") or {}
    at = z.get("attributes") or {}
    return float(at["latitude"]), float(at["longitude"])


def google_chave():
    return str((keys.segredos().get("google") or {}).get("key") or "").strip() or None


def osm_lojas(lat, lon, raio_m, cats, tipos=None):
    """As lojas do OpenStreetMap no raio; tipos: os filtros do Overpass no lugar dos de OSM_TIPOS (os mercados da região)."""
    circle = overpass.around(lat, lon, raio_m)
    partes = "".join(f"{t}{circle};" for t in (tipos or [t for c in cats for t in names.OSM_TIPOS.get(c, [])]))
    out = []
    for e in overpass.ask(f"[out:json][timeout:25];({partes});out center tags;"):
        t = e.get("tags") or {}
        nome = text.texto(t.get("name") or t.get("brand"), 60)
        la, lo = e.get("lat") or (e.get("center") or {}).get("lat"), e.get("lon") or (e.get("center") or {}).get("lon")
        if not nome or la is None or lo is None:
            continue
        cat = ("farmacias" if t.get("amenity") == "pharmacy" or t.get("shop") == "chemist"
               else "petshops" if t.get("shop") in ("pet", "agrarian") else "mercados")
        km = names.km_entre(lat, lon, float(la), float(lo))
        if km * 1000 > raio_m or not names.da_categoria(cat, nome):
            continue
        rua = ", ".join(x for x in [t.get("addr:street"), t.get("addr:housenumber")] if x)
        bairro = t.get("addr:suburb") or t.get("addr:neighbourhood")
        out.append({"nome": nome, "categoria": cat, "endereco": ", ".join(x for x in [rua, bairro] if x) or None,
                    "distancia_km": km, "fonte": "OpenStreetMap",
                    "lat": round(float(la), 6), "lon": round(float(lo), 6),
                    "site": next((u for u in (t.get("website"), t.get("contact:website"), t.get("brand:website")) if names.site_loja(u)), None),
                    "social": next((u for u in (t.get("website"), t.get("contact:website"), t.get("contact:instagram")) if names.social_loja(u)), None)})
    return out


GOOGLE_MUDO = "O Google não respondeu. Tente de novo."


def google_lojas(lat, lon, raio_m, cats, chave):
    out = []
    for cat in cats:
        corpo = {"includedTypes": GOOGLE_TIPOS.get(cat, []), "maxResultCount": 20, "rankPreference": "DISTANCE", "languageCode": "pt-BR",
                 "locationRestriction": {"circle": {"center": {"latitude": lat, "longitude": lon}, "radius": float(raio_m)}}}
        if not corpo["includedTypes"]:
            continue
        req = urllib.request.Request(GOOGLE_PLACES, data=json.dumps(corpo).encode(), method="POST", headers={
            "Content-Type": "application/json", "X-Goog-Api-Key": chave,
            "X-Goog-FieldMask": "places.id,places.displayName,places.shortFormattedAddress,places.formattedAddress,places.location,places.businessStatus,places.websiteUri,places.primaryType"})
        google_quota.check("lojas")
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                d = json.loads(web._le(r, 4_000_000).decode("utf-8") or "{}")
            google_quota.count("lojas")
        except urllib.error.HTTPError as e:
            try:
                msg = (json.loads(web._le(e, 100_000).decode("utf-8") or "{}").get("error") or {}).get("message")
            except (ValueError, OSError):
                msg = None
            raise settings.ErroBusca(settings.com_motivo(GOOGLE_MUDO if e.code >= 500 else "O Google recusou a chave. Confira em Mais › Configurações › Integrações › Mais fontes de preço.",
                                       f"{e.code}: {msg or ''}")) from e
        for pl in d.get("places") or []:
            if pl.get("businessStatus") == "CLOSED_PERMANENTLY":
                continue
            nome = names.nome_bonito((pl.get("displayName") or {}).get("text"))
            loc = pl.get("location") or {}
            if not nome or loc.get("latitude") is None or not names.da_categoria(cat, nome, pl.get("primaryType")):
                continue
            out.append({"nome": nome, "categoria": cat, "endereco": text.texto(pl.get("shortFormattedAddress") or pl.get("formattedAddress"), 90),
                        "distancia_km": names.km_entre(lat, lon, loc["latitude"], loc["longitude"]), "fonte": "Google",
                        "lat": round(float(loc["latitude"]), 6), "lon": round(float(loc["longitude"]), 6), "place_id": text.texto(pl.get("id"), 200),
                        "site": names.site_loja(pl.get("websiteUri")), "social": names.social_loja(pl.get("websiteUri"))})
    return out


GOOGLE_BUSCA = {"farmacias": ["farmácia", "drogaria"], "mercados": ["supermercado", "mercado", "atacadista"], "petshops": ["pet shop", "agropecuária"]}
AGRO = re.compile(r"\bagro|\bra[cç](?:ao|ão|oes|ões)\b", re.I)
# atacarejo (Fort, Atacadão, Assaí, Komprão) às vezes é só "wholesaler"/"warehouse_store" no Google, sem "supermarket"
ATACAREJO = re.compile(r"\batacad\w*|\batacarejo|\bassai\b|\bmakro\b|\bkomprao\b")
ATACADO_FORA = re.compile(r"\b(materia\w*|constru\w*|tintas?|embalage\w*|pisos?|ferrage\w*|roupas?|confec\w*|moda|calcados?|autope\w*|pecas|eletro\w*|"
                          r"moveis|papelaria|bebidas|aviamentos|tecidos|brinquedos|cosmeticos|utilidades)\b")
TIPOS_ATACADO = {"wholesaler", "warehouse_store", "food_store", "discount_store"}


def google_post(url, corpo, chave, campos, timeout=25):
    google_quota.check(google_quota.kind_of(campos))
    req = urllib.request.Request(url, data=json.dumps(corpo).encode(), method="POST", headers={
        "Content-Type": "application/json", "X-Goog-Api-Key": chave, "X-Goog-FieldMask": campos})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(web._le(r, 4_000_000).decode("utf-8") or "{}")
        google_quota.count(google_quota.kind_of(campos))
        return d
    except urllib.error.HTTPError as e:
        try:
            msg = (json.loads(web._le(e, 100_000).decode("utf-8") or "{}").get("error") or {}).get("message")
        except (ValueError, OSError):
            msg = None
        raise settings.ErroBusca(settings.com_motivo(GOOGLE_MUDO if e.code >= 500 else "O Google recusou o pedido. Veja o motivo no Registro do EconomIA.", f"{e.code}: {msg or ''}")) from e


PLACE_FIELDS = ("places.id,places.displayName,places.shortFormattedAddress,places.formattedAddress,places.location,"
                "places.businessStatus,places.websiteUri,places.types,places.primaryType")


def _place_row(pl, cat, lat, lon, raio_m):
    """A loja de um lugar do Google, ou None: sem nome, fechada, longe ou de outro tipo."""
    loc, types = pl.get("location") or {}, set(pl.get("types") or [])
    nome = names.nome_bonito((pl.get("displayName") or {}).get("text"))
    if not nome or loc.get("latitude") is None or pl.get("businessStatus") == "CLOSED_PERMANENTLY":
        return None
    km, tipos = names.km_entre(lat, lon, loc["latitude"], loc["longitude"]), set(GOOGLE_TIPOS.get(cat, []))
    agro = cat == "petshops" and AGRO.search(text.norm(nome))
    atac = cat == "mercados" and ATACAREJO.search(text.norm(nome)) and not ATACADO_FORA.search(text.norm(nome)) and TIPOS_ATACADO & types
    if km * 1000 > raio_m or (tipos and not tipos & types and not agro and not atac) or not names.da_categoria(cat, nome, pl.get("primaryType")):
        return None
    return {"nome": nome, "categoria": cat, "endereco": text.texto(pl.get("shortFormattedAddress") or pl.get("formattedAddress"), 90),
            "distancia_km": km, "fonte": "Google", "lat": round(float(loc["latitude"]), 6), "lon": round(float(loc["longitude"]), 6),
            "place_id": text.texto(pl.get("id"), 200), "site": names.site_loja(pl.get("websiteUri")), "social": names.social_loja(pl.get("websiteUri"))}


def google_markets(lat, lon, raio_m, chave):
    """Os mercados mais procurados até a distância, sem ser só os mais perto: um pedido por palavra."""
    around = {"circle": {"center": {"latitude": lat, "longitude": lon}, "radius": float(min(raio_m, 50000))}}
    found = []
    for q in MARKET_SEARCHES:
        d = google_post(GOOGLE_TEXTO, {"textQuery": q, "pageSize": 20, "languageCode": "pt-BR", "regionCode": "BR", "locationBias": around}, chave, PLACE_FIELDS)
        found += [row for row in (_place_row(pl, "mercados", lat, lon, raio_m) for pl in d.get("places") or []) if row]
    return found


def google_varredura(lat, lon, raio_m, cats, chave, paginas=3):
    """Text Search por "farmácia", "supermercado"…: até 60 lugares por palavra, dentro do quadrado da casa.
    O Nearby para em 20; aqui a busca continua página a página enquanto vierem lojas dentro da distância."""
    import math
    dla = raio_m / 111_000.0
    dlo = raio_m / (111_000.0 * max(0.2, math.cos(math.radians(lat))))
    caixa = {"rectangle": {"low": {"latitude": lat - dla, "longitude": lon - dlo}, "high": {"latitude": lat + dla, "longitude": lon + dlo}}}
    campos = PLACE_FIELDS + ",nextPageToken"
    out = []
    for cat in cats:
        for q in GOOGLE_BUSCA.get(cat, []):
            corpo = {"textQuery": q, "pageSize": 20, "languageCode": "pt-BR", "regionCode": "BR", "locationRestriction": caixa, "rankPreference": "DISTANCE"}
            for _ in range(paginas):
                d = google_post(GOOGLE_TEXTO, corpo, chave, campos)
                dentro = 0
                for pl in d.get("places") or []:
                    row = _place_row(pl, cat, lat, lon, raio_m)
                    if row:
                        dentro += 1
                        out.append(row)
                if not d.get("nextPageToken") or not dentro:
                    break
                corpo = dict(corpo, pageToken=d["nextPageToken"])
    return out


def google_site(nome, lat, lon, chave):
    """O site de uma loja pelo Google (Text Search), para as que o mapa trouxe sem site: {site, place_id} ou {}."""
    corpo = {"textQuery": nome, "maxResultCount": 3, "languageCode": "pt-BR",
             "locationBias": {"circle": {"center": {"latitude": lat, "longitude": lon}, "radius": 500.0}}}
    req = urllib.request.Request(GOOGLE_TEXTO, data=json.dumps(corpo).encode(), method="POST", headers={
        "Content-Type": "application/json", "X-Goog-Api-Key": chave,
        "X-Goog-FieldMask": "places.id,places.displayName,places.location,places.websiteUri"})
    google_quota.check("lojas")
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(web._le(r, 2_000_000).decode("utf-8") or "{}")
    google_quota.count("lojas")
    for pl in d.get("places") or []:
        loc = pl.get("location") or {}
        if loc.get("latitude") is None or not names.mesma_loja(nome, (pl.get("displayName") or {}).get("text") or ""):
            continue
        if names.km_entre(lat, lon, loc["latitude"], loc["longitude"]) <= 0.4:
            return {"site": names.site_loja(pl.get("websiteUri")), "social": names.social_loja(pl.get("websiteUri")), "place_id": text.texto(pl.get("id"), 200)}
    return {}


def answered(path, since):
    """Quem respondeu na última leitura guardada em path, se ela é de since para cá; [] quando o mapa ficou mudo e valem as lojas de antes."""
    memo = data_files.ler_json(path, {}) or {}
    return (memo.get("fontes") or ["OpenStreetMap"]) if memo.get("em", "") >= since else []


def silent_notice(cfg, cats, stores):
    """[o aviso da busca] quando faz mais de uma semana que o mapa não responde: as lojas perto de casa são as de antes, ou faltam."""
    week = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
    if not any(c in names.OSM_TIPOS for c in cats) or answered(LOJAS_MAPA, week):
        return []
    try:
        casa(cfg)
    except Exception:  # noqa: BLE001
        return []  # sem saber onde é a casa, ninguém perguntou ao mapa
    return ["O mapa não respondeu. As lojas perto de casa continuam as de antes." if any(stores.values()) else "O mapa não respondeu: faltam as lojas perto de casa. Busque de novo mais tarde."]


def lojas_do_mapa(cfg, cats, forcar=False):
    """{categoria: [lojas]} do raio, da mais perto para a mais longe, uma por rede (a filial mais perto). Guardado por 7 dias."""
    cats = [c for c in cats if c in names.OSM_TIPOS]
    if not cats:
        return {}
    try:
        lat, lon = casa(cfg)
    except Exception as e:  # noqa: BLE001
        settings.log(f"mapa: sem a localização da Casa no Home Assistant ({e})")
        return {}
    try:
        raio_m = int(float(cfg.get("raio_km") or 2) * 1000)
    except (TypeError, ValueError):
        raio_m = 2000
    g = google_chave()
    chave = f"v6,{lat:.4f},{lon:.4f},{raio_m},{','.join(sorted(cats))},{'g' if g else 'o'}"
    memo = data_files.ler_json(LOJAS_MAPA, {}) or {}
    semana = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
    if not forcar and memo.get("chave") == chave and memo.get("em", "") >= semana:
        return memo.get("lojas") or {}
    todas, fontes = [], []
    try:
        todas += osm_lojas(lat, lon, raio_m, cats)
        fontes.append("OpenStreetMap")
    except Exception as e:  # noqa: BLE001
        settings.log(f"mapa: OpenStreetMap sem resposta ({e})")
        if memo.get("chave") == chave:  # as que só ele tem continuam como estavam
            todas += [l for rows in (memo.get("lojas") or {}).values() for l in rows if l.get("fonte") == "OpenStreetMap"]
    if g:
        try:
            todas += google_lojas(lat, lon, raio_m, cats, g)
            fontes.append("Google")
        except Exception as e:  # noqa: BLE001
            settings.log(f"mapa: {e}")
        try:
            todas += google_varredura(lat, lon, raio_m, cats, g)
            if "Google" not in fontes:
                fontes.append("Google")
        except Exception as e:  # noqa: BLE001
            settings.log(f"mapa: busca por texto no Google: {e}")
    if not fontes:
        return memo.get("lojas") or {}
    lojas = {}
    for l in sorted(todas, key=lambda x: (x["fonte"] != "Google", x["distancia_km"])):
        lista = lojas.setdefault(l["categoria"], [])
        igual = next((x for x in lista if names.mesma_loja(x["nome"], l["nome"]) or names.mesmo_lugar(x, l, x["nome"], l["nome"])), None)
        if igual is None:
            lista.append(l)
        else:
            for k in ("site", "social"):
                if not igual.get(k) and l.get(k):
                    igual[k] = l[k]
        if igual is not None and l["distancia_km"] < igual["distancia_km"] - 0.05:  # a filial mais perto da mesma rede
            igual.update({k: l.get(k) for k in ("endereco", "distancia_km", "lat", "lon", "place_id")})
    for c in lojas:
        lojas[c] = sorted(lojas[c], key=lambda x: x["distancia_km"])[:30]
    mes = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(timespec="seconds")
    sites = {k: v for k, v in (memo.get("sites") or {}).items() if isinstance(v, dict) and v.get("em", "") >= mes}
    if g:  # lojas sem site (o OpenStreetMap quase nunca traz): pergunta ao Google, uma por uma, até 30; a resposta vale 30 dias
        n = 0
        for l in [x for c in lojas for x in lojas[c]]:
            if l.get("site") or stores_direct.site_da_rede(l["nome"]) or l.get("lat") is None:
                continue
            ks = f"{names.chave_loja(l['nome'])}@{l['lat']:.3f},{l['lon']:.3f}"
            if ks not in sites:
                if n >= 30:
                    continue
                n += 1
                try:
                    sites[ks] = dict(google_site(l["nome"], l["lat"], l["lon"], g), em=dates.agora())
                except Exception as e:  # noqa: BLE001
                    settings.log(f"mapa: site de {l['nome']} no Google: {e}")
                    break
            for k in ("site", "social", "place_id"):
                if sites[ks].get(k) and not l.get(k):
                    l[k] = sites[ks][k]
    data_files.gravar_json(LOJAS_MAPA, {"chave": chave, "em": dates.agora(), "fontes": fontes, "lojas": lojas, "sites": sites})
    settings.log("mapa: " + ", ".join(f"{len(v)} {settings.CATEGORIAS[c]['nome'].lower()}" for c, v in lojas.items()) + f" no raio ({' e '.join(fontes)})")
    return lojas

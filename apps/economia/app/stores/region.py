"""Os mercados da região que entregam."""
import os
import re
from datetime import datetime, timedelta, timezone

from ai import search_prompts
from data import files as data_files
from helpers import dates, text
from integrations import postal_code, web
import settings
from stores import direct as stores_direct, map as map_mod, names

# ---------- Mercados da região que entregam: os mercados do mapa entre o raio da casa e o raio de entrega
# (no alto da aba Online de Mais › Lojas, maior que o da casa). O site de cada um diz se entrega no CEP (a consulta de entrega
# da VTEX); sem resposta, a loja aparece em Online sem preço, com o porquê em Como foi testado, e a pessoa confirma
# (online.entrega_sim, pelo nome). Os que entregam, pelo site ou confirmados, entram na busca como mercados que entregam.
ENTREGA_KM = (10, 15, 20, 30, 50)  # as prontas da tela; Pelo Outro, qualquer uma até a última
REGIAO_FILE = os.path.join(settings.DATA, "mercados_regiao.json")
MAX_REGIAO = 12


def entrega_km(cfg):
    """O raio de entrega escolhido; sem escolha (ou menor que o da casa), 15 km ou o primeiro maior que o da casa."""
    try:
        raio = float(cfg.get("raio_km") or 2)
    except (TypeError, ValueError):
        raio = 2.0
    ok = [k for k in ENTREGA_KM if k > raio]
    v = (cfg.get("online") or {}).get("entrega_km")
    if isinstance(v, (int, float)) and not isinstance(v, bool) and raio < v <= ENTREGA_KM[-1]:
        return v
    return 15 if 15 in ok else (ok[0] if ok else None)


def regiao_ligada(cfg):
    return search_prompts.entrega_ligada(cfg) and "online" in (cfg.get("categorias") or list(settings.CATEGORIAS)) and bool(entrega_km(cfg))


def testa_entrega(site, cep):
    """Se o mercado entrega no CEP, pelo site: {atende: True | False | None, passos: [...]} (None: o site não diz)."""
    if not site:
        return {"atende": None, "passos": ["✗ Sem site no mapa: não dá para saber se entrega no seu CEP.", "Confirme se entrega."]}
    o = stores_direct.origem_de(site)
    t = stores_direct.testa_site(o, cep)
    if t.get("erro"):
        return {"atende": None, "passos": [f"✗ O site {names.host_de(o)} {t['erro']}.", "Confirme se entrega."]}
    if not t.get("permite"):
        return {"atende": None, "passos": [f"✗ O site {names.host_de(o)} não deixa programas consultarem a entrega.", "Confirme se entrega."]}
    if not t.get("vtex"):
        return {"atende": None, "passos": [f"✗ O site {names.host_de(o)} não tem a consulta de entrega por CEP.", "Confirme se entrega."]}
    try:
        d = web.http_json(o + "/api/checkout/pub/regions?country=BRA&postalCode=" + re.sub(r"\D", "", str(cep or "")), timeout=15)
    except Exception as e:  # noqa: BLE001
        return {"atende": None, "passos": [settings.com_motivo(f"✗ A consulta de entrega de {names.host_de(o)} não respondeu.", e), "Confirme se entrega."]}
    atende = bool(isinstance(d, list) and d and (d[0] or {}).get("sellers"))
    cep_txt = re.sub(r"\D", "", str(cep or ""))
    cep_txt = f"{cep_txt[:5]}-{cep_txt[5:]}" if len(cep_txt) == 8 else cep_txt
    return {"atende": atende, "passos": [f"✓ O site {names.host_de(o)} tem a consulta de entrega por CEP.",
                                         f"✓ Entrega no CEP {cep_txt}." if atende else f"✗ Não entrega no CEP {cep_txt}."]}


def mercados_da_regiao(cfg, forcar=False):
    """Os mercados do mapa entre o raio da casa e o de entrega, um por rede (a filial mais perto), com a entrega conferida
    pelo site. Guardado por 7 dias (e de novo quando muda a casa, o raio ou o CEP)."""
    if not regiao_ligada(cfg):
        return []
    try:
        lat, lon = map_mod.casa(cfg)
    except Exception as e:  # noqa: BLE001
        settings.log(f"mercados da região: sem a localização da Casa ({e})")
        return []
    km = entrega_km(cfg)
    raio = float(cfg.get("raio_km") or 2)
    chave = f"r1,{lat:.4f},{lon:.4f},{raio:g},{km},{re.sub(r'[^0-9]', '', str(cfg.get('cep') or ''))}"
    memo = data_files.ler_json(REGIAO_FILE, {}) or {}
    semana = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
    if not forcar and memo.get("chave") == chave and memo.get("em", "") >= semana:
        return memo.get("lojas") or []
    todas, respondeu = [], False
    # primeiro as redes conhecidas pelo nome (leve, mesmo com a distância grande); depois os supermercados e atacados
    redes = "|".join(REDES_REGIAO.values())
    for tipos in ([f'nwr["shop"~"^(supermarket|wholesale)$"]["name"~"{redes}",i]', f'nwr["shop"~"^(supermarket|wholesale)$"]["brand"~"{redes}",i]'],
                  ['nwr["shop"~"^(supermarket|wholesale)$"]']):
        try:
            todas += map_mod.osm_lojas(lat, lon, int(km * 1000), ["mercados"], tipos=tipos)
            respondeu = True
        except Exception as e:  # noqa: BLE001
            settings.log(f"mercados da região: OpenStreetMap sem resposta ({e})")
    g = map_mod.google_chave()
    if g:  # o Nearby traz só os 20 mais perto (todos no raio da casa): as redes conhecidas, uma por uma, pelo nome
        try:
            todas += google_redes(lat, lon, int(km * 1000), g)
            respondeu = True
        except Exception as e:  # noqa: BLE001
            settings.log(f"mercados da região: {e}")
    if not respondeu:  # o mapa não respondeu: fica o que já se sabia
        return memo.get("lojas") or []
    try:
        cidade, _ = postal_code.cidade_do_cep(cfg.get("cep"), data_files.ler_json(settings.FOLHETOS, {}) or {})
    except Exception:  # noqa: BLE001
        cidade = ""
    perto = search_prompts.lojas_perto_cat(cfg)  # a rede que tem loja no raio já é buscada como loja do bairro
    out = []
    for l in sorted(todas, key=lambda x: x["distancia_km"]):
        if not raio < l["distancia_km"] <= km or any(names.mesma_loja(x["nome"], l["nome"]) for x in out) or search_prompts.categoria_da_loja(l["nome"], perto) != "online":
            continue
        site = l.get("site") if names.site_loja(l.get("site")) else stores_direct.site_da_rede(l["nome"], cidade or "")
        out.append({"nome": names.nome_bonito(l["nome"]) if l["nome"] == l["nome"].upper() else l["nome"], "distancia_km": round(l["distancia_km"], 1),
                    "endereco": l.get("endereco"), "site": site, "lat": l.get("lat"), "lon": l.get("lon")})
        if len(out) >= MAX_REGIAO:
            break
    for l in out:
        l["entrega"] = dict(testa_entrega(l["site"], cfg.get("cep")), em=dates.agora())
    data_files.gravar_json(REGIAO_FILE, {"chave": chave, "em": dates.agora(), "km": km, "lojas": out})
    settings.log(f"mercados da região até {km} km: " + (", ".join(f"{l['nome']} ({'entrega' if l['entrega']['atende'] else 'não entrega' if l['entrega']['atende'] is False else 'sem resposta'})" for l in out) or "nenhum"))
    return out


# as redes de mercado com loja online própria (o site delas em SITES_REDES): o nome como aparece no mapa
REDES_REGIAO = {"bistek": "Bistek", "fort": "Fort Atacadista", "atacadao": "Atacad[aã]o", "giassi": "Giassi", "angeloni": "Angeloni"}


def google_redes(lat, lon, raio_m, chave):
    """Cada rede de REDES_REGIAO pelo nome no Google (Text Search perto da casa): as lojas dela até a distância."""
    campos = "places.id,places.displayName,places.shortFormattedAddress,places.location,places.businessStatus,places.websiteUri"
    out = []
    for k, nome in REDES_REGIAO.items():
        busca = nome.replace("[aã]", "ã")
        corpo = {"textQuery": busca, "pageSize": 5, "languageCode": "pt-BR", "regionCode": "BR",
                 "locationBias": {"circle": {"center": {"latitude": lat, "longitude": lon}, "radius": float(min(raio_m, 50000))}}}
        d = map_mod.google_post(map_mod.GOOGLE_TEXTO, corpo, chave, campos)
        for pl in d.get("places") or []:
            loc = pl.get("location") or {}
            n = names.nome_bonito((pl.get("displayName") or {}).get("text"))
            if not n or loc.get("latitude") is None or pl.get("businessStatus") == "CLOSED_PERMANENTLY" or not names.mesma_loja(n, busca):
                continue
            km = names.km_entre(lat, lon, loc["latitude"], loc["longitude"])
            if km * 1000 <= raio_m:
                out.append({"nome": n, "categoria": "mercados", "endereco": text.texto(pl.get("shortFormattedAddress"), 90), "distancia_km": km,
                            "fonte": "Google", "lat": round(float(loc["latitude"]), 6), "lon": round(float(loc["longitude"]), 6),
                            "site": names.site_loja(pl.get("websiteUri")) or stores_direct.SITES_REDES.get(k)})
    return out


def regiao_guardada(cfg):
    """Os mercados da região da última leitura (sem ir ao mapa), se ainda valem para a casa e o raio de agora."""
    if not regiao_ligada(cfg):
        return []
    memo = data_files.ler_json(REGIAO_FILE, {}) or {}
    return [l for l in memo.get("lojas") or [] if isinstance(l, dict) and l.get("nome")] if memo.get("km") == entrega_km(cfg) else []


def entrega_confirmada(cfg, nome):
    return any(names.mesma_loja(n, nome) for n in (cfg.get("online") or {}).get("entrega_sim") or [])


def aplica_regiao(categorias, cfg):
    """Os mercados da região em Online (regional), com a distância, o endereço e a entrega; os que já vieram da busca
    ganham a distância e a entrega."""
    regiao = regiao_guardada(cfg)
    if not regiao:
        return
    on = next((c for c in categorias if c.get("id") == "online"), None)
    if on is None:
        on = {"id": "online", "nome": settings.CATEGORIAS["online"]["nome"], "singular": settings.CATEGORIAS["online"]["singular"],
              "redes": [], "lojas": [], "cupons": [], "ofertas": [], "contas": []}
        categorias.append(on)
    nomes = {r["id"]: r["nome"] for r in on.get("redes") or [] if isinstance(r, dict) and r.get("id")}
    for m in regiao:
        rid = next((k for k, n in nomes.items() if names.mesma_loja(n, m["nome"])), None)
        if rid is None:
            rid = "onli-" + text.slug(stores_direct.nome_direta(m["nome"]), 30)
            nomes[rid] = m["nome"]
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
        if entrega_confirmada(cfg, m["nome"]):
            l["entrega"] = dict(l["entrega"], confirmada=True)

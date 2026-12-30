"""O botão Encontrar lojas."""
import contextlib
import os
import threading
from datetime import datetime, timedelta, timezone

from data import config, files as data_files
from helpers import dates, text_economia as text
from integrations import google_quota, postal_code
from search import merge
import settings
from stores import direct as stores_direct, map as map_mod, names, price_test, region


def mapa_txt(cfg, cat_id):
    lojas = (cfg.get("_mapa") or {}).get(cat_id) or []
    if not lojas:
        return ""
    itens = [f"{l['nome']}" + (f" ({l['endereco']})" if l.get("endereco") else "") + f", {str(l['distancia_km']).replace('.', ',')} km" for l in lojas[:25]]
    return ("Lojas do raio, pelo mapa (são estas que existem perto da casa, com a distância certa): " + "; ".join(itens) + ". "
            "Procure o preço dos itens da lista nessas lojas e use esses nomes. Em \"lojas\", não repita as do mapa: traga só outras do raio que achar.")


def aplica_mapa(categorias, mapa, cfg, marcar_novas=False):
    """Endereço e distância de verdade nas lojas (filial mais perto) e as lojas do mapa que a busca não trouxe."""
    for cid in mapa:
        if mapa[cid] and cid in settings.CATEGORIAS and not any(c.get("id") == cid for c in categorias):
            categorias.append({"id": cid, "nome": settings.CATEGORIAS[cid]["nome"], "singular": settings.CATEGORIAS[cid]["singular"],
                               "redes": [], "lojas": [], "cupons": [], "ofertas": [], "contas": []})
    for cat in categorias:
        lojas_m = mapa.get(cat.get("id")) or []
        for r in cat.get("redes") or []:  # "DROGARIA DROGÃO EXEMPLÓPOLIS", registrada antes assim, vira "Drogaria Drogão Exemplópolis"
            if r.get("nome") and r["nome"] == r["nome"].upper():
                r["nome"] = names.nome_bonito(r["nome"])
                r["curto"] = r["nome"][:16]
        nomes = {r["id"]: r["nome"] for r in cat.get("redes") or []}
        if cat.get("lojas"):  # registradas antes pelo mapa, mas de outra categoria (pet shop nas farmácias): saem
            cat["lojas"] = [l for l in cat["lojas"] if not (set(l.get("fontes") or []) <= {"Mapa"}
                                                            and not names.da_categoria(cat.get("id"), nomes.get(l.get("rede"), "")))]
        if not lojas_m:
            continue
        usadas = set()
        for l in cat.get("lojas") or []:
            m = next((x for x in lojas_m if names.mesma_loja(x["nome"], nomes.get(l["rede"], ""))
                      or names.mesmo_lugar(x, l, x["nome"], nomes.get(l["rede"], ""))), None)
            if m:
                usadas.add(m["nome"])
                if m.get("fonte") == "Google" and not names.mesma_loja(m["nome"], nomes.get(l["rede"], "")):  # nome com erro de digitação no mapa
                    for r in cat.get("redes") or []:
                        if r.get("id") == l["rede"]:
                            r["nome"], r["curto"] = m["nome"], m["nome"][:16]
                    nomes[l["rede"]] = m["nome"]
                l["distancia_km"], l["endereco"] = m["distancia_km"], m.get("endereco") or l.get("endereco")
                l["fontes"] = sorted(set(l.get("fontes") or []) | {"Mapa"})
                l.update({k: m[k] for k in ("lat", "lon", "place_id", "social") if m.get(k)})
                if not names.site_loja(l.get("site")) and l.get("site"):
                    l["social"] = l.get("social") or names.social_loja(l["site"])
                    l.pop("site", None)
                if m.get("site") and not text.url_ok(l.get("site")):
                    l["site"] = m["site"]
        for m in lojas_m:
            if m["nome"] in usadas or any(names.mesma_loja(m["nome"], n) for n in nomes.values()):
                continue
            rid = cat["id"][:4] + "-" + text.slug(stores_direct.nome_direta(m["nome"]), 30)
            if rid in nomes:
                continue
            nomes[rid] = m["nome"]
            cat.setdefault("redes", []).append({"id": rid, "nome": m["nome"], "curto": m["nome"][:16]})
            nova = {"rede": rid, "distancia_km": m["distancia_km"], "horario": "", "endereco": m.get("endereco"), "fontes": ["Mapa"]}
            nova.update({k: m[k] for k in ("lat", "lon", "place_id", "site", "social") if m.get(k)})
            if marcar_novas:
                nova["nova"] = True  # registrada pelo Encontrar lojas: os preços vêm na próxima busca
            cat.setdefault("lojas", []).append(nova)
        # a mesma loja registrada duas vezes (nome com erro de digitação ou com " - Exemplópolis"): fica a que tem mais fontes
        ficam = []
        for l in sorted(cat.get("lojas") or [], key=lambda x: (set(x.get("fontes") or []) <= {"Mapa"}, x.get("distancia_km") or 99)):
            dup = next((f for f in ficam if names.mesma_loja(nomes.get(f["rede"], ""), nomes.get(l["rede"], "")) and f["rede"] != l["rede"]
                        and set(l.get("fontes") or []) <= {"Mapa"}
                        or names.mesmo_lugar(f, l, nomes.get(f["rede"], ""), nomes.get(l["rede"], ""))), None)
            if dup is None:
                ficam.append(l)
            elif not dup.get("site") and l.get("site"):
                dup["site"] = l["site"]
        cat["lojas"] = sorted(ficam, key=lambda l: l["distancia_km"] if l.get("distancia_km") is not None else 99)


def atualizar_lojas_mapa(dado):
    """O botão Encontrar lojas: lê o mapa agora e registra as lojas do raio, sem buscar preços."""
    cfg = config.ler_config()
    with contextlib.suppress(TypeError, ValueError):
        if dado.get("raio_km"):
            cfg = dict(cfg, raio_km=float(dado["raio_km"]))
    cats = [c for c in (dado.get("categorias") or cfg.get("categorias") or list(settings.CATEGORIAS)) if c in names.OSM_TIPOS]
    if not cats:
        return {"ok": False, "msg": "Marque farmácias, mercados ou pet shops."}
    try:
        map_mod.casa(cfg)
    except Exception:  # noqa: BLE001
        return {"ok": False, "msg": "Não achei a localização da Casa no Home Assistant. Confira em Configurações › Sistema › Geral."}
    start = dates.agora()
    mapa = map_mod.lojas_do_mapa(cfg, cats, forcar=True)
    fontes = map_mod.answered(map_mod.LOJAS_MAPA, start)
    if not fontes:
        return {"ok": False, "msg": "O mapa não respondeu agora. " + ("As lojas que você já tem continuam. " if any(mapa.values()) else "") + "Tente de novo em alguns minutos."}
    regiao = []
    try:
        regiao = region.mercados_da_regiao(cfg, forcar=True)
    except Exception as e:  # noqa: BLE001
        settings.log(f"mercados da região: {e}")
    if not any(mapa.values()):
        return {"ok": False, "msg": "O mapa não tem lojas nessa distância. Aumente a distância e tente de novo."}
    merge.mesclar_resultado([], cfg, mapa=mapa, novas_lojas=True)
    try:
        localiza_sem_local(cfg)
    except Exception as e:  # noqa: BLE001
        settings.log(f"lojas sem localização: {e}")
    if not price_test.SONDA["rodando"]:
        threading.Thread(target=price_test.sonda_lojas, args=(cfg,), daemon=True).start()
    partes = [f"{len(v)} {settings.CATEGORIAS[c]['nome'].lower()}" for c, v in mapa.items() if v]
    txt = partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " e " + partes[-1]
    msg = f"Achei {txt} até {names._km_txt(cfg.get('raio_km') or 2)} km ({' e '.join(fontes)})."
    if "OpenStreetMap" not in fontes:
        msg += " O OpenStreetMap não respondeu: as lojas que só ele mostra continuam como estavam."
    if map_mod.google_chave() and google_quota.stopped("lojas"):
        msg += " " + google_quota.stopped("lojas")
    if region.regiao_ligada(cfg) and not map_mod.answered(region.REGIAO_FILE, start):
        msg += " O mapa não respondeu sobre os mercados que entregam: continuam os de antes."
    elif region.regiao_ligada(cfg):  # E os mercados da região que entregam, até a distância de entrega
        sim = sum(1 for l in regiao if (l.get("entrega") or {}).get("atende"))
        msg += (f" Mercados que entregam, até {names._km_txt(region.entrega_km(cfg))} km: {len(regiao)}" + (f", {sim} confirmado{'s' if sim != 1 else ''} pelo site" if sim else "")
                + " (veja em Online)." if regiao else f" Nenhum mercado com site até {names._km_txt(region.entrega_km(cfg))} km.")
    return {"ok": True, "msg": msg, "lojas": {c: len(v) for c, v in mapa.items()}, "teste": True}


def atualizar_regiao(dado):
    """Mais › Lojas, aba Online: ligar os mercados que entregam ou mudar a distância lê os mercados da região agora."""
    cfg = config.ler_config()
    on = dict(cfg.get("online") or {})
    if dado.get("entrega_km") is not None:  # o entrega_km confere o número
        on["entrega_km"] = dado["entrega_km"]
    if isinstance(dado.get("mercados_entrega"), bool):
        on["mercados_entrega"] = dado["mercados_entrega"]
    cfg = dict(cfg, online=on)
    if not region.regiao_ligada(cfg):
        return {"ok": True, "msg": ""}
    try:
        map_mod.casa(cfg)
    except Exception:  # noqa: BLE001
        return {"ok": False, "msg": "Não achei a localização da Casa no Home Assistant. Confira em Configurações › Sistema › Geral."}
    start = dates.agora()
    lojas = region.mercados_da_regiao(cfg, forcar=True)
    if not map_mod.answered(region.REGIAO_FILE, start):
        return {"ok": False, "msg": "O mapa não respondeu agora. " + ("Os mercados de antes continuam. " if lojas else "") + "Tente de novo em alguns minutos."}
    merge.mesclar_resultado([], cfg)
    km = names._km_txt(region.entrega_km(cfg))
    if not lojas:
        return {"ok": True, "msg": f"Nenhum mercado com site entre {names._km_txt(cfg.get('raio_km') or 2)} e {km} km."}
    sim = sum(1 for l in lojas if (l.get("entrega") or {}).get("atende"))
    nao = sum(1 for l in lojas if (l.get("entrega") or {}).get("atende") is False)
    partes = [f"{sim} entrega{'m' if sim != 1 else ''} no seu CEP"] if sim else []
    if nao:
        partes.append(f"{nao} não")
    if len(lojas) - sim - nao:
        partes.append(f"{len(lojas) - sim - nao} sem resposta (confirme em Online)")
    return {"ok": True, "msg": f"{len(lojas)} mercado{'s' if len(lojas) != 1 else ''} até {km} km: " + ", ".join(partes) + "."}


def _regiao_logo():
    try:
        atualizar_regiao({})
    except Exception as e:  # noqa: BLE001
        settings.log(f"mercados da região: {e}")


LOCAIS = os.path.join(settings.DATA, "locais.json")


def localiza_sem_local(cfg, maximo=10):
    """Loja física sem localização (cadastrada à mão, ou que veio de um site): o Google diz onde fica a filial mais perto
    (nome parecido, até 20 km). Achada, ganha endereço e distância; senão continua sem localização, e conta como online.
    A resposta fica guardada por 30 dias, também o "não achei"."""
    chave = map_mod.google_chave()
    if not chave:
        return 0
    try:
        lat, lon = map_mod.casa(cfg)
    except Exception:  # noqa: BLE001
        return 0
    cache = data_files.ler_json(LOCAIS, {}) or {}
    mes = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(timespec="seconds")
    cidade = postal_code.cidade_da_casa(cfg)
    achadas, consultas = 0, 0
    with merge._mescla_trava:
        of = data_files.ler_json(settings.OFERTAS, {}) or {}
        for c in of.get("categorias") or []:
            if not isinstance(c, dict) or c.get("id") not in ("mercados", "farmacias", "petshops"):
                continue
            nomes = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
            for l in c.get("lojas") or []:
                if not isinstance(l, dict) or l.get("distancia_km") is not None or l.get("lat") is not None or l.get("place_id") or not nomes.get(l.get("rede")):
                    continue
                nome = nomes[l["rede"]]
                g = cache.get(text.norm(nome))
                if not g or g.get("em", "") < mes:
                    if consultas >= maximo:
                        continue
                    consultas += 1
                    g = {"em": dates.agora()}
                    try:
                        corpo = {"textQuery": f"{nome} {cidade}".strip(), "maxResultCount": 5, "languageCode": "pt-BR", "regionCode": "BR",
                                 "locationBias": {"circle": {"center": {"latitude": lat, "longitude": lon}, "radius": 20000.0}}}
                        d = map_mod.google_post(map_mod.GOOGLE_TEXTO, corpo, chave, "places.id,places.displayName,places.shortFormattedAddress,places.location,places.businessStatus")
                    except Exception as e:  # noqa: BLE001
                        settings.log(f"onde fica {nome}: {e}")
                        continue
                    melhor = None
                    for pl in d.get("places") or []:
                        loc = pl.get("location") or {}
                        if loc.get("latitude") is None or pl.get("businessStatus") == "CLOSED_PERMANENTLY" \
                                or not names.mesma_loja(nome, (pl.get("displayName") or {}).get("text") or ""):
                            continue
                        km = names.km_entre(lat, lon, loc["latitude"], loc["longitude"])
                        if km <= 20 and (not melhor or km < melhor["distancia_km"]):
                            melhor = {"distancia_km": km, "lat": round(float(loc["latitude"]), 6), "lon": round(float(loc["longitude"]), 6),
                                      "endereco": text.texto(pl.get("shortFormattedAddress"), 90), "place_id": text.texto(pl.get("id"), 200)}
                    g.update(melhor or {"nada": True})
                    cache[text.norm(nome)] = g
                if g.get("nada") or g.get("lat") is None:
                    continue
                l.update({k: g[k] for k in ("distancia_km", "lat", "lon", "endereco", "place_id") if g.get(k) is not None})
                l["fontes"] = sorted(set(l.get("fontes") or []) | {"Mapa"})
                achadas += 1
        if achadas:
            data_files.gravar_json(settings.OFERTAS, of)
    data_files.gravar_json(LOCAIS, cache)
    if consultas or achadas:
        settings.log(f"lojas sem localização: {achadas} achada(s) no Google, {consultas} consulta(s)")
    return achadas

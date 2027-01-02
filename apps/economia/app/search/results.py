"""A resposta de uma busca, conferida e junta por item."""
from datetime import datetime, timedelta

from ai import requests_economia as requests
from data import config, files as data_files
from helpers import dates, money, text_economia as text
from matching import size
from services import price_history, shopping_list
import settings
import state
from stores import direct as stores_direct, names


def normalize(cat_id, raw, cfg):
    if not isinstance(raw, dict):
        raise settings.SearchError("Não deu para ler a resposta da IA. Tente de novo.")
    if raw.get("erro") == "sem_busca":
        raise settings.SearchError(requests.without_search())
    pre = cat_id[:4] + "-"
    networks = {}
    # As lojas que a casa já conhece (o mapa, as mantidas e as indicadas) entram mesmo sem endereço na resposta
    stores_cfg = cfg.get("lojas") or {}
    known_ones = [text.norm(x.get("nome") if isinstance(x, dict) else x) for x in ((cfg.get("_mapa") or {}).get(cat_id) or [])]
    known_ones += [text.norm(x) for x in stores_cfg.get("manter") or [] if isinstance(x, str)]
    known_ones += [text.norm(a.get("nome")) for a in stores_cfg.get("adicionar") or [] if isinstance(a, dict) and a.get("nome")]
    known_ones += [text.norm(x.get("nome")) for x in stores_direct.all_direct().values() if isinstance(x, dict) and x.get("nome")]
    known_ones = [c for c in known_ones if len(c) >= 3]

    def known(name):
        n = text.norm(name)
        return any(c in n or n in c for c in known_ones)
    try:
        radius_limit = max(float(cfg.get("raio_km") or 2), 1.0) * 2 + 1
    except (TypeError, ValueError):
        radius_limit = 5.0
    until = {"ate": raw["_ate"]} if raw.get("_ate") else {}  # o encarte: o preço dele vence com ele
    seen = {"em": dates.now(), "via": raw.get("_via") if raw.get("_via") in ("site", "api", "encarte") else "web", **until}

    def network_id(name):
        name = text.clipped_text(name, 60)
        if not name:
            return None
        name = names.store_name(name)  # «Amazon (outro vendedor)» é a Amazon
        name = stores_direct.direct_name(name)
        rid = pre + text.slug(name, 30)
        networks.setdefault(rid, name)
        return rid

    stores, blocked = {}, set()
    for l in raw.get("lojas") or []:
        if not isinstance(l, dict):
            continue
        rid = network_id(l.get("rede"))
        if not rid:
            continue
        d = money.number(l.get("distancia_km"), price=False)
        # A loja do bairro sem endereço nem distância, ou longe demais, não entra; o site que não é dela sai
        if cat_id != "online" and seen["via"] == "web" and not known(networks[rid]):  # o que veio do site da loja vale
            if not names.real_address(l.get("endereco")) and d is None:
                blocked.add(rid)
                continue
            if d is not None and d > radius_limit:
                blocked.add(rid)
                continue
        if text.url_ok(l.get("site")) and not names.store_site(networks[rid], l["site"]):
            l = dict(l, site=None)
        current = stores.get(rid)
        if current and current.get("distancia_km") is not None and (d is None or d >= current["distancia_km"]):
            continue
        stores[rid] = {"rede": rid, "distancia_km": d, "horario": text.clipped_text(l.get("horario"), 60) or "",
                      "endereco": text.clipped_text(l.get("endereco"), 90),
                      "fontes": [f for f in (l.get("fontes") or []) if f in settings.SOURCES][:5] or ["Site"]}
        if text.url_ok(l.get("site")):
            stores[rid]["site"] = l["site"][:300]

    discarded = {}

    def discards(reason):
        discarded[reason] = discarded.get(reason, 0) + 1

    coupons = []
    for c in raw.get("cupons") or []:
        if isinstance(c, dict):
            c = dict(c, fonte=text.source_ok(c.get("fonte")))
        if not isinstance(c, dict) or not c["fonte"] or not text.clipped_text(c.get("codigo"), 40):
            discards("cupom sem link ou sem código")
            continue
        rid = network_id(c.get("rede"))
        if not rid:
            continue
        coupons.append({"rede": rid, "codigo": text.clipped_text(c.get("codigo"), 40), "valor": money.number(c.get("valor")),
                       "beneficio": text.clipped_text(c.get("beneficio"), 60) or "Cupom de desconto",
                       "condicao": text.clipped_text(c.get("condicao"), 120) or "", "valido_ate": dates.data_ok(c.get("valido_ate")),
                       "status": "confirmado" if c.get("oficial") is True else "testar", "fonte": c["fonte"]})

    offers, ids = [], set()
    for o in raw.get("ofertas") or []:
        if not isinstance(o, dict):
            continue
        rid, prod = network_id(o.get("rede")), text.clipped_text(o.get("produto"), 100)
        normal, offer = money.number(o.get("preco_normal")), money.number(o.get("preco_oferta") or o.get("preco"))
        circular = o.get("encarte") is True
        if not (rid and prod and offer):
            discards("oferta sem loja, produto ou preço")
            continue
        if not (normal and offer < normal):
            normal = None  # encarte e site costumam mostrar só o preço da oferta
        oid = rid + "-" + text.slug(prod)
        if oid in ids:
            continue
        ids.add(oid)
        item = {"id": oid, "rede": rid, "produto": prod, "preco_normal": normal, "preco_oferta": offer,
                "tipo": o.get("tipo") if o.get("tipo") in ("promo", "clube", "atacado") else "promo",
                "tags": [t for t in (o.get("tags") or []) if t in settings.TAGS], "fonte": text.source_ok(o.get("fonte"))}
        if normal is None:
            item["tipo"] = "encarte" if circular else "preco"
        if circular:
            item["encarte"] = True
        if dates.data_ok(o.get("valido_ate")):
            item["valido_ate"] = dates.data_ok(o.get("valido_ate"))
        for field, lim in (("unidade", 12), ("condicao", 80)):
            if text.clipped_text(o.get(field), lim):
                item[field] = text.clipped_text(o.get(field), lim)
        if o.get("receita") in ("tarja", "mip"):
            item["receita"] = o["receita"]
        extent = o.get("tamanho") if isinstance(o.get("tamanho"), dict) else {}
        m = money.measurement(extent.get("quantidade"), extent.get("unidade"))
        if m and not item.get("unidade"):
            item["tamanho"] = {"quantidade": m[0], "unidade": m[1]}
        if cat_id == "online":
            shipping = money.item_shipping(o.get("frete"))
            if shipping is None or item.get("receita") == "tarja":
                ids.discard(oid)
                continue
            item["frete"] = None if shipping == "carrinho" else shipping
            if shipping == "carrinho":
                item["frete_carrinho"] = True
            for field in ("prazo_dias", "unidades"):
                n = money.integer(o.get(field))
                if n is not None and (field == "prazo_dias" or n > 1):
                    item[field] = n
            if text.clipped_text(o.get("vendedor"), 60):
                item["vendedor"] = text.clipped_text(o.get("vendedor"), 60)
            item["oficial"] = o.get("oficial") is True
            if o.get("importado") is True:
                item["importado"] = True
        offers.append(item)

    def whole_name(p):
        """O nome inteiro do produto de um preço, que só a busca direta manda: é ele que reconhece o odiado."""
        name = text.clipped_text(p.get("nome"), 120)
        return {"nome": name} if name else {}

    def list_value(p):
        """(rede, valor) de um preço da lista; online precisa de frete."""
        if not isinstance(p, dict):
            return None, None
        rid, price = network_id(p.get("rede")), money.number(p.get("preco"))
        if not (rid and price and price >= money.MIN_PRICE):
            discards("preço da lista sem loja ou valor")
            return None, None
        if cat_id != "online":
            club, obs = money.number(p.get("preco_clube")), text.clipped_text(p.get("obs"), 60)
            if not (club and club < price) and not obs:
                return rid, price
            value = {"preco": price}
            if club and club < price:
                value["clube"] = club
            if obs:
                value["obs"] = obs
                value.update(whole_name(p))
            return rid, value
        shipping = money.item_shipping(p.get("frete"))
        if shipping is None:
            discards("preço online sem frete")
            return None, None
        value = {"preco": price, "frete": None, "carrinho": True} if shipping == "carrinho" else {"preco": price, "frete": shipping}
        if money.integer(p.get("prazo_dias")) is not None:
            value["prazo_dias"] = money.integer(p.get("prazo_dias"))
        if text.clipped_text(p.get("obs"), 60):
            value["obs"] = text.clipped_text(p.get("obs"), 60)
            value.update(whole_name(p))
        return rid, value

    name_list = [config.name_of_item(i) for i in (cfg.get("lista") or []) if config.name_of_item(i)]
    item_list = {}
    for it in raw.get("lista") or []:
        if not isinstance(it, dict):
            continue
        original = shopping_list.match_item(it, name_list)
        if not original:
            discards("item que não está na lista")
            continue
        ent = item_list.setdefault(original, {"precos": {}, "base": None, "tamanhos": [], "links": {}, "vistos": {}})
        for p in it.get("precos") or []:
            if isinstance(p, dict) and not p.get("rede") and it.get("rede"):
                p = dict(p, rede=it["rede"])
            rid, value = list_value(p)
            if rid:
                ent["precos"][rid] = value
                ent["vistos"][rid] = seen
                if text.source_ok(p.get("fonte")):
                    ent["links"][rid] = text.source_ok(p.get("fonte"))
        for x in it.get("similares") or []:  # mais em conta na mesma seção da loja (busca direta)
            m, price, name_s = (money.measurement(x.get("quantidade"), x.get("unidade")), money.number(x.get("preco")), text.clipped_text(x.get("nome"), 80)) if isinstance(x, dict) else (None, None, None)
            rid = network_id(x.get("rede")) if m and price and name_s else None
            if rid:
                ent.setdefault("similares", []).append(dict({"rede": rid, "nome": name_s, "preco": price, "quantidade": m[0], "unidade": m[1]},
                                                            **({"fonte": text.source_ok(x.get("fonte"))} if text.source_ok(x.get("fonte")) else {})))
        b = it.get("base") if isinstance(it.get("base"), dict) else {}
        base = money.measurement(b.get("quantidade"), b.get("unidade"))
        if not base:
            continue
        if not ent["base"]:
            ent["base"] = {"quantidade": base[0], "unidade": base[1]}
            if base[1] == "un" and text.clipped_text(b.get("rotulo"), 14):
                ent["base"]["rotulo"] = text.clipped_text(b.get("rotulo"), 14).lower()
            if b.get("da_loja") is True or size.sold_otherwise(size.read(original), base):
                ent["base"]["da_loja"] = True
        bq, bu = ent["base"]["quantidade"], ent["base"]["unidade"]
        seen_items = {(t["rede"], t["quantidade"]) for t in ent["tamanhos"]}
        for t in it.get("tamanhos") or []:
            if not isinstance(t, dict):
                continue
            m = money.measurement(t.get("quantidade"), t.get("unidade") or bu)
            if not m or m[1] != bu:
                continue
            rid, value = list_value(t)
            if not rid:
                continue
            if money.same_size(m[0], bq):  # é o tamanho da base: vale como preço da loja
                ent["precos"].setdefault(rid, value)
                ent["vistos"].setdefault(rid, seen)
                if text.source_ok(t.get("fonte")):
                    ent["links"].setdefault(rid, text.source_ok(t.get("fonte")))
                continue
            ent["vistos"].setdefault(rid, seen)  # Também a que só tem outros tamanhos
            if (rid, m[0]) in seen_items:
                continue
            seen_items.add((rid, m[0]))
            other_size = {"rede": rid, "quantidade": m[0], **until}
            if text.clipped_text(t.get("embalagem"), 40):
                other_size["embalagem"] = text.clipped_text(t.get("embalagem"), 40)
            if isinstance(value, dict):
                other_size.update({k: value[k] for k in ("preco", "frete", "prazo_dias", "carrinho") if k in value})
            else:
                other_size["preco"] = value
            other_size.update(whole_name(t))
            if text.source_ok(t.get("fonte")):
                other_size["fonte"] = text.source_ok(t.get("fonte"))
            ent["tamanhos"].append(other_size)
    # A loja do bairro que a resposta não localiza (sem endereço, longe, ou fora do mapa da casa) sai com as ofertas e os preços dela; as do mapa, as
    # mantidas, as indicadas e as de busca direta ficam
    if cat_id != "online" and seen["via"] == "web":
        with_map = bool((cfg.get("_mapa") or {}).get(cat_id))
        outside = {rid for rid, name in networks.items() if rid not in stores and not known(name) and (rid in blocked or with_map)}
        if outside:
            discarded["loja que não é do raio"] = len(outside)
            coupons[:] = [c for c in coupons if c["rede"] not in outside]
            offers[:] = [o for o in offers if o["rede"] not in outside]
            for v in item_list.values():
                v["precos"] = {r: x for r, x in v["precos"].items() if r not in outside}
                v["tamanhos"] = [t for t in v["tamanhos"] if t["rede"] not in outside]
                if v.get("similares"):
                    v["similares"] = [x for x in v["similares"] if x["rede"] not in outside]
            for rid in outside:
                networks.pop(rid, None)
    item_list = {k: v for k, v in item_list.items() if v["precos"] or v["tamanhos"]}

    # só as redes que ficaram com loja, cupom, oferta ou preço; cada uma precisa de uma loja
    used = set(stores) | {c["rede"] for c in coupons} | {o["rede"] for o in offers}
    used |= {r for v in item_list.values() for r in list(v["precos"]) + [t["rede"] for t in v["tamanhos"]] + [x["rede"] for x in v.get("similares") or []]}
    networks = {k: v for k, v in networks.items() if k in used}
    online = cat_id == "online"
    for rid in networks:
        stores.setdefault(rid, {"rede": rid, "distancia_km": None, "horario": "Entrega no seu CEP" if online else "",
                               "endereco": None, "fontes": ["Site", "App"] if online else ["Site"]})
        if online and not names.is_marketplace(networks[rid]):
            stores[rid]["regional"] = True  # mercado da região que entrega, separado dos marketplaces

    n_prices = sum(len(v["precos"]) + len(v["tamanhos"]) for v in item_list.values())
    settings.log(f"{cat_id}: {len(stores)} loja(s), {len(offers)} oferta(s), {len(coupons)} cupom(ns), {n_prices} preço(s) da lista"
        + (" | descartados: " + ", ".join(f"{n} {m}" for m, n in discarded.items()) if discarded else ""))
    cat = settings.CATEGORIES[cat_id]
    return {
        "id": cat_id, "nome": cat["nome"], "singular": cat["singular"],
        "redes": [{"id": rid, "nome": name, "curto": name[:16]} for rid, name in networks.items()],
        "lojas": sorted(stores.values(), key=lambda l: l["distancia_km"] if l["distancia_km"] is not None else 99),
        "cupons": coupons,
        "ofertas": offers,
        "contas": [{"rede": l["rede"], "libera": "Preços e cupons do clube da loja", "status": "pendente"}
                   for l in stores.values() if "Clube" in l["fontes"]],
        # busca pelo site: o que foi procurado em quais lojas (o preço antigo dessas lojas para esses itens é trocado pelo novo)
        **({"_buscados": [text.norm(config.name_of_item(i)) for i in (cfg.get("lista") or []) if config.name_of_item(i)], "_redes_buscadas": sorted(networks)}
           if raw.get("_via") == "site" else {}),
    }, item_list


# ---------- similares guardados: o que a busca achou de parecido para cada item fica em /data/similares.json,
# para o item que volta à lista (ou os similares ligados de novo) já mostrar sem outra busca ----------


def save_similar_items(items):
    """Guarda os similares de cada item do ofertas.json gravado agora (item_offers), com a data da busca."""
    findings = {text.norm(i["produto"]): i for i in items if isinstance(i, dict) and i.get("produto") and i.get("similares")}
    if not findings:
        return
    with state.similar_lock:
        reg = data_files.read_json(state.SIMILAR_FILE, {}) or {}
        for k, i in findings.items():
            if (reg.get(k) or {}).get("itens") != i["similares"]:  # os mesmos de antes (o que a busca manteve): fica a data deles
                reg[k] = {"produto": i["produto"], "em": dates.today_br(), "itens": i["similares"]}
        data_files.write_json(state.SIMILAR_FILE, reg)


def saved_similar(cfg):
    """{nome do item: {em, itens}} dos itens da lista e do histórico (o que volta à lista já vem com eles) que têm similares guardados (vai para a
    página)."""
    reg = data_files.read_json(state.SIMILAR_FILE, {}) or {}
    out = {}
    for i in (cfg.get("lista") or []) + (cfg.get("historico") or []):
        name = config.name_of_item(i)
        g = reg.get(text.norm(name)) if name else None
        if isinstance(g, dict) and isinstance(g.get("itens"), list) and g["itens"] and dates.data_ok(str(g.get("em") or "")):
            out[name] = {"em": g["em"], "itens": g["itens"]}
    return out


def merge_item(dest, ent):
    """Junta o que uma categoria achou para um item da lista ao que as outras já acharam."""
    if ent.get("similares"):
        dest.setdefault("similares", []).extend(ent["similares"])
    b, nb = dest.get("base"), ent.get("base")
    links, dlinks = ent.get("links") or {}, dest.setdefault("links", {})
    # o dia de cada loja é o do preço no tamanho de sempre; A que só tem outros tamanhos, o deles
    seen_items = {r: v for r, v in (ent.get("vistos") or {}).items() if r in ent["precos"] or r not in dest["precos"]}
    d_watched = dest.setdefault("vistos", {})
    if not b and nb:
        dest["base"] = b = nb
    # O preço que veio sem tamanho, com o item tendo um, fica à parte ("tamanho"): fora do mais barato, da economia e do por litro
    ap, eap = dest.setdefault("a_parte", {}), ent.get("a_parte") or {}
    if not (b and nb) or (nb["unidade"] == b["unidade"] and money.same_size(nb["quantidade"], b["quantidade"])):
        dest["precos"].update(ent["precos"])
        dlinks.update(links)
        d_watched.update(seen_items)
        for rid in ent["precos"]:
            if (b and not nb) or eap.get(rid) == "tamanho":
                ap[rid] = "tamanho"
            else:
                ap.pop(rid, None)
        if b and nb:
            dest["tamanhos"] += ent["tamanhos"]
        return
    if nb["unidade"] != b["unidade"]:
        if "un" not in (nb["unidade"], b["unidade"]):  # é outro produto: o leite em pó, num item de litro
            return
        dest["precos"].update(ent["precos"])  # em unidades: o título não disse o tamanho, não dá para comparar
        dlinks.update(links)
        d_watched.update(seen_items)
        ap.update({rid: "tamanho" for rid in ent["precos"]})
        return
    # esta categoria usou outro tamanho como base: os preços dela viram tamanhos
    d_watched.update({r: v for r, v in seen_items.items() if r not in dest["precos"]})
    for rid, v in ent["precos"].items():
        t = {"rede": rid, "quantidade": nb["quantidade"], **{k: v for k, v in (seen_items.get(rid) or {}).items() if k == "ate"}}
        if isinstance(v, dict):
            t.update({k: v[k] for k in ("preco", "frete", "prazo_dias", "carrinho", "nome") if k in v})
        else:
            t["preco"] = v
        if links.get(rid):
            t["fonte"] = links[rid]
        dest["tamanhos"].append(t)
    for t in ent["tamanhos"]:
        if money.same_size(t["quantidade"], b["quantidade"]):
            v = {k: t[k] for k in ("preco", "frete", "prazo_dias", "carrinho", "nome") if k in t}
            dest["precos"].setdefault(t["rede"], v if "frete" in v or "nome" in v else v["preco"])
            if t.get("fonte"):
                dlinks.setdefault(t["rede"], t["fonte"])
        else:
            dest["tamanhos"].append(t)


# Onde comprar cada item. Com um setor escolhido na lista, só as lojas dele (e as online) contam para o item: nada se compara entre setores (o álcool
# de 30 ml da farmácia não é o galão de 5 L do atacado)
DEPARTMENTS = ("mercados", "farmacias", "petshops")


def list_departments(cfg):
    """{nome do item (normalizado): setor} dos itens da lista com um setor escolhido."""
    return {text.norm(config.name_of_item(i)): i["setor"] for i in (cfg or {}).get("lista") or []
            if isinstance(i, dict) and i.get("setor") in DEPARTMENTS and config.name_of_item(i)}


def network_cat(rid):
    """A categoria de uma loja pelo começo do id (merc-, farm-, pets-, onli-)."""
    return next((c for c in settings.CATEGORIES if str(rid or "").startswith(c[:4] + "-")), None)


def department_only(ent, department):
    """O que uma categoria achou para o item, só com as lojas do setor e as online (None se não sobra nada)."""
    ok = lambda rid: network_cat(rid) in (department, "online")  # noqa: E731
    out = dict(ent, precos={r: v for r, v in (ent.get("precos") or {}).items() if ok(r)},
               tamanhos=[t for t in ent.get("tamanhos") or [] if isinstance(t, dict) and ok(t.get("rede"))],
               links={r: v for r, v in (ent.get("links") or {}).items() if ok(r)},
               vistos={r: v for r, v in (ent.get("vistos") or {}).items() if ok(r)})
    if ent.get("similares"):
        out["similares"] = [x for x in ent["similares"] if isinstance(x, dict) and ok(x.get("rede"))]
    return out if out["precos"] or out["tamanhos"] or out.get("similares") else None


def merge_categories(partials, departments=None):
    """Junta os itens da lista de todas as categorias usando, para cada um, a base com mais preços. setores: os
    setores escolhidos na lista (list_departments): o item fica só com as lojas do setor dele e as online."""
    item_list = {}
    for prod in dict.fromkeys(p for partial in partials for p in partial):
        ents = [partial[prod] for partial in partials if prod in partial]
        department = (departments or {}).get(text.norm(prod))
        if department:
            ents = [e for e in (department_only(e, department) for e in ents) if e]
            if not ents:
                continue
        vote_list = {}
        for e in ents:
            if e.get("base"):
                k = (e["base"]["unidade"], e["base"]["quantidade"])
                vote_list[k] = vote_list.get(k, 0) + len(e["precos"]) + 0.5
        dest = {"precos": {}, "base": None, "tamanhos": [], "links": {}, "vistos": {}}
        if vote_list:
            wanted = size.read(prod)
            if size.in_pieces(wanted):  # a medida do nome do item vale mais que a da loja («Banana 6 unidades» e o preço do quilo)
                own = {(b["unidade"], b["quantidade"]) for b in (e["base"] for e in ents if e.get("base") and (e["precos"] or e["tamanhos"]))
                       if not b.get("da_loja") and not size.sold_otherwise(wanted, (b["quantidade"], b["unidade"]))}
                vote_list = {k: n for k, n in vote_list.items() if k in own} or vote_list
            unit, q = max(vote_list, key=vote_list.get)
            dest["base"] = next(e["base"] for e in ents if e.get("base") and (e["base"]["unidade"], e["base"]["quantidade"]) == (unit, q))
        for e in ents:
            merge_item(dest, e)
        item_list[prod] = dest
    return item_list


def dedupe_sizes(size_list):
    """O mesmo produto da mesma loja pode vir uma vez por busca: fica o mais recente (o último)."""
    uniques = {}
    for t in size_list:
        if isinstance(t, dict) and money.number(t.get("preco")) and money.qty_ok(t.get("quantidade")):
            k = (t.get("rede"), round(float(t["quantidade"]), 4), text.norm(t.get("obs") or t.get("nome") or ""))
            uniques.pop(k, None)
            uniques[k] = t
    return list(uniques.values())


def usual_prices():
    """{produto sem acento: o preço de costume} do histórico de preços: a mediana do mais barato de cada dia, nos últimos 60
    dias, de quem tem 3 dias ou mais (sem o de hoje, que é o que se confere)."""
    hist, out, today = data_files.read_json(price_history.DAY_PRICES, {}) or {}, {}, dates.today_br()
    src = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=60)).strftime("%Y-%m-%d")
    for k, h in hist.items() if isinstance(hist, dict) else []:
        days = (h.get("dias") if isinstance(h, dict) else None) or {}
        ps = sorted(money.number(v[0]) for d, v in days.items() if src <= d < today and isinstance(v, list) and v and money.number(v[0]))
        if len(ps) > 2:
            out[k] = ps[len(ps) // 2]
    return out


def is_ai_reading(ent, rid):
    """O preço foi lido pela IA (a busca na web, o encarte), e não dito pelo site ou pela API da loja."""
    return ((ent.get("vistos") or {}).get(rid) or {}).get("via") not in ("site", "api")


def unusual(ent, already=(), usual=None):
    """{rede: "kit", "baixo" ou "confira"}: o preço que deve estar errado e fica fora do mais barato e da economia. "kit": o por quilo ou litro mais de
    3 vezes a mediana dos outros do item, um kit ou uma caixa que a busca não entendeu. "baixo": o que não chega a um terço de todos os
    outros e também foge do de costume do item (do histórico); sem histórico, o que foge de duas lojas de rua que concordam entre si, ou
    o 30 vezes menor (nenhum kit tem tanto). Sozinho, só o que a IA leu (a vírgula no lugar errado) e só com o histórico. Entre duas lojas de rua sem histórico não dá para saber qual está errado: "confira"."""
    q = money.qty_ok((ent.get("base") or {}).get("quantidade")) or (1 if usual and len(ent["precos"]) == 1 and not ent.get("tamanhos") else 0)
    if not q:
        return {}
    pus = {}
    for rid, v in ent["precos"].items():
        p = money.number(v.get("preco") if isinstance(v, dict) else v)
        if p and rid not in already:
            pus[rid] = p / q
    size_list = [(t.get("rede"), money.number(t.get("preco")) / money.qty_ok(t.get("quantidade"))) for t in ent.get("tamanhos") or []
            if isinstance(t, dict) and money.number(t.get("preco")) and money.qty_ok(t.get("quantidade"))]
    out, street = {}, lambda r: network_cat(r) != "online"
    for rid, pu in sorted(pus.items(), key=lambda x: x[1]):  # do mais baixo para cima
        other_items = [(r, x) for r, x in list(pus.items()) + size_list if r != rid and r not in out]
        if min((x for _, x in other_items), default=float("inf")) <= 3 * pu or not other_items and not (usual and is_ai_reading(ent, rid)):
            break
        street_ones = [x for r, x in other_items if street(r)]
        if usual:
            low = pu < usual / q / 3
        else:
            low = min(x for _, x in other_items) > 30 * pu or (len(street_ones) > 1 and max(street_ones) <= 3 * min(street_ones))
        if not low:
            break
        out[rid] = "baixo"
    pus = {r: x for r, x in pus.items() if r not in out}
    for rid, pu in pus.items():
        other_items = sorted([(x, r) for r, x in pus.items() if r != rid] + [(x, r) for r, x in size_list])
        if other_items:
            n = len(other_items)
            med = other_items[n // 2][0] if n % 2 else (other_items[n // 2 - 1][0] + other_items[n // 2][0]) / 2
            if pu > 3 * med:
                out[rid] = "confira" if n == 1 and not usual and street(rid) and street(other_items[0][1]) and other_items[0][1] != rid else "kit"
    return out


def set_aside(ent, usual=None):
    """{rede: o porquê} dos preços fora das contas. Com todos à parte, não há o que comparar e eles ficam como estão, fora o baixo demais: sozinho, ele seria
    o mais barato, o aviso no celular e o menor da história."""
    ap = {r: v for r, v in (ent.get("a_parte") or {}).items() if r in ent["precos"] and v == "tamanho"} if ent.get("base") else {}
    ap.update(unusual(ent, ap, usual))
    return ap if len(ap) < len(ent["precos"]) else {r: v for r, v in ap.items() if v == "baixo"}


def compare_again(item, usual):
    """O `a_parte` de um item do documento, depois que um preço dele saiu."""
    ap = set_aside(dict(item, precos=item.get("precos") or {}), usual.get(text.norm(item.get("produto"))))
    item.pop("a_parte", None)
    if ap:
        item["a_parte"] = ap


def item_offers(prod, ent, usual=None):
    out = {"produto": prod, "precos": ent["precos"]}
    links = {r: u for r, u in (ent.get("links") or {}).items() if r in ent["precos"]}
    if links:
        out["links"] = links
    with_ = set(ent["precos"]) | ({t.get("rede") for t in ent["tamanhos"] if isinstance(t, dict)} if ent.get("base") else set())
    seen_items = {r: v for r, v in (ent.get("vistos") or {}).items() if r in with_}
    if seen_items:
        out["vistos"] = seen_items
    ap = set_aside(ent, (usual or {}).get(text.norm(prod)))
    if ap:
        out["a_parte"] = ap
    if ent.get("base"):
        out["base"] = ent["base"]
        if ent["tamanhos"]:
            per_unit = lambda t: (t["preco"] + (t.get("frete") or 0)) / t["quantidade"]  # noqa: E731
            out["tamanhos"] = sorted(dedupe_sizes(ent["tamanhos"]), key=per_unit)
    if ent.get("similares"):
        uniques_s = {}
        for x in ent["similares"]:  # o mesmo produto da mesma loja: fica o mais recente
            if isinstance(x, dict) and money.number(x.get("preco")) and money.qty_ok(x.get("quantidade")):
                uniques_s.pop((x.get("rede"), text.norm(x.get("nome") or "")), None)
                uniques_s[(x.get("rede"), text.norm(x.get("nome") or ""))] = x
        out["similares"] = sorted(uniques_s.values(), key=lambda x: x["preco"] / x["quantidade"])
    return out


def uniques(cands):
    """Os mesmos produtos de duas buscas (um lado e o outro do "ou"): cada link uma vez."""
    seen_items, out = set(), []
    for c in cands:
        if c.get("link") not in seen_items:
            seen_items.add(c.get("link"))
            out.append(c)
    return out

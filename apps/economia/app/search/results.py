"""A resposta de uma busca, conferida e junta por item."""
from datetime import datetime, timedelta

from ai import requests
from data import config, files as data_files
from helpers import dates, money, text
from services import price_history, shopping_list
import settings
import state
from stores import direct as stores_direct, names


def normalizar(cat_id, bruto, cfg):
    if not isinstance(bruto, dict):
        raise settings.ErroBusca("A IA respondeu fora do formato esperado.")
    if bruto.get("erro") == "sem_busca":
        raise settings.ErroBusca(requests.sem_busca())
    pre = cat_id[:4] + "-"
    redes = {}
    # As lojas que a casa já conhece (o mapa, as mantidas e as indicadas) entram mesmo sem endereço na resposta
    lojas_cfg = cfg.get("lojas") or {}
    conhecidas = [text.norm(x.get("nome") if isinstance(x, dict) else x) for x in ((cfg.get("_mapa") or {}).get(cat_id) or [])]
    conhecidas += [text.norm(x) for x in lojas_cfg.get("manter") or [] if isinstance(x, str)]
    conhecidas += [text.norm(a.get("nome")) for a in lojas_cfg.get("adicionar") or [] if isinstance(a, dict) and a.get("nome")]
    conhecidas += [text.norm(x.get("nome")) for x in stores_direct.todas_diretas().values() if isinstance(x, dict) and x.get("nome")]
    conhecidas = [c for c in conhecidas if len(c) >= 3]

    def conhecida(nome):
        n = text.norm(nome)
        return any(c in n or n in c for c in conhecidas)
    try:
        raio_limite = max(float(cfg.get("raio_km") or 2), 1.0) * 2 + 1
    except (TypeError, ValueError):
        raio_limite = 5.0
    visto = {"em": dates.agora(), "via": bruto.get("_via") if bruto.get("_via") in ("site", "api", "encarte") else "web"}

    def rede_id(nome):
        nome = text.texto(nome, 60)
        if not nome:
            return None
        nome = names.nome_da_loja(nome)  # «Amazon (outro vendedor)» é a Amazon
        nome = stores_direct.nome_direta(nome)
        rid = pre + text.slug(nome, 30)
        redes.setdefault(rid, nome)
        return rid

    lojas, barradas = {}, set()
    for l in bruto.get("lojas") or []:
        if not isinstance(l, dict):
            continue
        rid = rede_id(l.get("rede"))
        if not rid:
            continue
        d = money.numero(l.get("distancia_km"))
        # A loja do bairro sem endereço nem distância, ou longe demais, não entra; o site que não é dela sai
        if cat_id != "online" and visto["via"] == "web" and not conhecida(redes[rid]):  # o que veio do site da loja vale
            if not names.endereco_de_verdade(l.get("endereco")) and d is None:
                barradas.add(rid)
                continue
            if d is not None and d > raio_limite:
                barradas.add(rid)
                continue
        if text.url_ok(l.get("site")) and not names.site_da_loja(redes[rid], l["site"]):
            l = dict(l, site=None)
        atual = lojas.get(rid)
        if atual and atual.get("distancia_km") is not None and (d is None or d >= atual["distancia_km"]):
            continue
        lojas[rid] = {"rede": rid, "distancia_km": d, "horario": text.texto(l.get("horario"), 60) or "",
                      "endereco": text.texto(l.get("endereco"), 90),
                      "fontes": [f for f in (l.get("fontes") or []) if f in settings.FONTES][:5] or ["Site"]}
        if text.url_ok(l.get("site")):
            lojas[rid]["site"] = l["site"][:300]

    descartes = {}

    def descarta(motivo):
        descartes[motivo] = descartes.get(motivo, 0) + 1

    cupons = []
    for c in bruto.get("cupons") or []:
        if isinstance(c, dict):
            c = dict(c, fonte=text.fonte_ok(c.get("fonte")))
        if not isinstance(c, dict) or not c["fonte"] or not text.texto(c.get("codigo"), 40):
            descarta("cupom sem link ou sem código")
            continue
        rid = rede_id(c.get("rede"))
        if not rid:
            continue
        cupons.append({"rede": rid, "codigo": text.texto(c.get("codigo"), 40), "valor": money.numero(c.get("valor")),
                       "beneficio": text.texto(c.get("beneficio"), 60) or "Cupom de desconto",
                       "condicao": text.texto(c.get("condicao"), 120) or "", "valido_ate": dates.data_ok(c.get("valido_ate")),
                       "status": "confirmado" if c.get("oficial") is True else "testar", "fonte": c["fonte"]})

    ofertas, ids = [], set()
    for o in bruto.get("ofertas") or []:
        if not isinstance(o, dict):
            continue
        rid, prod = rede_id(o.get("rede")), text.texto(o.get("produto"), 100)
        normal, oferta = money.numero(o.get("preco_normal")), money.numero(o.get("preco_oferta") or o.get("preco"))
        encarte = o.get("encarte") is True
        if not (rid and prod and oferta):
            descarta("oferta sem loja, produto ou preço")
            continue
        if not (normal and oferta < normal):
            normal = None  # encarte e site costumam mostrar só o preço da oferta
        oid = rid + "-" + text.slug(prod)
        if oid in ids:
            continue
        ids.add(oid)
        item = {"id": oid, "rede": rid, "produto": prod, "preco_normal": normal, "preco_oferta": oferta,
                "tipo": o.get("tipo") if o.get("tipo") in ("promo", "clube", "atacado") else "promo",
                "tags": [t for t in (o.get("tags") or []) if t in settings.TAGS], "fonte": text.fonte_ok(o.get("fonte"))}
        if normal is None:
            item["tipo"] = "encarte" if encarte else "preco"
        if encarte:
            item["encarte"] = True
        if dates.data_ok(o.get("valido_ate")):
            item["valido_ate"] = dates.data_ok(o.get("valido_ate"))
        for campo, lim in (("unidade", 12), ("condicao", 80)):
            if text.texto(o.get(campo), lim):
                item[campo] = text.texto(o.get(campo), lim)
        if o.get("receita") in ("tarja", "mip"):
            item["receita"] = o["receita"]
        tam = o.get("tamanho") if isinstance(o.get("tamanho"), dict) else {}
        m = money.medida(tam.get("quantidade"), tam.get("unidade"))
        if m and not item.get("unidade"):
            item["tamanho"] = {"quantidade": m[0], "unidade": m[1]}
        if cat_id == "online":
            frete = money.frete_item(o.get("frete"))
            if frete is None or item.get("receita") == "tarja":
                ids.discard(oid)
                continue
            item["frete"] = None if frete == "carrinho" else frete
            if frete == "carrinho":
                item["frete_carrinho"] = True
            for campo in ("prazo_dias", "unidades"):
                n = money.inteiro(o.get(campo))
                if n is not None and (campo == "prazo_dias" or n > 1):
                    item[campo] = n
            if text.texto(o.get("vendedor"), 60):
                item["vendedor"] = text.texto(o.get("vendedor"), 60)
            item["oficial"] = o.get("oficial") is True
            if o.get("importado") is True:
                item["importado"] = True
        ofertas.append(item)

    def valor_lista(p):
        """(rede, valor) de um preço da lista; online precisa de frete."""
        if not isinstance(p, dict):
            return None, None
        rid, preco = rede_id(p.get("rede")), money.numero(p.get("preco"))
        if not (rid and preco and preco >= money.PRECO_MINIMO):
            descarta("preço da lista sem loja ou valor")
            return None, None
        if cat_id != "online":
            clube, obs = money.numero(p.get("preco_clube")), text.texto(p.get("obs"), 60)
            if not (clube and clube < preco) and not obs:
                return rid, preco
            valor = {"preco": preco}
            if clube and clube < preco:
                valor["clube"] = clube
            if obs:
                valor["obs"] = obs
            return rid, valor
        frete = money.frete_item(p.get("frete"))
        if frete is None:
            descarta("preço online sem frete")
            return None, None
        valor = {"preco": preco, "frete": None, "carrinho": True} if frete == "carrinho" else {"preco": preco, "frete": frete}
        if money.inteiro(p.get("prazo_dias")) is not None:
            valor["prazo_dias"] = money.inteiro(p.get("prazo_dias"))
        if text.texto(p.get("obs"), 60):
            valor["obs"] = text.texto(p.get("obs"), 60)
        return rid, valor

    nomes = [config.nome_item(i) for i in (cfg.get("lista") or []) if config.nome_item(i)]
    lista = {}
    for it in bruto.get("lista") or []:
        if not isinstance(it, dict):
            continue
        original = shopping_list.casar_item(it, nomes)
        if not original:
            descarta("item que não está na lista")
            continue
        ent = lista.setdefault(original, {"precos": {}, "base": None, "tamanhos": [], "links": {}, "vistos": {}})
        for p in it.get("precos") or []:
            if isinstance(p, dict) and not p.get("rede") and it.get("rede"):
                p = dict(p, rede=it["rede"])
            rid, valor = valor_lista(p)
            if rid:
                ent["precos"][rid] = valor
                ent["vistos"][rid] = visto
                if text.fonte_ok(p.get("fonte")):
                    ent["links"][rid] = text.fonte_ok(p.get("fonte"))
        for x in it.get("similares") or []:  # mais em conta na mesma seção da loja (busca direta)
            m, preco, nome_s = (money.medida(x.get("quantidade"), x.get("unidade")), money.numero(x.get("preco")), text.texto(x.get("nome"), 80)) if isinstance(x, dict) else (None, None, None)
            rid = rede_id(x.get("rede")) if m and preco and nome_s else None
            if rid:
                ent.setdefault("similares", []).append(dict({"rede": rid, "nome": nome_s, "preco": preco, "quantidade": m[0], "unidade": m[1]},
                                                            **({"fonte": text.fonte_ok(x.get("fonte"))} if text.fonte_ok(x.get("fonte")) else {})))
        b = it.get("base") if isinstance(it.get("base"), dict) else {}
        base = money.medida(b.get("quantidade"), b.get("unidade"))
        if not base:
            continue
        if not ent["base"]:
            ent["base"] = {"quantidade": base[0], "unidade": base[1]}
            if base[1] == "un" and text.texto(b.get("rotulo"), 14):
                ent["base"]["rotulo"] = text.texto(b.get("rotulo"), 14).lower()
        bq, bu = ent["base"]["quantidade"], ent["base"]["unidade"]
        vistos = {(t["rede"], t["quantidade"]) for t in ent["tamanhos"]}
        for t in it.get("tamanhos") or []:
            if not isinstance(t, dict):
                continue
            m = money.medida(t.get("quantidade"), t.get("unidade") or bu)
            if not m or m[1] != bu:
                continue
            rid, valor = valor_lista(t)
            if not rid:
                continue
            if money.mesmo_tamanho(m[0], bq):  # é o tamanho da base: vale como preço da loja
                ent["precos"].setdefault(rid, valor)
                ent["vistos"].setdefault(rid, visto)
                if text.fonte_ok(t.get("fonte")):
                    ent["links"].setdefault(rid, text.fonte_ok(t.get("fonte")))
                continue
            ent["vistos"].setdefault(rid, visto)  # Também a que só tem outros tamanhos
            if (rid, m[0]) in vistos:
                continue
            vistos.add((rid, m[0]))
            tam = {"rede": rid, "quantidade": m[0]}
            if text.texto(t.get("embalagem"), 40):
                tam["embalagem"] = text.texto(t.get("embalagem"), 40)
            if isinstance(valor, dict):
                tam.update({k: valor[k] for k in ("preco", "frete", "prazo_dias", "carrinho") if k in valor})
            else:
                tam["preco"] = valor
            if text.fonte_ok(t.get("fonte")):
                tam["fonte"] = text.fonte_ok(t.get("fonte"))
            ent["tamanhos"].append(tam)
    # A loja do bairro que a resposta não localiza (sem endereço, longe, ou fora do mapa da casa) sai com as ofertas e os preços dela; as do mapa, as
    # mantidas, as indicadas e as de busca direta ficam
    if cat_id != "online" and visto["via"] == "web":
        com_mapa = bool((cfg.get("_mapa") or {}).get(cat_id))
        fora = {rid for rid, nome in redes.items() if rid not in lojas and not conhecida(nome) and (rid in barradas or com_mapa)}
        if fora:
            descartes["loja que não é do raio"] = len(fora)
            cupons[:] = [c for c in cupons if c["rede"] not in fora]
            ofertas[:] = [o for o in ofertas if o["rede"] not in fora]
            for v in lista.values():
                v["precos"] = {r: x for r, x in v["precos"].items() if r not in fora}
                v["tamanhos"] = [t for t in v["tamanhos"] if t["rede"] not in fora]
                if v.get("similares"):
                    v["similares"] = [x for x in v["similares"] if x["rede"] not in fora]
            for rid in fora:
                redes.pop(rid, None)
    lista = {k: v for k, v in lista.items() if v["precos"] or v["tamanhos"]}

    # só as redes que ficaram com loja, cupom, oferta ou preço; cada uma precisa de uma loja
    usadas = set(lojas) | {c["rede"] for c in cupons} | {o["rede"] for o in ofertas}
    usadas |= {r for v in lista.values() for r in list(v["precos"]) + [t["rede"] for t in v["tamanhos"]] + [x["rede"] for x in v.get("similares") or []]}
    redes = {k: v for k, v in redes.items() if k in usadas}
    online = cat_id == "online"
    for rid in redes:
        lojas.setdefault(rid, {"rede": rid, "distancia_km": None, "horario": "Entrega no seu CEP" if online else "",
                               "endereco": None, "fontes": ["Site", "App"] if online else ["Site"]})
        if online and not names.e_marketplace(redes[rid]):
            lojas[rid]["regional"] = True  # mercado da região que entrega, separado dos marketplaces

    n_precos = sum(len(v["precos"]) + len(v["tamanhos"]) for v in lista.values())
    settings.log(f"{cat_id}: {len(lojas)} loja(s), {len(ofertas)} oferta(s), {len(cupons)} cupom(ns), {n_precos} preço(s) da lista"
        + (" | descartados: " + ", ".join(f"{n} {m}" for m, n in descartes.items()) if descartes else ""))
    cat = settings.CATEGORIAS[cat_id]
    return {
        "id": cat_id, "nome": cat["nome"], "singular": cat["singular"],
        "redes": [{"id": rid, "nome": nome, "curto": nome[:16]} for rid, nome in redes.items()],
        "lojas": sorted(lojas.values(), key=lambda l: l["distancia_km"] if l["distancia_km"] is not None else 99),
        "cupons": cupons,
        "ofertas": ofertas,
        "contas": [{"rede": l["rede"], "libera": "Preços e cupons do clube da loja", "status": "pendente"}
                   for l in lojas.values() if "Clube" in l["fontes"]],
        # busca pelo site: o que foi procurado em quais lojas (o preço antigo dessas lojas para esses itens é trocado pelo novo)
        **({"_buscados": [text.norm(config.nome_item(i)) for i in (cfg.get("lista") or []) if config.nome_item(i)], "_redes_buscadas": sorted(redes)}
           if bruto.get("_via") == "site" else {}),
    }, lista


# ---------- similares guardados: o que a busca achou de parecido para cada item fica em /data/similares.json,
# para o item que volta à lista (ou os similares ligados de novo) já mostrar sem outra busca ----------
MAX_SIMILARES_SALVOS = 300


def guardar_similares(itens):
    """Guarda os similares de cada item do ofertas.json gravado agora (item_ofertas), com a data da busca."""
    achados = {text.norm(i["produto"]): i for i in itens if isinstance(i, dict) and i.get("produto") and i.get("similares")}
    if not achados:
        return
    with state._similares_trava:
        reg = data_files.ler_json(state.SIMILARES_FILE, {}) or {}
        for k, i in achados.items():
            if (reg.get(k) or {}).get("itens") != i["similares"][:6]:  # os mesmos de antes (o que a busca manteve): fica a data deles
                reg[k] = {"produto": i["produto"], "em": dates.hoje_br(), "itens": i["similares"][:6]}
        if len(reg) > MAX_SIMILARES_SALVOS:  # ficam os mais recentes
            reg = dict(sorted(reg.items(), key=lambda kv: str(kv[1].get("em") or ""))[-MAX_SIMILARES_SALVOS:])
        data_files.gravar_json(state.SIMILARES_FILE, reg)


def similares_salvos(cfg):
    """{nome do item: {em, itens}} dos itens da lista e do histórico (o que volta à lista já vem com eles) que têm similares guardados (vai para a
    página)."""
    reg = data_files.ler_json(state.SIMILARES_FILE, {}) or {}
    out = {}
    for i in (cfg.get("lista") or []) + (cfg.get("historico") or []):
        nome = config.nome_item(i)
        g = reg.get(text.norm(nome)) if nome else None
        if isinstance(g, dict) and isinstance(g.get("itens"), list) and g["itens"] and dates.data_ok(str(g.get("em") or "")):
            out[nome] = {"em": g["em"], "itens": g["itens"]}
    return out


def juntar_item(dest, ent):
    """Junta o que uma categoria achou para um item da lista ao que as outras já acharam."""
    if ent.get("similares"):
        dest.setdefault("similares", []).extend(ent["similares"])
    b, nb = dest.get("base"), ent.get("base")
    links, dlinks = ent.get("links") or {}, dest.setdefault("links", {})
    # o dia de cada loja é o do preço no tamanho de sempre; A que só tem outros tamanhos, o deles
    vistos = {r: v for r, v in (ent.get("vistos") or {}).items() if r in ent["precos"] or r not in dest["precos"]}
    dvistos = dest.setdefault("vistos", {})
    if not b and nb:
        dest["base"] = b = nb
    # O preço que veio sem tamanho, com o item tendo um, fica à parte ("tamanho"): fora do mais barato, da economia e do por litro
    ap, eap = dest.setdefault("a_parte", {}), ent.get("a_parte") or {}
    if not (b and nb) or (nb["unidade"] == b["unidade"] and money.mesmo_tamanho(nb["quantidade"], b["quantidade"])):
        dest["precos"].update(ent["precos"])
        dlinks.update(links)
        dvistos.update(vistos)
        for rid in ent["precos"]:
            if (b and not nb) or eap.get(rid) == "tamanho":
                ap[rid] = "tamanho"
            else:
                ap.pop(rid, None)
        if b and nb:
            dest["tamanhos"] += ent["tamanhos"]
        return
    if nb["unidade"] != b["unidade"]:
        if "un" not in (nb["unidade"], b["unidade"]):  # 1.110.2 (a simulação: o leite em pó no item de litro): é outro produto
            return
        dest["precos"].update(ent["precos"])  # em unidades: o título não disse o tamanho, não dá para comparar
        dlinks.update(links)
        dvistos.update(vistos)
        ap.update({rid: "tamanho" for rid in ent["precos"]})
        return
    # esta categoria usou outro tamanho como base: os preços dela viram tamanhos
    dvistos.update({r: v for r, v in vistos.items() if r not in dest["precos"]})
    for rid, v in ent["precos"].items():
        t = {"rede": rid, "quantidade": nb["quantidade"]}
        if isinstance(v, dict):
            t.update({k: v[k] for k in ("preco", "frete", "prazo_dias", "carrinho") if k in v})
        else:
            t["preco"] = v
        if links.get(rid):
            t["fonte"] = links[rid]
        dest["tamanhos"].append(t)
    for t in ent["tamanhos"]:
        if money.mesmo_tamanho(t["quantidade"], b["quantidade"]):
            v = {k: t[k] for k in ("preco", "frete", "prazo_dias", "carrinho") if k in t}
            dest["precos"].setdefault(t["rede"], v if "frete" in v else v["preco"])
            if t.get("fonte"):
                dlinks.setdefault(t["rede"], t["fonte"])
        else:
            dest["tamanhos"].append(t)


# Onde comprar cada item. Com um setor escolhido na lista, só as lojas dele (e as online) contam para o item: nada se compara entre setores (o álcool
# de 30 ml da farmácia não é o galão de 5 L do atacado)
SETORES = ("mercados", "farmacias", "petshops")


def setores_da_lista(cfg):
    """{nome do item (normalizado): setor} dos itens da lista com um setor escolhido."""
    return {text.norm(config.nome_item(i)): i["setor"] for i in (cfg or {}).get("lista") or []
            if isinstance(i, dict) and i.get("setor") in SETORES and config.nome_item(i)}


def cat_da_rede(rid):
    """A categoria de uma loja pelo começo do id (merc-, farm-, pets-, onli-)."""
    return next((c for c in settings.CATEGORIAS if str(rid or "").startswith(c[:4] + "-")), None)


def so_do_setor(ent, setor):
    """O que uma categoria achou para o item, só com as lojas do setor e as online (None se não sobra nada)."""
    ok = lambda rid: cat_da_rede(rid) in (setor, "online")  # noqa: E731
    out = dict(ent, precos={r: v for r, v in (ent.get("precos") or {}).items() if ok(r)},
               tamanhos=[t for t in ent.get("tamanhos") or [] if isinstance(t, dict) and ok(t.get("rede"))],
               links={r: v for r, v in (ent.get("links") or {}).items() if ok(r)},
               vistos={r: v for r, v in (ent.get("vistos") or {}).items() if ok(r)})
    if ent.get("similares"):
        out["similares"] = [x for x in ent["similares"] if isinstance(x, dict) and ok(x.get("rede"))]
    return out if out["precos"] or out["tamanhos"] or out.get("similares") else None


def juntar_categorias(parciais, setores=None):
    """Junta os itens da lista de todas as categorias usando, para cada um, a base com mais preços. setores: os
    setores escolhidos na lista (setores_da_lista): o item fica só com as lojas do setor dele e as online."""
    lista = {}
    for prod in dict.fromkeys(p for parcial in parciais for p in parcial):
        ents = [parcial[prod] for parcial in parciais if prod in parcial]
        setor = (setores or {}).get(text.norm(prod))
        if setor:
            ents = [e for e in (so_do_setor(e, setor) for e in ents) if e]
            if not ents:
                continue
        votos = {}
        for e in ents:
            if e.get("base"):
                k = (e["base"]["unidade"], e["base"]["quantidade"])
                votos[k] = votos.get(k, 0) + len(e["precos"]) + 0.5
        dest = {"precos": {}, "base": None, "tamanhos": [], "links": {}, "vistos": {}}
        if votos:
            un, q = max(votos, key=votos.get)
            dest["base"] = next(e["base"] for e in ents if e.get("base") and (e["base"]["unidade"], e["base"]["quantidade"]) == (un, q))
        for e in ents:
            juntar_item(dest, e)
        lista[prod] = dest
    return lista


def sem_repetir_tamanhos(tams):
    """O mesmo produto da mesma loja vinha uma vez por busca: fica o mais recente (o último)."""
    unicos = {}
    for t in tams:
        if isinstance(t, dict) and money.numero(t.get("preco")) and money.qtd_ok(t.get("quantidade")):
            k = (t.get("rede"), round(float(t["quantidade"]), 4), text.norm(t.get("obs") or t.get("nome") or ""))
            unicos.pop(k, None)
            unicos[k] = t
    return list(unicos.values())


def precos_de_costume():
    """{produto sem acento: o preço de costume} do histórico de preços: a mediana do mais barato de cada dia, nos últimos 60
    dias, de quem tem 3 dias ou mais (sem o de hoje, que é o que se confere)."""
    hist, out, hoje = data_files.ler_json(price_history.PRECOS_DIA, {}) or {}, {}, dates.hoje_br()
    de = (datetime.strptime(hoje, "%Y-%m-%d") - timedelta(days=60)).strftime("%Y-%m-%d")
    for k, h in hist.items() if isinstance(hist, dict) else []:
        dias = (h.get("dias") if isinstance(h, dict) else None) or {}
        ps = sorted(money.numero(v[0]) for d, v in dias.items() if de <= d < hoje and isinstance(v, list) and v and money.numero(v[0]))
        if len(ps) > 2:
            out[k] = ps[len(ps) // 2]
    return out


def fora_do_comum(ent, ja=(), costume=None):
    """{rede: "kit"} do preço por quilo ou litro mais de 3 vezes a mediana dos outros do item (as outras lojas e
    os outros tamanhos): deve ser um kit ou uma caixa que a busca não entendeu; fica fora do mais barato e da economia.
    E "baixo" o que não
    chega a um terço de todos os outros e também foge do de costume do item (costume, do histórico); sem histórico, o que foge de
    duas lojas de rua que concordam entre si, ou o 30 vezes menor (nenhum kit tem tanto). Entre duas lojas de rua sem histórico não
    dá para saber qual está errado: "confira"."""
    q = money.qtd_ok((ent.get("base") or {}).get("quantidade"))
    if not q:
        return {}
    pus = {}
    for rid, v in ent["precos"].items():
        p = money.numero(v.get("preco") if isinstance(v, dict) else v)
        if p and rid not in ja:
            pus[rid] = p / q
    tams = [(t.get("rede"), money.numero(t.get("preco")) / money.qtd_ok(t.get("quantidade"))) for t in ent.get("tamanhos") or []
            if isinstance(t, dict) and money.numero(t.get("preco")) and money.qtd_ok(t.get("quantidade"))]
    out, rua = {}, lambda r: cat_da_rede(r) != "online"
    for rid, pu in sorted(pus.items(), key=lambda x: x[1]):  # do mais baixo para cima
        outros = [(r, x) for r, x in list(pus.items()) + tams if r != rid and r not in out]
        if not outros or min(x for _, x in outros) <= 3 * pu:
            break
        de_rua = [x for r, x in outros if rua(r)]
        if costume:
            baixo = pu < costume / q / 3
        else:
            baixo = min(x for _, x in outros) > 30 * pu or (len(de_rua) > 1 and max(de_rua) <= 3 * min(de_rua))
        if not baixo:
            break
        out[rid] = "baixo"
    pus = {r: x for r, x in pus.items() if r not in out}
    for rid, pu in pus.items():
        outros = sorted([(x, r) for r, x in pus.items() if r != rid] + [(x, r) for r, x in tams])
        if outros:
            n = len(outros)
            med = outros[n // 2][0] if n % 2 else (outros[n // 2 - 1][0] + outros[n // 2][0]) / 2
            if pu > 3 * med:
                out[rid] = "confira" if n == 1 and not costume and rua(rid) and rua(outros[0][1]) and outros[0][1] != rid else "kit"
    return out


def item_ofertas(prod, ent, costume=None):
    out = {"produto": prod, "precos": ent["precos"]}
    links = {r: u for r, u in (ent.get("links") or {}).items() if r in ent["precos"]}
    if links:
        out["links"] = links
    com = set(ent["precos"]) | ({t.get("rede") for t in ent["tamanhos"] if isinstance(t, dict)} if ent.get("base") else set())
    vistos = {r: v for r, v in (ent.get("vistos") or {}).items() if r in com}
    if vistos:
        out["vistos"] = vistos
    if ent.get("base"):
        out["base"] = ent["base"]
        ap = {r: v for r, v in (ent.get("a_parte") or {}).items() if r in ent["precos"] and v == "tamanho"}
        ap.update(fora_do_comum(ent, ap, (costume or {}).get(text.norm(prod))))
        if ap and len(ap) < len(ent["precos"]):  # todos à parte: nenhum dá para comparar, ficam como estão
            out["a_parte"] = ap
        if ent["tamanhos"]:
            por_un = lambda t: (t["preco"] + (t.get("frete") or 0)) / t["quantidade"]  # noqa: E731
            out["tamanhos"] = sorted(sem_repetir_tamanhos(ent["tamanhos"]), key=por_un)[:12]
    if ent.get("similares"):
        unicos_s = {}
        for x in ent["similares"]:  # o mesmo produto da mesma loja: fica o mais recente
            if isinstance(x, dict) and money.numero(x.get("preco")) and money.qtd_ok(x.get("quantidade")):
                unicos_s.pop((x.get("rede"), text.norm(x.get("nome") or "")), None)
                unicos_s[(x.get("rede"), text.norm(x.get("nome") or ""))] = x
        out["similares"] = sorted(unicos_s.values(), key=lambda x: x["preco"] / x["quantidade"])[:6]
    return out


def unicos(cands):
    """Os mesmos produtos de duas buscas (um lado e o outro do "ou"): cada link uma vez."""
    vistos, out = set(), []
    for c in cands:
        if c.get("link") not in vistos:
            vistos.add(c.get("link"))
            out.append(c)
    return out

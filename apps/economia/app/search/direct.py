"""Perguntar o preço às lojas com busca direta."""

from ai import meaning
from data import config
from helpers import money, text_economia as text
from integrations import mercado_livre
from matching import another_product, barcodes, loose, match, sections, size, vocabulary
from search import brands, focused, results, silent_stores
from services import not_this, shopping_list, tastes
import settings
import state
from stores import direct as stores_direct


def direct_search(cfg, items=None, cats=("mercados",), relax=False):
    """Pergunta a cada loja com busca direta o preço de cada item da lista. Devolve [(categoria, parcial)]."""
    names = items or shopping_list.list_names(cfg)
    vet, rivals = meaning._meaning_of(cfg), shopping_list.list_names(cfg)  # O sentido, só com ele ligado
    if not names or not cfg.get("cep"):
        return []
    every_one = {k: v for k, v in stores_direct.all_direct().items() if (v.get("categoria") or "mercados") in cats or not v.get("da_casa")}
    findings, stores, yeses = {}, {}, {}  # categoria -> item -> loja -> [candidatos]; categoria -> lojas; similares do mesmo jeito
    similars = {}  # Item -> loja -> achado pela busca solta
    with_sim = barcodes.wants_similar(cfg)
    relax = relax and len(names) <= focused.MAX_FOCUSED  # A busca solta, só no Buscar item (veja relaxed_terms)
    ean_item = barcodes.list_eans(cfg)  # o código de barras lido na hora de pôr na lista
    for name, e in ean_item.items():
        barcodes.store_matched(name, [e])
    departments = results.list_departments(cfg)
    pend, of_stores = [], {}  # A busca solta que falta, (loja, item, códigos de barras); loja -> (loja, categoria, região, unidade)
    for k, store, cat_id, reg, measure_unit in brands._zip_direct(cfg, cats, every_one):  # O mesmo laço do Escolher a marca
        state.SEARCH["etapa"] = "preços no site · " + store["nome"]
        of_stores[k] = (store, cat_id, reg, measure_unit)
        errors, answered = 0, False  # Os erros seguidos (o DESISTE)
        for name in names:
            if errors >= silent_stores.GIVES_UP:
                silent_stores._searched(name, store["nome"], "falhou")
                continue
            try:
                alts = vocabulary.alternatives(name)  # "coxinha da asa ou asinha": busca cada lado
                res = results.uniques([c for a in alts for c in stores_direct.search_vtex(k, a, reg)])
                errors, answered = 0, True
                cand = loose._home_search(name, res, vet, rivals, monday=True)
                cores = [t for t in (match.core_term(a) for a in alts) if t]
                if not cand and cores:  # "álcool perfumado": busca "álcool" e fica com os que combinam
                    res = results.uniques(res + [c for t in cores for c in stores_direct.search_vtex(k, t, reg, 40)])
                    cand = loose._home_search(name, res, vet, rivals, monday=True)
                if not cand:  # «Biscoito maisena» na loja que escreve «Bolacha»
                    for other in another_product.other_terms(name):
                        res = results.uniques(res + stores_direct.search_vtex(k, other, reg))
                        cand = loose._home_search(name, res, vet, rivals, monday=True)
                        if cand:
                            break
                if not cand and vocabulary.fix_text(name):  # "Álcool de lompeza": busca como "Álcool de limpeza"
                    fixed = vocabulary.fix_text(name)
                    res2 = stores_direct.search_vtex(k, fixed, reg)
                    cand = loose._home_search(fixed, res2, vet, rivals, monday=True)
                    res = results.uniques(res + res2)
                eans = set((barcodes.matched().get(text.norm(name)) or {}).get("eans") or [])
                e_item = ean_item.get(text.norm(name))
                if e_item and not any(c.get("ean") == e_item for c in res):  # o produto do código de barras, pelo próprio código
                    res = results.uniques(res + [c for c in stores_direct.search_vtex(k, e_item, reg, 5) if c.get("ean") == e_item])
                cand += [c for c in res if c.get("ean") in eans and c not in cand]  # o mesmo produto achado antes, por código de barras
                cand, firm = sections.filter_section(name, k, cand, eans, departments.get(text.norm(name)), cat_id)
                if relax and not cand:  # Nada pelo nome: a busca solta (depois, quando se sabe a categoria do item)
                    pend.append((k, name, eans))
                    continue
                if relax:  # O galão e o fardo, quando só vieram as embalagens pequenas
                    cand = results.uniques(cand + loose._largest_items(k, name, reg, cand))
                silent_stores._searched(name, store["nome"], "achou" if cand else "nada")
                # só o casamento firme (nome ou vocabulário inicial) ensina o código de barras e a seção
                barcodes.store_matched(name, [c.get("ean") for c in firm], k, [c.get("secao") for c in firm])
                if cand and text.norm(name) in with_sim:
                    s = sections.vtex_similar(k, reg, name, cand)
                    if s:
                        yeses.setdefault(cat_id, {}).setdefault(name, {})[k] = s
            except Exception as e:  # noqa: BLE001
                settings.log(f"busca direta {store['nome']} '{name}': {e}")
                silent_stores._searched(name, store["nome"], "falhou")
                errors += silent_stores._error_weight(e)
                continue
            if cand:
                findings.setdefault(cat_id, {}).setdefault(name, {})[k] = cand
                similars.setdefault(name, {})[store["nome"]] = False
        if errors >= silent_stores.GIVES_UP or not answered:
            silent_stores._went_mute(store["nome"])
        stores.setdefault(cat_id, []).append({"rede": store["nome"], "endereco": measure_unit or None, "distancia_km": None, "site": store["site"], "fontes": ["Site"]})
    # com a categoria do item (a escolhida ou a das lojas que mais o acharam pelo nome), sai o achado numa seção de bicho ou de saúde que
    # não é dele, e a busca solta fica só nas lojas da categoria do item
    eans_of = {name: set((barcodes.matched().get(text.norm(name)) or {}).get("eans") or []) for name in names}

    def prune(filter_sel, drop):
        """Tira de cada loja o que o filtro não deixa; a loja que fica sem nada vai para a busca solta (soltar) ou fica sem."""
        for cat_id, by_item in findings.items():
            for name, by_store in by_item.items():
                for k in list(by_store):
                    stays = filter_sel(name, cat_id, by_store[k])
                    if len(stays) < len(by_store[k]):
                        by_store[k] = stays
                    if not stays:
                        del by_store[k]
                        similars[name][of_stores[k][0]["nome"]] = False
                        if relax and drop:
                            pend.append((k, name, eans_of[name]))
                        else:
                            silent_stores._searched(name, of_stores[k][0]["nome"], "nada")
    # o tipo do item em segundo, depois de outro tipo («Pão Bisnaguinha»), só vale quando nenhuma loja tem o item com o tipo na
    # frente: aí o «Lenço desinfetante» é outro produto
    front = {name for by_item in findings.values() for name, by_store in by_item.items()
              if any(match.kind_in_front(name, c) for cs in by_store.values() for c in cs)}
    prune(lambda name, cat_id, cs: [c for c in cs if name not in front or c.get("ean") in eans_of[name] or match.kind_in_front(name, c)], False)
    # o tipo com um "de|em <x>" ou um uso que os nomes vistos não decidem sai quando outra loja tem o tipo sem isso (o «Abacaxi Pérola»)
    simple = {name for by_item in findings.values() for name, by_store in by_item.items()
               if any(not match.over_qualified(name, c) for cs in by_store.values() for c in cs)}
    match.SIMPLE_FOUND.update({text.norm(name): name in simple for name in names})  # a Shopee, logo depois, faz o mesmo
    prune(lambda name, cat_id, cs: [c for c in cs if name not in simple or c.get("ean") in eans_of[name] or not match.over_qualified(name, c)], False)
    found_cat, secs = {}, {}
    for cat_id, by_item in findings.items():
        for name, by_store in by_item.items():
            for k, cs in by_store.items():
                found_cat.setdefault(name, {}).setdefault(cat_id, set()).add(k)
                secs.setdefault(name, []).extend(c.get("secao") for c in cs)
    cat_item = {name: sections.item_category(name, departments, found_cat.get(name), secs.get(name)) for name in names}
    prune(lambda name, cat_id, cs: sections.without_outside_section(name, cs, eans_of[name], cat_item[name], cat_id), True)
    cats_ok = {name: {cat_item[name]} | {c for c, by_item in findings.items() if by_item.get(name)} for name in names}
    for k, name, eans in pend:
        store, cat_id, reg, _ = of_stores[k]
        if store["nome"] in silent_stores.SILENT_STORES:
            silent_stores._searched(name, store["nome"], "falhou")
            continue
        cand = []
        if not cat_item[name] or cat_id in cats_ok[name] or cat_id not in results.DEPARTMENTS:
            state.SEARCH["etapa"] = "preços no site · " + store["nome"]
            try:  # cada vez mais solto (relaxed_terms), e o que vier é parecido; não ensina o código de barras nem a seção
                cand, _ = sections.filter_section(name, k, loose.relax_vtex(k, name, reg), eans, cat_item[name], cat_id)
                if cand and text.norm(name) in with_sim:
                    s = sections.vtex_similar(k, reg, name, cand)
                    if s:
                        yeses.setdefault(cat_id, {}).setdefault(name, {})[k] = s
            except Exception as e:  # noqa: BLE001
                settings.log(f"busca direta {store['nome']} '{name}': {e}")
                silent_stores._searched(name, store["nome"], "falhou")
                continue
        silent_stores._searched(name, store["nome"], "achou" if cand else "nada")
        if cand:
            findings.setdefault(cat_id, {}).setdefault(name, {})[k] = cand
            similars.setdefault(name, {})[store["nome"]] = True
    for k, (store, cat_id, _, measure_unit) in of_stores.items():
        n = sum(1 for by_store in (findings.get(cat_id) or {}).values() if k in by_store)
        settings.log(f"busca direta {store['nome']}{' (' + measure_unit + ')' if measure_unit else ''}: {n} de {len(names)} item(ns) com preço")
    loose.store_similar(similars)
    out = []
    cfg_items = dict(cfg, lista=[{"produto": n} for n in names])
    for cat_id, ls in stores.items():
        raw_list, offers = [], []
        for name, by_store in (findings.get(cat_id) or {}).items():
            s = {every_one[k]["nome"]: v for k, v in ((yeses.get(cat_id) or {}).get(name) or {}).items()}
            ent, ofs = build_item(name, {every_one[k]["nome"]: cands for k, cands in by_store.items()}, similar=s)
            raw_list.append(ent)
            offers += ofs
        out.append(results.normalize(cat_id, {"lojas": ls, "cupons": [], "ofertas": offers, "lista": raw_list, "_via": "site"}, cfg_items))
    return out


def _most_common(cands):
    account = {}
    for c in cands:
        if c["tam"]:
            account[c["tam"]] = account.get(c["tam"], 0) + 1
    return max(account, key=lambda t: (account[t], -t[0])) if account else None


def _usual_size(wanted, by_network):
    """(os produtos que servem, com a medida do jeito que o item é contado; o tamanho de sempre; se ele é o da loja, e não o do nome do item)."""
    by_network = {r: [dict(c, tam=size.in_units(wanted, size.read(c["nome"]), c["tam"])) for c in cs] for r, cs in by_network.items()}
    if wanted.capacity:  # o saco de 50 L: os que dizem 50 L; sem nenhum, os que não dizem quanto cabe; e só então os outros
        for holds in (lambda got: got.capacity and size.same_capacity(wanted, got), lambda got: not got.capacity):
            same = {r: [c for c in cs if holds(size.read(c["nome"]))] for r, cs in by_network.items()}
            if any(same.values()):
                by_network = same
                break
    every_one = [c for cs in by_network.values() for c in cs]
    base = wanted.total
    if not size.in_pieces(wanted):
        return by_network, base or _most_common(every_one), False
    # «Papel higiênico 12 rolos»: primeiro o pacote com os mesmos rolos, e só depois os metros
    rolls = _most_common([c for c in every_one if c["tam"] and c["tam"][1] == "m" and size.fits(wanted, size.read(c["nome"]), c["tam"])])
    if rolls:
        return {r: [c for c in cs if not c["tam"] or not money.same_size(c["tam"][0], rolls[0]) or size.fits(wanted, size.read(c["nome"]), c["tam"])]
                for r, cs in by_network.items()}, rolls, False
    # «Banana 6 unidades» na loja que só vende por quilo: vale a medida da loja, e o preço diz qual é
    if not any(c["tam"] and c["tam"][1] == "un" for c in every_one):
        base = _most_common(every_one)
        return by_network, base, bool(base)
    return by_network, base, False


def build_item(name, by_network, shipping=None, similar=None):
    """Os produtos achados para um item da lista, de uma ou mais lojas, no formato da busca: o preço no tamanho de
    sempre, os outros tamanhos e as promoções. frete="carrinho" para loja online que só mostra o frete no carrinho."""
    hated = tastes.home_tastes().get("odiados")
    by_network = {r: tastes.not_hated(cs, hated, name) for r, cs in ((r, mercado_livre.filter_ml(name, [c for c in cs if c["preco"] >= money.MIN_PRICE]))
                                                                     for r, cs in by_network.items()) if cs}
    refused = not_this.refused_of(next((i for i in config.raw_config().get("lista") or [] if isinstance(i, dict) and text.norm(config.name_of_item(i)) == text.norm(name)), None))
    by_network = {r: not_this.kept_ones(cs, refused, r) for r, cs in by_network.items()} if refused else by_network
    by_network, base, of_store = _usual_size(size.read(name), by_network)
    extra = {"frete": shipping} if shipping is not None else {}

    def _ex(c):
        e = dict(extra)
        if c.get("frete") is not None:
            e["frete"] = c["frete"]
        if c.get("prazo_dias") is not None:
            e["prazo_dias"] = c["prazo_dias"]
        return e

    def _whole(c):
        """O nome inteiro, quando o curto não o traz: sem ele, um produto odiado depois da busca não seria reconhecido."""
        return {} if text.norm(c["nome"]) in text.norm(c.get("curto") or c["nome"]) else {"nome": c["nome"]}

    price_values, sizes, offers = [], [], []
    for network, cands in by_network.items():
        equal = [c for c in cands if c["tam"] and c["tam"][1] == base[1] and money.same_size(c["tam"][0], base[0])] if base else cands
        if equal:
            c = min(equal, key=lambda x: x["preco"])
            price_values.append(dict({"rede": network, "preco": c["preco"], "obs": c.get("curto") or c["nome"], "fonte": c["link"]}, **_ex(c), **_whole(c)))
        if base:
            other_items = sorted((c for c in cands if c["tam"] and c["tam"][1] == base[1] and c not in equal), key=lambda x: x["preco"] / x["tam"][0])
            for c in other_items[:4]:
                sizes.append(dict({"rede": network, "embalagem": (c.get("curto") or c["nome"])[:40], "quantidade": c["tam"][0], "unidade": c["tam"][1],
                                      "preco": c["preco"], "fonte": c["link"]}, **_ex(c), **_whole(c)))
        for c in cands[:3]:
            if c.get("de"):
                offers.append(dict({"rede": network, "produto": c["nome"], "preco_normal": c["de"], "preco_oferta": c["preco"], "tipo": "promo",
                                     "fonte": c["link"], "tamanho": {"quantidade": c["tam"][0], "unidade": c["tam"][1]} if c["tam"] else None}, **_ex(c)))
    ent = {"produto": name, "precos": price_values, "tamanhos": sizes}
    yes = [dict({"rede": network, "nome": c["nome"][:80], "preco": c["preco"], "quantidade": c["tam"][0], "unidade": c["tam"][1], "fonte": c["link"]}, **extra)
           for network, cs in (similar or {}).items() for c in cs if c.get("tam")]
    if yes:
        ent["similares"] = yes
    if base:
        ent["base"] = {"quantidade": base[0], "unidade": base[1], **({"da_loja": True} if of_store else {})}
    return ent, offers

"""Ferramentas: lojas, cupons e clubes."""
import secrets

from services import invoice_programs, spending_limit, vouchers
from ai import search_prompts
from assistant import common, contact_tools, own_price_tools
from data import config, export
from helpers import dates, money, text_economia as text
from matching import aisles
from integrations import google_routes, postal_code, serpapi, store_rating, tomtom
from search import silent_stores
from services import cheapest, fits_money, month_limit, offers, popular_pharmacy, restock, shopping_account, shopping_list, travel
import settings
from stores import names, site_age, store_list
from assistant import schema
from shared.text_sizes import NAME

MAX_COUPONS = 20


def _apply_store(cfg, network, active, keep=False, mkt=None):
    """Mais › Lojas: inativa, a rede vai para lojas.ignorar; ativa, sai de lá (e, a de fora do raio, fica em lojas.manter).
    A loja online (mkt, o id dela) sai das marcadas e volta para elas, como na tela: deixada pelo CorrerIA, a busca seguia nela."""
    lj = cfg.setdefault("lojas", {})
    ign = [r for r in lj.get("ignorar") or [] if r != network]
    man = [r for r in lj.get("manter") or [] if r != network]
    if mkt:
        cfg["online"] = dict(cfg.get("online") or {}, marketplaces=[m for m in search_prompts.marked_mkts(cfg) if m != mkt] + ([mkt] if active else []))
        if active:  # como o market_brand da página: as linhas da loja saem das escondidas, menos a loja dentro do iFood ou do Rappi
            ign = [r for r in ign if not str(r).startswith("onli-") or names.mkt_id(str(r)[5:].replace("-", " ")) != mkt or str(r).startswith(("onli-ifood-", "onli-rappi-"))]
    if not active:
        ign.append(network)
    elif keep and not mkt:
        man.append(network)
    lj["ignorar"], lj["manter"] = ign, man


def _tool_stores(a, cfg, of):
    info, is_tracking = export.followed_networks(cfg, of)
    cat = a.get("categoria") if a.get("categoria") in schema.CORRERIA_CATS else None
    if not info:
        return "Nenhuma loja: a primeira busca do EconomIA é que acha as lojas perto do CEP. Comece uma com economia_buscar_agora."
    active, inactive_list, silent_list, rows_of = [], [], silent_stores.no_response(), contact_tools.rows_by_store(of)
    for rid, i in sorted(info.items(), key=lambda x: (str(x[1]["tipo"]), x[1]["dist"] is None, x[1]["dist"] or 0, text.norm(x[1]["nome"]))):
        if cat and i["cat"] != cat:
            continue
        row = f'- {i["nome"]} ({i["tipo"]}' + (f', {str(round(i["dist"], 1)).replace(".", ",")} km' if money.number(i["dist"]) else "") + ")"
        if is_tracking(rid) and text.norm(i["nome"]) in silent_list:
            row += f": sem resposta desde {dates.br_date(silent_list[text.norm(i['nome'])])[:5]}"
        elif is_tracking(rid) and i["cat"] != "online" and (said := contact_tools.contact_txt(cfg, rid, rows_of.get(rid), i["nome"])):
            row += f": {said}"
        if has := _has_there(cfg, rid, i["nome"]):
            row += f"; a casa tem ali: {has}"
        (active if is_tracking(rid) else inactive_list).append(row)
    none_found = cat in (None, "online") and "online" in (cfg.get("categorias") or settings.CATEGORIES) and not search_prompts.marked_mkts(cfg)
    if not active and not inactive_list:
        return search_prompts.NO_ONLINE_STORE if none_found else "Nenhuma loja desse tipo na última busca."
    return "\n".join([f"Acompanhadas ({len(active)}):"] + (active or ["- nenhuma"]) + ([f"Inativas ({len(inactive_list)}):", *inactive_list] if inactive_list else [])
                     + ([search_prompts.NO_ONLINE_STORE] if none_found else []))


def _aisles_of(a, cfg, network, label):
    """A Ordem dos corredores de uma loja; vazia, ela volta à de sempre."""
    ids = {text.norm(n): i for i, n in aisles.AISLE_NAMES.items()}
    said = [ids.get(text.norm(n)) for n in a["corredores"] if str(n or "").strip()] if isinstance(a["corredores"], list) else [None]
    if None in said:
        raise schema.ToolError("corredores: uma lista com " + ", ".join(aisles.AISLE_NAMES.values()) + ".")
    stores = cfg.setdefault("lojas", {})
    kept = stores["corredores"] = {k: v for k, v in (stores.get("corredores") or {}).items() if k != network}
    if said:
        kept[network] = list(dict.fromkeys(said))
    order = [aisles.AISLE_NAMES[i] for i in aisles.order(cfg, network) if i != aisles.OTHERS]
    return f"{label}, os corredores nesta ordem: {', '.join(order)}." if said else f"{label}: a ordem dos corredores de sempre.", \
        common._redoes("mudar_loja", {"loja": a["loja"], **({"categoria": a["categoria"]} if a.get("categoria") else {}), "corredores": [aisles.AISLE_NAMES[i] for i in said]}, label)
def _has_there(cfg, store, name):
    """O que a casa tem nesta loja, como na linha O que eu tenho aqui da tela. A carteirinha fica de fora: o número dela não sai da casa."""
    pct = money.discount_pct(cfg, store, name)
    coupons = sum(1 for c in cfg.get("cupons_meus") or [] if isinstance(c, dict) and c.get("rede") == store and not c.get("usado") and not (c.get("valido_ate") and c["valido_ate"] < dates.today_br()))
    return ", ".join(x for x in ("clube" if store in (cfg.get("clubes") or []) else "", f"{str(pct).replace('.', ',').removesuffix(',0')}% de desconto" if pct else "", *map(vouchers.said, vouchers.accepted_at(cfg, store)),
                                 f"{coupons} {'cupom' if coupons == 1 else 'cupons'}" if coupons else "") if x)




def _tool_change_store(a, cfg, of):
    name = " ".join(str(a.get("loja") or "").split())[:NAME]
    if not name:
        raise schema.ToolError('Falta "loja": o nome da loja, como em economia_lojas.')
    if not isinstance(a.get("acompanhar"), bool) and a.get("nao_compro") is None and a.get("corredores") is None and not contact_tools.asked(a) and a.get("aceita_vale") is None:
        raise schema.ToolError('Falta "acompanhar": true (volta a acompanhar) ou false (deixa de acompanhar), "nao_compro": o que a casa não compra ali, "corredores": a ordem deles, o telefone e o horário, ou "aceita_vale": os vales que passam ali.')
    info, is_tracking = export.followed_networks(cfg, of)
    outside = {}
    finds = lambda: common.stores_named(info, info, name, a.get("categoria"))  # noqa: E731
    found = finds()
    if not found and "online" in (cfg.get("categorias") or settings.CATEGORIES):
        # A loja online que a última busca não trouxe: a desmarcada sai da busca, e o CorrerIA precisa achá-la para voltar
        outside = {"onli-" + text.slug(m, 30): {"nome": m, "tipo": "Online", "cat": "online", "dist": None, "loja": False, "regional": False} for m in store_list.MARKETPLACES.values()}
        info.update(outside)
        found = finds()
    if not found:
        raise schema.ToolError(f'Não achei a loja "{name}". Veja os nomes em economia_lojas.')
    if len(found) > 1:
        raise schema.ToolError(common.which_store(info, found) + (" Mande também a categoria." if len({text.norm(info[r]["nome"]) for r in found}) < len(found) else ""))
    network, wants = found[0], a.get("acompanhar")
    label = common.store_label(info, network)
    if a.get("nao_compro") is not None:
        return own_price_tools.not_bought_here(a, cfg, network, label)
    if a.get("corredores") is not None:
        return _aisles_of(a, cfg, network, label)
    if a.get("aceita_vale") is not None:
        kept = vouchers.keep(cfg, network, a["aceita_vale"] if isinstance(a["aceita_vale"], list) else [a["aceita_vale"]])
        return (f"{label}: aceita {text.join_and(vouchers.said(v) for v in kept)}." if kept else f"{label}: nenhum vale da casa passa ali."), common._redoes("mudar_loja", {"loja": a["loja"], **({"categoria": a["categoria"]} if a.get("categoria") else {}), "aceita_vale": kept}, label)
    if contact_tools.asked(a):
        return contact_tools.change_contact(a, cfg, of, network, label)
    if is_tracking(network) == wants:
        return f'{label} já {"é acompanhada" if wants else "está inativa"}.', None
    mkt = names.mkt_id(info[network]["nome"]) if info[network]["cat"] == "online" else None
    _apply_store(cfg, network, wants, keep=True, mkt=mkt)
    if wants and not outside and not export.followed_networks(cfg, of)[1](network):
        raise schema.ToolError(f'{label} não volta por aqui: o tipo de loja dela está desligado (Configurações › Casa) ou a opção dela em Mais › Lojas › Online.')
    return (f'{label}: ' + ("acompanhada de novo; " + ("os preços dela vêm na próxima busca." if outside else "as ofertas e os preços dela voltam.")
                                       if wants else "inativa; as ofertas e os preços dela saem.")), \
        dict({"tipo": "loja", "produto": info[network]["nome"], "rede": network, "ativa": wants, "manter": True}, **({"mkt": mkt} if mkt else {}))


def _tool_coupons(a, cfg, of):
    _, coupons = offers._live_offers(cfg, of)
    if not coupons:
        return "Nenhum cupom válido nas lojas acompanhadas."
    left = len(coupons) - MAX_COUPONS
    return "\n".join(["Cupons válidos:"] + [
        f'- {k["_loja"]}: {k["beneficio"]}' + (f' (código {k["codigo"]})' if k.get("codigo") else "") + (f' ({k["condicao"]})' if k.get("condicao") else "")
        + (f' até {dates.br_date(k["valido_ate"])}' if dates.data_ok(k.get("valido_ate")) else "") + (", guardado pela pessoa" if k.get("_meu") else "")
        for k in offers.coupons_that_fit(coupons, MAX_COUPONS)] + ([f"E mais {left}, na tela Ofertas do EconomIA."] if left > 0 else []))


def plan_rows(plan, info):
    """O Roteiro como a tela recomenda: em cada parada, os itens com a quantidade e quanto dão; a loja escolhida pela pessoa vem dita."""
    def item(taken):
        return (f'{taken["n"]} × ' if taken["n"] > 1 else "") + taken["produto"]

    stops = [*plan["lojas"], *dict.fromkeys(x["loja"]["rede"] for x in plan["linhas"] if x["loja"]["online"])]
    rows = [f'Roteiro recomendado: {money.br_price(plan["total"])}' + (f' em {len(plan["lojas"])} {"parada" if len(plan["lojas"]) == 1 else "paradas"}' if plan["lojas"] else "") + "."]
    for at, r in enumerate(stops, 1):
        here = [x for x in plan["linhas"] if x["loja"]["rede"] == r]
        rows.append(f'{at}. {info[r]["nome"]}{" (online)" if here[0]["loja"]["online"] else ""}, {money.br_price(sum(x["valor"] for x in here) - ((plan.get("cupons") or {}).get(r) or {}).get("vale", 0))}: ' + "; ".join(
            f'{item(x["item"])} {money.br_price(x["valor"])}' + (f' ({dates.watched_txt(x["loja"], "")})' if x["loja"].get("pago") else "") + (" (a escolha da casa" + (f', {x["loja"]["obs"]}' if x["loja"].get("obs") else "") + ")" if x["item"]["escolha"] else "") + (f" ({own_price_tools.own_txt(x['loja'])})" if x["loja"].get("meu") else "") for x in here) + "." + own_price_tools.coupon_txt((plan.get("cupons") or {}).get(r), (plan.get("lembrar") or {}).get(r)))
    usual = plan.get("costuma") or {}
    rows += [f'{info[r]["nome"]}, sem preço agora: ' + "; ".join(f'{item(t)} (costuma sair mais barato ali, em {u["vezes"]} de {u["de"]} vezes)' for t, u in found) + "." for r, found in usual.items()]
    placed = [t["produto"] for found in usual.values() for t, _ in found]
    left = [item(t) for t in plan["fora"] + [t for t in plan["sem_preco"] if t["produto"] not in placed]]
    return rows + ([f'Sem preço neste Roteiro: {"; ".join(left)}.'] if left else [])


def _trip_of(a, cfg, info):
    """O que a pessoa disse da ida de hoje, como na Preparação do Roteiro: {lists, via, way}."""
    way = next((k for k, v in travel.WAYS.items() if a.get("como_vai") and text.norm(a["como_vai"]).removeprefix("de ") in (k, text.norm(v[0]).removeprefix("de "))), None)
    if a.get("como_vai") and not way:
        raise schema.ToolError("como_vai: a pé, de bicicleta, de ônibus ou de carro.")
    via = []
    for said in a.get("ja_passo_em") or []:
        found = [r for r, i in info.items() if i["cat"] != "online" and text.norm(said) in text.norm(i["nome"])]
        if not found:
            raise schema.ToolError(f"Não achei a loja {said} entre as acompanhadas.")
        via.append(next((r for r in found if text.norm(info[r]["nome"]) == text.norm(said)), found[0]))
    lists = [found["id"] for name in a.get("listas") or [] if (found := shopping_list.find_ready_list(cfg.get("listas") or [], name))]
    if a.get("listas") and not lists:
        raise schema.ToolError("listas: o nome das listas prontas, como estão em economia_lista.")
    return {"lists": lists, "via": via[:2], "way": "" if way == "carro" else way or "", "voucher": _voucher_of(a, cfg)}


def _voucher_of(a, cfg):
    """O vale desta ida: o que a pessoa disse ou, sem dizer, o da Preparação; «não» deixa todas as lojas."""
    said = a.get("so_vale")
    if said is None:
        return vouchers.chosen(cfg)
    if text.norm(said) in ("", "nao"):
        return ""
    known = vouchers.names(cfg)
    found = [v for v in known if text.norm(said) in text.norm(v)] or (known if text.norm(said) in ("vale", "sim") and len(known) == 1 else [])
    if len(found) != 1:
        raise schema.ToolError("so_vale: qual vale? " + (f"Os da casa: {', '.join(known)}." if known else "Nenhuma loja está marcada como Aceita o meu vale: pergunte em quais ele passa e use economia_mudar_loja com aceita_vale."))
    return found[0]


def _tool_trip(a, cfg, of):
    """O Roteiro da ida de hoje: por onde a pessoa já passa, como vai, quanto tem e de quais listas."""
    book = cheapest.Prices(cfg, of)
    trip = _trip_of(a, cfg, book.info)
    later, common, has = [], [], a.get("tenho")
    if has is not None:
        if isinstance(has, bool) or not isinstance(has, (int, float)) or has <= 0:
            raise schema.ToolError("tenho: quanto dinheiro há para esta ida, em reais.")
        plan, later, common = fits_money.plan(book, has, **trip)
    else:
        plan = shopping_account.itinerary(book, **trip)
    if not plan:
        return f"Nenhuma loja onde passa o {vouchers.said(trip['voucher'])} tem preço dos itens desta ida." if trip["voucher"] else "Nenhum item desta ida tem preço. Para buscar os preços, use economia_buscar_agora."
    rows = ([f"Só nas lojas onde passa o {vouchers.said(trip['voucher'])}."] if trip["voucher"] else []) + plan_rows(plan, book.info) + contact_tools.hours_rows(cfg, of, book.info, plan["lojas"]) + popular_pharmacy.recipe_row(cfg, of, [x["item"]["produto"] for x in plan["linhas"]]) + (invoice_programs.rows_txt(cfg) if plan["lojas"] else [])
    if trip["via"]:
        only = plan["so_la"]
        rows.append(f'Só por onde já passa: {money.br_price(only["total"])}, com {len(only["linhas"])} de {len(plan["linhas"])} itens.')
    weights = [(x["item"]["produto"], travel.kilos(book.entry(x["item"]["produto"]).get("base"), _list_item(cfg, x["item"]["produto"]), x["item"]["n"])) for x in plan["linhas"]]
    names_of = {text.norm(config.name_of_item(i)): config.name_of_item(i) for i in cfg.get("lista") or []}
    return "\n".join([*rows, *([w] if (w := travel.weight_txt(weights, trip["way"])) else []),
                      *([f'Com {money.br_price(has)}, ficam para depois: {", ".join(names_of[k] for k in later)}.'] if later else []),
                      *([f'Na embalagem comum, para caber: {", ".join(names_of[k] for k in common)}.'] if common else []),
                      *(["O que está sem preço pode passar da conta."] if has and plan["sem_preco"] else [])])


def _list_item(cfg, name):
    return next((i for i in cfg.get("lista") or [] if text.norm(config.name_of_item(i)) == text.norm(name)), None)


def _tool_itinerary(a, cfg, of):
    """O Roteiro: as lojas acompanhadas e o total da lista em cada uma (a conta da melhor loja). Só o que falta comprar, como na tela."""
    if any(a.get(k) for k in ("ja_passo_em", "como_vai", "tenho", "listas")) or a.get("so_vale") is not None or vouchers.chosen(cfg):
        return _tool_trip(a, cfg, of)
    order, n, plan, info = offers.totals_by_store(cfg, of, only_missing=True)
    _, is_tracking = export.followed_networks(cfg, of)
    stores = [r for r in info if is_tracking(r)]
    if not stores:
        return "Nenhuma loja acompanhada. Veja as lojas em economia_lojas."
    rows = ["Lojas acompanhadas: " + "; ".join(
        info[r]["nome"] + (f' ({str(round(info[r]["dist"], 1)).replace(".", ",")} km)' if isinstance(info[r]["dist"], (int, float)) else "") for r in stores) + "."]
    all_items = sum(1 for i in cfg.get("lista") or [] if config.name_of_item(i))
    if not order:
        rows.append("A lista de compras está vazia." if not all_items else "Tudo comprado." if not n else
                      "Nenhum item da lista tem preço nas lojas físicas. Para buscar os preços, use economia_buscar_agora.")
        return "\n".join(rows)
    rows += plan_rows(plan, info) + contact_tools.hours_rows(cfg, of, info, plan["lojas"]) + popular_pharmacy.recipe_row(cfg, of, [x["item"]["produto"] for x in plan["linhas"]])
    discounts = [f'{info[r]["nome"]} {str(money.discount_pct(cfg, r, info[r]["nome"])).replace(".", ",").removesuffix(",0")}%' for r in info if is_tracking(r) and money.discount_pct(cfg, r, info[r]["nome"])]
    rows.append(f"Total {'do que falta comprar' if n < all_items else 'da lista'} em cada loja física (de {n} {'item' if n == 1 else 'itens'}"
                  + (f"; {all_items - n} já {'comprado' if all_items - n == 1 else 'comprados'} fora da conta" if n < all_items else "")
                  + "; com a quantidade; o clube só onde é sócia"
                  + (f"; com o desconto fixo de {', '.join(discounts)}" if discounts else "") + "):")
    missing, nas = restock.names_to_buy(cfg), {info[r]["nome"] for r in stores}
    stale = any(p.get("visto") and p["loja"] in nas for i in export.list_data(cfg, of)[0] if text.norm(i["produto"]) in missing for p in i["precos"])
    rows += [f'- {info[r]["nome"]}: {t["itens"]} {"item" if t["itens"] == 1 else "itens"}, {money.br_price(t["total"])}' + (f' ({n - t["itens"]} sem preço nela)' if n > t["itens"] else "") for r, t in order]
    if stale:
        rows.append("Alguns preços são de antes da última busca: o dia de cada um está em economia_lista.")
    lim = month_limit.grocery_limit(cfg)
    if lim.get("limite"):  # Quanto sobra do limite do mês
        rows.append(spending_limit.text(lim, lim["ate"], money.br_price))
    # De carro, pelo TomTom ou pelo Routes do Google: a ida de cada loja e a melhor ordem das de menor total
    rl = google_routes.store_routes(cfg, of)
    if rl:
        rows.append("De carro, da casa até a loja (só a ida), pelo Google: "
                      + "; ".join(f'{info[r]["nome"]} {names._km_txt(rl[r]["km"])} km, {names._min_txt(rl[r]["min"])}' for r in stores if r in rl) + ".")
    if google_routes.tem_rotas():
        top = [r for r, _ in order[:3] if r in rl or tomtom.key()]
        ro = google_routes.itinerary_route(cfg, of, top) if len(top) > 1 else None
        if ro:
            top = ro["ordem"]
            rows.append(f"Para passar nas {len(top)} de menor total, a melhor ordem: " + " › ".join(info[r]["nome"] for r in ro["ordem"])
                          + f', {names._km_txt(ro["km"])} km e {names._min_txt(ro["min"])}, ida e volta, de carro' + (f' ({ro["credito"]}).' if ro.get("credito") else '.'))
    if google_routes.erro_das_rotas():
        rows.append(google_routes.erro_das_rotas())
    return "\n".join(rows)


def _tool_store_coupon(a, cfg, of):
    info, is_tracking = export.followed_networks(cfg, of)
    networks = [r for r in info if is_tracking(r)] or list(info)
    network = common._match_store(info, networks, a.get("loja"), a.get("categoria"))
    if not network:
        name_list = ", ".join(sorted(info[r]["nome"] for r in networks)[:30]) or "nenhuma"
        raise schema.ToolError((f"Loja não encontrada: {a['loja']}." if str(a.get("loja") or "").strip() else "Falta a loja.") + f" As lojas acompanhadas: {name_list}.")
    ben = " ".join(str(a.get("beneficio") or "").split())[:NAME]
    if not ben:
        raise schema.ToolError("Falta o beneficio (o desconto).")
    until = str(a.get("valido_ate") or "").strip() or None
    if until and not dates.data_ok(until):
        raise schema.ToolError("valido_ate: AAAA-MM-DD.")
    if until and until < dates.today_br():
        raise schema.ToolError(f"Não guardei: esse cupom venceu em {dates.br_date(until)}. Pergunte à pessoa se a data está certa e, se for outra, mande em valido_ate.")
    code = " ".join(str(a.get("codigo") or "").split())[:NAME] or None
    mine_list = cfg.setdefault("cupons_meus", [])
    if any(isinstance(k, dict) and k.get("rede") == network and text.norm(k.get("beneficio")) == text.norm(ben) and (k.get("codigo") or None) == code for k in mine_list):
        raise schema.ToolError("Esse cupom já está guardado.")
    k = {"id": "meu-" + secrets.token_hex(4), "rede": network, "beneficio": ben, "codigo": code, "condicao": " ".join(str(a.get("condicao") or "").split())[:NAME],
         "valido_ate": until, "produto": " ".join(str(a.get("produto") or "").split())[:NAME], "criado": dates.today_br(), **({"uma_vez": False} if a.get("uma_vez") is False else {})}
    mine_list.append(k)
    return (f"Cupom guardado: {common.store_label(info, network)}, {ben}" + (f" (código {code})" if code else "") + (f", até {dates.br_date(until)}" if until else "") + ". " + own_price_tools.account_txt(k)), \
        {"tipo": "cupom", "produto": ben, "cupom": k}


def _tool_cep(a, cfg, of):
    """O endereço de um CEP (a BrasilAPI). Só o CEP mandado; sem cep, pede o CEP (antes
     devolvia o endereço da casa), e o da casa não vem marcado como tal."""
    cep = common._arg_text(a, "cep", False, 20)
    if not cep:
        raise schema.ToolError("Qual CEP? Mande cep com os 8 números, como 01000-000. O CEP e o endereço da casa não saem do EconomIA.")
    if not postal_code.cep_digits(cep):
        raise schema.ToolError("cep: os 8 números, como 01000-000.")
    g = postal_code.cep_address(cep)
    if g is None:
        return "A BrasilAPI não respondeu agora (sem internet?). Tente de novo daqui a pouco."
    if g.get("nada"):
        return f"O CEP {g['cep']} não existe na BrasilAPI. Confira os números."
    return f"CEP {g['cep']}: {postal_code.address_txt(g)}."


def _tool_complaints(a, cfg, of):
    """Economia_reclame_aqui: a nota da loja, guardada por 30 dias ou perguntada agora ao SerpApi."""
    name = " ".join(str(a.get("loja") or "").split())[:NAME]
    if len(text.norm(name)) < 2:
        raise schema.ToolError("Mande o nome da loja.")
    try:
        r = store_rating.reclame_aqui(name, common._store_link(name, cfg, of), a.get("site"))
    except serpapi.SerpApiError as e:
        raise schema.ToolError(str(e)) from e
    e = r["empresa"]
    if not e:
        return f"Não achei a loja {name} no Reclame Aqui com certeza de que é ela."
    br = lambda n: f"{n:g}".replace(".", ",")  # noqa: E731
    parts = [e["reputacao"]] + ([f"nota {br(e['nota'])} de 10"] if e["nota"] is not None else [])
    if e["resolve"] is not None and e["reclamacoes"] != 0:
        parts.append(f"resolve {br(e['resolve'])}% das reclamações")
    if e["reclamacoes"] is not None:
        parts.append(f"{e['reclamacoes']} " + ("reclamação" if e["reclamacoes"] == 1 else "reclamações"))
    return f"{e['nome']}" + (f" ({e['site']})" if e["site"] else "") + " no Reclame Aqui: " + ", ".join(parts) + f". {e['link']}"


def _tool_site(a, cfg, of):
    """Economia_site_da_loja: desde quando existe o site que a pessoa disse ou o da loja com esse nome."""
    name, site = " ".join(str(a.get("loja") or "").split())[:NAME], store_rating.domain_of(a.get("site"))
    if not site and len(text.norm(name)) < 2:
        raise schema.ToolError("Mande o nome da loja ou o site dela.")
    try:
        r = site_age.site_since(site) if site and site not in store_list.PLATFORMS else site_age.store_since(name, a.get("site") or common._store_link(name, cfg, of))
    except site_age.MutedSite as e:
        raise schema.ToolError(settings.with_reason(site_age.SITE_MUTED, e)) from e
    if not r["desde"]:
        return f"Não consegui saber desde quando o site {'de ' + name if name else site} existe."
    return f"O site {r['site']} existe desde {dates.br_date(r['desde'])}" + (
        ": tem menos de 6 meses. Peça para a pessoa conferir bem a loja antes de comprar." if r["novo"] else ".")


def _tool_club(a, cfg, of):
    if not isinstance(a.get("ligado"), bool):
        raise schema.ToolError("ligado: true (a casa é do clube) ou false.")
    network, name = (a["_rede"], a["_rede"]) if a.get("_rede") else common._network_by_name(cfg, of, a.get("loja"), only_followed=False, kind=a.get("categoria"))
    name, clubs = common.spoken_store(cfg, of, network, name), cfg.setdefault("clubes", [])
    if a["ligado"] == (network in clubs):
        return f"{name}: o preço de clube já estava {'ligado' if a['ligado'] else 'desligado'}.", None
    if a["ligado"]:
        clubs.append(network)
    else:
        clubs.remove(network)
    return f"Preço de clube {'ligado' if a['ligado'] else 'desligado'}: {name}.", common._redoes("clube", {"_rede": network, "ligado": a["ligado"]}, name)


def _tool_discount(a, cfg, of):
    """O Desconto da linha da loja em Mais › Lojas: {pct, como} em cfg.descontos, pela rede. Com um produto, o de um item só."""
    if a.get("produto"):
        return own_price_tools.discount_of_item(a, cfg, of)
    if a.get("_rede"):
        network, name = a["_rede"], a.get("_nome") or a["_rede"]
    else:
        try:
            network, name = common._network_by_name(cfg, of, a.get("loja"), only_followed=False, kind=a.get("categoria"))
        except common.AmbiguousError:
            raise
        except schema.ToolError:
            name = text.clipped_text(a.get("loja"), 60)  # Vale para qualquer loja, também a que a busca ainda não trouxe
            if not name or not text.norm(name):
                raise
            network = money.desc_key(name)
    ds = cfg.get("descontos")
    if not isinstance(ds, dict):
        ds = cfg["descontos"] = {}
    back = {"_rede": network, "_nome": name}
    if a.get("tirar") is True:
        if not money.discount_pct(cfg, network, name):
            return f"{name} não tinha desconto fixo.", None
        ds.pop(network, None)
        ds.pop(money.desc_key(name), None)
        return f"Sem desconto fixo: {common.spoken_store(cfg, of, network, name)}.", common._redoes("desconto_loja", dict(back, tirar=True), name)
    pct = a.get("pct")
    if isinstance(pct, bool) or not isinstance(pct, (int, float)) or not 0.5 <= pct <= 50:
        raise schema.ToolError("pct: o desconto em %, de 0,5 a 50 (5 para 5%).")
    pct = round(float(pct), 1)
    how = text.clipped_text(a.get("como"), 40) or ""
    ds[network] = {"pct": pct, **({"como": how} if how else {})}
    pct_txt = str(pct).replace(".", ",").removesuffix(",0")
    return f"Desconto fixo de {pct_txt}% em {common.spoken_store(cfg, of, network, name)}" + (f" ({how})" if how else "") + ": vale no mais barato e no roteiro.", \
        common._redoes("desconto_loja", dict(back, pct=pct, como=how), name)


def _tool_delete_coupon(a, cfg, of):
    k = text.norm(a.get("cupom") or "")
    mine_list = [c for c in cfg.get("cupons_meus") or [] if isinstance(c, dict)]
    findings = [c for c in mine_list if c.get("id") == a.get("cupom") or (k and (k in text.norm(c.get("beneficio")) or k == text.norm(c.get("codigo"))))]
    if a.get("loja"):
        info, _ = export.followed_networks(cfg, of)
        findings = [c for c in findings if text.norm(a["loja"]) in text.norm((info.get(c.get("rede")) or {}).get("nome") or c.get("rede") or "")]
    if not findings:
        raise schema.ToolError("Cupom não encontrado." + (" Os guardados: " + "; ".join(c.get("beneficio") or "" for c in mine_list[:15]) + "." if mine_list else " Nenhum cupom guardado."))
    if len(findings) > 1:
        raise schema.ToolError("Mais de um cupom: " + "; ".join(c.get("beneficio") or "" for c in findings[:8]) + ". Diga a loja ou o benefício inteiro.")
    c = findings[0]
    if a.get("usado") is True:
        c["usado"] = dates.today_br()
        return f"Cupom usado: {c.get('beneficio')}. Ele sai da conta dos preços.", common._redoes("apagar_cupom", {"cupom": c["id"], "usado": True}, c.get("beneficio") or "cupom")
    cfg["cupons_meus"] = [x for x in cfg.get("cupons_meus") or [] if not (isinstance(x, dict) and x.get("id") == c["id"])]
    return f"Cupom apagado: {c.get('beneficio')}.", common._redoes("apagar_cupom", {"cupom": c["id"]}, c.get("beneficio") or "cupom")

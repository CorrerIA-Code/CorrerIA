"""Ferramentas: preços, ofertas e marcas."""
import json

from services import year_economia as year
from integrations import anp
from integrations import cmed
from services import charts_economia as charts
from ai import meaning, search_prompts
from assistant import common
from data import config, export, files as data_files
from helpers import dates, money, text_economia as text
from integrations import google_quota, quotas, serpapi, tomtom
from matching import same_item, size, vocabulary
from search import brands, compare, focused, queue, run as search_run
from services import allergy, cheapest, ethanol, fair_price, fuel, generics, numbers, offers, options, popular_pharmacy, price_history, reviews, shopping_list, spending, tastes
import settings
from stores import cart, direct as stores_direct, map as map_mod, names, sites
from assistant import schema
from shared.text_sizes import NAME


def _tool_good_price(a, cfg, of):
    """«Esse preço está bom?» pela Conversa e pelo CorrerIA."""
    r = fair_price.good_price(cfg, a.get("produto"), a.get("preco"), a.get("tamanho"))
    if not r["ok"]:
        return r["msg"]
    sources = "; ".join(f'{f["titulo"]} ({f["url"]})' for f in r["fontes"][:4])
    try:  # De quanto em quanto tempo ele baixa; na dúvida entre dois itens da lista, nada
        lowers = price_history._drop_txt(cfg, cfg["lista"][shopping_list._index_in_list(cfg, r["produto"])])
    except schema.ToolError:
        lowers = ""
    return f'{fair_price.GOOD_PRICE_NAMES[r["veredito"]]}. {r["texto"]}' + (f"\n{lowers}" if lowers else "") + (f"\nFontes: {sources}." if sources else "")


MAX_PROMOTIONS = 12


def _tool_promotions(a, cfg, of):
    """Os itens da lista em oferta agora numa loja acompanhada (o ofertas_da_lista), em JSON para o quadro Promoções do CorrerIA: {itens:
    [{produto, loja, preco, preco_normal?, ate?}]}, o maior desconto primeiro, até 12. produto é o nome da oferta; a que bate com dois
    itens vai uma vez; preco_normal só quando a loja diz um preço maior; ate só com a data da oferta."""
    found, _ = offers.list_offers(cfg, of)
    out, seen_items = [], set()
    for x in found:
        k = (text.norm(x["produto"]), text.norm(x["loja"]), x["preco"])
        if k in seen_items:
            continue
        seen_items.add(k)
        it = {"produto": x["produto"], "loja": x["loja"], "preco": x["preco"]}
        if x["preco_normal"] and x["preco_normal"] > x["preco"]:
            it["preco_normal"] = x["preco_normal"]
        if x["valido_ate"]:
            it["ate"] = x["valido_ate"]
        out.append(it)
        if len(out) == MAX_PROMOTIONS:
            break
    return json.dumps({"itens": out}, ensure_ascii=False)


def _tool_offers(a, cfg, of):
    cat = str(a.get("categoria") or "")
    if cat and cat not in schema.CORRERIA_CATS:
        raise schema.ToolError("categoria vale: " + ", ".join(schema.CORRERIA_CATS) + ".")
    order = str(a.get("ordem") or "desconto")
    if order not in schema.OFFERS_ORDER:
        raise schema.ToolError("ordem vale: " + ", ".join(schema.OFFERS_ORDER) + ".")
    if a.get("so_da_lista") is not None and not isinstance(a["so_da_lista"], bool):
        raise schema.ToolError("so_da_lista: true ou false.")
    try:
        limit = int(a.get("limite") or 15)
    except (TypeError, ValueError):
        raise schema.ToolError("limite é um número de 1 a 50.") from None
    limit = max(1, min(schema.MAX_CORRERIA_OFFERS, limit))
    store, search = text.norm(a.get("loja") or ""), " ".join(str(a.get("busca") or "").split())[:NAME]
    every_one = [o for o in offers._live_offers(cfg, of)[0] if (not cat or o["_cat"] == cat) and (not store or store in text.norm(o["_loja"]))]
    # As ordens e o filtro do cartão Ofertas (o Ordenar por e o Só o que está na lista)
    in_list = offers.offers_on_list(cfg, of, shopping_list.list_names(cfg)) if a.get("so_da_lista") or order == "para_voce" else {}
    if a.get("so_da_lista"):
        every_one = [o for o in every_one if offers.offer_id(o) in in_list]
        if not every_one:
            return "Nenhuma oferta de um item da lista" + (" com esse filtro" if cat or store else "") + " nas lojas acompanhadas."
    if order == "preco":
        every_one = sorted(every_one, key=lambda o: money.number(o["preco_oferta"]))
    elif order == "para_voce":
        every_one = offers._for_you(cfg, every_one, in_list)
    every_one = sorted(every_one, key=lambda o: bool(o.get("site_novo")))  # As de um site novo por último, como na tela
    found, other_ones, notice = every_one, [], ""
    if vocabulary.search_words(search):  # A regra do Buscar item (o tipo, a palavra inteira, os compostos e o tamanho)
        q = set(same_item.words(search))
        loose_items = [o for o in every_one if q <= set(same_item.words(compare.offer_term(o["produto"])))]  # a palavra inteira no nome
        if all(w in vocabulary.vocab()["marcas"] for w in vocabulary.search_words(search)):  # uma marca: tudo dela
            found = loose_items
        else:
            found, other_ones = offers.offers_for_item(search, every_one, meaning._meaning_of(cfg), shopping_list.list_names(cfg))
            if not found and not other_ones and loose_items:  # nada do produto: as com a palavra, dizendo que podem ser outra coisa
                found, notice = loose_items, f" Nenhuma é «{search}» mesmo: estas só têm a palavra no nome e podem ser outro produto."
    if not found and not other_ones:
        return "Nenhuma oferta" + (" com esse filtro" if cat or store or search else "") + " nas lojas acompanhadas."
    when = dates._when_search(of)
    rows = [f"Ofertas{' da lista' if a.get('so_da_lista') else ''} ({min(limit, len(found))} de {len(found)}, {schema.OFFERS_ORDER[order]}" + (f"; {when}" if when else "") + f"):{notice}"
              if found else f"Nenhuma oferta de «{search}» nesse tamanho" + (f" ({when})" if when else "") + "."]
    rows += [offers._offer_row(o) for o in found[:limit]]
    if other_ones:
        rows += ["Em outro tamanho (compare pelo preço por quilo, litro ou unidade):"] + [offers._offer_row(o) for o in other_ones[:limit]]
    return "\n".join(rows)


def _tool_price(a, cfg, of):
    prod = common._arg_text(a, "produto")
    rows, item_list = [], cfg.get("lista") or []
    try:
        items = [item_list[shopping_list._index_in_list(cfg, prod)]]
    except common.AmbiguousError as e:  # Mais de um item (os dois leites): cada um, nunca um escolhido à toa nem a média
        items = [item_list[i] for i in e.candidates[:4]]
        rows.append((f'"{prod}" bate com {len(e.candidates)} itens da lista: ' if len(e.candidates) > 1 else f'"{prod}" não está na lista, mas pode ser este item: ') + "; ".join(config.name_of_item(item_list[i]) for i in e.candidates[:8])
                      + ". Diga o preço de cada um, separado, ou pergunte qual.")
    except schema.ToolError:
        items = []
    dl, book = {text.norm(i["produto"]): i for i in export.list_data(cfg, of)[0]} if items else {}, cheapest.Prices(cfg, of)
    free_of_charge = popular_pharmacy.home_free_stuff(cfg)
    medicines = generics.generics(allergy._allerg_items(items) if items else [(prod[:NAME], "", "")], cfg, of)["itens"]
    if not items and medicines.get(prod[:NAME]):
        rows.append(f"{prod}: {cmed.sentence(medicines[prod[:NAME]], money.br_price)}.")
    for item in items:
        data = dl.get(text.norm(config.name_of_item(item)))
        if data and data["precos"]:
            rows.append(offers._prices_row(data, of, book.base(data["produto"])))
        else:
            rows.append(f"{config.name_of_item(item)} está na lista, mas " + (tastes.no_price_txt(data) if data and data.get("so_odiado") else "ficou sem preço na última busca") + ".")
        if free_of_charge.get(text.norm(config.name_of_item(item))):
            rows.append(f"{config.name_of_item(item)}: {popular_pharmacy.free_txt(free_of_charge[text.norm(config.name_of_item(item))])}.")
        if price_history._drop_txt(cfg, item):
            rows.append(price_history._drop_txt(cfg, item))
        if medicines.get(config.name_of_item(item)):
            rows.append(f"{config.name_of_item(item)}: {cmed.sentence(medicines[config.name_of_item(item)], money.br_price)}.")
    # As ofertas pela regra do Buscar item; sem tamanho na pergunta, o do item da lista («arroz» com o «Arroz 5 kg» na lista: as de 1 kg vão
    # para o outro tamanho)
    target, t_item = prod, size.name_size(config.name_of_item(items[0])) if len(items) == 1 else None
    if t_item and not size.name_size(prod):
        target = f"{prod} {offers.size_txt(t_item)}"
    identical_list, other_ones = offers.offers_for_item(target, offers._live_offers(cfg, of)[0], meaning._meaning_of(cfg), shopping_list.list_names(cfg))
    when = f" ({dates._when_search(of)})" if dates._when_search(of) else ""
    if identical_list:
        rows.append(f"Ofertas que batem{when}:")
        rows += [offers._offer_row(o) for o in identical_list[:5]]
    if other_ones:
        rows.append(f"Ofertas em outro tamanho{when}; compare pelo preço por quilo, litro ou unidade:")
        rows += [offers._offer_row(o) for o in other_ones[:5]]
    if not rows:
        return f'Não achei preço de "{prod}" na última busca. Com economia_por_na_lista, o preço vem na próxima busca do EconomIA.'
    return "\n".join(rows)


MAX_BRANDS_TEXT = 7000  # o CorrerIA corta uma resposta de mais de 8.000 letras
UNIT_NAMES = {"L": "litro", "kg": "quilo", "un": "unidade", "m": "metro"}


def _brand_row(i, l):
    return (f"{i}. {l['nome']}" + (f" ({l['marca']})" if l.get("marca") and text.norm(l["marca"]) not in text.norm(l["nome"]) else "")
            + f": {money.br_price(l['preco'])} no {l['loja']}" + (f" (em {l['lojas']} lojas)" if l.get("lojas", 0) > 1 else "")
            + (f", {money.br_price(l['por_unidade'])} por {UNIT_NAMES.get(l['unidade'], l['unidade'])}" if l.get("por_unidade") else "")
            + (" · Vocês amam" + (f" ({l['amado']['porque']})" if l["amado"].get("porque") else "") if l.get("amado") else "")
            + (" · Vocês não gostam (odiado no InventarIA: não recomende)" if l.get("odiado") else ""))


def _tool_brands(a, cfg, of):
    """Escolher_marca: as linhas do Escolher a marca, com o amado e o odiado; as que não couberem, pelo a_partir_de. Sem busca fresca, começa uma."""
    prod = common._arg_text(a, "produto")
    try:
        first = max(1, int(a.get("a_partir_de") or 1))
    except (TypeError, ValueError):
        raise schema.ToolError("a_partir_de é o número da linha para continuar, como 60.") from None
    r = brands.item_brands(prod, cfg)
    if r["estado"] in ("fila", "buscando"):
        return f"Estou buscando as marcas de {prod} nas lojas. Pergunte de novo em 1 minuto."
    if not brands.fresh_brands(prod):
        if not cfg.get("cep"):
            raise schema.ToolError("Falta o CEP da casa: salve em Configurações › Casa, no EconomIA, antes de buscar.")
        queue.request_search("marcas", prod)
        return f"Comecei a buscar as marcas de {prod} nas lojas com busca no site. Leva cerca de 1 minuto; pergunte de novo."
    every_one = r.get("linhas") or []
    if not every_one:
        return f"Não achei {prod} nas lojas com busca no site ({', '.join(r.get('lojas') or []) or 'nenhuma respondeu'}). Tente outro nome."
    if first > len(every_one):
        return f"São {len(every_one)} produtos de {prod} nas lojas: não há nenhum a partir do {first}."
    rows = [f"As marcas de {prod} nas lojas" + (" (parecidos: as lojas não têm com esse nome)" if r.get("parecido") else "") + ":"]
    letters = 0
    for i, l in enumerate(every_one[first - 1:], first):
        row = _brand_row(i, l)
        letters += len(row) + 1
        if letters > MAX_BRANDS_TEXT and i > first:
            rows.append(f"E mais {len(every_one) - i + 1}: para ver, chame de novo com a_partir_de {i}.")
            break
        rows.append(row)
    return "\n".join(rows)


def _history_key(hist, prod, cfg):
    """A chave do histórico de preços de um nome: o igual ou, pelas palavras inteiras («sal» não é «salame»), o único que bate (com mais de um, o único que está na lista);
    None sem nenhum. Com mais de um, pergunta qual."""
    k = text.norm(prod)
    if k in hist:
        return k
    names = sorted(kk for kk in hist if isinstance(hist[kk], dict))
    answer, found = same_item.find(prod, names, shopping_list._near_word)
    similars = [names[i] for i in found]
    if len(similars) > 1:
        in_list = {text.norm(n) for n in shopping_list.list_names(cfg)}
        similars = [kk for kk in similars if kk in in_list] or similars
    if len(similars) > 1:
        raise schema.ToolError(f'"{prod}" bate com mais de um item com preço guardado: ' + "; ".join(str(hist[kk].get("nome") or kk) for kk in similars[:8]) + ". Pergunte qual e use o nome inteiro.")
    if similars and answer == same_item.MAYBE:
        raise schema.ToolError(f'Não há preço guardado de "{prod}". Há de {hist[similars[0]].get("nome") or similars[0]}: pergunte se é ele e use o nome inteiro.')
    return similars[0] if similars else None


def _tool_price_history(a, cfg, of):
    hist = data_files.read_json(price_history.DAY_PRICES, {}) or {}
    hist = hist if isinstance(hist, dict) else {}
    prod = " ".join(str(a.get("produto") or "").split())
    if prod:
        h = hist.get(_history_key(hist, prod, cfg))
        r = price_history._prices_summary(h) if isinstance(h, dict) else None
        if not r:
            return f'Não há preço guardado de "{prod}". O EconomIA guarda o menor preço de cada item da lista a cada busca, desde a versão 1.58.0.'
        days, smaller, larger, media = r
        last = days[-1]
        rows = [f'{h["nome"]}: {money.br_price(last[1])}' + (f" ({last[2]})" if last[2] else "") + f" em {dates.br_date(last[0])}, {price_history._contra_media(last[1], media)}.",
                  f'{len(days)} {"dia" if len(days) == 1 else "dias"} com preço guardado, desde {dates.br_date(days[0][0])}: o menor foi {money.br_price(smaller[1])} em {dates.br_date(smaller[0])}'
                  + (f" ({smaller[2]})" if smaller[2] else "") + f", o maior {money.br_price(larger[1])} em {dates.br_date(larger[0])}, a média {money.br_price(media)}."]
        if len(days) < 7:
            rows.append("São poucos dias para dizer se é promoção de verdade.")
        item = next((i for i in cfg.get("lista") or [] if text.norm(config.name_of_item(i)) == text.norm(h["nome"])), h["nome"])
        if price_history._drop_txt(cfg, item):
            rows.append(price_history._drop_txt(cfg, item))
        rows.append("Os últimos: " + "; ".join(f"{dates.br_date(d)[:5]} {money.br_price(p)}" for d, p, _ in days[-8:]) + ".")
        pg = spending.paid_for(h["nome"])
        if pg:
            rows.append("Você pagou: " + "; ".join(f"{money.br_price(x[1])} em {dates.br_date(x[0])}" + (f" ({x[2]})" if len(x) > 2 and x[2] else "") for x in pg[-4:]) + ".")
        return "\n".join(rows)
    in_list = [text.norm(config.name_of_item(i)) for i in cfg.get("lista") or [] if config.name_of_item(i)]
    findings = []
    for k in in_list:
        r = price_history._prices_summary(hist[k]) if isinstance(hist.get(k), dict) else None
        if r and len(r[0]) >= 2:
            days, smaller, _, media = r
            findings.append(((days[-1][1] - media) / media if media else 0, hist[k]["nome"], days, smaller, media))
    if not findings:
        return "Nenhum item da lista tem 2 dias de preço guardado. O EconomIA guarda o menor preço de cada item a cada busca, desde a versão 1.58.0."
    findings.sort(key=lambda x: (x[0], x[1]))
    below = sum(1 for x in findings if round(x[0] * 100) < 0)
    rows = [f"{len(findings)} {'item' if len(findings) == 1 else 'itens'} da lista com histórico de preços; {below} abaixo da média hoje:"]
    for _, name, days, smaller, media in findings[:20]:
        last = days[-1]
        rows.append(f"- {name}: {money.br_price(last[1])}" + (f" ({last[2]})" if last[2] else "") + f", {price_history._contra_media(last[1], media)} de {len(days)} dias ({money.br_price(media)}); o menor foi {money.br_price(smaller[1])}.")
    return "\n".join(rows)


def fetch_correria_now(a):
    """Economia_buscar_agora: o Buscar da tela (ou só de alguns itens da lista), em segundo plano."""
    target, args, the_what, rest = search_run.fetch, (), "a busca de ofertas e de preços", ""
    requests = a.get("itens")
    if requests is not None:
        name_list = {text.norm(n): n for n in shopping_list.list_names(config.raw_config())}
        items = list(dict.fromkeys(name_list[text.norm(i)] for i in (requests if isinstance(requests, list) else []) if isinstance(i, str) and text.norm(i) in name_list))
        if not items:
            raise schema.ToolError("Nenhum desses itens está na lista. Veja os nomes em economia_lista.")
        target, args, the_what = queue.search_items, (items[:focused.MAX_FOCUSED],), "a busca de " + ", ".join(items[:focused.MAX_FOCUSED])
        if len(items) > focused.MAX_FOCUSED:
            rest = f" Ficaram de fora {len(items) - focused.MAX_FOCUSED}, porque são até {focused.MAX_FOCUSED} por vez: {', '.join(items[focused.MAX_FOCUSED:])}. Peça estes depois."
    if not config.raw_config().get("cep"):
        raise schema.ToolError("Falta o CEP da casa: salve em Configurações › Casa, no EconomIA, antes de buscar.")
    if search_prompts.no_place_to_fetch(config.raw_config()):
        raise schema.ToolError(search_prompts.NO_ONLINE_STORE)
    # A mesma fila da tela (nunca recusa; com outra rodando, começa depois dela)
    if target is queue.search_items:
        est = queue.request_search("itens", args[0])
        now_ = all(e["estado"] == "buscando" for e in est.values())
    else:
        now_ = queue.request_search("tudo") == "agora"
    if not now_:
        return f"Pus {the_what} na fila: começa quando a busca de agora terminar. O resultado vem em economia_lista e economia_preco." + rest
    return f"Comecei {the_what}. Leva alguns minutos; o resultado vem em economia_lista e economia_preco." + rest


def _tool_indices(a, cfg, of):
    """Os números dos Gráficos para o CorrerIA (o formato do CONTRATO.md); com graficos: true, os de cada gráfico; Com o
    ano, só o resumo dele (o ano.py), para O ano da casa."""
    if a.get("ano") is not None:
        if type(a["ano"]) is not int or not 2000 <= a["ano"] <= 2100:
            raise schema.ToolError("ano: use 4 números, como 2026.")
        paid_items, price_values, today = data_files.read_json(spending.PAID_ALL, {}), data_files.read_json(price_history.DAY_PRICES, {}), dates.today_br()
        return json.dumps(year.of_home(spending.expenses_read(today), paid_items if isinstance(paid_items, dict) else {}, price_values if isinstance(price_values, dict) else {},
                                      a["ano"], today, a.get("dinheiro") is True), ensure_ascii=False, separators=(",", ":"))
    return json.dumps(charts.indicators(numbers.charts_data(cfg, of), bool(a.get("graficos"))), ensure_ascii=False, separators=(",", ":"))


def _monthly(company, kinds):
    return [{"nome": f"{company} ({x['nome']})", "periodo": "mes", "usadas": x["usadas"], "limite": x["limite"], "restam": x["restam"], "real": False} for x in google_quota.for_screen(kinds)]


def _tool_quotas(a, cfg, of):
    """Cotas das APIs gratuitas configuradas no EconomIA (sem segredos)."""
    apis = []
    if serpapi.serpapi_key():
        try:
            c = serpapi.serpapi_account()
        except serpapi.SerpApiError:  # sem resposta agora: a última conta guardada
            c = serpapi.serpapi_status().get("cota")
        if isinstance(c, dict) and c.get("mes"):
            apis.append({"nome": "SerpApi", "periodo": "mes", "usadas": c.get("usadas", 0), "limite": c["mes"], "restam": c.get("restam", 0), "real": True})
        else:
            apis.append({"nome": "SerpApi", "periodo": "mes", "usadas": None, "limite": None, "restam": None, "real": True})
    if sites.brave_key():
        c = quotas.read_quota("brave") or {}
        lim = c.get("limite")
        rest = c.get("restam")
        us = c.get("usadas", 0)
        apis.append({"nome": "Brave Search", "periodo": "mes", "usadas": us, "limite": lim, "restam": rest, "real": lim is not None})
    if map_mod.google_key():
        apis += _monthly("Google", google_quota.KINDS)
    if tomtom.key():
        apis += _monthly("TomTom", google_quota.TOMTOM)
    return json.dumps({"app": "EconomIA", "apis": apis}, ensure_ascii=False, separators=(",", ":"))


def _tool_cart(a, cfg, of):
    """O simulate_cart pela IA (a tela faz o mesmo no Roteiro)."""
    store = " ".join(str(a.get("loja") or "").split())[:NAME]
    if not cart.store_cart(store):
        with_cart = ", ".join(sorted(v["nome"] for v in stores_direct.all_direct().values()))
        raise schema.ToolError(f"loja: uma loja com o carrinho no site. {f'As daqui: {with_cart}.' if with_cart else 'Nenhuma das lojas daqui tem.'}")
    item_list = [i for i in cfg.get("lista") or [] if config.name_of_item(i)]
    requests = [p for p in a.get("produtos") or [] if isinstance(p, str) and p.strip()] if isinstance(a.get("produtos"), list) else []
    prods = requests or [config.name_of_item(i) for i in item_list]
    qty_count = {text.norm(config.name_of_item(i)): config.item_qty(i) for i in item_list}
    try:
        r = cart.simulate_cart(cfg, store, [{"produto": p, "quantidade": qty_count.get(text.norm(p)) or 1} for p in prods])
    except settings.SearchError as e:
        raise schema.ToolError(str(e)) from e
    except Exception as e:  # noqa: BLE001 (a página de erro do site dava o texto do programa, em inglês)
        raise schema.ToolError(settings.with_reason(cart.CART_MUTED, e)) from e
    return json.dumps(r, ensure_ascii=False)


def _tool_rate(a, cfg, of):
    """Economia_avaliar_produto: a avaliação guardada (30 dias) ou a IA com a busca na web agora, como o Avaliar."""
    prod = " ".join(str(a.get("produto") or "").split())[:NAME]
    if len(text.norm(prod)) < 2:
        raise schema.ToolError("Mande o produto, com a marca e o tamanho.")
    if not options.is_ai_enabled(cfg):
        raise schema.ToolError(options.AI_DISABLED)
    current = " ".join(str(a.get("comparar_com") or "").split())[:NAME] or None
    current = None if current and text.norm(current) == text.norm(prod) else current
    d = None if a.get("de_novo") is True else reviews.stored_rating(prod, current)
    if d is None:
        try:
            d = reviews.rate_now(prod, current)
        except settings.SearchError as e:
            raise schema.ToolError(str(e)) from e
    if d.get("nada"):
        return reviews.REVIEW_NOT_FOUND
    return json.dumps({k: d[k] for k in ("produto", "atual", "media", "total", "fontes", "pros", "contras", "alertas", "veredito", "em") if d.get(k) not in (None, [], "")},
                      ensure_ascii=False)


def _tool_fuel(a, cfg, of):
    prod = anp.product(a.get("produto")) if a.get("produto") not in (None, "") else ""
    if a.get("produto") not in (None, "") and not prod:
        raise schema.ToolError("produto: gasolina, gasolina aditivada, etanol, diesel, diesel s10 ou gnv.")
    e = fuel.fuel_state(fetch=True, map_data=False)  # O mapa que não abriu, só no Atualizar da tela
    if not e["cidade"]:
        raise schema.ToolError(e["erro"])
    sel = fuel.fuels_cfg(cfg)
    ps = [p for p in e["produtos"] if (p["produto"] == prod) if prod] or [p for p in e["produtos"] if not prod and p["produto"] in sel]
    if not ps:
        if e["buscando"]:
            return "Estou buscando os preços dos postos na ANP (o arquivo é grande): pergunte de novo daqui a um minuto."
        return e["erro"] or (f"A ANP não tem {anp.product_name(prod).lower()} pesquisado em {e['cidade']} nas últimas semanas." if prod
                             else f"A ANP não tem postos pesquisados em {e['cidade']} nas últimas semanas.")
    dm = lambda iso: f"{iso[8:10]}/{iso[5:7]}"  # noqa: E731
    near = f"a até {names._km_txt(e['raio_km'])} km de casa" if e.get("raio_km") else f"em {e['cidade']}"
    out = [f"Preços dos postos {near} pela pesquisa semanal da ANP (nem todo posto entra toda semana):"]
    for p in ps:
        out.append(f"{p['nome']}: média {money._brl3(p['media'])} em {p['n']} posto{'s' if p['n'] != 1 else ''} (coleta de {dm(p['data'])}). Os mais baratos:")
        for x in p["postos"][:5 if prod else 3]:
            where = ", ".join(v for v in (x["rua"], x["bairro"], x.get("cidade"), f"a {str(x['km']).replace('.', ',')} km" if x.get("km") is not None else "") if v)
            out.append(f"- {money._brl3(x['preco'])}: {x['posto']}" + (f" ({where})" if where else "") + (f", {dm(x['data'])}" if x["data"] != p["data"] else ""))
    average = {p["produto"]: p["media"] for p in e["produtos"]}
    if prod in ("", "gasolina", "etanol") and average.get("gasolina") and average.get("etanol"):
        ratio, limit = average["etanol"] / average["gasolina"], ethanol.ethanol_limit(cfg)
        out.append(f"Na média, o etanol custa {round(ratio * 100)}% da gasolina. No carro desta casa, compensa até {limit}%: abasteça com {ethanol.fuel_to_buy(ratio, limit)}.")
    if e["velho"]:
        out.append(e["velho"])
    if e["buscando"]:
        out.append("Estou atualizando com o arquivo desta semana: daqui a um minuto pode ter mudado.")
    return "\n".join(out)


def _tool_never(a, cfg, of):
    p = cfg.setdefault("perfil", {})
    item_list = p.setdefault("nunca_produtos", [])
    word = " ".join(str(a.get("palavra") or "").split())[:NAME].strip()
    if not word:
        return ("Nunca mostrar: " + ", ".join(item_list) + ".") if item_list else "Nenhuma palavra em Nunca mostrar.", None
    if a.get("tirar") is True:
        before = len(item_list)
        p["nunca_produtos"] = [x for x in item_list if text.norm(x) != text.norm(word)]
        if len(p["nunca_produtos"]) == before:
            raise schema.ToolError(f"{word} não está em Nunca mostrar." + (f" Estão: {', '.join(item_list)}." if item_list else ""))
        return f"Volta a aparecer: {word}.", common._redoes("nunca_mostrar", {"palavra": word, "tirar": True}, word)
    if any(text.norm(x) == text.norm(word) for x in item_list):
        return f"{word} já está em Nunca mostrar.", None
    item_list.append(word)
    return f"Nenhuma oferta com «{word}» aparece mais.", common._redoes("nunca_mostrar", {"palavra": word}, word)

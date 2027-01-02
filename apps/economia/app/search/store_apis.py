"""O preço de cada item nas lojas que respondem por uma API: a Shopee, o AliExpress e, pelo SerpApi, a Amazon, o Mercado Livre e o Google Shopping."""
from integrations import keys
from matching import item_name, size
from search import answers, direct as search_direct, results, silent_stores
import settings


def _api_stopped(e, name_list, i, source, serv="serpapi"):
    """O erro na consulta do item i: anota que a fonte não respondeu por ele e diz se a busca para aqui (a chave recusada, o limite acabado,
    sem resposta). Parando, os itens que faltavam também ficam sem resposta, e o preço de antes deles continua."""
    settings.log(f"{_label(serv, source)} '{name_list[i]}': {e}")
    keys.note_refusal(serv, {"ok": False, "msg": str(e)})
    to = not str(e).startswith(keys.SERVICE_LIST[serv] + " recusou a consulta")
    if to:
        answers.note_unanswered(source, answers.PRICES_STAY)
    for n in name_list[i:] if to else name_list[i:i + 1]:
        silent_stores._searched(n, source, "falhou")
    return to


def _label(serv, source):
    return serv if source == keys.SERVICE_LIST[serv][2:] else f"{serv} {source}"


def _candidates(name, came_list, source, lowest_grade, fits):
    """{categoria: {loja: [produtos]}} dos que têm nome e preço, são o item e não têm nota baixa."""
    groups = {}
    for x in came_list:
        pn, price, before, grade = str(x["nome"] or "").strip(), x["preco"], x.get("de"), x.get("nota")
        if not pn or not price or (grade is not None and grade < lowest_grade) or not fits(name, pn):
            continue
        category, store = x.get("onde") or ("online", source)
        groups.setdefault(category, {}).setdefault(store, []).append(
            {"nome": pn[:80], "preco": price, "de": before if before and before > price else None, "tam": size.name_size(pn), "link": x["link"], "frete": x.get("frete")})
    return groups


def search_items(cfg, name_list, source, findings, serv="serpapi", lowest_grade=4.0, fits=None):
    """Uma consulta por item. findings(cfg, item): [{"nome", "preco", "link"}] e, quando há, "de" (o preço de antes), "nota", "frete" e "onde" (a
    categoria e a loja; sem ele, a própria source, no Online). Devolve [(categoria, parcial)]."""
    by_cat, n = {}, 0
    for i, name in enumerate(name_list):
        try:
            came_list = list(findings(cfg, name))
        except settings.StoreApiError as e:
            if _api_stopped(e, name_list, i, source, serv):
                break
            continue
        groups = _candidates(name, came_list, source, lowest_grade, fits or item_name.combines)
        silent_stores._searched(name, source, "achou" if groups else "nada")
        n += bool(groups)
        for category, by_network in groups.items():
            ent, offers = search_direct.build_item(name, by_network, shipping="carrinho" if category == "online" else None)
            raw_list, raw_offers = by_cat.setdefault(category, ([], []))
            raw_list.append(ent)
            raw_offers += offers
    settings.log(f"{_label(serv, source)}: {n} de {len(name_list)} item(ns) com preço")
    if n:  # a chave que um teste de antes deu como recusada voltou a valer
        keys.note_refusal(serv, {"ok": True})
    asked = dict(cfg, lista=[{"produto": x} for x in name_list])
    return [results.normalize(category, {"lojas": [], "cupons": [], "ofertas": raw_offers, "lista": raw_list, "_via": "api"}, asked) for category, (raw_list, raw_offers) in by_cat.items()]

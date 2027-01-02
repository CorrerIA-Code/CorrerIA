"""O resultado novo junto com o de antes."""
import copy
import threading

from data import files as data_files
from helpers import dates, money, text_economia as text
from matching import vocabulary
from search import compare, flyer_prices, focused, results, silent_stores
from services import offers, price_tiers, shopping_list
import settings
import state
from stores import find, home_mark, names as store_names, region, sites

_blend_lock = threading.Lock()
_BLENDS_IN_SEARCH = []  # o que foi juntado de fora (o encarte por foto) enquanto a busca rodava: ela junta no fim


def _prices_of(previous):
    """{produto: preços, tamanhos, links…} do ofertas.json, do jeito que o merge_categories recebe; sem os dos encartes vencidos."""
    base, previous = {}, flyer_prices.without_expired(previous)
    for i in previous.get("lista") or []:
        if isinstance(i, dict) and i.get("produto"):
            base[i["produto"]] = {"precos": dict(i.get("precos") or {}), "base": i.get("base"), "vistos": dict(i.get("vistos") or {}),
                                  "tamanhos": list(i.get("tamanhos") or []), "links": dict(i.get("links") or {}),
                                  "similares": list(i.get("similares") or []),
                                  "a_parte": {r: v for r, v in (i.get("a_parte") or {}).items() if v == "tamanho"}}
    return base


def _strip_networks(ent, outside):
    """Tira do item os preços, os tamanhos e os similares das lojas `fora` (os ids)."""
    for k in ("precos", "links", "vistos", "a_parte"):
        ent[k] = {rid: v for rid, v in ent[k].items() if rid not in outside}
    for k in ("tamanhos", "similares"):
        ent[k] = [t for t in ent[k] if not (isinstance(t, dict) and t.get("rede") in outside)]


def _what_stays(previous, old, cats, without_ai, names):
    """Do resultado de antes, o que a busca com a IA (que faz a lista toda de novo) não pôde conferir: o preço da loja
    que não respondeu pelo item e os da categoria em que a IA falhou (sem_ia). Devolve (os preços por item, [as categorias só
    com essas lojas, e as ofertas da que não respondeu nada])."""
    name_of = store_names.names_by_id(*old.values())
    pre_failures, base = {c[:4] + "-" for c in without_ai}, {}
    for prod, ent in _prices_of(previous).items():
        if prod not in names:
            continue
        networks = set(ent["precos"]) | {t.get("rede") for t in ent["tamanhos"] + ent["similares"] if isinstance(t, dict)}
        # E o que veio pelo Google Shopping, quando ele não respondeu pelo item (o limite do SerpApi acabou no meio) ou o item já comprado não foi perguntado
        no_google = {rid for rid, v in ent["vistos"].items() if (v or {}).get("via") == "api"} if silent_stores._is_muted(prod, "Google Shopping") or text.norm(prod) in silent_stores.SPARED else set()
        _strip_networks(ent, {rid for rid in networks if not silent_stores._is_muted(prod, name_of.get(rid, ""))
                          and not ((str(rid)[:5] in pre_failures or rid in no_google) and not silent_stores.QUERY.get((text.norm(prod), text.norm(name_of.get(rid, "")))))})
        if ent["precos"] or ent["tamanhos"]:
            base[prod] = ent
    they_stay = {rid for ent in base.values() for rid in list(ent["precos"]) + [t["rede"] for t in ent["tamanhos"] + ent["similares"]]}
    silent_list = {text.norm(x) for x in silent_stores.SILENT_STORES} | {store for item, store in silent_stores.LATER if not item}
    they_stay |= {rid for rid, name in name_of.items() if text.norm(name) in silent_list}
    stale_items = []
    for cid, c in old.items():
        ids = {r["id"] for r in c.get("redes") or [] if r.get("id") in they_stay}
        if cid in cats and cid not in without_ai and ids:
            stale_items.append((dict(c, redes=[r for r in c["redes"] if r["id"] in ids], cupons=[], contas=[],
                                lojas=[dict(l, fontes=l.get("fontes") or []) for l in c.get("lojas") or [] if l.get("rede") in ids],
                                ofertas=[o for o in c.get("ofertas") or [] if text.norm(name_of.get(o.get("rede"), "")) in silent_list]), {}))
    return base, stale_items


def list_items(item_list, categories):
    """Os itens da lista como ficam no documento, com a faixa de quantidade que a oferta de atacado de cada loja diz."""
    usual, wholesale = results.usual_prices(), [o for c in categories if isinstance(c, dict) for o in c.get("ofertas") or [] if isinstance(o, dict) and o.get("tipo") == "atacado"]
    items = [results.item_offers(p, v, usual) for p, v in item_list.items()]
    for i in items if wholesale else ():
        base = (i.get("base") or {}).get("quantidade")

        def same_size(o, base=base):
            extent = compare.offer_size(o)
            return not base or not extent or money.same_size(extent[0], base)
        price_tiers.note_from_offers(i, offers.offers_for_item(i["produto"], wholesale)[0], same_size)
    return items


def blend_result(result, cfg, extra=None, map_data=None, full=False, new_stores=False, out_of_search=False):
    """Junta [(categoria, parcial)] ao ofertas.json atual, sem apagar o resto. Devolve a lista de preços juntada.
    fora_da_busca: veio de fora da busca (o encarte por foto); com uma busca rodando, ela junta isso de novo no fim."""
    with _blend_lock:
        if out_of_search and state.SEARCH["rodando"]:
            _BLENDS_IN_SEARCH.extend(copy.deepcopy(result))
        previous = data_files.read_json(settings.OFFERS, {}) or {}
        new_list = [c for c in (previous.get("categorias") or []) if isinstance(c, dict)]
        base = _prices_of(previous)
        # A loja que acabou de ser consultada pelo site manda: o preço antigo dela para o item sai, mesmo se agora não achou nada. Assim um
        # produto casado errado numa busca antiga não fica para sempre. A que não respondeu pelo item não manda: o preço de antes dela
        # continua
        for cat, _ in result:
            searched, networks_b = set(cat.get("_buscados") or []), set(cat.get("_redes_buscadas") or [])
            if not searched or not networks_b:
                continue
            # a mesma loja em outra categoria também sai: o Fort que era "mercado que entrega" e agora é loja do bairro
            name_of = {r["id"][5:]: r["nome"] for r in cat.get("redes") or []}
            networks_b |= {pre + rid[5:] for rid in list(networks_b) for pre in ("merc-", "farm-", "pets-", "onli-") if len(rid) > 5}
            for prod, ent in base.items():
                if text.norm(prod) in searched:
                    _strip_networks(ent, {rid for rid in networks_b if not silent_stores._is_muted(prod, name_of.get(rid[5:], ""))})
        partials = [base]
        focused.merge_focused(new_list, partials, result)
        if full:  # busca feita: nenhuma loja está mais "esperando a próxima busca"
            for c in new_list:
                for l in c.get("lojas") or []:
                    l.pop("nova", None)
        if map_data:
            find.apply_map(new_list, map_data, cfg, mark_new=new_stores)
        region.apply_region(new_list, cfg)
        sites.mark_sources(new_list)
        item_list = results.merge_categories(partials, results.list_departments(cfg))
        report = previous.get("relatorio") if isinstance(previous.get("relatorio"), dict) else {}
        report["sem_preco"] = [n for n in shopping_list.list_names(cfg) if n not in item_list]
        report["sugestoes"] = vocabulary.suggestions_for(report["sem_preco"])
        # O relatório de cada fonte, também a do SerpApi: com a IA desligada, é ele que diz na tela Lojas de onde vem o preço
        for k in ("diretas", "shopee", "aliexpress", "folhetos", "google_shopping", "amazon", "mercadolivre"):
            if k in (extra or {}):
                report[k] = extra[k]
            elif full and not cfg.get("_sozinha"):  # a busca de tudo refaz o relatório: a fonte desligada sai
                report.pop(k, None)
        if full:
            report["sem_resposta"] = silent_stores.who_is_silent()
        offer_items = list_items(item_list, new_list)
        results.save_similar_items(offer_items)
        data_files.write_json(settings.OFFERS, dict(previous, versao=2, origem="ia_home_assistant", gerado_em=dates.now() if full else previous.get("gerado_em") or dates.now(),
                                  atualizado_em=dates.now(), lista=offer_items, **{home_mark.MARK: home_mark.mark_of(cfg)},
                                  categorias=new_list, relatorio=report))
        return item_list

"""O que se acha sem gastar IA."""
from functools import partial

from flyers import instagram, weekly
from integrations import aliexpress, serpapi, shopee
from search import answers, direct as search_direct, silent_stores
from services import options
import settings
from stores import catalog, direct as stores_direct, offers_page


def _ask(what, source, fn, *args, waits=answers.PRICES_STAY, default=(), **kw):
    """O que a fonte respondeu. A que falhou por inteiro fica anotada pelo nome: vazio seria «não há»."""
    try:
        return fn(*args, **kw)
    except Exception as e:  # noqa: BLE001
        settings.log(f"{what}: {e}")
        answers.note_unanswered(source, waits)
        return default


def _join(already, found):
    for c, _ in found:
        already[c["id"]] = sorted(set(already.get(c["id"]) or []) | {r["nome"] for r in c["redes"]})


def _house_sites(cfg, cats, items, relax, already):
    """Os sites das próprias lojas: a busca direta, as páginas de produto, a busca do site e a página de ofertas."""
    found, sites = [], "O site das lojas"
    local_list = [c for c in cats if c in ("mercados", "farmacias", "petshops")]
    if local_list:
        _ask("busca direta", sites, stores_direct.refreshes_direct, cfg)
        direct = _ask("busca direta", sites, search_direct.direct_search, cfg, items, local_list, relax=relax)
        for c, _ in direct:
            already[c["id"]] = sorted(r["nome"] for r in c["redes"] if r["nome"] not in silent_stores.SILENT_STORES)  # A IA procura o da que não respondeu
        found += direct
    for what, fn, args in (("páginas de produto", catalog.search_catalogs, (items, cats)), ("busca do site", offers_page.search_sites, (items, cats)),
                           ("ofertas do site", offers_page.search_offer_pages, (cats, already, items))):
        came = _ask(what, sites, fn, cfg, *args)
        _join(already, came)
        found += came
    return found


def _services(cfg, cats, items, already):
    """(nome no relatório, o que veio) de cada serviço de preço ligado."""
    online = "online" in cats
    counted = not cfg.get("_sozinha")  # o que tem limite no mês fica para a busca que a pessoa pede
    if counted and serpapi.serpapi_shopping_enabled(cfg):
        came = _ask("serpapi shopping", "Google Shopping", serpapi.search_serpapi_shopping, cfg, cats, items, already=already)
        _join(already, came)
        yield "google_shopping", came
    for key, name, on, fn in (("amazon", "Amazon", serpapi.serpapi_amazon_enabled, partial(serpapi.search_serpapi_store, "amazon")), ("mercadolivre", "Mercado Livre", serpapi.serpapi_ml_enabled, partial(serpapi.search_serpapi_store, "mercadolivre")),
                              ("shopee", "Shopee", shopee.shopee_enabled, shopee.search_shopee), ("aliexpress", "AliExpress", aliexpress.aliexpress_enabled, aliexpress.search_aliexpress)):
        if online and on(cfg) and (counted or key not in ("amazon", "mercadolivre")):
            came = _ask(f"serpapi {name}" if key in ("amazon", "mercadolivre") else key, name, fn, cfg, items)
            if came:
                already["online"] = sorted(set(already.get("online") or []) | {name})
            yield key, came


# ---------- primeiro o que não gasta IA ----------
def search_scripts(cfg, cats, items=None, read_flyers=True, relax=False):
    """Busca direta nas lojas, Shopee pela API e folhetos (lidos uma vez por semana). Devolve (resultado, relatório)."""
    result, rel, already = [], {}, {}
    if options.option("lojas_diretas", cfg):
        result += _house_sites(cfg, cats, items, relax, already)
        if result:
            rel["diretas"] = sorted({r["nome"] for c, _ in result for r in c["redes"]})
    for key, came in _services(cfg, cats, items, already):
        if came:
            result += came
            rel[key] = sum(len(p) for _, p in came)
    # logo depois do site: o folheto das lojas que não têm preço por lá
    found, status = _ask("folhetos", "O site dos folhetos", lambda: weekly.search_flyers(cfg, weekly.flyer_stores(cfg, cats, already=already), only_stored=not read_flyers), waits=answers.FLYERS_WAIT, default=([], {}))
    result += found
    weekly.merge_flyer_status(rel, status)
    posts = _ask("Instagram", "Instagram", instagram.search_instagram, cfg, cats, already, waits=answers.FLYERS_WAIT, read=read_flyers)
    if posts:
        result += posts
        rel["instagram"] = sorted({r["nome"] for c, _ in posts for r in c["redes"]})
    return result, rel, already

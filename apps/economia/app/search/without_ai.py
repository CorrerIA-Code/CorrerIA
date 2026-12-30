"""O que se acha sem gastar IA."""

from flyers import instagram, weekly
from integrations import aliexpress, serpapi, shopee
from search import direct as search_direct, silent_stores
from services import options
import settings
from stores import catalog, direct as stores_direct, offers_page

# ---------- primeiro o que não gasta IA ----------
def search_scripts(cfg, cats, items=None, read_flyers=True, relax=False):
    """Busca direta nas lojas, Shopee pela API e folhetos (lidos uma vez por semana). Devolve (resultado, relatório)."""
    result, rel, already = [], {}, {}
    local_list = [c for c in cats if c in ("mercados", "farmacias", "petshops")]
    if local_list and options.option("lojas_diretas", cfg):
        try:
            stores_direct.refreshes_direct(cfg)
            d = search_direct.direct_search(cfg, items, local_list, relax=relax)
        except Exception as e:  # noqa: BLE001
            d = []
            settings.log(f"busca direta: {e}")
        if d:
            result += d
            rel["diretas"] = sorted({r["nome"] for c, _ in d for r in c["redes"]})
            for c, _ in d:
                already[c["id"]] = sorted(r["nome"] for r in c["redes"] if r["nome"] not in silent_stores.SILENT_STORES)  # A IA procura o da que não respondeu
    if options.option("lojas_diretas", cfg):
        try:
            ca = catalog.search_catalogs(cfg, items, cats)
        except Exception as e:  # noqa: BLE001
            ca = []
            settings.log(f"páginas de produto: {e}")
        if ca:
            result += ca
            rel["diretas"] = sorted(set(rel.get("diretas") or []) | {r["nome"] for c, _ in ca for r in c["redes"]})
            for c, _ in ca:
                already[c["id"]] = sorted(set(already.get(c["id"]) or []) | {r["nome"] for r in c["redes"]})
        try:
            bs = offers_page.search_sites(cfg, items, cats)
        except Exception as e:  # noqa: BLE001
            bs = []
            settings.log(f"busca do site: {e}")
        if bs:
            result += bs
            rel["diretas"] = sorted(set(rel.get("diretas") or []) | {r["nome"] for c, _ in bs for r in c["redes"]})
            for c, _ in bs:
                already[c["id"]] = sorted(set(already.get(c["id"]) or []) | {r["nome"] for r in c["redes"]})
        try:
            po = offers_page.search_offer_pages(cfg, cats, already, items)
        except Exception as e:  # noqa: BLE001
            po = []
            settings.log(f"ofertas do site: {e}")
        if po:
            result += po
            rel["diretas"] = sorted(set(rel.get("diretas") or []) | {r["nome"] for c, _ in po for r in c["redes"]})
            for c, _ in po:
                already[c["id"]] = sorted(set(already.get(c["id"]) or []) | {r["nome"] for r in c["redes"]})
    if serpapi.serpapi_shopping_enabled(cfg):
        try:
            gs = serpapi.search_serpapi_shopping(cfg, cats, items, already=already)
        except Exception as e:  # noqa: BLE001
            gs = []
            settings.log(f"serpapi shopping: {e}")
        if gs:
            result += gs
            rel["google_shopping"] = sum(len(p) for _, p in gs)
            for c, _ in gs:
                already[c["id"]] = sorted(set(already.get(c["id"]) or []) | {r["nome"] for r in c["redes"]})
    if "online" in cats and serpapi.serpapi_amazon_enabled(cfg):
        try:
            am = serpapi.search_serpapi_amazon(cfg, items)
        except Exception as e:  # noqa: BLE001
            am = []
            settings.log(f"serpapi amazon: {e}")
        if am:
            result += am
            rel["amazon"] = sum(len(p) for _, p in am)
            already["online"] = sorted(set(already.get("online") or []) | {"Amazon"})
    if "online" in cats and serpapi.serpapi_ml_enabled(cfg):
        try:
            ml = serpapi.search_serpapi_ml(cfg, items)
        except Exception as e:  # noqa: BLE001
            ml = []
            settings.log(f"serpapi Mercado Livre: {e}")
        if ml:
            result += ml
            rel["mercadolivre"] = sum(len(p) for _, p in ml)
            already["online"] = sorted(set(already.get("online") or []) | {"Mercado Livre"})
    if "online" in cats and shopee.shopee_enabled(cfg):
        try:
            sh = shopee.search_shopee(cfg, items)
        except Exception as e:  # noqa: BLE001
            sh = []
            settings.log(f"shopee: {e}")
        if sh:
            result += sh
            rel["shopee"] = sum(len(p) for _, p in sh)
            already["online"] = sorted(set(already.get("online") or []) | {"Shopee"})
    if "online" in cats and aliexpress.aliexpress_enabled(cfg):
        try:
            al = aliexpress.search_aliexpress(cfg, items)
        except Exception as e:  # noqa: BLE001
            al = []
            settings.log(f"aliexpress: {e}")
        if al:
            result += al
            rel["aliexpress"] = sum(len(p) for _, p in al)
            already["online"] = sorted(set(already.get("online") or []) | {"AliExpress"})
    try:  # logo depois do site: o folheto das lojas que não têm preço por lá
        fo, st = weekly.search_flyers(cfg, weekly.flyer_stores(cfg, cats, already=already), only_stored=not read_flyers)
    except Exception as e:  # noqa: BLE001
        fo, st = [], {}
        settings.log(f"folhetos: {e}")
    result += fo
    weekly.merge_flyer_status(rel, st)
    try:
        ig = instagram.search_instagram(cfg, cats, already, read=read_flyers)
    except Exception as e:  # noqa: BLE001
        ig = []
        settings.log(f"Instagram: {e}")
    if ig:
        result += ig
        rel["instagram"] = sorted({r["nome"] for c, _ in ig for r in c["redes"]})
    return result, rel, already

"""O que se acha sem gastar IA."""

from flyers import instagram, weekly
from integrations import aliexpress, serpapi, shopee
from search import direct as search_direct, silent_stores
from services import options
import settings
from stores import catalog, direct as stores_direct, offers_page

# ---------- primeiro o que não gasta IA ----------
def busca_scripts(cfg, cats, itens=None, ler_folhetos=True, relaxar=False):
    """Busca direta nas lojas, Shopee pela API e folhetos (lidos uma vez por semana). Devolve (resultado, relatório)."""
    resultado, rel, ja = [], {}, {}
    locais = [c for c in cats if c in ("mercados", "farmacias", "petshops")]
    if locais and options.opcao("lojas_diretas", cfg):
        try:
            stores_direct.atualiza_diretas(cfg)
            d = search_direct.busca_direta(cfg, itens, locais, relaxar=relaxar)
        except Exception as e:  # noqa: BLE001
            d = []
            settings.log(f"busca direta: {e}")
        if d:
            resultado += d
            rel["diretas"] = sorted({r["nome"] for c, _ in d for r in c["redes"]})
            for c, _ in d:
                ja[c["id"]] = sorted(r["nome"] for r in c["redes"] if r["nome"] not in silent_stores.MUDAS)  # A IA procura o da que não respondeu
    if options.opcao("lojas_diretas", cfg):
        try:
            ca = catalog.busca_catalogos(cfg, itens, cats)
        except Exception as e:  # noqa: BLE001
            ca = []
            settings.log(f"páginas de produto: {e}")
        if ca:
            resultado += ca
            rel["diretas"] = sorted(set(rel.get("diretas") or []) | {r["nome"] for c, _ in ca for r in c["redes"]})
            for c, _ in ca:
                ja[c["id"]] = sorted(set(ja.get(c["id"]) or []) | {r["nome"] for r in c["redes"]})
        try:
            bs = offers_page.busca_sites(cfg, itens, cats)
        except Exception as e:  # noqa: BLE001
            bs = []
            settings.log(f"busca do site: {e}")
        if bs:
            resultado += bs
            rel["diretas"] = sorted(set(rel.get("diretas") or []) | {r["nome"] for c, _ in bs for r in c["redes"]})
            for c, _ in bs:
                ja[c["id"]] = sorted(set(ja.get(c["id"]) or []) | {r["nome"] for r in c["redes"]})
        try:
            po = offers_page.busca_paginas_ofertas(cfg, cats, ja, itens)
        except Exception as e:  # noqa: BLE001
            po = []
            settings.log(f"ofertas do site: {e}")
        if po:
            resultado += po
            rel["diretas"] = sorted(set(rel.get("diretas") or []) | {r["nome"] for c, _ in po for r in c["redes"]})
            for c, _ in po:
                ja[c["id"]] = sorted(set(ja.get(c["id"]) or []) | {r["nome"] for r in c["redes"]})
    if serpapi.serpapi_shopping_ligado(cfg):
        try:
            gs = serpapi.busca_serpapi_shopping(cfg, cats, itens, ja=ja)
        except Exception as e:  # noqa: BLE001
            gs = []
            settings.log(f"serpapi shopping: {e}")
        if gs:
            resultado += gs
            rel["google_shopping"] = sum(len(p) for _, p in gs)
            for c, _ in gs:
                ja[c["id"]] = sorted(set(ja.get(c["id"]) or []) | {r["nome"] for r in c["redes"]})
    if "online" in cats and serpapi.serpapi_amazon_ligada(cfg):
        try:
            am = serpapi.busca_serpapi_amazon(cfg, itens)
        except Exception as e:  # noqa: BLE001
            am = []
            settings.log(f"serpapi amazon: {e}")
        if am:
            resultado += am
            rel["amazon"] = sum(len(p) for _, p in am)
            ja["online"] = sorted(set(ja.get("online") or []) | {"Amazon"})
    if "online" in cats and serpapi.serpapi_ml_ligado(cfg):
        try:
            ml = serpapi.busca_serpapi_ml(cfg, itens)
        except Exception as e:  # noqa: BLE001
            ml = []
            settings.log(f"serpapi Mercado Livre: {e}")
        if ml:
            resultado += ml
            rel["mercadolivre"] = sum(len(p) for _, p in ml)
            ja["online"] = sorted(set(ja.get("online") or []) | {"Mercado Livre"})
    if "online" in cats and shopee.shopee_ligada(cfg):
        try:
            sh = shopee.busca_shopee(cfg, itens)
        except Exception as e:  # noqa: BLE001
            sh = []
            settings.log(f"shopee: {e}")
        if sh:
            resultado += sh
            rel["shopee"] = sum(len(p) for _, p in sh)
            ja["online"] = sorted(set(ja.get("online") or []) | {"Shopee"})
    if "online" in cats and aliexpress.aliexpress_ligado(cfg):
        try:
            al = aliexpress.busca_aliexpress(cfg, itens)
        except Exception as e:  # noqa: BLE001
            al = []
            settings.log(f"aliexpress: {e}")
        if al:
            resultado += al
            rel["aliexpress"] = sum(len(p) for _, p in al)
            ja["online"] = sorted(set(ja.get("online") or []) | {"AliExpress"})
    try:  # logo depois do site: o folheto das lojas que não têm preço por lá
        fo, st = weekly.busca_folhetos(cfg, weekly.lojas_folheto(cfg, cats, ja=ja), so_guardados=not ler_folhetos)
    except Exception as e:  # noqa: BLE001
        fo, st = [], {}
        settings.log(f"folhetos: {e}")
    resultado += fo
    weekly.juntar_folheto_status(rel, st)
    try:
        ig = instagram.busca_instagram(cfg, cats, ja, ler=ler_folhetos)
    except Exception as e:  # noqa: BLE001
        ig = []
        settings.log(f"Instagram: {e}")
    if ig:
        resultado += ig
        rel["instagram"] = sorted({r["nome"] for c, _ in ig for r in c["redes"]})
    return resultado, rel, ja

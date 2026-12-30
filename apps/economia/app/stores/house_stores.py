"""As lojas que a casa já tem: as do mapa, da última leitura, e as que já davam o preço pelo site."""
from datetime import datetime, timedelta, timezone

from data import files as data_files
from helpers import text_economia as text
import settings
from stores import direct as stores_direct, map as map_mod


def on_the_map():
    """{categoria: [{nome, site…}]} do mapa guardado, da mais perto para a mais longe."""
    kept = data_files.read_json(map_mod.MAP_STORES, {}) or {}
    stores = kept.get("lojas") if isinstance(kept, dict) else None
    return {c: [l for l in ls if isinstance(l, dict) and l.get("nome")] for c, ls in stores.items() if c in ("mercados", "farmacias", "petshops") and isinstance(ls, list)} if isinstance(stores, dict) else {}


def keep_used():
    """Os sites testados (lojas_site.json), com as lojas em uso que faltam nele. Até a 1.192.0, duas redes vinham escritas no módulo e não ficavam neste arquivo: a que
    deu preço na última busca entra como da casa e continua, também se o mapa não a mostra. Depois disso, toda loja com preço já está aqui, e nada entra."""
    memo = data_files.read_json(stores_direct.SITE_STORES, {}) or {}
    offers = data_files.read_json(settings.OFFERS, {}) or {}
    names_of = {r["id"]: (r["nome"], c["id"]) for c in offers.get("categorias") or [] if isinstance(c, dict) for r in c.get("redes") or [] if isinstance(r, dict) and r.get("id") and r.get("nome")}
    added, last_week = {}, (datetime.now(timezone.utc) - timedelta(days=8)).isoformat(timespec="seconds")  # testado de novo na próxima busca
    for item in offers.get("lista") or []:
        seen, links = (item.get("vistos"), item.get("links")) if isinstance(item, dict) else (None, None)
        for store, how in (seen or {}).items():
            link = (links or {}).get(store)
            if (how or {}).get("via") != "site" or store not in names_of or not text.url_ok(link):
                continue
            site = stores_direct.source_of(link)
            if site not in memo:
                name, category = names_of[store]
                added[site] = {"nome": name, "categoria": category, "vtex": True, "permite": True, "em": last_week, **({"da_casa": True} if category != "online" else {})}
    if added:
        memo.update(added)
        data_files.write_json(stores_direct.SITE_STORES, memo)
        settings.log("lojas com preço direto que continuam: " + ", ".join(v["nome"] for v in added.values()))
    return memo

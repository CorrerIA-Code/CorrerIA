"""As lojas que a casa já tem: as que ela ainda quer, as do mapa, da última leitura, e as que já davam o preço pelo site."""
from datetime import datetime, timedelta, timezone

from data import export, files as data_files
from helpers import text_economia as text
import settings
from stores import direct as stores_direct, known_stores, map as map_mod

NEARBY = ("mercados", "farmacias", "petshops")


def radius_of(cfg):
    try:
        return float(cfg.get("raio_km") or 2)
    except (TypeError, ValueError):
        return 2.0


class Followed:
    """«A casa ainda quer esta loja, e ela está perto?»: quem vai ler, buscar ou perguntar o preço de uma loja pergunta aqui. A conta é a do followed_networks, a
    mesma das telas. categories: as de uma busca que ainda não foi gravada."""

    def __init__(self, cfg, categories=None):
        if categories is None:
            categories = (data_files.read_json(settings.OFFERS, {}) or {}).get("categorias") or []
        self.cfg, self.categories = cfg, [c for c in categories if isinstance(c, dict)]
        self.info, self.wants = export.followed_networks(cfg, {"categorias": self.categories})
        self._known = {}

    def wants_name(self, name, cat_id):
        """A mesma pergunta pelo nome, para a loja que a busca pode ainda não ter trazido: a posta à mão, a do site testado."""
        name = (text.clipped_text(name, 60) or "").split(",")[0].strip()
        if not name or not cat_id:
            return False
        if cat_id not in self._known:
            self._known[cat_id] = known_stores.KnownStores(self.cfg, cat_id, [r for c in self.categories if c.get("id") == cat_id for r in c.get("redes") or []])
        rid, _ = self._known[cat_id].find(stores_direct.direct_name(name))
        return self.wants(rid) if rid in self.info else rid not in ((self.cfg.get("lojas") or {}).get("ignorar") or [])

    def nearby(self, cats=None):
        """[(tipo, id, nome, loja)] das lojas com endereço que a casa quer."""
        return [(c["id"], l["rede"], self.info[l["rede"]]["nome"], l) for c in self.categories if c.get("id") in NEARBY and (cats is None or c["id"] in cats)
                for l in c.get("lojas") or [] if isinstance(l, dict) and l.get("rede") in self.info and self.wants(l["rede"])]

    def added(self, cats=None):
        """As postas à mão que a casa quer, cada uma com o nome sem o endereço."""
        rows = [a for a in (self.cfg.get("lojas") or {}).get("adicionar") or [] if isinstance(a, dict) and text.clipped_text(a.get("nome"), 60)]
        return [dict(a, nome=text.clipped_text(a["nome"], 60).split(",")[0].strip()) for a in rows
                if (cats is None or a.get("categoria") in cats) and self.wants_name(a["nome"], a.get("categoria") or "mercados")]


def stores_around(cfg):
    """[(tipo, nome)] das lojas com endereço no raio, queira a casa ou não: a desligada continua a ser do bairro, e não um mercado que entrega."""
    out, radius = [], radius_of(cfg)
    for c in (data_files.read_json(settings.OFFERS, {}) or {}).get("categorias") or []:
        if not isinstance(c, dict) or c.get("id") not in NEARBY:
            continue
        name_list = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        for l in c.get("lojas") or []:
            far = l.get("distancia_km") if isinstance(l, dict) else None
            if isinstance(far, (int, float)) and far <= radius and name_list.get(l.get("rede")):
                out.append((c["id"], name_list[l["rede"]]))
    return out


def on_the_map():
    """{categoria: [{nome, site…}]} do mapa guardado, da mais perto para a mais longe."""
    kept = data_files.read_json(map_mod.MAP_STORES, {}) or {}
    stores = kept.get("lojas") if isinstance(kept, dict) else None
    return {c: [l for l in ls if isinstance(l, dict) and l.get("nome")] for c, ls in stores.items() if c in NEARBY and isinstance(ls, list)} if isinstance(stores, dict) else {}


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

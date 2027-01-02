"""A loja que a casa já conhece. É no id dela que ficam o desligar, o desconto, o clube e os cupons: com o nome escrito de outro jeito («Mar Supermercados», «Supermercado Mar»),
a loja que chega é a mesma, e não outra."""
from data import files as data_files
from helpers import text_economia as text
from integrations import postal_code
import settings
from stores import names


def store_id(cat_id, name):
    return f"{str(cat_id)[:4]}-{text.slug(name, 30)}"


def name_of_id(rid):
    """«Supermercado Mar» de "merc-supermercado-mar": o nome da loja que nenhuma busca trouxe ainda para esta casa."""
    return names.pretty_name(str(rid or "")[5:].replace("-", " ").upper()) or ""


def same_written(a, b, city=()):
    """Os dois nomes são a mesma loja escrita de outro jeito? Mais exigente que o same_store, que compara lojas do mesmo lugar: uma palavra a mais só não muda nada
    quando é a da cidade."""
    if names.two_formats(a, b):
        return False
    short, whole = sorted((names.store_key(a).split(), names.store_key(b).split()), key=len)
    return bool(short) and whole[:len(short)] == short and all(w in city for w in whole[len(short):])


def chosen_ids(cfg):
    """Os ids das lojas em que a casa mexeu: as desligadas, as mantidas, as do clube, as com desconto, telefone ou vale, as dos cupons guardados e as escolhidas para um item."""
    stores, discounts = cfg.get("lojas") or {}, cfg.get("descontos")
    ids = [*(stores.get("ignorar") or []), *(stores.get("manter") or []), *(cfg.get("clubes") or []), *(discounts if isinstance(discounts, dict) else {})]
    ids += [i for field in ("nao_compro", "contato", "vales", "cartoes") if isinstance(stores.get(field), dict) for i in stores[field]]
    ids += [c.get("rede") for c in cfg.get("cupons_meus") or [] if isinstance(c, dict)]
    ids += [i["escolha"].get("rede") for i in cfg.get("lista") or [] if isinstance(i, dict) and isinstance(i.get("escolha"), dict)]
    return [i for i in dict.fromkeys(ids) if isinstance(i, str)]


def site_by_hand(cfg, name):
    """O site que a pessoa escreveu para esta loja. A de nome igual vem antes da parecida: o do Mercado Sol não é o do Mercado Sol Atacado."""
    rows = [(text.clipped_text(a["nome"], 60).split(",")[0], a["site"]) for a in (cfg.get("lojas") or {}).get("adicionar") or []
            if isinstance(a, dict) and text.url_ok(a.get("site")) and text.clipped_text(a.get("nome"), 60)]
    return next((site for n, site in rows if text.norm(n) == text.norm(name)), None) or next((site for n, site in rows if names.same_store(n, name)), None)


class KnownStores:
    """As lojas de um tipo que a casa já conhece: as em que ela mexeu, as da última busca e as postas à mão. networks: as redes de uma busca que ainda não foi gravada."""

    def __init__(self, cfg, cat_id, networks=None):
        self.cat_id, self.networks = cat_id, {}
        if networks is None:
            kept = (data_files.read_json(settings.OFFERS, {}) or {}).get("categorias") or []
            networks = [r for c in kept if isinstance(c, dict) and c.get("id") == cat_id for r in c.get("redes") or []]
        self.networks.update({r["id"]: r["nome"] for r in networks if isinstance(r, dict) and r.get("id") and r.get("nome")})
        self.chosen = [i for i in chosen_ids(cfg) if i.startswith(str(cat_id)[:4] + "-")]
        for a in (cfg.get("lojas") or {}).get("adicionar") or []:
            if isinstance(a, dict) and a.get("categoria") == cat_id and (name := (text.clipped_text(a.get("nome"), 60) or "").split(",")[0].strip()):
                self.networks.setdefault(store_id(cat_id, name), name)
        self.city = set(text.norm((postal_code.cep_address(cfg.get("cep"), network=False) or {}).get("cidade") or "").split())

    def find(self, name):
        """(o id, o nome) da loja: os da que a casa já conhece ou, sem nenhuma, os deste nome. Uma loja da lista com o nome igual vem antes de qualquer parecida."""
        own = store_id(self.cat_id, name)
        if own not in self.networks and own not in self.chosen and not names.is_marketplace(name):
            for rid in [*self.chosen, *self.networks]:
                if same_written(name, self.networks.get(rid) or name_of_id(rid), self.city):
                    return rid, self.networks.setdefault(rid, name)
        self.networks.setdefault(own, name)
        return own, name

"""O nome, o site e a rede de uma loja."""
import re
import urllib.request
from functools import lru_cache

from helpers import text_economia as text
from stores import direct as stores_direct, store_list

# O que a IA põe depois do nome da loja («(outro vendedor)», «(online)», «- vendido por…») não é outra loja
_STORE_SUFFIX = re.compile(r"\s*(?:[\(\[][^)\]]*[\)\]]|[-–—|·]\s*(?:vendido|vendedor|loja oficial|online|site|app|marketplace|parceir)[^-–—|·]*)\s*$", re.I)
_EMPTY_ADDRESS = re.compile(r"^(?:n[aã]o (?:informad[oa]|dispon[ií]vel|encontrad[oa]|identificad[oa])|desconhecid[oa]|sem endere[cç]o|n/?a|null|none|-+|\?+)$", re.I)
_GENERIC_WORD = {"supermercado", "supermercados", "mercado", "mercados", "farmacia", "farmacias", "drogaria", "drogarias",
                     "petshop", "shop", "loja", "lojas", "store", "online", "atacado", "atacadista", "hiper", "super", "center", "brasil"}


def store_name(name):
    """O nome da loja sem o que vem depois dele (o vendedor, «online»); o nome sozinho, se não sobrar nada."""
    n = str(name or "").strip()
    for _ in range(3):
        m = _STORE_SUFFIX.sub("", n).strip()
        if not m or m == n:
            break
        n = m
    return n or str(name or "").strip()


def real_address(e):
    t = " ".join(str(e or "").split())
    return len(t) >= 6 and not _EMPTY_ADDRESS.match(t)


def store_site(name, url):
    """O site é da loja quando uma palavra do nome (de 4 letras ou mais, sem as genéricas) está no endereço dele (o domínio ou
    o caminho, como a página da loja no site de um shopping)."""
    u = urllib.parse.urlsplit(url)
    host = re.sub(r"[^a-z0-9]", "", text.norm(u.netloc + u.path))
    words = [p for p in re.split(r"[^a-z0-9]+", text.norm(name)) if len(p) >= 4 and p not in _GENERIC_WORD]
    if not words:
        return True  # só palavras genéricas: não dá para conferir
    together = "".join(p for p in re.split(r"[^a-z0-9]+", text.norm(name)) if p)
    return any(p in host for p in words) or (len(together) >= 6 and together[:10] in host)


def is_marketplace(name):
    n = text.norm(name)
    return any(text.norm(m) in n for m in [*list(store_list.MARKETPLACES.values()), "magazine luiza", "aliexpress", "temu", "shein", "submarino"])


def mkt_id(name):
    """"Mercado Livre" → "mercadolivre"; "Magazine Luiza" → "magalu"; None se não for um dos marketplaces do app."""
    n = text.norm(name)
    if "magazine luiza" in n:
        return "magalu"
    return next((k for k, v in store_list.MARKETPLACES.items() if text.norm(v) in n), None)


def ignored_store(name, cat, ignore):
    """A loja que o morador desmarcou em Mais › Lojas, pelo nome (o id é a categoria e o nome): vale também para
    as que ele cadastrou e as da lista antiga de folhetos, que não passam pelo resultado da busca."""
    n = (text.clipped_text(name, 60) or "").split(",")[0].strip()
    return bool(n) and bool(cat) and f"{str(cat)[:4]}-{text.slug(stores_direct.direct_name(n), 30)}" in ignore
OSM_KINDS = {
    "farmacias": ['nwr["amenity"="pharmacy"]', 'nwr["shop"="chemist"]'],
    "mercados": ['nwr["shop"~"^(supermarket|convenience|wholesale|greengrocer|butcher)$"]'],
    "petshops": ['nwr["shop"="pet"]', 'nwr["shop"="agrarian"]'],
}
# pet shop que vende remédio também é "pharmacy" no Google: o tipo principal e o nome dizem que não é farmácia
OTHER_CATEGORY = {"farmacias": {"pet_store", "veterinary_care"}, "mercados": {"pet_store", "veterinary_care", "pharmacy", "drugstore"}}
EXCLUDED_NAME = {"farmacias": re.compile(r"\b(pet|pets|petshop|vet|veterinari[ao]s?|animal|animais|agropecuari[ao]|agrovet\w*)\b"),
             "mercados": re.compile(r"\b(pet|pets|petshop|veterinari[ao]s?|agrovet\w*)\b")}
STORE_WORDS = {"farmacia", "farmacias", "drogaria", "drogarias", "droga", "supermercado", "supermercados", "mercado", "mercados",
                 "mercearia", "minimercado", "hipermercado", "atacadista", "atacado", "pet", "shop", "petshop", "loja", "lojas",
                 "super", "hiper", "de", "do", "da", "dos", "das", "e", "ltda", "me", "filial", "unidade"}


SOCIAL_NETWORKS = {"instagram.com": "o Instagram", "facebook.com": "o Facebook", "fb.com": "o Facebook", "wa.me": "o WhatsApp",
                 "whatsapp.com": "o WhatsApp", "linktr.ee": "um Linktree", "tiktok.com": "o TikTok", "youtube.com": "o YouTube",
                 "ifood.com.br": "o iFood", "rappi.com.br": "o Rappi", "business.site": "uma página do Google", "g.page": "uma página do Google"}


def social_network(u):
    """"o Instagram" quando o "site" da loja no mapa é rede social, WhatsApp ou app de entrega (não tem preço para ler)."""
    if not text.url_ok(u):
        return None
    h = urllib.parse.urlsplit(u).netloc.lower().split(":")[0]
    return next((v for k, v in SOCIAL_NETWORKS.items() if h == k or h.endswith("." + k)), None)


def site_store(u):
    return u if text.url_ok(u) and not social_network(u) else None


def social_store(u):
    return u if social_network(u) else None


def of_category(cat, name, primary=None):
    """A loja é mesmo desta categoria? ("Vanilla Pet Center" e "Farmácia Veterinária" não entram em farmácias.)"""
    if primary and primary in OTHER_CATEGORY.get(cat, ()):
        return False
    r = EXCLUDED_NAME.get(cat)
    return not (r and r.search(text.norm(name)))


def km_between(a, b, c, d):
    import math
    r = 6371.0
    p1, p2 = math.radians(a), math.radians(c)
    dp, dl = math.radians(c - a), math.radians(d - b)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(h)), 1)


@lru_cache(maxsize=16384)  # o mapa de uma cidade grande compara centenas de lojas, todas com todas
def store_key(name):
    """"Droga Raia" e "Raia" viram "raia"; "Farmácia da Praça" vira "praca";
    "Supermercado Vale - Exemplópolis" vira "vale" (o que vem depois do traço é filial, bairro ou cidade)."""
    base = re.split(r"\s+[-–|]\s+", str(name or ""), maxsplit=1)[0]
    w = [x for x in text.norm(base).split() if x not in STORE_WORDS]
    if not w:
        w = [x for x in text.norm(name).split() if x not in STORE_WORDS]
    return " ".join(w) or text.norm(name)


def same_store(a, b):
    ka, kb = store_key(a), store_key(b)
    return ka == kb or ka.startswith(kb + " ") or kb.startswith(ka + " ")


def same_place(a, b, name_a, name_b):
    """Duas lojas no mesmo lugar (até 150 m) com nomes quase iguais são a mesma ("Impeatriz", erro de digitação no mapa)."""
    import difflib
    if a.get("lat") is None or b.get("lat") is None or abs(a["lat"] - b["lat"]) > 0.002 or abs(a["lon"] - b["lon"]) > 0.003:  # longe demais, sem fazer a conta
        return False
    if km_between(a["lat"], a["lon"], b["lat"], b["lon"]) > 0.15:
        return False
    return difflib.SequenceMatcher(None, store_key(name_a), store_key(name_b)).ratio() >= 0.8


def pretty_name(n):
    """"DROGARIA DROGÃO EXEMPLÓPOLIS" → "Drogaria Drogão Exemplópolis" (nomes todos em maiúsculas no Google)."""
    n = text.clipped_text(n, 60)
    if not n or n != n.upper() or not any(ch.isalpha() for ch in n):
        return n
    small = {"de", "do", "da", "dos", "das", "e"}
    return " ".join(w.lower() if i and w.lower() in small else w.capitalize() for i, w in enumerate(n.split()))


def host_of(u):
    return re.sub(r"^www\.", "", urllib.parse.urlsplit(u).netloc) if "://" in str(u) else str(u)


def _km_txt(v):
    return str(v).replace(".", ",").removesuffix(",0")


def _min_txt(m):
    return f"{m} min" if m < 60 else f"{m // 60} h" + (f" {m % 60:02d}" if m % 60 else "")

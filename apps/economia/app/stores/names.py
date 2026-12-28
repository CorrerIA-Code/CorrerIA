"""O nome, o site e a rede de uma loja."""
import re
import urllib.request

from helpers import text
import settings
from stores import direct as stores_direct

# O que a IA põe depois do nome da loja («(outro vendedor)», «(online)», «- vendido por…») não é outra loja
_SUFIXO_LOJA = re.compile(r"\s*(?:[\(\[][^)\]]*[\)\]]|[-–—|·]\s*(?:vendido|vendedor|loja oficial|online|site|app|marketplace|parceir)[^-–—|·]*)\s*$", re.I)
_ENDERECO_VAZIO = re.compile(r"^(?:n[aã]o (?:informad[oa]|dispon[ií]vel|encontrad[oa]|identificad[oa])|desconhecid[oa]|sem endere[cç]o|n/?a|null|none|-+|\?+)$", re.I)
_PALAVRA_GENERICA = {"supermercado", "supermercados", "mercado", "mercados", "farmacia", "farmacias", "drogaria", "drogarias",
                     "petshop", "shop", "loja", "lojas", "store", "online", "atacado", "atacadista", "hiper", "super", "center", "brasil"}


def nome_da_loja(nome):
    """O nome da loja sem o que vem depois dele (o vendedor, «online»); o nome sozinho, se não sobrar nada."""
    n = str(nome or "").strip()
    for _ in range(3):
        m = _SUFIXO_LOJA.sub("", n).strip()
        if not m or m == n:
            break
        n = m
    return n or str(nome or "").strip()


def endereco_de_verdade(e):
    t = " ".join(str(e or "").split())
    return len(t) >= 6 and not _ENDERECO_VAZIO.match(t)


def site_da_loja(nome, url):
    """O site é da loja quando uma palavra do nome (de 4 letras ou mais, sem as genéricas) está no endereço dele (o domínio ou
    o caminho, como a página da loja no site de um shopping)."""
    u = urllib.parse.urlsplit(url)
    host = re.sub(r"[^a-z0-9]", "", text.norm(u.netloc + u.path))
    palavras = [p for p in re.split(r"[^a-z0-9]+", text.norm(nome)) if len(p) >= 4 and p not in _PALAVRA_GENERICA]
    if not palavras:
        return True  # só palavras genéricas: não dá para conferir
    junto = "".join(p for p in re.split(r"[^a-z0-9]+", text.norm(nome)) if p)
    return any(p in host for p in palavras) or (len(junto) >= 6 and junto[:10] in host)


def e_marketplace(nome):
    n = text.norm(nome)
    return any(text.norm(m) in n for m in [*list(settings.MARKETPLACES.values()), "magazine luiza", "aliexpress", "temu", "shein", "submarino"])


def mkt_id(nome):
    """"Mercado Livre" → "mercadolivre"; "Magazine Luiza" → "magalu"; None se não for um dos marketplaces do app."""
    n = text.norm(nome)
    if "magazine luiza" in n:
        return "magalu"
    return next((k for k, v in settings.MARKETPLACES.items() if text.norm(v) in n), None)


def loja_ignorada(nome, cat, ignorar):
    """A loja que o morador desmarcou em Mais › Lojas, pelo nome (o id é a categoria e o nome): vale também para
    as que ele cadastrou e as da lista antiga de folhetos, que não passam pelo resultado da busca."""
    n = (text.texto(nome, 60) or "").split(",")[0].strip()
    return bool(n) and bool(cat) and f"{str(cat)[:4]}-{text.slug(stores_direct.nome_direta(n), 30)}" in ignorar
OSM_TIPOS = {
    "farmacias": ['nwr["amenity"="pharmacy"]', 'nwr["shop"="chemist"]'],
    "mercados": ['nwr["shop"~"^(supermarket|convenience|wholesale|greengrocer|butcher)$"]'],
    "petshops": ['nwr["shop"="pet"]', 'nwr["shop"="agrarian"]'],
}
# pet shop que vende remédio também é "pharmacy" no Google: o tipo principal e o nome dizem que não é farmácia
OUTRA_CATEGORIA = {"farmacias": {"pet_store", "veterinary_care"}, "mercados": {"pet_store", "veterinary_care", "pharmacy", "drugstore"}}
NOME_FORA = {"farmacias": re.compile(r"\b(pet|pets|petshop|vet|veterinari[ao]s?|animal|animais|agropecuari[ao]|agrovet\w*)\b"),
             "mercados": re.compile(r"\b(pet|pets|petshop|veterinari[ao]s?|agrovet\w*)\b")}
PALAVRAS_LOJA = {"farmacia", "farmacias", "drogaria", "drogarias", "droga", "supermercado", "supermercados", "mercado", "mercados",
                 "mercearia", "minimercado", "hipermercado", "atacadista", "atacado", "pet", "shop", "petshop", "loja", "lojas",
                 "super", "hiper", "de", "do", "da", "dos", "das", "e", "ltda", "me", "filial", "unidade"}


REDES_SOCIAIS = {"instagram.com": "o Instagram", "facebook.com": "o Facebook", "fb.com": "o Facebook", "wa.me": "o WhatsApp",
                 "whatsapp.com": "o WhatsApp", "linktr.ee": "um Linktree", "tiktok.com": "o TikTok", "youtube.com": "o YouTube",
                 "ifood.com.br": "o iFood", "rappi.com.br": "o Rappi", "business.site": "uma página do Google", "g.page": "uma página do Google"}


def rede_social(u):
    """"o Instagram" quando o "site" da loja no mapa é rede social, WhatsApp ou app de entrega (não tem preço para ler)."""
    if not text.url_ok(u):
        return None
    h = urllib.parse.urlsplit(u).netloc.lower().split(":")[0]
    return next((v for k, v in REDES_SOCIAIS.items() if h == k or h.endswith("." + k)), None)


def site_loja(u):
    return u if text.url_ok(u) and not rede_social(u) else None


def social_loja(u):
    return u if rede_social(u) else None


def da_categoria(cat, nome, primario=None):
    """A loja é mesmo desta categoria? ("Vanilla Pet Center" e "Farmácia Veterinária" não entram em farmácias.)"""
    if primario and primario in OUTRA_CATEGORIA.get(cat, ()):
        return False
    r = NOME_FORA.get(cat)
    return not (r and r.search(text.norm(nome)))


def km_entre(a, b, c, d):
    import math
    r = 6371.0
    p1, p2 = math.radians(a), math.radians(c)
    dp, dl = math.radians(c - a), math.radians(d - b)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(h)), 1)


def chave_loja(nome):
    """"Droga Raia" e "Raia" viram "raia"; "Farmácia Preço Popular" vira "preco popular";
    "Supermercado Imperatriz - Exemplópolis" vira "imperatriz" (o que vem depois do traço é filial, bairro ou cidade)."""
    base = re.split(r"\s+[-–|]\s+", str(nome or ""), maxsplit=1)[0]
    w = [x for x in text.norm(base).split() if x not in PALAVRAS_LOJA]
    if not w:
        w = [x for x in text.norm(nome).split() if x not in PALAVRAS_LOJA]
    return " ".join(w) or text.norm(nome)


def mesma_loja(a, b):
    ka, kb = chave_loja(a), chave_loja(b)
    return ka == kb or ka.startswith(kb + " ") or kb.startswith(ka + " ")


def mesmo_lugar(a, b, nome_a, nome_b):
    """Duas lojas no mesmo lugar (até 150 m) com nomes quase iguais são a mesma ("Impeatriz", erro de digitação no mapa)."""
    import difflib
    if a.get("lat") is None or b.get("lat") is None:
        return False
    if km_entre(a["lat"], a["lon"], b["lat"], b["lon"]) > 0.15:
        return False
    return difflib.SequenceMatcher(None, chave_loja(nome_a), chave_loja(nome_b)).ratio() >= 0.8


def nome_bonito(n):
    """"DROGARIA DROGÃO EXEMPLÓPOLIS" → "Drogaria Drogão Exemplópolis" (nomes todos em maiúsculas no Google)."""
    n = text.texto(n, 60)
    if not n or n != n.upper() or not any(ch.isalpha() for ch in n):
        return n
    pequenas = {"de", "do", "da", "dos", "das", "e"}
    return " ".join(w.lower() if i and w.lower() in pequenas else w.capitalize() for i, w in enumerate(n.split()))


def host_de(u):
    return re.sub(r"^www\.", "", urllib.parse.urlsplit(u).netloc) if "://" in str(u) else str(u)


def _km_txt(v):
    return str(v).replace(".", ",").removesuffix(",0")


def _min_txt(m):
    return f"{m} min" if m < 60 else f"{m // 60} h" + (f" {m % 60:02d}" if m % 60 else "")

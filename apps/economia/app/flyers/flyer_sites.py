"""Os sites que juntam os folhetos das lojas, da tabela flyer-sites (shared/tables): o endereço de cada um, o jeito da página de uma loja nele e de onde vêm as imagens. A lista muda no
lugar quando a tabela muda."""
import functools
import re
import urllib.parse

from shared.live_tables import is_page

TABLE = "flyer-sites"
AGGREGATORS = []
READERS = {"kimbino", "seusfolhetos", "catalogosofertas"}  # os formatos que o aggregators.py entende
MAX_SITES = 20
IDENTIFIER, HOST, FOLDER = re.compile(r"[a-z0-9]{3,30}"), re.compile(r"(?:[a-z0-9-]+\.)+[a-z]{2,}"), re.compile(r"/(?:[A-Za-z0-9_-]+/)+")
STORE_PATH, NAME, SIZE, SLUG = re.compile(r"/[a-z0-9/_-]*\{\}[a-z0-9/_-]*"), re.compile(r"[a-z0-9-]*\{\}[a-z0-9-]*"), re.compile(r"[A-Za-z0-9]{3,20}"), re.compile(r"[a-z0-9-]{2,60}")


def _texts(value, pattern, least, most):
    return isinstance(value, list) and least <= len(value) <= most and all(isinstance(v, str) and pattern.fullmatch(v) for v in value)


def check_table(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro. Um leitor desconhecido não é erro: é de uma versão mais nova."""
    sites = data.get("sites") if isinstance(data, dict) else None
    if not isinstance(sites, list) or not 1 <= len(sites) <= MAX_SITES or not all(isinstance(s, dict) for s in sites):
        raise ValueError("os sites de folhetos: a forma")
    ids = [s.get("id") for s in sites]
    for s in sites:
        name, page = s.get("nome"), s.get("site")
        good = _texts([s.get("id"), s.get("leitor")], IDENTIFIER, 2, 2) and isinstance(name, str) and 1 <= len(name.strip()) == len(name) <= 40 and is_page(page) and urllib.parse.urlsplit(page)[2:] == ("", "", "")
        if not good or not _texts([s.get("loja")], STORE_PATH, 1, 1) or not _texts(s.get("nomes"), NAME, 1, 10) or not _texts(s.get("imagens"), HOST, 1, 5) or not _texts([s.get("pasta")], FOLDER, 1, 1) \
                or not _texts(s.get("tamanhos", []), SIZE, 0, 40) or not _texts([s.get("exemplo")], SLUG, 1, 1):
            raise ValueError(f"os sites de folhetos: {str(name)[:40]}")
    if len(set(ids)) != len(ids):
        raise ValueError("os sites de folhetos: um repetido")


def use_table(data):
    AGGREGATORS[:] = [{"id": s["id"], "nome": s["nome"], "base": s["site"], "loja": s["loja"], "variantes": s["nomes"], "leitor": s["leitor"], "imagens": s["imagens"], "pasta": s["pasta"], "tamanhos": s.get("tamanhos", [])}
                      for s in data["sites"] if s["leitor"] in READERS]


def for_screen():
    return [{"nome": a["nome"], "site": a["base"]} for a in AGGREGATORS]


def _is_of(host, domain):
    return f".{(host or '').lower().removeprefix('www.')}".endswith("." + domain.lower().removeprefix("www."))


def same_site(url, page):
    """O link está no mesmo site da página?"""
    return _is_of(urllib.parse.urlsplit(url).hostname, urllib.parse.urlsplit(page).hostname or "")


def is_image_host(url, site):
    return any(_is_of(urllib.parse.urlsplit(url).hostname, domain) for domain in site["imagens"])


@functools.lru_cache(maxsize=40)
def _pattern(reader, domains, folder):
    end, stop = r"\.(?:jpe?g|png|webp)", r"[^\"'\s<>"
    if reader == "kimbino":
        return re.compile(rf"https?://{stop}]*(?:{'|'.join(map(re.escape, domains))})/{stop}]*?{re.escape(folder)}(\d+/\d+)/(\d+){end}{stop},]*", re.I)
    if reader == "seusfolhetos":
        return re.compile(rf"(?:https?://{stop}/]+)?{re.escape(folder)}(?:\d+/)+(\d+)-(\d+)-(\d+){end}", re.I)
    return re.compile(rf"(?:https?://{stop}]*?)?{re.escape(folder)}(\d+)/([A-Za-z0-9_]+)/([a-z0-9-]+?)-(\d+)-(\d+)-([0-9a-f]+)\.(webp|jpe?g|png)", re.I)


def image_pattern(site):
    """As páginas de um folheto no HTML do site."""
    return _pattern(site["leitor"], tuple(site["imagens"]), site["pasta"])

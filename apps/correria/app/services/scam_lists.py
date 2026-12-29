"""Confere as listas do «É golpe?» (shared/tables/scam-signs.json): os sites oficiais das marcas, os encurtadores, os serviços onde qualquer um monta uma página e os
finais de endereço. Um site errado entre os oficiais faria um golpe parecer verdadeiro: a tabela que não passa inteira não entra."""
import re

SITE_RE = re.compile(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+")
SECOND_LEVEL = {"com", "co", "net", "org", "gov", "app", "blog", "art", "ind", "srv", "adv", "eco", "tec"}  # «com.br» e «co.uk» são finais, não o site de alguém
NAME_RE = re.compile(r"(?:do|da|dos|das) [^\W_][\w .&-]{1,38}")
WORD_RE = re.compile(r"[a-z0-9]{2,30}")
SAID_RE = re.compile(r"[a-z0-9][a-z0-9 .&-]{2,39}")
ENDING_RE = re.compile(r"[a-z]{2,24}")
LABEL_RE = re.compile(r"[^\W_][\w .-]{1,39}")
GOVERNMENT = "gov.br"
MAX_BRANDS, MAX_SITES, MAX_ROWS = 500, 60, 5000


def _need(ok, what):
    if not ok:
        raise ValueError(f"é golpe?: {what}")


def _check_list(value, pattern, what, fewest=1, most=MAX_ROWS):
    _need(isinstance(value, list) and fewest <= len(value) <= most and all(isinstance(x, str) and pattern.fullmatch(x) for x in value) and len(set(value)) == len(value), what)


def _check_names(value, what):
    """{site: o nome que a pessoa lê}."""
    _need(isinstance(value, dict) and 1 <= len(value) <= MAX_ROWS and all(SITE_RE.fullmatch(site) and isinstance(name, str) and LABEL_RE.fullmatch(name) for site, name in value.items()), what)


def is_shared_ending(site):
    first, *rest = site.split(".")
    return len(rest) == 1 and len(rest[0]) == 2 and first in SECOND_LEVEL


def check_table(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro."""
    _need(isinstance(data, dict), "a tabela")
    _check_list(data.get("encurtadores"), SITE_RE, "os encurtadores")
    _check_list(data.get("iscas"), WORD_RE, "as iscas")
    _check_list(data.get("finais"), ENDING_RE, "os finais")
    _check_list(data.get("finais_com_barra"), ENDING_RE, "os finais que são palavra")
    for field in ("servicos", "conversas", "abre"):
        _check_names(data.get(field), field)
    brands, sites = data.get("marcas"), []
    _need(isinstance(brands, list) and 1 <= len(brands) <= MAX_BRANDS, "as marcas")
    for brand in brands:
        _need(isinstance(brand, dict) and isinstance(brand.get("nome"), str) and NAME_RE.fullmatch(brand["nome"]) and isinstance(brand.get("outros"), list), "uma marca")
        own = [brand.get("site"), *brand["outros"]]
        _check_list(own, SITE_RE, f"os sites {brand['nome']}", most=MAX_SITES)
        _check_list(brand.get("no_endereco"), WORD_RE, f"as palavras do endereço {brand['nome']}", most=MAX_SITES)
        _check_list(brand.get("na_mensagem"), SAID_RE, f"as palavras da mensagem {brand['nome']}", 0, MAX_SITES)
        sites += own
    _need(len(set(sites)) == len(sites), "um site em duas marcas")
    for site in sites:
        _need(site == GOVERNMENT or not is_shared_ending(site) and site not in data["servicos"] and site not in data["encurtadores"], f"{site} não é de uma empresa só")

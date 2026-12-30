"""Por onde se lê o e-mail de cada provedor (IMAP), da tabela que fica no GitHub (shared/tables/mail-servers.json): o servidor, e se ele aceita uma senha de app.

O e-mail e a senha da pessoa vão para esse servidor. Por isso a tabela só pode dizer um que é do próprio provedor: no domínio do e-mail ou nos da mesma empresa,
que ficam aqui."""
import re

from shared.live_tables import is_page

TABLE = "mail-servers"
PORT = 993  # o IMAP que já nasce protegido
MAX_ROWS, MAX_NAME, MAX_DOMAINS = 100, 30, 40
DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}")
ANY_COUNTRY = re.compile(r"[a-z]{2,3}(?:\.[a-z]{2})?")  # o fim de «outlook.*»: com, com.br, co.uk, pt
# Os domínios de cada empresa que atende um e-mail com outro nome
COMPANIES = (
    {"gmail.com", "googlemail.com", "google.com"},
    {"icloud.com", "me.com", "mac.com", "apple.com"},
    {"yahoo.com", "yahoo.com.br", "ymail.com", "rocketmail.com"},
    {"uol.com.br", "bol.com.br"},
    {"zoho.com", "zohomail.com"},
    {"outlook.*", "hotmail.*", "live.*", "msn.*", "outlook.com", "office365.com", "microsoft.com"},
)
_now = {"provedores": []}


def _is_inside(host, domain):
    return f".{host}".endswith(f".{domain}")


def is_from_provider(host, domain):
    """O servidor é do próprio provedor daquele fim de e-mail?"""
    return _is_inside(host, domain) or any(domain in company and any(_is_inside(host, d) for d in company) for company in COMPANIES)


def is_safe_port(port):
    """A do IMAP protegido ou uma alta. As de sempre sem proteção, como a 143, não entram."""
    return type(port) is int and (port == PORT or 1024 <= port <= 65535)


def check_table(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro."""
    rows = data.get("provedores") if isinstance(data, dict) else None
    if not isinstance(rows, list) or not 5 <= len(rows) <= MAX_ROWS or not all(isinstance(row, dict) for row in rows):
        raise ValueError("os servidores de e-mail: a forma")
    known = []
    for row in rows:
        name, domains, server = row.get("nome"), row.get("dominios"), row.get("servidor")
        if not isinstance(name, str) or not 1 <= len(name.strip()) == len(name) <= MAX_NAME or not name.isprintable():
            raise ValueError("os servidores de e-mail: um nome")
        if not isinstance(domains, list) or not 1 <= len(domains) <= MAX_DOMAINS or not all(isinstance(d, str) and DOMAIN.fullmatch(f"{d[:-1]}com" if d.endswith(".*") else d) for d in domains):
            raise ValueError(f"os servidores de e-mail: os domínios do {name}")
        if not isinstance(server, str) or not DOMAIN.fullmatch(server) or not is_safe_port(row.get("porta", PORT)) or not all(is_from_provider(server, d) for d in domains):
            raise ValueError(f"os servidores de e-mail: o servidor do {name}")
        if row.get("senha") not in (None, "app", "conta", "nao") or not isinstance(row.get("ativar", False), bool):
            raise ValueError(f"os servidores de e-mail: a senha do {name}")
        page = row.get("pagina")
        if page is not None and not (is_page(page) and all(is_from_provider(page.split("/")[2], d) for d in domains)):
            raise ValueError(f"os servidores de e-mail: a página do {name}")
        known += domains
    if len(set(known)) != len(known):
        raise ValueError("os servidores de e-mail: um domínio repetido")


def use_table(data):
    global _now
    _now = data


def _matches(domain, pattern):
    return domain == pattern or (pattern.endswith(".*") and domain.startswith(pattern[:-1]) and ANY_COUNTRY.fullmatch(domain[len(pattern) - 1:]) is not None)


def find(email):
    """O provedor de um e-mail, ou {} (a pessoa escreve o servidor)."""
    domain = str(email or "").rsplit("@", 1)[-1].strip().lower()
    return next((row for row in _now["provedores"] if any(_matches(domain, d) for d in row["dominios"])), {})


def server_for(email):
    return find(email).get("servidor", "")


def port_of(server):
    return next((row.get("porta", PORT) for row in _now["provedores"] if row["servidor"] == server), PORT)


def refuses_password(email):
    return find(email).get("senha") == "nao"


def no_password_text(email):
    """O provedor parou de aceitar senha: o que a pessoa faz (igual ao noPasswordText da tela)."""
    name = find(email).get("nome")
    other = next((row["nome"] for row in _now["provedores"] if row.get("senha") == "app" and row["nome"] != name), "")
    return f"{f'O {name}' if name else 'Este provedor'} não deixa o GerencIA entrar com senha. Encaminhe as faturas para um e-mail de outro provedor{f', como o {other},' if other else ''} e ligue esse e-mail aqui."


def refused_text(email):
    """O e-mail ou a senha não valeu: qual senha é."""
    kind = find(email).get("senha")
    which = {"app": "A senha é a de app, não a da conta.", "conta": "A senha é a do próprio e-mail."}.get(kind, "Se o provedor tiver senha de app, crie uma e use aqui. Se não, use a senha do e-mail.")
    return f"O e-mail ou a senha não foi aceito. {which}"

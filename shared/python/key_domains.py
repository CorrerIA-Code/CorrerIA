"""Para onde uma chave, uma senha ou um login pode ir: a lista única dos domínios (key-domains.json), a mesma dos oito módulos e do site (key-domains.js, o par em Node). Todo pedido
que leva uma chave a um serviço de fora passa por aqui antes. Fora da lista, nada sai: nem por uma tabela trocada, nem por um redirecionamento."""
import functools
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = next(p for p in (os.path.join(HERE, "key-domains.json"), os.path.join(HERE, "..", "keys", "key-domains.json")) if os.path.exists(p))
with open(FILE, encoding="utf-8") as f:
    LIST = json.load(f)
HOST = re.compile(r"(?:[a-z0-9-]+\.)+[a-z]{2,}")
TRIAL = re.compile(r"(?:127\.0\.0\.1|localhost)(?::\d+)?")  # o serviço de mentira dos testes


class Refused(urllib.error.URLError, ValueError):
    """O endereço não é do dono da chave. Para quem pediu é uma falha de rede: a tela mostra o «não respondeu» do serviço."""

    def __str__(self):
        return str(self.reason)


def addresses(*names):
    """{nome: domínio} dos endereços da service-addresses que um módulo usa, para o check_addresses."""
    return {name: LIST["addresses"][name] for name in names}


def is_allowed(service, url):
    """Se a chave do serviço pode ir a este endereço: https, sem usuário nem porta, no domínio dele ou dentro dele."""
    parts = urllib.parse.urlsplit(str(url))
    if parts.username or parts.password or "\\" in str(url):
        return False
    if TRIAL.fullmatch(parts.netloc):
        return True  # a própria máquina: não sai de casa
    return parts.scheme == "https" and HOST.fullmatch(parts.netloc.lower()) is not None and any(f".{parts.netloc.lower()}".endswith(f".{d}") for d in LIST["keys"][service]["domains"])


def to(service, url):
    """O endereço, se a chave do serviço pode ir a ele. Refused: nada sai."""
    if not is_allowed(service, url):
        raise Refused(f"A chave não saiu: {urllib.parse.urlsplit(str(url)).hostname or 'o endereço'} não é de {LIST['keys'][service]['name']}.")
    return url


class SameOwner(urllib.request.HTTPRedirectHandler):
    """Um redirecionamento só é seguido dentro dos domínios do serviço: o urllib levaria a chave junto."""

    def __init__(self, service):
        self.service = service

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if TRIAL.fullmatch(urllib.parse.urlsplit(newurl).netloc) and not TRIAL.fullmatch(urllib.parse.urlsplit(req.full_url).netloc):
            raise Refused("A chave não saiu: o serviço mandou para dentro da casa.")
        return super().redirect_request(req, fp, code, msg, headers, to(self.service, newurl))


@functools.lru_cache(maxsize=None)
def _opener(service):
    return urllib.request.build_opener(SameOwner(service))


def open_with_key(service, request, timeout):
    """O urlopen de um pedido que leva a chave do serviço. Quem já tem o seu jeito de abrir usa o to() antes, com um que não segue desvio."""
    to(service, request if isinstance(request, str) else request.full_url)
    return _opener(service).open(request, timeout=timeout)

"""A lista de sites suspeitos do Google (Safe Browsing), para o «É golpe?»: sem custo, para uso não comercial, com a chave da casa. O endereço não sai
daqui: vai só o começo (4 bytes) do código SHA-256 de cada pedaço dele, e quem compara o código inteiro é o CorrerIA.
https://developers.google.com/safe-browsing/reference"""
import base64
import hashlib
import http.client
import ipaddress
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from data import tables
from helpers import key_shape
from services import scam_signs
from shared import api_versions, key_domains

API = os.environ.get("CORRERIA_SAFE_BROWSING", "https://safebrowsing.googleapis.com/{v}")  # a versão vem da tabela (shared/api_versions.py)
KEY_RE = re.compile(r"^[A-Za-z0-9_-]{20,80}$")
MAX_LINKS = 5
MAX_BYTES = 512 * 1024
MAX_KEPT = 5000
PREFIX = 4
ADVISORY = "safe_browsing_advisory"  # na service-addresses: os termos pedem o crédito com este link, e «suspeito», nunca uma certeza
ANY_SITE = "example.com/"  # para testar a chave basta perguntar por um site qualquer: este é reservado para exemplos
KINDS = {"SOCIAL_ENGINEERING": "suspeito de golpe, de imitar outro site para roubar dados", "MALWARE": "suspeito de ter vírus",
         "UNWANTED_SOFTWARE": "suspeito de instalar programa que ninguém pediu", "POTENTIALLY_HARMFUL_APPLICATION": "suspeito de ter um aplicativo perigoso"}
BAD_KEY = "O Google não aceitou a chave. Ative a Safe Browsing API no projeto da chave e tente de novo."
LIMIT = "As consultas da chave acabaram por hoje. Amanhã volta."
SILENT = "O Google não respondeu. Tente de novo."
STOPPED = "Esta conferência está parada: o Google mudou o endereço dela. O resto do «É golpe?» continua funcionando."


class SafeBrowsingError(Exception):
    pass


class VersionGone(SafeBrowsingError):
    """O Google tirou do ar a versão que a tabela diz."""


def _unescape(text):
    while True:
        plain = urllib.parse.unquote_to_bytes(text).decode("latin-1")
        if plain == text:
            return text
        text = plain


def _escape(text):
    return "".join(c if 32 < ord(c) < 127 and c not in "#%" else f"%{ord(c):02X}" for c in text)


def _host(host):
    """O nome do site como a documentação pede; um IP escrito de outro jeito vira os quatro números."""
    host = re.sub(r"\.+", ".", host.strip(".")).lower()
    try:
        return str(ipaddress.ip_address(int(host, 0) if re.fullmatch(r"0x[0-9a-f]+|\d+", host) else host)), True
    except ValueError:
        return host, False


def expressions(url):
    """Os pedaços do endereço que o Google pode ter na lista: até 5 nomes de site com até 6 caminhos cada."""
    url = re.sub(r"[\t\r\n]", "", url.strip()).split("#", 1)[0]
    url = url if "://" in url else "http://" + url
    parts = urllib.parse.urlsplit(url)
    host, is_ip = _host(_unescape(parts.hostname or ""))
    path = _unescape(parts.path) or "/"
    pieces = []
    for piece in path.split("/")[1:]:
        if piece == "..":
            pieces = pieces[:-1]
        elif piece != ".":
            pieces.append(piece)
    ends_open = path.endswith(("/", "/.", "/.."))
    path = re.sub(r"/+", "/", "/" + "/".join(pieces) + ("/" if ends_open and pieces and pieces[-1] else ""))
    path, host = _escape(path), _escape(host)
    names, root, words = [host], scam_signs.root(host), host.split(".")
    if not is_ip:
        size = len(root.split("."))
        names += [name for name in (".".join(words[-n:]) for n in range(size, size + 4)) if name != host and len(name) < len(host)]
    folders = path.split("/")[1:-1]
    paths = [path + "?" + _escape(_unescape(parts.query)) if parts.query else path, path, "/", *("/" + "/".join(folders[:n]) + "/" for n in range(1, 4) if n <= len(folders))]
    return list(dict.fromkeys(name + p for name in names for p in paths))


def _digest(expression):
    return hashlib.sha256(expression.encode("latin-1")).digest()


def _seconds(text):
    m = re.fullmatch(r"(\d+)(?:\.\d+)?s", str(text or ""))
    return min(int(m[1]), 24 * 3600) if m else 0


def _bytes(text):
    """O base64 do JSON do Google, o comum ou o dos endereços, com ou sem os sinais de igual."""
    try:
        return base64.b64decode(str(text).replace("-", "+").replace("_", "/") + "=" * (-len(str(text)) % 4))
    except ValueError:
        return b""


def _version():
    return api_versions.version("safe_browsing")


def _ask(key, prefixes, timeout=8):
    """([(o código inteiro, os tipos)], por quantos segundos vale)."""
    query = [("key", key), ("alt", "json"), *(("hashPrefixes", base64.urlsafe_b64encode(p).decode().rstrip("=")) for p in prefixes)]
    try:
        with key_domains.open_with_key("google", urllib.request.Request(f"{api_versions.address('safe_browsing', API)}/hashes:search?{urllib.parse.urlencode(query)}", headers={"User-Agent": "CorrerIA"}), timeout=timeout) as r:
            answer = json.loads(r.read(MAX_BYTES))
    except urllib.error.HTTPError as e:
        e.close()
        if e.code in (404, 410):
            raise VersionGone(STOPPED) from None
        raise SafeBrowsingError(LIMIT if e.code == 429 else BAD_KEY if e.code in (400, 401, 403) else SILENT) from None
    except (OSError, ValueError, http.client.HTTPException):  # o endereço leva a chave: o erro do programa não vai para o registro
        raise SafeBrowsingError(SILENT) from None
    if not isinstance(answer, dict):
        raise SafeBrowsingError(SILENT)
    found = []
    for x in answer.get("fullHashes") or []:
        # o detalhe com um tipo ou um atributo que não se conhece não conta; o CANARY e o FRAME_ONLY não valem para um link que a pessoa abre
        kinds = [d["threatType"] for d in (x.get("fullHashDetails") or []) if isinstance(d, dict) and d.get("threatType") in KINDS and not d.get("attributes")]
        if kinds:
            found.append((_bytes(x.get("fullHash")), kinds))
    return found, _seconds(answer.get("cacheDuration"))


class Checker:
    """Pergunta pelos endereços de um texto. O que o Google respondeu vale pelo tempo que ele diz, só na memória."""

    def __init__(self, get_key, log):
        self.get_key, self.log = get_key, log
        self.gone = ""  # a versão que o Google tirou do ar
        self.lock, self.kept = threading.Lock(), {}  # o começo do código -> (até quando vale, [(o código inteiro, os tipos)])

    @property
    def is_stopped(self):
        """O Google tirou do ar a versão de agora? Com outra na tabela, vale a nova."""
        return self.gone == _version()

    def _lookup(self, key, prefixes):
        now = time.time()
        with self.lock:
            missing = [p for p in prefixes if self.kept.get(p, (0,))[0] <= now]
        fresh = {}
        if missing:
            try:
                found, seconds = _ask(key, missing)
                self.gone = ""
            except VersionGone:
                self.gone = _version()
                raise
            fresh = {p: (now + seconds, [f for f in found if f[0].startswith(p)]) for p in missing}
            with self.lock:
                if len(self.kept) > MAX_KEPT:
                    self.kept.clear()
                self.kept.update({p: v for p, v in fresh.items() if seconds})
        with self.lock:
            return [f for p in prefixes for f in (fresh.get(p) or self.kept.get(p) or (0, []))[1]]

    def check(self, links):
        """{link: o tipo} dos que estão na lista. SafeBrowsingError sem resposta."""
        codes = {link: {_digest(x) for x in expressions(link)} for link in links[:MAX_LINKS]}
        prefixes = list(dict.fromkeys(c[:PREFIX] for cs in codes.values() for c in sorted(cs)))
        listed = {full: kinds for full, kinds in self._lookup(self.get_key(), prefixes)} if prefixes else {}
        return {link: next(listed[c][0] for c in cs if c in listed) for link, cs in codes.items() if any(c in listed for c in cs)}

    def lines(self, text):
        """(os sinais, os fatos) para a resposta do «É golpe?»; vazios sem a chave ou sem um link."""
        links = scam_signs.links(text) if self.get_key() else []
        if not links:
            return [], []
        try:
            found = self.check(links)
        except SafeBrowsingError as e:
            self.log("É golpe?: a lista do Google não respondeu:", e)
            if isinstance(e, VersionGone):
                return [], ["A conferência na lista de sites suspeitos do Google está parada: o Google mudou o endereço dela. O resto desta resposta continua valendo."]
            return [], ["Não consegui ver agora se o link está na lista de sites suspeitos do Google."]
        except ValueError:  # um endereço que não se lê
            return [], []
        if not found:
            which = "O link não está" if len(links) == 1 else "Os links não estão" if len(links) <= MAX_LINKS else f"Só conferi os {MAX_LINKS} primeiros links, e eles não estão"
            return [], [f"{which} na lista de sites suspeitos do Google. Isso não prova que é seguro."]
        page = tables.address(ADVISORY)
        credit = f": {page}" if page else "."
        return [f"O site **{scam_signs.shown_host(link)}** está na lista do Google como {KINDS[kind]}. Aviso dado pelo Google{credit}" for link, kind in found.items()], []


def test_key(key):
    """O Salvar e testar: pergunta por um site de exemplo. ValueError com o que fazer."""
    with key_shape.tested(key, "Google", KEY_RE, "AIza"):
        try:
            _ask(key, [_digest(ANY_SITE)[:PREFIX]])
        except SafeBrowsingError as e:
            raise ValueError(str(e)) from None
    return key

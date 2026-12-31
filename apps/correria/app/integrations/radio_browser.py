"""O Radio Browser (https://api.radio-browser.info), a lista aberta de rádios da internet: procurar, achar uma estação pelo código e contar que ela tocou.

É de voluntários, sem chave, e os dados são de domínio público. Eles pedem três coisas (https://api.radio-browser.info/howto.html): escolher ao acaso um
servidor da lista e tentar outro quando um falha, dizer no User-Agent quem pede e avisar cada vez que alguém põe uma estação para tocar."""
import concurrent.futures
import contextlib
import http.client
import json
import random
import re
import threading
import time
import urllib.parse
import urllib.request

from shared import internet
from shared import home_country
from shared.text_sizes import NAME

UUID_RE = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
SERVER_RE = re.compile(r"[a-z0-9-]{1,40}\.api\.radio-browser\.info")
SERVERS_LAST = 3600
TRIES = 3
TIMEOUT = 8
MAX_ANSWER = 4 * 1024 * 1024
PER_SEARCH = 500
ENOUGH = 8  # com menos do país da casa do que isto, a busca vai ao mundo todo
NO_ANSWER = "A lista de rádios não respondeu. Espere um pouco e tente de novo."


class RadioError(ValueError):
    """A frase para a pessoa: a tela e a ferramenta da IA mostram como está."""


def _clean(text, size):
    """O texto de quem cadastrou a estação: numa linha, sem sinais de controle e cortado."""
    return " ".join("".join(c if c.isprintable() else " " for c in str(text or "")).split())[:size].strip()


def is_stream(url):
    """Só http ou https, com um nome e sem usuário nem senha dentro."""
    try:
        parts = urllib.parse.urlsplit(str(url or ""))
        return parts.scheme in ("http", "https") and bool(parts.hostname) and not parts.username and parts.port != 0 and len(url) <= 1000 and url.isascii() and url.isprintable() and " " not in url
    except ValueError:
        return False


def station(raw):
    """{id, name, url, country, state, tags, codec, bitrate, hls} de uma estação da lista, ou None quando ela não serve."""
    raw = raw if isinstance(raw, dict) else {}
    url = str(raw.get("url_resolved") or raw.get("url") or "").strip()
    uuid, name = str(raw.get("stationuuid") or ""), _clean(raw.get("name"), 80)
    if not UUID_RE.fullmatch(uuid) or not name or not is_stream(url):
        return None
    country = str(raw.get("countrycode") or "")
    bitrate = raw.get("bitrate")
    return {"id": uuid, "name": name, "url": url, "country": country if re.fullmatch(r"[A-Z]{2}", country) else "", "state": _clean(raw.get("state"), 60),
            "tags": [t for t in (_clean(x, 30) for x in str(raw.get("tags") or "").split(",")) if t][:3], "codec": re.sub(r"[^A-Za-z0-9+]", "", str(raw.get("codec") or ""))[:8],
            "bitrate": bitrate if isinstance(bitrate, int) and 0 < bitrate <= 5000 else 0, "hls": raw.get("hls") == 1}


class RadioBrowser:
    """address: o nome que leva a todos os servidores; agent: quem pede («CorrerIA/1.2.3»)."""

    def __init__(self, address, agent, log, now=time.time):
        self.address, self.agent, self.log, self.now = address, agent, log, now
        self.lock, self._servers = threading.Lock(), (0, [])

    def _get(self, url):
        request = urllib.request.Request(url, headers={"User-Agent": self.agent, "Accept": "application/json"})
        with internet.open_(request, timeout=TIMEOUT) as response:
            data = response.read(MAX_ANSWER + 1)
        if len(data) > MAX_ANSWER:
            raise ValueError("a resposta veio grande demais")
        return json.loads(data)

    def servers(self):
        """Os servidores de agora, em ordem sorteada; sem a lista, o nome que leva a todos."""
        with self.lock:
            since, names = self._servers
            if self.now() - since > SERVERS_LAST:
                try:
                    found = self._get(f"{self.address()}/json/servers")
                    names = sorted({s["name"] for s in found if isinstance(s, dict) and SERVER_RE.fullmatch(str(s.get("name") or ""))})
                    self._servers = (self.now(), names)
                except (OSError, ValueError, TypeError, http.client.HTTPException):
                    names = []
        return random.sample([f"https://{n}" for n in names], len(names)) or [self.address()]

    def ask(self, path, **query):
        """A resposta de um servidor, tentando outro quando um falha."""
        why = ""
        for server in (self.servers() * TRIES)[:TRIES]:
            try:
                return self._get(f"{server}{path}" + (f"?{urllib.parse.urlencode(query)}" if query else ""))
            except (OSError, ValueError, http.client.HTTPException) as e:
                why = f"{type(e).__name__} {getattr(e, 'code', '')}".strip()
        self.log(f"Rádio: a lista não respondeu ({why}).")
        raise RadioError(NO_ANSWER)

    def _find(self, field, text, country=""):
        found = self.ask("/json/stations/search", **{field: text}, **({"countrycode": country} if country else {}), hidebroken="true", order="clickcount", reverse="true", limit=PER_SEARCH)
        return [s for s in map(station, found if isinstance(found, list) else []) if s]

    def search(self, text):
        """As estações pelo nome, pela cidade ou pelo gênero: as do país da casa primeiro e, quando são poucas, as do mundo. Das mais ouvidas para as menos."""
        text = _clean(text, NAME)
        if len(text) < 2:
            raise RadioError("Escreva o nome, a cidade ou o gênero da rádio.")
        out = {}
        for country, fields in ((home_country.code(), ("name", "state", "tag")), ("", ("name", "tag"))):
            with concurrent.futures.ThreadPoolExecutor(len(fields)) as pool:
                for found in pool.map(lambda field, country=country: self._find(field, text.lower() if field == "tag" else text, country), fields):
                    for s in found:
                        out.setdefault(s["id"], s)
            if len(out) >= ENOUGH:
                break
        return list(out.values())

    def by_id(self, uuid):
        """A estação como está na lista agora; None quando saiu de lá."""
        if not UUID_RE.fullmatch(str(uuid or "")):
            return None
        found = self.ask("/json/stations/byuuid", uuids=uuid)
        return next((s for s in map(station, found if isinstance(found, list) else []) if s), None)

    def count_play(self, uuid):
        """Avisa que alguém pôs esta estação para tocar. Sem resposta, a rádio toca do mesmo jeito."""
        with contextlib.suppress(RadioError):
            self.ask(f"/json/url/{uuid}")

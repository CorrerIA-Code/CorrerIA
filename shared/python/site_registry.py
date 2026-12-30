"""Desde quando um site existe, pelo registro público do endereço (RDAP), sem chave. Cada final (.br, .com, .shop) tem o seu registro, e o servidor dele vem da lista mundial da
IANA, guardada na casa e renovada de tempos em tempos. Para fora vai só o nome do site."""
import http.client
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date

from shared import internet, safe_files

LIST_SECONDS, LIST_RETRY = 30 * 86400, 3600
MAX_LIST, MAX_ANSWER = 3_000_000, 300_000
MAX_WAIT = 86400
SITE = re.compile(r"(?=.{4,253}$)(?:[a-z0-9-]{1,63}\.)+[a-z0-9-]{2,63}")
ENDING = re.compile(r"[a-z0-9-]{2,63}")
MUST_HAVE = ("br", "com")  # uma lista sem eles não é a da IANA


class Silent(Exception):
    """O registro recusou, não respondeu ou está em pausa: outra hora ele pode dizer."""


def _is_server(url):
    parts = urllib.parse.urlsplit(url)
    return (parts.scheme == "https" or parts.scheme == "http" and internet.LOCAL_TEST_NETWORK) and bool(parts.hostname) and not parts.username and not parts.query and not parts.fragment and len(url) <= 200


def read_list(data):
    """{final: o servidor} da lista da IANA ({"services": [[finais], [endereços]]}, RFC 9224). ValueError quando não é ela."""
    out = {}
    for row in data.get("services") or [] if isinstance(data, dict) else []:
        endings, urls = row if isinstance(row, list) and len(row) == 2 and all(isinstance(x, list) for x in row) else ([], [])
        url = next((u for u in urls if isinstance(u, str) and _is_server(u)), "")
        out.update({e.lower(): url.rstrip("/") for e in endings if url and isinstance(e, str) and ENDING.fullmatch(e.lower())})
    if not all(e in out for e in MUST_HAVE):
        raise ValueError("não é a lista de registros da IANA")
    return out


class Registry:
    """saved: o arquivo da lista guardada; list_url: quem diz o endereço dela; agent: o nome do módulo no pedido; wait: quanto esperar, em segundos, do registro que recusou."""

    def __init__(self, saved, list_url, agent, wait):
        self.saved, self.list_url, self.agent, self.wait = saved, list_url, agent, wait
        self.lock, self.opener = threading.Lock(), internet.opener()
        self.servers, self.read_at, self.next_try, self.paused = {}, 0.0, 0.0, {}

    def _get(self, url, accept, limit):
        with self.opener.open(urllib.request.Request(url, headers={"User-Agent": self.agent, "Accept": accept}), timeout=10) as r:
            body = r.read(limit + 1)
        if len(body) > limit:
            raise ValueError("a resposta veio grande demais")
        return json.loads(body.decode("utf-8"))

    def _load(self):
        try:
            with open(self.saved, encoding="utf-8") as f:
                d = json.load(f)
            self.servers, self.read_at = read_list({"services": [[[e], [u]] for e, u in d["servidores"].items()]}), float(d["em"])
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass  # sem uma cópia que preste, a lista vem da internet

    def _renew(self, now):
        """A lista guardada vale 30 dias; sem conseguir outra, continua a de antes."""
        if not self.servers:
            self._load()
        if self.servers and 0 <= now - self.read_at < LIST_SECONDS or now < self.next_try:
            return
        self.next_try = now + LIST_RETRY
        try:
            self.servers, self.read_at, self.next_try = read_list(self._get(self.list_url(), "application/json", MAX_LIST)), now, 0.0
            safe_files.write(self.saved, json.dumps({"em": int(now), "servidores": self.servers}))
        except (OSError, ValueError, http.client.HTTPException):
            pass  # vale a de antes, e daqui a pouco tenta de novo

    def server(self, ending, clock=time.time):
        """O servidor deste final; "" quando ele não tem registro que responda."""
        with self.lock:
            self._renew(clock())
            if not self.servers:
                raise Silent("a lista dos registros não abriu")
            return self.servers.get(ending, "")

    def created(self, site, clock=time.time):
        """O dia em que o endereço foi criado (AAAA-MM-DD); None: ele não existe; "": não dá para saber (o final não tem registro, ou ele não diz)."""
        server = self.server(site.rsplit(".", 1)[-1], clock) if SITE.fullmatch(site) else ""
        if not server:
            return ""
        if self.paused.get(server, 0) > clock():
            raise Silent("em pausa")
        try:
            answer = self._get(f"{server}/domain/{site}", "application/rdap+json", MAX_ANSWER)
        except urllib.error.HTTPError as e:
            e.close()
            if e.code == 404:
                return None
            if e.code == 400:
                return ""
            if e.code in (403, 429):
                asked = str(e.headers.get("Retry-After") or "")
                self.paused[server] = clock() + min(max(int(asked) if asked.isdigit() else 0, self.wait), MAX_WAIT)
            raise Silent(f"erro {e.code}") from None
        except (OSError, ValueError, http.client.HTTPException) as e:
            raise Silent(str(e)) from None
        events = answer.get("events") if isinstance(answer, dict) else None
        day = next((str(e.get("eventDate") or "")[:10] for e in events or [] if isinstance(e, dict) and e.get("eventAction") == "registration"), "") if isinstance(events, list) else ""
        try:
            return date.fromisoformat(day).isoformat()
        except ValueError:
            return ""

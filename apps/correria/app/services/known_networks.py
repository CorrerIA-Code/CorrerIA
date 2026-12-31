"""As redes do Claude e da Cloudflare, que dizem se um endereço de fora é estranho (services/access_log.py). As do Claude vêm da tabela known-networks. As da Cloudflare, da lista
que ela publica, uma vez por semana, só com o Avisar acesso estranho ligado; a última boa fica em /data/redes_cloudflare.json.

Uma rede a mais esconde um acesso copiado, e uma a menos dá alarme falso. Por isso a lista vale inteira ou não vale: uma linha torta, uma rede larga demais ou de dentro
da casa, ou uma lista curta demais, e fica a de antes.

A mesma tabela diz para que sites o Claude pede para voltar depois do login: é por eles que o CorrerIA sabe que uma conexão é a do Claude (ai/oauth.py)."""
import ipaddress
import json
import re
import time
import urllib.parse
import urllib.request

from shared import key_domains, safe_files

TABLE = "known-networks"
CLAUDE, CLOUDFLARE = "claude", "cloudflare"
WIDEST = {4: 8, 6: 19}  # o menor prefixo que vale
FEWEST = {CLAUDE: {4: 1, 6: 0}, CLOUDFLARE: {4: 8, 6: 4}}
MOST = 200
CLAUDE_HOSTS = "claude_volta"  # no data da tabela
# O nome da empresa tem de ser o do dono do domínio: claude.exemplo.com, claude-login.com e *.claude.ai não passam
HOST = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)*(?:claude|anthropic)\.[a-z]{2,10}")
MOST_HOSTS = 10
EVERY, RETRY = 7 * 86400, 6 * 3600
MAX_BYTES, TIMEOUT = 32 * 1024, 15
DOMAIN = key_domains.LIST["addresses"]["cloudflare_ips"]


def _networks(*texts):
    return tuple(ipaddress.ip_network(t) for t in texts)


# O que não é um endereço da internet: a rede de casa, a do roteador da operadora (CGNAT), o Pseudo IPv4 da Cloudflare
INSIDE = _networks("0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16", "172.16.0.0/12", "192.168.0.0/16", "224.0.0.0/3", "::/127", "fc00::/7", "fe80::/10", "ff00::/8")
# E as que carregam um IPv4 qualquer dentro do IPv6, ou que são de exemplo: numa lista de verdade, nenhuma aparece
_NEVER = INSIDE + _networks("192.0.0.0/24", "192.0.2.0/24", "192.88.99.0/24", "198.18.0.0/15", "198.51.100.0/24", "203.0.113.0/24", "::/96", "::ffff:0:0/96", "64:ff9b::/96", "64:ff9b:1::/48", "100::/64",
                            "2001::/23", "2001:db8::/32", "2002::/16")


def read(texts, company, before=()):
    """As redes de uma lista; levanta ValueError. before: a lista de antes, porque a nova não encolhe para menos da metade."""
    if not isinstance(texts, (list, tuple)) or not 0 < len(texts) <= MOST or not all(isinstance(t, str) for t in texts):
        raise ValueError(f"as redes de {company}: a lista")
    networks = tuple(dict.fromkeys(ipaddress.ip_network(t) for t in texts))  # estrito: um endereço que não é o começo da rede não vale
    for n in networks:
        if n.prefixlen < WIDEST[n.version]:
            raise ValueError(f"as redes de {company}: {n} é larga demais")
        if any(n.version == x.version and n.overlaps(x) for x in _NEVER):
            raise ValueError(f"as redes de {company}: {n} não é da internet")
    for version, fewest in FEWEST[company].items():
        count, old = (sum(n.version == version for n in ns) for ns in (networks, before))
        if count < max(fewest, (old + 1) // 2):
            raise ValueError(f"as redes de {company}: só {count} de IPv{version}")
    return networks


def check_table(data):
    """Confere a tabela inteira ({claude: [redes], cloudflare: [redes], claude_volta?: [sites]}); levanta ValueError. A tabela de antes não tem o claude_volta."""
    if not isinstance(data, dict):
        raise ValueError("as redes: a forma")
    for company in FEWEST:
        read(data.get(company), company)
    if CLAUDE_HOSTS in data:
        hosts = data[CLAUDE_HOSTS]
        if not isinstance(hosts, list) or not 1 <= len(hosts) <= MOST_HOSTS or not all(isinstance(h, str) and HOST.fullmatch(h) for h in hosts):
            raise ValueError("os sites do Claude")


class CloudflareList:
    """path: onde fica a última lista boa; address(): onde ela publica; table(): a lista da tabela."""

    def __init__(self, path, address, table, log=print, now=time.time):
        self.path, self.address, self.table, self.log, self.now = path, address, table, log, now
        self._kept, self._tried = None, 0

    def _saved(self):
        """(quando leu, as redes), da última lista boa; (0, ()) sem ela."""
        if self._kept is None:
            try:
                with open(self.path, encoding="utf-8") as f:
                    saved = json.load(f)
                self._kept = (float(saved["em"]), read(saved["redes"], CLOUDFLARE))
            except (OSError, ValueError, KeyError, TypeError):
                self._kept = (0.0, ())
        return self._kept

    def networks(self):
        return self._saved()[1] or read(self.table(), CLOUDFLARE)

    def _ask(self, which):
        """As linhas de uma das duas listas, só do site da Cloudflare, também depois de um desvio."""
        request = urllib.request.Request(f"{self.address()}/{which}", headers={"User-Agent": "CorrerIA", "Accept": "text/plain"})
        with urllib.request.urlopen(request, timeout=TIMEOUT) as r:
            final = urllib.parse.urlsplit(r.geturl())
            if final.scheme != "https" or not re.fullmatch(rf"(?:[a-z0-9-]+\.)*{re.escape(DOMAIN)}", final.hostname or ""):
                raise ValueError(f"a lista da Cloudflare foi para {final.hostname}")
            raw = r.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("a lista da Cloudflare veio grande demais")
        return raw.decode("ascii").split()

    def refresh(self):
        """Lê a lista se passou uma semana. Devolve se ela mudou."""
        when, before = self._saved()
        now = self.now()
        if 0 <= now - when < EVERY or 0 <= now - self._tried < RETRY:
            return False
        self._tried, current = now, self.networks()
        try:
            fresh = read([*self._ask("ips-v4"), *self._ask("ips-v6")], CLOUDFLARE, current)
        except (OSError, ValueError) as e:  # o UnicodeDecodeError e o AddressValueError também são ValueError
            self.log("Redes da Cloudflare: vale a lista de antes:", e)
            return False
        self._kept = (now, fresh)
        try:
            safe_files.write(self.path, json.dumps({"em": now, "redes": [str(n) for n in fresh]}), 0o600)
        except OSError as e:
            self.log("Redes da Cloudflare: não guardei a lista:", e)
        if set(fresh) != set(current):
            self.log(f"Redes da Cloudflare: a lista mudou, agora são {len(fresh)}")
        return set(fresh) != set(current)

"""Abre uma vez por semana cada endereço que os módulos usam e que não tem uma lista oficial: as lojas, as assinaturas, as páginas dos bancos e as consultas das notas.
Um de cada vez, com calma, e só o que o robots.txt do site deixa. Diz se o endereço abriu, se morreu (não existe, o domínio sumiu ou manda para outro site) ou se não deu
para saber: um site que recusa robô não está parado. Nada é trocado sozinho: uma pessoa escolhe o endereço novo."""
import concurrent.futures
import http.client
import http.cookiejar
import json
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser

import fetch

OPENED, DEAD, UNKNOWN = "abriu", "morto", "não deu para saber"
NO_ROBOTS = "o site não deixa robô abrir"
TIMEOUT, HOPS, ROBOTS_BYTES = 20, 6, 512 * 1024
PAUSE, SECOND_LOOK = 4, 20  # segundos: entre dois pedidos ao mesmo site, e antes de conferir de novo o que parece morto
TOTAL_TIME, AT_ONCE = 600, 4  # a rodada inteira (o que não coube fica para a outra semana) e quantos sites ao mesmo tempo
FEW = 5  # mais mortos do que isto, e do que um terço da lista, é problema daqui, e não dos sites
SAMPLE = "arroz"  # o produto com que se abre a busca de cada loja
GONE = {404, 410}
TABLES, HOME = ("receipt-portals", "banks", "stores", "subscriptions"), "https://github.com/CorrerIA-Code/.github/tree/main/tables"
MOVED = {301, 302, 303, 307, 308}


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def registered(host):
    """O domínio que tem dono: conta.exemplo.com.br → exemplo.com.br. O governo é um só: o Espírito Santo mostra as notas no site do Rio Grande do Sul."""
    if host.lower().endswith(".gov.br"):
        return "gov.br"
    return ".".join(host.lower().split(".")[-3 if host.endswith(".br") else -2:])


def same_owner(host, other):
    """O mesmo domínio, ou o mesmo nome noutro país: quem abre dos Estados Unidos é levado de aliexpress.com para aliexpress.us."""
    a, b = registered(host), registered(other)
    return a == b or a.split(".")[0] == b.split(".")[0]


def ask(url, limit=0, cookies=None):
    """(o código, para onde manda, o começo do que veio) de um pedido só, sem seguir para outro endereço."""
    request = urllib.request.Request(url, headers={"User-Agent": fetch.AGENT, "Accept-Language": "pt-BR", "Accept": "text/html,*/*;q=0.5"})
    try:
        with urllib.request.build_opener(_Stay, urllib.request.HTTPCookieProcessor(cookies)).open(request, timeout=TIMEOUT) as r:
            return r.status, "", r.read(limit) if limit else b""
    except urllib.error.HTTPError as e:
        with e:
            return e.code, e.headers.get("Location") or "" if e.code in MOVED else "", b""


def no_such_domain(error):
    reason = getattr(error, "reason", error)
    return isinstance(reason, socket.gaierror) and reason.errno in (socket.EAI_NONAME, getattr(socket, "EAI_NODATA", socket.EAI_NONAME))


class Visitor:
    """Um pedido de cada vez, com uma pausa entre dois ao mesmo site."""

    def __init__(self, get=ask, sleep=time.sleep, clock=time.monotonic):
        self.get, self.sleep, self.clock = get, sleep, clock
        self.start, self.last, self.rules = clock(), {}, {}

    def request(self, url, limit=0, cookies=None):
        host = urllib.parse.urlsplit(url).hostname
        wait = self.last.get(host, -PAUSE) + PAUSE - (self.clock() - self.start)
        if wait > 0:
            self.sleep(wait)
        try:
            return self.get(url, limit, cookies)
        finally:
            self.last[host] = self.clock() - self.start

    def may_open(self, url):
        """O que o robots.txt deixa. Sem ele (404), tudo; quando ele não responde, nada."""
        parts = urllib.parse.urlsplit(url)
        root = f"{parts.scheme}://{parts.netloc}"
        if root not in self.rules:
            rules = urllib.robotparser.RobotFileParser()
            code, moved, body = self.request(f"{root}/robots.txt", ROBOTS_BYTES)
            if code == 200:
                rules.parse(body.decode("utf-8", "replace").splitlines())
            elif moved or 400 <= code < 500 and code != 429:
                rules.allow_all = True
            else:
                rules.disallow_all = True
            rules.modified()
            self.rules[root] = rules
        return self.rules[root].can_fetch(fetch.AGENT, url)

    def look(self, url):
        """(OPENED, DEAD ou UNKNOWN, por quê)."""
        first, cookies = urllib.parse.urlsplit(url).hostname or "", http.cookiejar.CookieJar()  # há página que só abre com o cookie que ela mesma deu
        try:
            for _ in range(HOPS):
                if not self.may_open(url):
                    return UNKNOWN, NO_ROBOTS
                code, moved, _ = self.request(url, cookies=cookies)
                if code in GONE:
                    return DEAD, f"a página não existe ({code})"
                if not moved:
                    return (OPENED, "") if 200 <= code < 300 else (UNKNOWN, f"o site respondeu {code}")
                url = urllib.parse.urldefrag(urllib.parse.urljoin(url, moved))[0]
                parts = urllib.parse.urlsplit(url)
                if parts.scheme not in ("http", "https") or not same_owner(parts.hostname or "", first):
                    return DEAD, f"manda para outro site: {parts.hostname or parts.scheme}"[:120]
            return UNKNOWN, "manda de uma página para outra sem parar"
        except (OSError, http.client.HTTPException, ValueError) as e:
            return (DEAD, "o domínio não existe") if no_such_domain(e) else (UNKNOWN, f"sem resposta ({type(getattr(e, 'reason', e)).__name__})")

    def check(self, url):
        """Como o look, com uma segunda conferência do que parece morto. Um dos dois abriu ou não soube: não está morto."""
        found = self.look(url)
        if found[0] != DEAD:
            return found
        self.sleep(SECOND_LOOK)
        return self.look(url)


def addresses(tables):
    """{endereço: (a tabela, de quem é)} do que os módulos usam. tables: {nome: o data}."""
    portals, banks, stores, plans = tables["receipt-portals"], tables["banks"], tables["stores"], tables["subscriptions"]
    rows = [("receipt-portals", "Nota fiscal, consulta nacional", portals["nacional"])]
    rows += [("receipt-portals", f"Nota fiscal, {state} (o ENCAT diz {row['encat']})", row["consulta"]) for state, row in portals["estados"].items()]
    rows += [("banks", f"Ofertas do {bank['nome']}", bank["ofertas"]) for bank in banks["bancos"] if "ofertas" in bank]
    rows += [("stores", store["nome"], store["site"]) for store in [*stores["lojas"], *stores.get("redes", [])]]
    rows += [("stores", f"Busca em {store['nome']}", store["busca"].replace("{q}", SAMPLE).replace("{q-}", SAMPLE)) for store in stores["lojas"] if "busca" in store]
    rows += [("subscriptions", plan["nome"], plan["url"]) for kind in ("promocoes", "precos") for plan in plans[kind]]
    found = {}
    for table, name, url in rows:
        found.setdefault(url, (table, name))
    return found


def visit(urls, visitor=Visitor, clock=time.monotonic):
    """{endereço: (estado, por quê)}. Alguns sites ao mesmo tempo, e em cada site um endereço por vez."""
    sites, start = {}, clock()
    for url in urls:
        sites.setdefault(".".join(urllib.parse.urlsplit(url).hostname.split(".")[-3:]), []).append(url)

    def one_site(own):
        here = visitor()
        return {url: here.check(url) if clock() - start < TOTAL_TIME else (UNKNOWN, "não deu tempo nesta rodada") for url in own}
    with concurrent.futures.ThreadPoolExecutor(AT_ONCE) as pool:
        found = {url: result for part in pool.map(one_site, sites.values()) for url, result in part.items()}
    dead = sum(state == DEAD for state, _ in found.values())
    if dead > max(FEW, len(found) // 3):
        raise fetch.FetchError(f"{dead} de {len(found)} endereços pareceram mortos de uma vez")
    return found


def remember(before, found, today):
    """{endereço: {desde, porque}} dos mortos. O que não deu para saber fica como estava; o que saiu da tabela sai daqui."""
    kept = {url: row for url, row in before.items() if url in found and found[url][0] == UNKNOWN}
    return kept | {url: {"desde": before.get(url, {}).get("desde", today), "porque": why} for url, (state, why) in found.items() if state == DEAD}


def dump(table):
    """Uma linha da tabela por linha do arquivo: a mudança aparece no git."""
    line, data = (lambda value: json.dumps(value, ensure_ascii=False)), table["data"]
    head = "".join(f'"{k}": {line(table[k])},\n' for k in ("name", "updated", "source", "about"))
    parts = (f'"{k}": ' + ("[\n" + ",\n".join(map(line, rows)) + "\n]" if isinstance(rows, list) and rows and isinstance(rows[0], dict) else line(rows)) for k, rows in data.items())
    return f'{{\n{head}"data": {{\n' + ",\n".join(parts) + "\n}\n}\n"

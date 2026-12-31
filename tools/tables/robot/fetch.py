"""O que o robô traz da internet: só https, só dos sites da lista, com limite de tamanho e de tempo. O que chega é dado: nunca vira comando, caminho nem
endereço de outro site."""
import html
import html.parser
import http.client
import os
import re
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser

HOSTS = {"www.gov.br", "versionhistory.googleapis.com", "api.bcb.gov.br", "brasilindicadores.com.br", "platform.claude.com", "ai.google.dev", "aistudio.google.com", "developers.openai.com", "models.dev",
         "developers.google.com", "core.telegram.org", "learn.microsoft.com", "cloud.google.com", "davidmegginson.github.io", "brasilapi.com.br", "www2.camara.leg.br", "nfce.encat.org", "openrouter.ai", "docs.tomtom.com", "www.omdbapi.com", "www.wikidata.org", "olinda.bcb.gov.br", "rdap.registro.br",
         "www.tesourotransparente.gov.br", "dados.cvm.gov.br", "dadosabertos.aneel.gov.br", "developer.android.com", "developer.apple.com", "www.nfe.fazenda.gov.br", "developers.cloudflare.com", "www.cloudflare.com", "raw.githubusercontent.com",
         "apiprevmet3.inmet.gov.br", "idapfile.mdr.gov.br", "servicodados.ibge.gov.br", "www.cheapshark.com", "store-site-backend-static-ipv4.ak.epicgames.com", "www.gamerpower.com",
         "fipe.parallelum.com.br", "viacep.com.br", "science.nasa.gov", "api.open-meteo.com", "data.iana.org", "brapi.dev", "docs.pluggy.ai",
         "docs.tavily.com", "brave.com", "serpapi.com", "claude.com", "alerts.home-assistant.io", "api.github.com", "modelcontextprotocol.io", "registry.npmjs.org", "cdn.jsdelivr.net", "code.claude.com", "antigravity.google",
         "olinda.bcb.gov.br", "apidadosabertos.saude.gov.br", "info.dengue.mat.br", "encontracep.com.br", "tabuamare.api.br", "agenciabrasil.ebc.com.br", "www.camara.leg.br",
         "www12.senado.leg.br", "dataserver-coids.inpe.br", "wiki.openstreetmap.org", "ovp.dresel.systems", "overpass.private.coffee", "pacotevicio.dev", "painel.pacotevicio.dev", "api.pacotevicio.dev", "world.openfoodfacts.org", "global.si5.com.br", "portalunico.siscomex.gov.br", "www.googleapis.com", "notebook.googleapis.com", "generativelanguage.googleapis.com", "docs.cloud.google.com", "developer.spotify.com",
         "air-quality-api.open-meteo.com", "geocoding-api.open-meteo.com", "api.tavily.com", "api.openai.com",
         "accounts.google.com", "airlabs.co", "www.football-data.org", "api-dashboard.search.brave.com", "developer.themoviedb.org", "api-docs.igdb.com", "open-meteo.com", "openweathermap.org",
         "www.weatherapi.com", "docs.ckan.org", "dadosabertos.bcb.gov.br", "docs.isthereanydeal.com", "deividfortuna.github.io", "www.justwatch.com", "www.pelando.com.br"}
# As APIs que o próprio dono oferece para programas: o robots.txt delas só afasta os buscadores
FOR_PROGRAMS = {"air-quality-api.open-meteo.com", "api.open-meteo.com", "viacep.com.br", "world.openfoodfacts.org", "www.cheapshark.com", "www.gamerpower.com",
                "www.wikidata.org"}
SCHEMES = {"https"}
AGENT = "CorrerIA-tables/1.0 (+https://github.com/CorrerIA-Code)"
PAGE_BYTES, FILE_BYTES, TEXT_BYTES = 4 * 1024 * 1024, 60 * 1024 * 1024, 8 * 1024 * 1024
TIMEOUT, TOTAL_TIME, PDF_TIME = 30, 180, 90
RETRY_WAIT = (15, 45)  # os sites do governo caem por instantes
# O que um site pode gastar sem responder na rodada inteira; depois disso, cada página dele tem uma tentativa só, curta
SITE_TIME, SHORT_TIMEOUT, SHORT_TOTAL = 150, 10, 60
ROBOTS_BYTES = 512 * 1024
RULES = {}  # {site: o robots.txt dele, ou None quando não tem}: lido uma vez por rodada
LOST = {}  # {site: os segundos que ele já gastou}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class FetchError(Exception):
    """A página ou o arquivo não veio, ou não é o que devia ser."""


class WrongPage(Exception):
    """A página abriu, mas mudou de forma: o que se procura nela não está mais lá."""


def allowed(url):
    parts = urllib.parse.urlsplit(url)
    return parts.scheme in SCHEMES and parts.hostname in HOSTS and not parts.username


class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise FetchError("a página manda para outro site")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _read(url, limit, timeout, total_time, only_start=False):
    deadline, parts, total = time.monotonic() + total_time, [], 0
    opener = urllib.request.build_opener(Redirects, urllib.request.HTTPCookieProcessor())  # o Portal da NF-e só responde a quem devolve o cookie dele; vale só para este pedido
    with opener.open(urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Language": "pt-BR"}), timeout=timeout) as r:
        while part := r.read(1 << 16):
            parts.append(part)
            total += len(part)
            if total > limit and only_start:
                break
            if total > limit:
                raise FetchError("veio grande demais")
            if time.monotonic() > deadline:
                raise FetchError("demorou demais")
        else:
            if r.length:  # a conexão caiu antes do fim, e o read só devolve o que chegou: meia lista passaria por inteira
                raise http.client.IncompleteRead(b"", r.length)
    return b"".join(parts)[:limit]


def refuses(url):
    """Se o robots.txt do site não deixa mais o robô ler este endereço. Quem não tem robots.txt, ou não responde com um, deixa."""
    parts = urllib.parse.urlsplit(url)
    site = parts.hostname
    if site in FOR_PROGRAMS:
        return False
    if site not in RULES:
        RULES[site] = None
        try:
            text = _read(f"{parts.scheme}://{parts.netloc}/robots.txt", ROBOTS_BYTES, SHORT_TIMEOUT, SHORT_TOTAL).decode("utf-8", "replace")
        except (OSError, http.client.HTTPException, FetchError):
            text = ""
        if text and not text.lstrip().startswith("<"):
            RULES[site] = urllib.robotparser.RobotFileParser()
            RULES[site].parse(text.splitlines())
    return bool(RULES[site]) and not RULES[site].can_fetch(AGENT, url)


def download(url, limit=FILE_BYTES, only_start=False):
    """only_start: basta o começo, até o limite. Um site que passou a recusar robô conta como quem não respondeu: vale a tabela de antes, e a issue sai em 7 dias."""
    if not allowed(url):
        raise FetchError("este site não está na lista")
    if refuses(url):
        raise FetchError("o robots.txt do site não deixa mais um robô ler esta página: o robô parou")
    site, start = urllib.parse.urlsplit(url).hostname, time.monotonic()
    before = LOST.get(site, 0)
    try:
        for wait in (*RETRY_WAIT, None):
            tired = before + time.monotonic() - start >= SITE_TIME
            try:
                data = _read(url, limit, *((SHORT_TIMEOUT, SHORT_TOTAL) if tired else (TIMEOUT, TOTAL_TIME)), *([True] if only_start else []))
                start = time.monotonic()  # respondeu: a demora não conta
                return data
            except urllib.error.HTTPError as e:
                error = f"o site respondeu {e.code}"
                if e.code < 500 and e.code != 429:
                    break
            except (OSError, http.client.HTTPException) as e:
                error = f"sem resposta ({type(e).__name__})"
            if tired or wait is None:
                break
            time.sleep(wait)
        raise FetchError(error)
    finally:
        LOST[site] = before + time.monotonic() - start


def page(url):
    return download(url, PAGE_BYTES).decode("utf-8", "replace")


def links(text, url, pattern):
    """Os endereços da página que casam com o padrão, só os do mesmo site, sem o «/view» que abre a ficha do arquivo no lugar dele."""
    found = {urllib.parse.urldefrag(urllib.parse.urljoin(url, html.unescape(h)))[0].removesuffix("/view") for h in re.findall(r'href="([^"<>\s]{1,500})"', text)}
    host = urllib.parse.urlsplit(url).netloc
    return sorted(u for u in found if allowed(u) and urllib.parse.urlsplit(u).netloc == host and re.search(pattern, u))


class _Element(html.parser.HTMLParser):
    """O texto de dentro de um elemento, pelo id."""

    def __init__(self, element_id):
        super().__init__()
        self.element_id, self.open, self.found, self.hidden, self.parts = element_id, [], False, 0, []

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            self.parts.append("\n" if self.open else "")
        elif self.open or (not self.found and dict(attrs).get("id") == self.element_id):
            self.found = True
            self.open.append(tag)
            self.hidden += tag in ("script", "style")
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag not in self.open:
            return
        while True:  # fecha também o que a página deixou aberto dentro dele
            last = self.open.pop()
            self.hidden -= last in ("script", "style")
            if last == tag:
                break
        self.parts.append("\n" if tag in ("p", "li", "tr", "div", "h1", "h2", "h3", "h4", "table") else " ")

    def handle_data(self, data):
        if self.open and not self.hidden:
            self.parts.append(data)


def plain(text):
    """O texto da página inteira, numa linha só."""
    return " ".join(html.unescape(re.sub(r"<[^<>]*>", " ", re.sub(r"(?s)<(script|style)\b[^>]*>.*?</\1>", " ", text))).split())


def element_text(text, element_id):
    parser = _Element(element_id)
    parser.feed(text)
    if not parser.found:
        raise WrongPage("a página mudou de forma")
    return "".join(parser.parts)


def pdf_text(data, layout):
    """O texto do PDF, pelo pdftotext; layout: com as colunas no lugar (True) ou na ordem em que foi escrito (False)."""
    if not data.startswith(b"%PDF-"):
        raise FetchError("o arquivo não é um PDF")
    with tempfile.TemporaryDirectory() as folder:
        name = os.path.join(folder, "file.pdf")
        with open(name, "wb") as f:
            f.write(data)
        with subprocess.Popen(["pdftotext", "-layout" if layout else "-raw", "-enc", "UTF-8", name, "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
            timer = threading.Timer(PDF_TIME, process.kill)
            timer.start()
            try:
                out = process.stdout.read(TEXT_BYTES + 1)
            finally:
                timer.cancel()
                if process.poll() is None and len(out) > TEXT_BYTES:
                    process.kill()
    if process.returncode or len(out) > TEXT_BYTES or not out.strip():
        raise FetchError("não consegui ler o PDF")
    return out.decode("utf-8", "replace").replace("\r\n", "\n")

"""O que o robô traz da internet: só https, só dos sites da lista, com limite de tamanho e de tempo. O que chega é dado: nunca vira comando, caminho nem
endereço de outro site."""
import html
import html.parser
import os
import re
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

HOSTS = {"www.gov.br", "brasilindicadores.com.br", "platform.claude.com", "ai.google.dev", "aistudio.google.com", "developers.openai.com", "models.dev",
         "davidmegginson.github.io", "brasilapi.com.br"}
SCHEMES = {"https"}
AGENT = "CorrerIA-tables/1.0 (+https://github.com/CorrerIA-Code)"
PAGE_BYTES, FILE_BYTES, TEXT_BYTES = 4 * 1024 * 1024, 60 * 1024 * 1024, 8 * 1024 * 1024
TIMEOUT, TOTAL_TIME, PDF_TIME = 30, 180, 90
RETRY_WAIT = (15, 45)  # os sites do governo caem por instantes
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class FetchError(Exception):
    """A página ou o arquivo não veio, ou não é o que devia ser."""


def allowed(url):
    parts = urllib.parse.urlsplit(url)
    return parts.scheme in SCHEMES and parts.hostname in HOSTS and not parts.username


class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise FetchError("a página manda para outro site")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _read(url, limit):
    deadline, parts, total = time.monotonic() + TOTAL_TIME, [], 0
    opener = urllib.request.build_opener(Redirects)
    with opener.open(urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Language": "pt-BR"}), timeout=TIMEOUT) as r:
        while part := r.read(1 << 16):
            parts.append(part)
            total += len(part)
            if total > limit:
                raise FetchError("veio grande demais")
            if time.monotonic() > deadline:
                raise FetchError("demorou demais")
    return b"".join(parts)


def download(url, limit=FILE_BYTES):
    if not allowed(url):
        raise FetchError("este site não está na lista")
    for wait in (*RETRY_WAIT, None):
        try:
            return _read(url, limit)
        except urllib.error.HTTPError as e:
            error = f"o site respondeu {e.code}"
            if e.code < 500 and e.code != 429:
                break
        except OSError as e:
            error = f"sem resposta ({type(e).__name__})"
        if wait is not None:
            time.sleep(wait)
    raise FetchError(error)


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


def element_text(text, element_id):
    parser = _Element(element_id)
    parser.feed(text)
    if not parser.found:
        raise FetchError("a página mudou de forma")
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

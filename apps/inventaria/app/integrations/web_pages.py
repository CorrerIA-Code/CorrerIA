"""Abrir uma página da internet e achar as fotos dela."""
from shared import central_ai
import contextlib
import html
import http.client
import ipaddress
import json
import os
import re
import socket
import ssl
import struct
import threading
import time
import urllib.request
import zlib
from html.parser import HTMLParser

import settings

# As fotos da internet: a IA, com a busca na web, acha páginas do produto; o app lê a foto principal de cada uma (JSON-LD de produto,
# og:image) e confere se é uma imagem de verdade e de bom tamanho. Só endereços públicos da internet, nada da rede de casa.

WEB_UA = f"Mozilla/5.0 (compatible; InventarIA/{settings.VERSION}; +https://github.com/CorrerIA-Code/CorrerIA)"
WEB_ALLOW_LOCAL = settings.DEV and os.environ.get("INV_WEB_ALLOW_LOCAL") == "1"  # só nos testes locais
WEB_PAGE_MAX = 3 * 1024 * 1024
WEB_IMG_MAX = 8 * 1024 * 1024
WEB_JOB_TTL = 30 * 60
WEB_JOB_ID = re.compile(r"[a-f0-9]{16}")
WEB_JOBS: dict[str, dict] = {}
WEB_LOCK = threading.Lock()


def web_jobs() -> list:
    """Uma cópia dos trabalhos, tirada na trava."""
    with WEB_LOCK:
        return list(WEB_JOBS.items())


def running_batch(kind: str):
    """O id do lote desse tipo que está andando (e não foi parado), ou None. Chame dentro da WEB_LOCK."""
    return next((j for j, v in WEB_JOBS.items() if v.get("kind") == kind and v["stage"] == "busy" and not v.get("cancelled")), None)
WEB_KINDS = {"jpeg": ("jpg", "image/jpeg"), "png": ("png", "image/png"), "webp": ("webp", "image/webp"), "avif": ("avif", "image/avif")}
# Frases curtas e o nome da caixa como a tela diz
SEARCH_HOWTO = ("Na Anthropic, ligue \"Enable web search\" nas opções da tarefa de IA. No Gemini, ligue \"Enable Google Search "
                "tool\" num assistente de conversa. Escolha esse assistente em Mais › Configurações › Integrações › IA, em Para "
                "pesquisar na internet.")


def how_to_search(entity: str) -> str:
    """O que fazer quando a IA respondeu sem a busca na web: pelo Home Assistant, ligar a busca na IA de lá; Pelo CorrerIA, a busca já vai ligada no
    pedido (o pesquisar), e só resta tentar de novo."""
    return "Tente de novo." if central_ai.is_central(entity) else SEARCH_HOWTO


class WebError(Exception):
    pass


class _PinnedHTTP(http.client.HTTPConnection):
    """Conecta no IP já conferido (evita que o nome aponte para outro lugar entre a conferência e a conexão)."""

    def __init__(self, host, port, ip, timeout):
        super().__init__(host, port, timeout=timeout)
        self._ip = ip

    def connect(self):
        self.sock = socket.create_connection((self._ip, self.port), self.timeout)


class _PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, port, ip, timeout):
        super().__init__(host, port, timeout=timeout, context=ssl.create_default_context())
        self._ip = ip

    def connect(self):
        sock = socket.create_connection((self._ip, self.port), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


def _public_ip(host: str, port: int) -> str:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError) as e:
        raise WebError("site não encontrado") from e
    addrs = []
    for *_, sa in infos:
        ip = ipaddress.ip_address(str(sa[0]).split("%")[0])
        if not ip.is_global and not WEB_ALLOW_LOCAL:
            raise WebError("endereço fora da internet")
        addrs.append(str(sa[0]))
    if not addrs:
        raise WebError("site não encontrado")
    return addrs[0]


def web_get(url: str, max_bytes: int, accept: str, timeout=12, hops=5):
    """GET de um endereço público, seguindo até 5 redirecionamentos. Devolve (url final, tipo, conteúdo)."""
    for _ in range(hops + 1):
        u = urllib.parse.urlsplit(url)
        if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password:
            raise WebError("endereço inválido")
        try:
            host = u.hostname.encode("idna").decode("ascii")
            port = u.port or (443 if u.scheme == "https" else 80)
        except (UnicodeError, ValueError) as e:
            raise WebError("endereço inválido") from e
        if port not in (80, 443) and not WEB_ALLOW_LOCAL:
            raise WebError("porta não permitida")
        ip = _public_ip(host, port)
        conn = (_PinnedHTTPS if u.scheme == "https" else _PinnedHTTP)(host, port, ip, timeout)
        path = (u.path or "/") + (f"?{u.query}" if u.query else "")
        try:
            conn.request("GET", path, headers={"User-Agent": WEB_UA, "Accept": accept, "Accept-Encoding": "gzip",
                                               "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.5"})
            r = conn.getresponse()
            if r.status in (301, 302, 303, 307, 308):
                loc = (r.getheader("Location") or "").strip()
                if not loc:
                    raise WebError("redirecionamento sem destino")
                url = urllib.parse.urljoin(url, loc)
                continue
            if r.status != 200:
                raise WebError(f"o site respondeu {r.status}")
            size = r.getheader("Content-Length") or ""
            if size.isdigit() and int(size) > max_bytes:
                raise WebError("arquivo grande demais")
            body = r.read(max_bytes + 1)
            if len(body) > max_bytes:
                raise WebError("arquivo grande demais")
            if r.length:  # a conexão caiu no meio: o read com limite não reclama, e a foto entraria pela metade
                raise http.client.IncompleteRead(body, r.length)
            if (r.getheader("Content-Encoding") or "").lower() == "gzip":
                d = zlib.decompressobj(16 + zlib.MAX_WBITS)
                body = d.decompress(body, max_bytes + 1)
                if len(body) > max_bytes or d.unconsumed_tail:
                    raise WebError("arquivo grande demais")
            ctype = (r.getheader("Content-Type") or "").split(";")[0].strip().lower()
            return url, ctype, body
        except (OSError, http.client.HTTPException, zlib.error) as e:
            raise WebError(f"sem resposta do site ({e.__class__.__name__})") from e
        finally:
            conn.close()
    raise WebError("redirecionamentos demais")


class _PageImages(HTMLParser):
    """Lê as fotos que a página declara: JSON-LD de produto, og:image, twitter:image e image_src."""
    META = {"og:image:secure_url": 1, "og:image": 1, "og:image:url": 1, "twitter:image": 2, "twitter:image:src": 2, "image": 3}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.goals: list[tuple[int, str]] = []
        self.ld: list[str] = []
        self.shown: list[tuple[str, str]] = []  # (o endereço, o texto) das fotos à vista
        self.title = ""
        self._mode = None
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "meta":
            key = (a.get("property") or a.get("name") or a.get("itemprop") or "").lower()
            if key in self.META and a.get("content"):
                self.goals.append((self.META[key], a["content"]))
        elif tag == "link" and "image_src" in a.get("rel", "").lower() and a.get("href"):
            self.goals.append((4, a["href"]))
        elif tag == "img" and (a.get("src") or a.get("data-src")) and a.get("alt"):
            self.shown.append((a.get("src") or a["data-src"], a["alt"]))
        elif tag == "script" and "ld+json" in a.get("type", "").lower():
            self._mode, self._buf = "ld", []
        elif tag == "title" and not self.title:
            self._mode, self._buf = "title", []

    def handle_data(self, data):
        if self._mode:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if self._mode == "ld" and tag == "script":
            self.ld.append("".join(self._buf))
            self._mode = None
        elif self._mode == "title" and tag == "title":
            self.title = " ".join("".join(self._buf).split())[:200]
            self._mode = None


def _ld_images(raw: str) -> list[str]:
    try:
        data = json.loads(raw.strip())
    except ValueError:
        return []
    out: list[str] = []

    def walk(o, depth=0):
        if depth > 8 or len(out) >= 8:
            return
        if isinstance(o, list):
            for x in o:
                walk(x, depth + 1)
            return
        if not isinstance(o, dict):
            return
        types = o.get("@type") if isinstance(o.get("@type"), list) else [o.get("@type")]
        if any(str(t).lower() in ("product", "productgroup", "individualproduct", "productmodel") for t in types):
            img = o.get("image")
            for v in img if isinstance(img, list) else [img]:
                if isinstance(v, dict):
                    v = v.get("contentUrl") or v.get("url")
                if isinstance(v, str):
                    out.append(v)
        for k in ("@graph", "mainEntity", "hasVariant", "itemListElement", "item"):
            if k in o:
                walk(o[k], depth + 1)
    walk(data)
    return out


def _fix_url(u, base="") -> str | None:
    if not isinstance(u, str):
        return None
    u = html.unescape(u.strip())
    if u.startswith("//"):
        u = "https:" + u
    if base:
        u = urllib.parse.urljoin(base, u)
    return u if u.startswith(("https://", "http://")) and len(u) <= 1000 and " " not in u else None


def page_images(url: str, render=None):
    """Fotos declaradas pela página do produto. Devolve (url final, [fotos]). render(endereço, HTML): a mesma página depois de pronta num navegador (""
    quando não dá), pedida só quando a leitura daqui não achou foto."""
    final, ctype, body = web_get(url, WEB_PAGE_MAX, "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5")
    if ctype.startswith("image/"):
        return final, [final]
    page = body.decode("utf-8", "replace")
    found = declared_images(page, final)
    if not found and render:
        rendered_el = render(final, page)
        found = declared_images(rendered_el, final, shown=True) if rendered_el else []
    return final, found


def declared_images(page: str, final: str, shown=False) -> list[str]:
    """As fotos do produto que o HTML declara, até 4. shown: sem nenhuma, valem as que a página mostra com o nome dela no texto da foto."""
    p = _PageImages()
    try:
        p.feed(page)
        p.close()
    except Exception:  # noqa: BLE001  HTML quebrado: fica com o que já leu
        pass
    found = [u for raw in p.ld for u in _ld_images(raw)] + [u for _, u in sorted(p.goals, key=lambda m: m[0])]
    if shown and not found:
        words = lambda t: set(re.findall(r"\w{3,}", t.lower()))
        found = [src for src, alt in p.shown if len(words(alt) & words(p.title)) >= 2]
    out = []
    for raw in found:
        u = _fix_url(raw, final)
        if u and u not in out:
            out.append(u)
    return out[:4]


def image_kind(b: bytes) -> str | None:
    if b[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "webp"
    if b[4:8] == b"ftyp" and b[8:12] in (b"avif", b"avis"):
        return "avif"
    return None


def image_size(b: bytes, kind: str):
    """Largura e altura lendo só o cabeçalho (JPEG, PNG, WebP e AVIF); None se não der."""
    with contextlib.suppress(struct.error):
        if kind == "png":
            return struct.unpack(">II", b[16:24])
        if kind == "webp":
            chunk = b[12:16]
            if chunk == b"VP8 ":
                w, h = struct.unpack("<HH", b[26:30])
                return w & 0x3FFF, h & 0x3FFF
            if chunk == b"VP8L":
                v = int.from_bytes(b[21:25], "little")
                return (v & 0x3FFF) + 1, ((v >> 14) & 0x3FFF) + 1
            if chunk == b"VP8X":
                return int.from_bytes(b[24:27], "little") + 1, int.from_bytes(b[27:30], "little") + 1
        if kind == "avif":
            i = b.find(b"ispe")
            if i > 0:
                return struct.unpack(">II", b[i + 8:i + 16])
        if kind == "jpeg":
            i = 2
            while i + 9 < len(b):
                if b[i] != 0xFF:
                    i += 1
                    continue
                marker = b[i + 1]
                if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7 or marker == 0xFF:
                    i += 1 if marker == 0xFF else 2
                    continue
                sec = struct.unpack(">H", b[i + 2:i + 4])[0]
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                    h, w = struct.unpack(">HH", b[i + 5:i + 9])
                    return w, h
                i += 2 + sec
    return None


def fetch_image(url: str):
    final, _, body = web_get(url, WEB_IMG_MAX, "image/avif,image/webp,image/png,image/jpeg,image/*;q=0.8")
    kind = image_kind(body)
    if not kind:
        raise WebError("não é uma foto")
    size = image_size(body, kind)
    if len(body) < 3000 or (size and min(size) < 200):
        raise WebError("foto pequena demais")
    return final, kind, size, body


def site_of(url: str) -> str:
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    return re.sub(r"^(www\d?|m)\.", "", host)


def _web_job_files(jid: str):
    try:
        return [os.path.join(settings.TMP_DIR, n) for n in os.listdir(settings.TMP_DIR) if n.startswith(f"web-{jid}-")]
    except OSError:
        return []


def web_jobs_cleanup(max_age=WEB_JOB_TTL):
    now = time.time()
    with WEB_LOCK:
        for jid in [j for j, v in WEB_JOBS.items() if now - v["at"] > max_age]:
            WEB_JOBS.pop(jid, None)
    try:
        names = [n for n in os.listdir(settings.TMP_DIR) if n.startswith("web-")]
    except OSError:
        names = []
    for n in names:
        p = os.path.join(settings.TMP_DIR, n)
        with contextlib.suppress(OSError):
            if now - os.path.getmtime(p) > max_age:
                os.unlink(p)


def img_key(url: str) -> str:
    """A mesma foto em dois tamanhos (…-500x500.jpg e …-1000x1000.jpg, ?w=300) tem a mesma chave: o site e o nome do
    arquivo sem as marcas de tamanho."""
    try:
        u = urllib.parse.urlsplit(url)
    except ValueError:
        return url
    stem = os.path.splitext(u.path.rsplit("/", 1)[-1].lower())[0]
    stem = re.sub(r"[-_.@]?(\d{2,4}x\d{2,4}|\d{1,4}(w|h|px)|[1-4]x|small|medium|large|thumb(nail)?|mini|zoom|full|original|grande|media|pequen[ao])(?=$|[-_.@])", "", stem)
    return site_of(url) + "/" + (stem.strip("-_.") or u.path.lower())


def web_dedupe(imgs: list) -> list:
    """Tira as fotos repetidas: os mesmos bytes, ou a mesma foto em outro tamanho (a mesma chave do endereço e a mesma
    proporção); fica a maior. A ordem é a de chegada."""
    out = []
    for im in imgs:
        size = im.get("size")
        area = size[0] * size[1] if size else 0
        is_equal = None
        for o in out:
            if o["sha"] == im["sha"]:
                is_equal = o
                break
            if o["key"] == im["key"]:
                a, b = o.get("size"), size
                if not a or not b or abs(a[0] * b[1] - b[0] * a[1]) <= 0.03 * a[0] * b[1]:
                    is_equal = o
                    break
        if is_equal is None:
            out.append(dict(im, area=area))
        elif area > is_equal["area"]:
            is_equal.update(im, area=area)
    return out

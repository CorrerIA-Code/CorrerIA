"""Os livros: a busca pelo nome ou pelo ISBN (o código de barras), os detalhes de uma obra e as capas, pela Open Library (openlibrary.org,
sem conta), pelo Google Books (a busca pelo nome, em português na frente; a chave é opcional) e pela BrasilAPI (o ISBN, pelas editoras do
Brasil).

A Open Library pede que os apps se identifiquem no User-Agent e não passem de um pedido por segundo: os pedidos saem um de cada vez, com
um intervalo. Uma obra é a OL<número>W: o número é o que o app guarda (ol). Nada aqui grava."""
import html
import http.client
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from shared import api_versions, home_country, key_domains

API = "https://openlibrary.org"
IMG = "https://covers.openlibrary.org"
UA = "OdisseIA (app do Home Assistant; https://github.com/CorrerIA-Code/CorrerIA/tree/main/apps/odisseia)"
FIELDS = "key,title,author_name,first_publish_year,cover_i,number_of_pages_median,isbn,subject,editions,editions.title,editions.language"
SIZES = ("ol_S", "ol_M", "ol_L")
MAX_IMG = 3 * 1024 * 1024
INTERVAL = 1.0  # segundos entre dois pedidos (o limite de quem não tem cadastro)
ISBN_RE = re.compile(r"^(?:\d{9}[\dXx]|\d{13})$")
GB_API = "https://www.googleapis.com/books/{v}"  # a versão vem da tabela (shared/api_versions.py)
GB_IMG = "https://books.google.com/books/content"
GB_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")  # o id de um volume do Google Books
_LOCK = threading.Lock()
_FINAL_ONE = [0.0]


class BooksError(Exception):
    """Um erro para mostrar na tela, já em português."""
    def __init__(self, msg):
        super().__init__(msg)


class BooksLimit(BooksError):
    """O limite do dia acabou: por um tempo, ninguém pergunta de novo."""


def isbn_of(text):
    """O ISBN (10 ou 13 dígitos) de um texto que é só ele, com ou sem traços e espaços; "" se não é um."""
    t = re.sub(r"[\s-]", "", str(text or ""))
    return t.upper() if ISBN_RE.match(t) else ""


def _check_digit13(twelve):
    return str((10 - sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(twelve)) % 10) % 10)


def isbn13(text):
    """O ISBN-13 de um ISBN (o de 10 dígitos vira o de 13), se o dígito do fim confere; "" se não é um ISBN."""
    t = isbn_of(text)
    if len(t) == 10:
        total = sum((10 - i) * (10 if c == "X" else int(c)) for i, c in enumerate(t))
        if "X" in t[:9] or total % 11:
            return ""
        return "978" + t[:9] + _check_digit13("978" + t[:9])
    return t if len(t) == 13 and t.isdigit() and _check_digit13(t[:12]) == t[12] else ""


def number(key):
    """O número de uma obra: «/works/OL45804W» → 45804 (0 se não é uma obra)."""
    m = re.search(r"OL(\d{1,12})W$", str(key or ""))
    return int(m.group(1)) if m else 0


def _text(v, n):
    if isinstance(v, dict):
        v = v.get("value")
    return " ".join(str(v or "").split())[:n]


def _names(v, n=6):
    out = []
    for x in v if isinstance(v, list) else []:
        t = " ".join(str(x or "").split())[:60]
        if t and t.lower() not in (y.lower() for y in out):
            out.append(t)
    return out[:n]


def do_doc(d):
    """Um resultado da busca como o app usa (ou None): o nome da edição em português quando a busca trouxe uma."""
    n = number(d.get("key")) if isinstance(d, dict) else 0
    name = _text(d.get("title"), 160) if n else ""
    if not name:
        return None
    eds = (d.get("editions") or {}).get("docs") if isinstance(d.get("editions"), dict) else None
    ed = next((e for e in eds if isinstance(e, dict) and "por" in (e.get("language") or []) and _text(e.get("title"), 160)), None) if isinstance(eds, list) else None
    year = d.get("first_publish_year")
    page_no = d.get("number_of_pages_median")
    capa = d.get("cover_i")
    isbns = [str(x) for x in d.get("isbn") or [] if isbn_of(x)] if isinstance(d.get("isbn"), list) else []
    return {"tipo": "livro", "ol": n, "nome": _text(ed["title"], 160) if ed else name, "original": name if ed and _text(ed["title"], 160) != name else "",
            "ano": year if isinstance(year, int) and not isinstance(year, bool) and 0 < year < 3000 else None,
            "capa": str(capa) if isinstance(capa, int) and not isinstance(capa, bool) and capa > 0 else "",
            "autores": _names(d.get("author_name"), 4), "paginas": page_no if isinstance(page_no, int) and not isinstance(page_no, bool) and 0 < page_no < 20000 else None,
            "generos": _names(d.get("subject"), 6), "isbn": next((x for x in isbns if len(x) == 13), isbns[0] if isbns else ""), "sinopse": "", "saiu": True}


class Books:
    def __init__(self, api=API, img=IMG, timeout=12, interval=INTERVAL):
        self.api, self.img, self.timeout, self.interval = api.rstrip("/"), img.rstrip("/"), timeout, interval

    def _ask_for(self, full_path, params=None):
        url = self.api + full_path + ("?" + urllib.parse.urlencode(params) if params else "")
        with _LOCK:  # um pedido de cada vez, com o intervalo que a Open Library pede
            waits = _FINAL_ONE[0] + self.interval - time.time()
            if waits > 0:
                time.sleep(min(waits, self.interval))
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    return json.loads(r.read(4 * 1024 * 1024).decode("utf-8", "replace"))
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    raise BooksError("A Open Library não tem esse livro.") from None
                if e.code in (403, 429):
                    raise BooksError("A Open Library pediu para esperar um pouco: tente de novo daqui a um minuto.") from None
                raise BooksError(f"A Open Library respondeu com erro ({e.code}).") from None
            except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
                raise BooksError("Sem resposta da Open Library: confira a internet.") from None
            finally:
                _FINAL_ONE[0] = time.time()

    def fetch(self, q, limit=20):
        """Os livros com esse nome (ou autor), ou o livro desse ISBN."""
        q = " ".join(str(q or "").split())[:120]
        if not q:
            return []
        isbn = isbn_of(q)
        d = self._ask_for("/search.json", {"q": "isbn:" + isbn if isbn else q, "fields": FIELDS, "limit": limit, "lang": "pt"})
        out, seen_items = [], set()
        for x in d.get("docs") if isinstance(d, dict) and isinstance(d.get("docs"), list) else []:
            r = do_doc(x)
            if r and r["ol"] not in seen_items:
                seen_items.add(r["ol"])
                out.append(r)
        return out

    def details(self, n):
        """Os detalhes de uma obra pelo número: o que a busca diz dela e a sinopse da página da obra."""
        if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
            raise BooksError("Esse livro não veio da Open Library.")
        d = self._ask_for("/search.json", {"q": f"key:/works/OL{n}W", "fields": FIELDS, "limit": 1, "lang": "pt"})
        docs = d.get("docs") if isinstance(d, dict) and isinstance(d.get("docs"), list) else []
        r = next((x for x in (do_doc(y) for y in docs) if x and x["ol"] == n), None)
        if not r:
            raise BooksError("A Open Library não tem esse livro.")
        try:
            artwork = self._ask_for(f"/works/OL{n}W.json")
            r["sinopse"] = _text(artwork.get("description"), 1200) if isinstance(artwork, dict) else ""
        except BooksError:
            pass  # sem a sinopse, o resto vale
        r["link"] = f"https://openlibrary.org/works/OL{n}W"
        return r

    def image(self, capa, dimension="ol_M"):
        """Os bytes da capa (JPEG), ou None. A capa é o número da Open Library ou isbn-<ISBN-13> (a do ISBN)."""
        capa = str(capa or "")
        if dimension not in SIZES or not re.match(r"^(?:\d{1,12}|isbn-\d{13})$", capa):
            return None
        return _jpeg(f"{self.img}/b/{'isbn/' + capa[5:] if capa.startswith('isbn-') else 'id/' + capa}-{dimension[3:]}.jpg?default=false", self.timeout)


# ---------------------------------------------------------------- O Google Books e a BrasilAPI

def _strip_html(v, n):
    return _text(html.unescape(re.sub(r"<[^>]+>", " ", str(v or ""))), n)


def _year(v):
    m = re.match(r"^(\d{4})", str(v or ""))
    return int(m.group(1)) if m and 0 < int(m.group(1)) < 3000 else None


def _pages(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and 0 < v < 20000 else None


def do_volume(it):
    """Um volume do Google Books como o app usa (ou None)."""
    v = it.get("volumeInfo") if isinstance(it, dict) and isinstance(it.get("volumeInfo"), dict) else {}
    vid = str(it.get("id") or "") if isinstance(it, dict) else ""
    name = _text(v.get("title"), 160)
    if not GB_ID_RE.match(vid) or not name:
        return None
    ids = {x.get("type"): x.get("identifier") for x in v.get("industryIdentifiers") or [] if isinstance(x, dict)} if isinstance(v.get("industryIdentifiers"), list) else {}
    covers = v.get("imageLinks") if isinstance(v.get("imageLinks"), dict) else {}
    cats = [str(c).split(" / ")[0] for c in v.get("categories")] if isinstance(v.get("categories"), list) else []
    link = str(v.get("canonicalVolumeLink") or "")
    return {"tipo": "livro", "gb": vid, "nome": name, "original": "", "ano": _year(v.get("publishedDate")),
            "capa": "gb-" + vid if covers.get("thumbnail") or covers.get("smallThumbnail") else "", "autores": _names(v.get("authors"), 4),
            "paginas": _pages(v.get("pageCount")), "generos": _names(cats, 6), "isbn": isbn13(ids.get("ISBN_13")) or isbn13(ids.get("ISBN_10")),
            "editora": _text(v.get("publisher"), 80), "sinopse": _strip_html(v.get("description"), 1200), "idioma": _text(v.get("language"), 8),
            "link": link[:300] if link.startswith("https://") else "https://books.google.com/books?id=" + vid, "saiu": True}


def from_isbn(d, isbn):
    """O livro que a BrasilAPI achou pelo ISBN como o app usa (ou None). A capa é a do ISBN (Open Library ou Google Books)."""
    name = _text(d.get("title"), 160) if isinstance(d, dict) else ""
    if not name:
        return None
    return {"tipo": "livro", "isbn": isbn, "nome": name, "original": "", "ano": _year(d.get("year")), "capa": "isbn-" + isbn,
            "autores": _names(d.get("authors"), 4), "paginas": _pages(d.get("page_count")), "generos": _names(d.get("subjects"), 6),
            "editora": _text(d.get("publisher"), 80), "sinopse": _text(d.get("synopsis"), 1200), "link": "", "saiu": True}


def _jpeg(url, timeout):
    """Os bytes de uma capa JPEG, ou None (a imagem de «sem capa» do Google é PNG: fica de fora)."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
            datum = r.read(MAX_IMG + 1)
            if r.length:  # Chegou pela metade (com um limite, o read não reclama)
                return None
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        return None
    return datum if 100 < len(datum) <= MAX_IMG and datum[:2] == b"\xff\xd8" else None


class GoogleBooks:
    """A busca pelo nome (em português na frente), os detalhes de um volume e as capas. A chave da casa é opcional: sem
    ela vale a cota sem chave, dividida com todo mundo (e que acaba cedo)."""

    def __init__(self, key="", api=GB_API, img=GB_IMG, timeout=12):
        self.key, self.api, self.img, self.timeout = key, api.rstrip("/"), img.rstrip("/"), timeout

    def _ask_for(self, full_path, params):
        hdr = {"User-Agent": UA, "Accept": "application/json"}
        if self.key:
            hdr["X-Goog-Api-Key"] = self.key  # no cabeçalho, não no endereço
        try:
            req = urllib.request.Request(api_versions.address("google_books", self.api) + full_path + "?" + urllib.parse.urlencode(params), headers=hdr)
            with key_domains.open_with_key("google", req, timeout=self.timeout) as r:
                return json.loads(r.read(4 * 1024 * 1024).decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise BooksError("O Google Books não tem esse livro.") from None
            if e.code == 429:
                raise BooksLimit("O limite do Google Books acabou por hoje" + (
                    "." if self.key else ": sem a chave, ele é dividido com todo mundo. Ponha uma chave grátis em Configurações › Integrações.")) from None
            if e.code in (400, 401, 403) and self.key:
                raise BooksError("O Google Books recusou a chave: confira em Configurações › Integrações.") from None
            raise BooksError(f"O Google Books respondeu com erro ({e.code}).") from None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            raise BooksError("Sem resposta do Google Books: confira a internet.") from None

    def fetch(self, q, limit=20):
        """Os livros com esse nome (ou autor): primeiro os em português; poucos, os de outras línguas depois. Ou o do ISBN."""
        q = " ".join(str(q or "").split())[:120]
        if not q:
            return []
        isbn = isbn13(q)
        base = {"q": "isbn:" + isbn if isbn else q, "printType": "books", "maxResults": limit, "country": home_country.code()}
        out, seen_items = [], set()
        for extra in [{}] if isbn else [{"langRestrict": "pt"}, {}]:
            try:
                d = self._ask_for("/volumes", dict(base, **extra))
            except BooksError:
                if out:  # os em português já vieram: a cota que acabou no segundo pedido não os joga fora
                    break
                raise
            for it in d.get("items") if isinstance(d, dict) and isinstance(d.get("items"), list) else []:
                r = do_volume(it)
                if r and r["gb"] not in seen_items:
                    seen_items.add(r["gb"])
                    out.append(r)
            if len(out) >= 5:
                break
        return out[:limit]

    def details(self, vid):
        if not GB_ID_RE.match(str(vid or "")):
            raise BooksError("Esse livro não veio do Google Books.")
        r = do_volume(self._ask_for("/volumes/" + vid, {"country": home_country.code()}))
        if not r:
            raise BooksError("O Google Books não tem esse livro.")
        return r

    def testar(self):
        self._ask_for("/volumes", {"q": "livro", "maxResults": 1})

    def image(self, vid):
        return _jpeg(f"{self.img}?id={vid}&printsec=frontcover&img=1&zoom=1", self.timeout) if GB_ID_RE.match(str(vid or "")) else None

    def isbn_image(self, isbn):
        return _jpeg(f"{self.img}?vid=ISBN{isbn}&printsec=frontcover&img=1&zoom=1", self.timeout) if isbn13(isbn) == isbn else None


class BrasilAPI:
    """O livro de um ISBN pela BrasilAPI (brasilapi.com.br: a CBL e o Mercado Editorial, que conhecem as editoras do Brasil)."""

    def __init__(self, api, timeout=12):
        self.api, self.timeout = api.rstrip("/"), timeout

    def isbn(self, isbn):
        """O livro desse ISBN-13, ou None (a BrasilAPI não conhece)."""
        try:
            req = urllib.request.Request(f"{self.api}/isbn/{api_versions.version('brasilapi_books')}/{isbn}", headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                d = json.loads(r.read(1024 * 1024).decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
            raise BooksError(f"A BrasilAPI respondeu com erro ({e.code}).") from None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            raise BooksError("Sem resposta da BrasilAPI: confira a internet.") from None
        return from_isbn(d, isbn)

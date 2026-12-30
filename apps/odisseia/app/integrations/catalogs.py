"""As contas e as chaves dos catálogos: TMDB, IGDB, Open Library e Google Books."""
import json
import os
import re
import threading
import time

from integrations import igdb as G
from integrations import igdb_popularity
from integrations import book_search as L
from services import title_rules as R
from integrations import tmdb as T
from services import covers
from data import tables
import settings
from shared import google_limits, safe_files

# ---------------------------------------------------------------- a chave do TMDB e a conta do IGDB (só em /data, nunca na tela)

def secrets():
    try:
        with open(settings.SECRETS_PATH, encoding="utf-8") as f:
            s = json.load(f)
        return s if isinstance(s, dict) else {}
    except (OSError, ValueError):
        return {}


def tmdb_key():
    return str(secrets().get("tmdb") or "")


def store_key(key):
    s = secrets()
    if key:
        s["tmdb"] = key
    else:
        s.pop("tmdb", None)
    safe_files.write(settings.SECRETS_PATH, json.dumps(s), 0o600)


def client():
    return T.TMDB(tmdb_key(), settings.TMDB_API, settings.TMDB_IMG)


TMDB_STATE = {"erro": "", "em": ""}  # o último erro do TMDB (some no próximo pedido que dá certo)


def tmdb_did(fn, *args):
    """Chama o TMDB e lembra o último erro, para a tela mostrar no cartão."""
    try:
        r = fn(*args)
        TMDB_STATE.update(erro="", em=settings.now_iso())
        return r
    except T.TmdbError as e:
        TMDB_STATE.update(erro=str(e), em=settings.now_iso())
        raise


def tmdb_state():
    c = tmdb_key()
    return {"chave": bool(c), "fim": ("••••" + c[-4:]) if c else "", "erro": TMDB_STATE["erro"] if c else ""}


def igdb_account():
    """(Client ID, Client Secret) do app da casa no Twitch Developers, ou ("", "")."""
    s = secrets()
    return str(s.get("igdb_id") or ""), str(s.get("igdb_segredo") or "")


def store_igdb(cid, secret):
    s = secrets()
    if cid and secret:
        s.update(igdb_id=cid, igdb_segredo=secret)
    else:
        s.pop("igdb_id", None)
        s.pop("igdb_segredo", None)
    safe_files.write(settings.SECRETS_PATH, json.dumps(s), 0o600)


POPULARITY_TYPES = igdb_popularity.PopularityTypes(os.path.join(settings.DATA_DIR, "igdb_popularidade.json"), settings.log)


def igdb_client():
    return G.IGDB(*igdb_account(), settings.IGDB_API, settings.IGDB_TOKEN, settings.IGDB_IMG, popularity=POPULARITY_TYPES)


IGDB_STATE = {"erro": "", "em": ""}


def igdb_did(fn, *args):
    try:
        r = fn(*args)
        IGDB_STATE.update(erro="", em=settings.now_iso())
        return r
    except G.IgdbError as e:
        IGDB_STATE.update(erro=str(e), em=settings.now_iso())
        raise


def igdb_state():
    c = igdb_account()[0]
    return {"chave": bool(c), "fim": ("••••" + c[-4:]) if c else "", "erro": IGDB_STATE["erro"] if c else ""}


def books_client():
    return L.Books(settings.OL_API, settings.OL_IMG, interval=settings.OL_INTERVAL)


# A chave do Google Books é opcional (sem ela, a cota sem chave, dividida com todo mundo); fica em /data, como a do TMDB, e a tela só vê o fim
def gb_key():
    return str(secrets().get("google_books") or "")


def store_gb(key):
    s = secrets()
    if key:
        s["google_books"] = key
    else:
        s.pop("google_books", None)
    safe_files.write(settings.SECRETS_PATH, json.dumps(s), 0o600)


def gb_client():
    return L.GoogleBooks(gb_key(), settings.GB_API, settings.GB_IMG)


GB_STATE = {"erro": "", "em": ""}
GB_PAUSE = {"ate": 0.0}  # a cota sem chave acabou: a busca pelo nome vai direto à Open Library por meia hora
GB_ENDED = "As buscas de livros no Google chegaram ao limite do dia. Amanhã voltam."
_GB_QUOTA_LOCK = threading.Lock()


def _gb_quota_file():
    return os.path.join(settings.DATA_DIR, "gb_cota.json")


def gb_quota():
    day = settings.now_iso()[:10]
    try:
        with open(_gb_quota_file(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    used = int(d.get("usadas") or 0) if isinstance(d, dict) and d.get("dia") == day else 0
    return tables.LIMITS.quota(used, secrets().get("google_books_limite"))


def _gb_count():
    day = settings.now_iso()[:10]
    with _GB_QUOTA_LOCK:
        c = gb_quota()
        safe_files.write(_gb_quota_file(), json.dumps({"dia": day, "usadas": c["usadas"] + 1}), 0o600)


def gb_did(fn, *args):
    """O pedido ao Google Books, contado no dia; com a chave da casa, no limite, nem pergunta."""
    if gb_key() and not gb_quota()["restam"]:
        raise L.BooksError(GB_ENDED)
    try:
        r = fn(*args)
        _gb_count()
        GB_STATE.update(erro="", em=settings.now_iso())
        return r
    except L.BooksError as e:
        GB_STATE.update(erro=str(e), em=settings.now_iso())
        raise


def gb_state():
    c = gb_key()
    return dict({"chave": bool(c), "fim": ("••••" + c[-4:]) if c else "", "erro": GB_STATE["erro"]},
                **({"cota": gb_quota()} if c else {}))


def keep_limit(name, value):
    """O limite que a pessoa pôs no lugar do da tabela; None volta ao dela."""
    if value is not None and not google_limits.own_limit(value):
        raise ValueError(google_limits.TOO_FAR)
    safe_files.write(settings.SECRETS_PATH, json.dumps({k: v for k, v in {**secrets(), name: value}.items() if v is not None}), 0o600)


def save_gb(body):
    """A chave do Google Books (testada antes de guardar); vazia, apaga (volta a cota sem chave). Com {"limite"}, só o limite de buscas por dia que a pessoa pôs
    (None: o da tabela)."""
    if "limite" in body:
        keep_limit("google_books_limite", body["limite"])
        return gb_state()
    key = " ".join(str(body.get("chave") or "").split())
    if not key:
        store_gb("")
        GB_STATE.update(erro="", em="")
        return gb_state()
    if not re.match(r"^[A-Za-z0-9_-]{20,80}$", key):
        raise ValueError("Essa chave não parece do Google. Copie a «Chave de API» do Google Cloud, que começa com AIza.")
    L.GoogleBooks(key, settings.GB_API, settings.GB_IMG).testar()
    store_gb(key)
    GB_STATE.update(erro="", em=settings.now_iso())
    GB_PAUSE["ate"] = 0.0
    return gb_state()


SEEN_BOOKS = {}  # o ref → o livro que a busca trouxe: sem resposta da fonte no Adicionar (a cota), vale o da busca


def vi_books(rs):
    for r in rs:
        if len(SEEN_BOOKS) > 500:
            SEEN_BOOKS.clear()
        SEEN_BOOKS[R.ref(r)] = dict(r)
    return rs


def book_from_isbn(isbn):
    """O livro de um ISBN: a BrasilAPI (as editoras do Brasil); se ela não conhece, o Google Books; depois a Open Library."""
    i13 = L.isbn13(isbn)
    if not i13:
        raise L.BooksError("Esse número não é um ISBN: confira os dígitos.")
    error = None
    try:
        r = L.BrasilAPI(settings.BRASILAPI or tables.address("brasilapi")).isbn(i13)
        if r:
            return r
    except L.BooksError as e:
        error = e
    for fn in (lambda: gb_did(gb_client().fetch, i13), lambda: books_client().fetch(i13)):
        try:
            rs = fn()
            if rs:
                return rs[0]
        except L.BooksError as e:
            error = error or e
    if error:
        raise error
    raise L.BooksError("Nenhuma fonte conhece esse ISBN: procure pelo nome.")


def search_books(q):
    """A busca dos livros: pelo ISBN (o código de barras), a BrasilAPI na frente; pelo nome, o Google Books, com os em
    português primeiro. Sem o Google Books (a cota, a internet) ou sem nada lá, a Open Library."""
    if L.isbn_of(q):
        r = book_from_isbn(q)
        if str(r.get("capa") or "").startswith("isbn-") and not covers.search_cover("ol_M", r["capa"]):
            r["capa"] = ""  # nenhuma fonte tem a capa desse ISBN: a busca mostra sem
        return vi_books([r])
    rs = []
    if gb_key() or time.time() >= GB_PAUSE["ate"]:
        try:
            rs = gb_did(gb_client().fetch, q)
        except L.BooksError as e:
            if isinstance(e, L.BooksLimit) and not gb_key():
                GB_PAUSE["ate"] = time.time() + 1800
    return vi_books(rs or books_client().fetch(q))


def book_details(n):
    try:
        if isinstance(n, int):
            return books_client().details(n)
        k, _, v = n.partition(":")
        return gb_did(gb_client().details, v) if k == "gb" else book_from_isbn(v)
    except L.BooksError:
        if n in SEEN_BOOKS:
            return dict(SEEN_BOOKS[n])
        raise


def book_image(capa, dimension="ol_M"):
    """A capa de um livro: a da Open Library (o número), a do Google Books (gb-<id>) ou a do ISBN (isbn-<n>: a Open Library
    e, sem ela, o Google Books)."""
    if capa.startswith("gb-"):
        return gb_client().image(capa[3:])
    datum = books_client().image(capa, dimension)
    return datum or (gb_client().isbn_image(capa[5:]) if capa.startswith("isbn-") else None)

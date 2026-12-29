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

def segredos():
    try:
        with open(settings.SEGREDOS_ARQ, encoding="utf-8") as f:
            s = json.load(f)
        return s if isinstance(s, dict) else {}
    except (OSError, ValueError):
        return {}


def chave_tmdb():
    return str(segredos().get("tmdb") or "")


def guardar_chave(chave):
    s = segredos()
    if chave:
        s["tmdb"] = chave
    else:
        s.pop("tmdb", None)
    safe_files.gravar(settings.SEGREDOS_ARQ, json.dumps(s), 0o600)


def cliente():
    return T.TMDB(chave_tmdb(), settings.TMDB_API, settings.TMDB_IMG)


ESTADO_TMDB = {"erro": "", "em": ""}  # o último erro do TMDB (some no próximo pedido que dá certo)


def tmdb_fez(fn, *args):
    """Chama o TMDB e lembra o último erro, para a tela mostrar no cartão."""
    try:
        r = fn(*args)
        ESTADO_TMDB.update(erro="", em=settings.agora_iso())
        return r
    except T.ErroTMDB as e:
        ESTADO_TMDB.update(erro=str(e), em=settings.agora_iso())
        raise


def estado_tmdb():
    c = chave_tmdb()
    return {"chave": bool(c), "fim": ("••••" + c[-4:]) if c else "", "erro": ESTADO_TMDB["erro"] if c else ""}


def conta_igdb():
    """(Client ID, Client Secret) do app da casa no Twitch Developers, ou ("", "")."""
    s = segredos()
    return str(s.get("igdb_id") or ""), str(s.get("igdb_segredo") or "")


def guardar_igdb(cid, segredo):
    s = segredos()
    if cid and segredo:
        s.update(igdb_id=cid, igdb_segredo=segredo)
    else:
        s.pop("igdb_id", None)
        s.pop("igdb_segredo", None)
    safe_files.gravar(settings.SEGREDOS_ARQ, json.dumps(s), 0o600)


POPULARITY_TYPES = igdb_popularity.PopularityTypes(os.path.join(settings.DATA_DIR, "igdb_popularidade.json"), settings.log)


def cliente_igdb():
    return G.IGDB(*conta_igdb(), settings.IGDB_API, settings.IGDB_TOKEN, settings.IGDB_IMG, popularity=POPULARITY_TYPES)


ESTADO_IGDB = {"erro": "", "em": ""}


def igdb_fez(fn, *args):
    try:
        r = fn(*args)
        ESTADO_IGDB.update(erro="", em=settings.agora_iso())
        return r
    except G.ErroIGDB as e:
        ESTADO_IGDB.update(erro=str(e), em=settings.agora_iso())
        raise


def estado_igdb():
    c = conta_igdb()[0]
    return {"chave": bool(c), "fim": ("••••" + c[-4:]) if c else "", "erro": ESTADO_IGDB["erro"] if c else ""}


def cliente_livros():
    return L.Livros(settings.OL_API, settings.OL_IMG, intervalo=settings.OL_INTERVALO)


# A chave do Google Books é opcional (sem ela, a cota sem chave, dividida com todo mundo); fica em /data, como a do TMDB, e a tela só vê o fim
def chave_gb():
    return str(segredos().get("google_books") or "")


def guardar_gb(chave):
    s = segredos()
    if chave:
        s["google_books"] = chave
    else:
        s.pop("google_books", None)
    safe_files.gravar(settings.SEGREDOS_ARQ, json.dumps(s), 0o600)


def cliente_gb():
    return L.GoogleBooks(chave_gb(), settings.GB_API, settings.GB_IMG)


ESTADO_GB = {"erro": "", "em": ""}
GB_PAUSA = {"ate": 0.0}  # a cota sem chave acabou: a busca pelo nome vai direto à Open Library por meia hora
GB_ENDED = "As buscas de livros no Google chegaram ao limite do dia. Amanhã voltam."
_GB_COTA_TRAVA = threading.Lock()


def _gb_cota_arq():
    return os.path.join(settings.DATA_DIR, "gb_cota.json")


def gb_cota():
    dia = settings.agora_iso()[:10]
    try:
        with open(_gb_cota_arq(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    usadas = int(d.get("usadas") or 0) if isinstance(d, dict) and d.get("dia") == dia else 0
    return tables.LIMITS.quota(usadas, segredos().get("google_books_limite"))


def _gb_contar():
    dia = settings.agora_iso()[:10]
    with _GB_COTA_TRAVA:
        c = gb_cota()
        safe_files.gravar(_gb_cota_arq(), json.dumps({"dia": dia, "usadas": c["usadas"] + 1}), 0o600)


def gb_fez(fn, *args):
    """O pedido ao Google Books, contado no dia; com a chave da casa, no limite, nem pergunta."""
    if chave_gb() and not gb_cota()["restam"]:
        raise L.ErroLivros(GB_ENDED)
    try:
        r = fn(*args)
        _gb_contar()
        ESTADO_GB.update(erro="", em=settings.agora_iso())
        return r
    except L.ErroLivros as e:
        ESTADO_GB.update(erro=str(e), em=settings.agora_iso())
        raise


def estado_gb():
    c = chave_gb()
    return dict({"chave": bool(c), "fim": ("••••" + c[-4:]) if c else "", "erro": ESTADO_GB["erro"]},
                **({"cota": gb_cota()} if c else {}))


def keep_limit(name, value):
    """O limite que a pessoa pôs no lugar do da tabela; None volta ao dela."""
    if value is not None and not google_limits.own_limit(value):
        raise ValueError(google_limits.TOO_FAR)
    safe_files.gravar(settings.SEGREDOS_ARQ, json.dumps({k: v for k, v in {**segredos(), name: value}.items() if v is not None}), 0o600)


def salvar_gb(corpo):
    """A chave do Google Books (testada antes de guardar); vazia, apaga (volta a cota sem chave). Com {"limite"}, só o limite de buscas por dia que a pessoa pôs
    (None: o da tabela)."""
    if "limite" in corpo:
        keep_limit("google_books_limite", corpo["limite"])
        return estado_gb()
    chave = " ".join(str(corpo.get("chave") or "").split())
    if not chave:
        guardar_gb("")
        ESTADO_GB.update(erro="", em="")
        return estado_gb()
    if not re.match(r"^[A-Za-z0-9_-]{20,80}$", chave):
        raise ValueError("Essa chave não parece do Google. Copie a «Chave de API» do Google Cloud, que começa com AIza.")
    L.GoogleBooks(chave, settings.GB_API, settings.GB_IMG).testar()
    guardar_gb(chave)
    ESTADO_GB.update(erro="", em=settings.agora_iso())
    GB_PAUSA["ate"] = 0.0
    return estado_gb()


LIVROS_VISTOS = {}  # o ref → o livro que a busca trouxe: sem resposta da fonte no Adicionar (a cota), vale o da busca


def vi_livros(rs):
    for r in rs:
        if len(LIVROS_VISTOS) > 500:
            LIVROS_VISTOS.clear()
        LIVROS_VISTOS[R.ref(r)] = dict(r)
    return rs


def livro_do_isbn(isbn):
    """O livro de um ISBN: a BrasilAPI (as editoras do Brasil); se ela não conhece, o Google Books; depois a Open Library."""
    i13 = L.isbn13(isbn)
    if not i13:
        raise L.ErroLivros("Esse número não é um ISBN: confira os dígitos.")
    erro = None
    try:
        r = L.BrasilAPI(settings.BRASILAPI).isbn(i13)
        if r:
            return r
    except L.ErroLivros as e:
        erro = e
    for fn in (lambda: gb_fez(cliente_gb().buscar, i13), lambda: cliente_livros().buscar(i13)):
        try:
            rs = fn()
            if rs:
                return rs[0]
        except L.ErroLivros as e:
            erro = erro or e
    if erro:
        raise erro
    raise L.ErroLivros("Nenhuma fonte conhece esse ISBN: procure pelo nome.")


def buscar_livros(q):
    """A busca dos livros: pelo ISBN (o código de barras), a BrasilAPI na frente; pelo nome, o Google Books, com os em
    português primeiro. Sem o Google Books (a cota, a internet) ou sem nada lá, a Open Library."""
    if L.isbn_de(q):
        r = livro_do_isbn(q)
        if str(r.get("capa") or "").startswith("isbn-") and not covers.capa_da_busca("ol_M", r["capa"]):
            r["capa"] = ""  # nenhuma fonte tem a capa desse ISBN: a busca mostra sem
        return vi_livros([r])
    rs = []
    if chave_gb() or time.time() >= GB_PAUSA["ate"]:
        try:
            rs = gb_fez(cliente_gb().buscar, q)
        except L.ErroLivros as e:
            if "cota" in str(e) and not chave_gb():
                GB_PAUSA["ate"] = time.time() + 1800
    return vi_livros(rs or cliente_livros().buscar(q))


def detalhes_livro(n):
    try:
        if isinstance(n, int):
            return cliente_livros().detalhes(n)
        k, _, v = n.partition(":")
        return gb_fez(cliente_gb().detalhes, v) if k == "gb" else livro_do_isbn(v)
    except L.ErroLivros:
        if n in LIVROS_VISTOS:
            return dict(LIVROS_VISTOS[n])
        raise


def imagem_livro(capa, tamanho="ol_M"):
    """A capa de um livro: a da Open Library (o número), a do Google Books (gb-<id>) ou a do ISBN (isbn-<n>: a Open Library
    e, sem ela, o Google Books)."""
    if capa.startswith("gb-"):
        return cliente_gb().imagem(capa[3:])
    dado = cliente_livros().imagem(capa, tamanho)
    return dado or (cliente_gb().imagem_isbn(capa[5:]) if capa.startswith("isbn-") else None)

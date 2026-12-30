"""Buscar nos catálogos, as listas prontas e as coleções."""
import time
from concurrent.futures import ThreadPoolExecutor
from itertools import zip_longest

from integrations import igdb as G
from integrations import book_search as L
from services import title_rules as R
from integrations import tmdb as T
from data import store
from integrations import catalogs
from services import covers
from services import titles
import settings

NO_HISTORY = "O Guardar o que foi concluído está desligado: o que já foi visto não entra na lista."


def mark_already(rs, d=None):
    """Cada resultado do TMDB ou do IGDB com ja (o id na lista) e a situação dele (None fora da lista). O que está escondido (concluído, sem guardar
    o que foi concluído) conta como fora da lista."""
    d = d or store.read()
    d = dict(d, titulos=R.visible(d))
    for r in rs:
        already = R.already_in_list(d, r) if r["tipo"] in R.KINDS else None
        r.update(ja=already["id"] if already else None, situacao=already["situacao"] if already else None)
    return rs


def search_type(kind):
    """O tipo de uma busca: o pedido, ou o único ligado em Opções › O que controlar."""
    enabled = R.enabled_kinds(store.read())
    return kind if kind in enabled else (enabled[0] if len(enabled) == 1 else "")


def enabled_only(rs):
    enabled = R.enabled_kinds(store.read())
    return [r for r in rs if r["tipo"] in enabled or (r["tipo"] == "colecao" and "filme" in enabled) or (r["tipo"] == "colecao_jogos" and "jogo" in enabled)]


def sources(kind, books=True):
    """De onde vêm uma busca e uma lista: (TMDB, IGDB, Open Library). Com um tipo, a dele; sem tipo, as dos tipos ligados
    que têm a conta posta (os livros não pedem conta; sem nenhuma, a dos filmes e das séries, que diz o que falta). As
    listas prontas não têm livros (livros=False)."""
    if kind == "livro":
        return False, False, books
    if kind == "jogo":
        return False, True, False
    if kind in ("filme", "serie"):
        return True, False, False
    lig = set(R.enabled_kinds(store.read()))
    tv = bool(lig & {"filme", "serie"})
    tm, ig, ol = tv and bool(catalogs.tmdb_key()), "jogo" in lig and bool(catalogs.igdb_account()[0]), books and "livro" in lig
    return (tm, ig, ol) if tm or ig or ol else (tv, "jogo" in lig and not tv, False)


def do_merge(calls):
    """Chama cada fonte ((o que ela traz, a função)) e junta: as coleções na frente, depois um resultado de cada fonte por vez. Uma que falha fica de
    fora se outra deu certo, e a tela diz. (resultados, tem_mais, falhas)"""
    parts, failures, error = [], [], None
    for the_what, fn in calls:
        try:
            parts.append(fn())
        except covers.ERRORS as e:
            error = error or e
            failures.append(f"{e} Faltam {the_what}.")
    if error and not parts:
        raise error
    cols = [[r for r in p[0] if r["tipo"].startswith("colecao")] for p in parts]
    other_items = [[r for r in p[0] if not r["tipo"].startswith("colecao")] for p in parts]
    one_of_each = lambda ls: [x for group in zip_longest(*ls) for x in group if x]  # noqa: E731
    return one_of_each(cols) + one_of_each(other_items), any(p[1] for p in parts), failures


def from_tmdb_txt():
    """«os filmes e as séries», ou só os que estão ligados."""
    lig = R.enabled_kinds(store.read())
    return " e ".join(n for k, n in (("filme", "os filmes"), ("serie", "as séries")) if k in lig)


def fetch(q, kind):
    return search_screen(q, kind)["resultados"]


def search_screen(q, kind):
    """A busca do Adicionar: {resultados, falhas (as frases das fontes que não responderam)}."""
    kind = search_type(kind)
    tm, ig, ol = sources(kind)
    if ol and L.isbn_of(q):  # o número do código de barras de um livro: só as fontes dos livros sabem
        tm = ig = False
    calls = []
    if tm:
        calls.append((from_tmdb_txt(), lambda: (with_collection(enabled_only(catalogs.tmdb_did(catalogs.client().fetch, q, kind))), False)))
    if ig:
        calls.append(("os jogos", lambda: (enabled_only(catalogs.igdb_did(catalogs.igdb_client().fetch, q)), False)))
    if ol:
        calls.append(("os livros", lambda: (catalogs.search_books(q), False)))
    rs, _more, failures = do_merge(calls)
    return {"resultados": mark_already(rs), "falhas": failures}


def source_details(kind, n):
    det = catalogs.book_details(n) if kind == "livro" else catalogs.igdb_did(catalogs.igdb_client().details, n) if kind == "jogo" else catalogs.tmdb_did(catalogs.client().details, kind, n)
    # os gêneros e as plataformas em português, um nome só para cada, já ao ver da fonte
    det["generos"] = R.genres_pt(det.get("generos"))
    if "plataformas" in det:
        det["plataformas"] = R.pt_platforms(det["plataformas"])
    return det


DETAILS = {}  # (tipo, número) → (quando, detalhes): os detalhes lidos valem 12 horas (a coleção de cada filme da lista)


def details(kind, n):
    v = DETAILS.get((kind, n))
    if v and time.time() - v[0] < 12 * 3600:
        return v[1]
    det = source_details(kind, n)
    if len(DETAILS) > 3000:
        DETAILS.clear()
    DETAILS[(kind, n)] = (time.time(), det)
    return det


def with_collection(rs):
    """Cada filme da lista com a coleção
    dele, pelos detalhes (8 de cada vez, guardados por 12 horas). Um filme que não deu fica sem."""
    def one(r):
        try:
            r["colecao"] = details("filme", r["tmdb"]).get("colecao")
        except T.TmdbError:
            r["colecao"] = None
    movies = [r for r in rs if r["tipo"] == "filme"]
    if movies:
        with ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(one, movies))
    return rs


def _page(page, maximum=5):
    try:
        return max(1, min(maximum, int(page)))
    except (TypeError, ValueError):
        return 1


def list_collections(page):
    """As coleções dos filmes mais populares e mais bem avaliados (o TMDB não tem uma lista de coleções), sem repetir."""
    page = _page(page)
    movies = []
    for name in ("populares", "avaliados"):
        movies += catalogs.tmdb_did(catalogs.client().item_list, name, "filme", page)[0]
    out, seen_items = [], set()
    for r in with_collection(movies):
        c = r.get("colecao")
        if c and c["id"] not in seen_items:
            seen_items.add(c["id"])
            out.append({"tmdb": c["id"], "tipo": "colecao", "nome": c["nome"], "original": "", "ano": None, "data": "", "capa": c.get("capa") or "", "sinopse": ""})
    return out, page < 5


def list_game_collections(page):
    """As coleções (as séries de jogos) dos jogos em alta e dos mais bem avaliados, sem repetir."""
    page = _page(page)
    games = []
    for name in ("alta", "avaliados"):
        try:
            games += catalogs.igdb_did(catalogs.igdb_client().item_list, name, page)[0]
        except G.ListGone as e:  # os mais bem avaliados bastam para as coleções
            settings.log("Coleções de jogos:", e)
    out, seen_items = [], set()
    for j in games:
        c = j.get("colecao")
        if c and c["id"] not in seen_items:
            seen_items.add(c["id"])
            out.append(G.as_collection(c))
    return out, page < 5


def ready_list(name, kind="", page=1):
    """Uma lista pronta: a do TMDB (filmes e séries), a do IGDB (jogos) ou as duas juntas (Tudo)."""
    if name not in T.ALL_LISTS:
        raise ValueError("Lista desconhecida.")
    kind = search_type(kind)
    lig = R.enabled_kinds(store.read())
    tm, ig, _ = sources(kind, books=False)
    if not tm and not ig:  # os livros não têm listas prontas
        return {"resultados": [], "mais": False}
    calls = []
    if name == "colecoes":
        if tm and "filme" in lig and kind != "serie":
            calls.append(("os filmes", lambda: list_collections(page)))
        if ig:
            calls.append(("os jogos", lambda: list_game_collections(page)))
        if not calls:
            return {"resultados": [], "mais": False}
    else:
        if tm:
            def from_tmdb():
                rs, more = catalogs.tmdb_did(catalogs.client().item_list, name, kind, page)
                return with_collection(enabled_only(rs)), more
            calls.append((from_tmdb_txt(), from_tmdb))
        if ig:
            calls.append(("os jogos", lambda: catalogs.igdb_did(catalogs.igdb_client().item_list, name, page)))
    rs, more, failures = do_merge(calls)
    return {"resultados": mark_already(rs), "mais": more, "falhas": failures}


def collection_of(kind, n):
    return catalogs.igdb_did(catalogs.igdb_client().collection, n) if kind == "jogo" else catalogs.tmdb_did(catalogs.client().collection, n)


def collection(n, kind="filme"):
    """Uma coleção (uma saga de filmes ou uma série de jogos) com o que já está na lista: cada item com ja (o id),
    situacao e saiu."""
    col = collection_of(kind, n)
    d, today, k = store.read(), settings.now_iso()[:10], R.source(kind)
    for f in col["itens"]:
        already = R.of_source(d, kind, f[k])
        f.update(ja=already["id"] if already else None, situacao=already["situacao"] if already else None, saiu=bool(f["data"]) and f["data"] <= today)
    return col


def add_collection(body, who_uses=""):
    """Põe tudo de uma coleção na lista (os filmes de uma saga, os jogos de uma série), como Quero ver (jogar) ou como
    Visto (Jogado). Visto: só os que já saíram, e os que já estavam na lista viram Visto; Quero ver não mexe nos que já
    estavam. {nome, tipo, novos, marcados, ja, fora}"""
    n, situation, kind = body.get("colecao"), body.get("situacao") or "quero", body.get("tipo") or "filme"
    if not isinstance(n, int) or isinstance(n, bool):
        raise ValueError("Escolha uma coleção da busca.")
    if kind not in ("filme", "jogo"):
        raise ValueError("Uma coleção é de filmes ou de jogos.")
    if situation not in ("quero", "visto"):
        raise ValueError("Numa coleção, a situação vale quero ou visto.")
    R.check_kind(store.read(), kind)
    # A categoria vale para tudo o que entra (os novos e os que já estavam)
    cat = body.get("categoria")
    cats = {c["id"]: c["nome"] for c in store.read()["categorias"][kind]}
    if cat is not None and (not isinstance(cat, str) or (cat and cat not in cats)):
        raise ValueError("Categoria desconhecida.")
    col = collection_of(kind, n)
    today, k = settings.now_iso()[:10], R.source(kind)
    with settings.LOCK:
        d = store.read()
    enter_all = [f for f in col["itens"] if situation == "quero" or (f["data"] and f["data"] <= today)]
    still_missing = [f[k] for f in enter_all if not R.of_source(d, kind, f[k])]
    if kind == "jogo":
        dets = catalogs.igdb_did(catalogs.igdb_client().several, still_missing) if still_missing else {}
        dets = [dets[i] for i in still_missing if i in dets]
    else:
        dets = [details("filme", i) for i in still_missing]
    with ThreadPoolExecutor(max_workers=6) as ex:
        cover_list = list(ex.map(lambda det: covers.download_cover(kind, det.get("capa")), dets))
    res = {"nome": col["nome"], "tipo": kind, "novos": 0, "marcados": 0, "ja": 0, "fora": len(col["itens"]) - len(enter_all)}
    with settings.LOCK:
        d = store.read()
        before = titles.copies(d)
        who = [who_uses] if who_uses and d["ajustes"]["quem"] else []
        created_list = set()
        for det, capa in reversed(list(zip(dets, cover_list))):  # o primeiro da coleção fica em cima
            t, did_create = R.create(d, det, situation, who, settings.now_iso())
            if did_create:
                covers.write_cover(t, capa)
                created_list.add(t["id"])
                res["novos"] += 1
        for f in enter_all:
            t = R.of_source(d, kind, f[k])
            if not t or t["id"] in created_list:
                continue
            if situation == "visto" and t["situacao"] != "visto":
                R.do_change(t, {"situacao": "visto"}, None, settings.now_iso())
                res["marcados"] += 1
            else:
                res["ja"] += 1
        changed = False
        if cat is not None:
            res["categoria"] = cats.get(cat, "")
            for f in enter_all:
                t = R.of_source(d, kind, f[k])
                if t and t["categoria"] != cat:
                    t["categoria"], changed = cat, True
        res["concluidos"] = titles.remove_completed(d, before)
        if res["novos"] or res["marcados"] or changed:
            store.save_titles(d)
    res["rev"] = d["rev"]
    return res

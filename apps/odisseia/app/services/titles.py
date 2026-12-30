"""Os títulos: adicionar, mudar, atualizar, apagar e desfazer."""
import contextlib
import base64
import json
import os
import re
import threading
import time
from datetime import date, datetime, timedelta

from services import title_rules as R
from services import pace as RT
from data import progress
from data import store
from integrations import catalogs
from integrations import home_assistant
from services import covers
from services import search
import settings

# ---------------------------------------------------------------- os títulos

def add(body, who_uses=""):
    kind = body.get("tipo")
    kind = kind if isinstance(kind, str) else ""  # o tipo pode vir uma lista
    n = R.ref_book(R.ref(body)) if kind == "livro" else body.get(R.source(kind))  # O livro, de qualquer fonte
    if kind not in R.KINDS or not n or (kind != "livro" and (not isinstance(n, int) or isinstance(n, bool))):
        raise ValueError("Escolha um filme, uma série, um jogo ou um livro da busca.")
    situation = body.get("situacao") or "quero"
    if not isinstance(situation, str) or situation not in R.STATUSES:
        raise ValueError("A situação vale quero ou visto.")
    R.check_kind(store.read(), kind)
    with settings.LOCK:
        d = store.read()
        already = R.of_source(d, kind, n)
        if already and already["situacao"] == "visto" and not R.store_completed(d):
            # O que foi concluído antes está guardado, escondido: pôr de novo é voltar para o Quero ver
            if situation == "visto":
                raise ValueError(search.NO_HISTORY)
            R.do_change(already, {"situacao": "quero"}, None, settings.now_iso())
            store.save_titles(d)
            return {"titulo": already, "novo": True}
    if already:
        return {"titulo": already, "novo": False}
    if situation == "visto" and not R.store_completed(d):
        raise ValueError(search.NO_HISTORY)
    det = search.details(kind, n)
    capa = covers.download_cover(kind, det.get("capa"))
    who = [who_uses] if who_uses and store.read()["ajustes"]["quem"] else []
    with settings.LOCK:
        d = store.read()
        t, new_item = R.create(d, det, situation, who, settings.now_iso())
        if new_item:
            covers.write_cover(t, capa)
            store.save_titles(d)
    return {"titulo": t, "novo": new_item}


def cover_photo(b64):
    """A foto da capa de um título escrito à mão (a tela já a diminuiu): os bytes, só JPG ou PNG."""
    try:
        datum = base64.b64decode(str(b64), validate=True)
    except ValueError:
        datum = b""
    if not (datum[:3] == b"\xff\xd8\xff" or datum[:8] == b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Não consegui abrir a foto. Escolha outra, em JPG ou PNG.")
    return datum


def write_out(body, who_uses=""):
    """O título escrito à mão (sem o
    número de uma fonte, a conferência de cada dia não o toca)."""
    photo = cover_photo(body["foto"]) if body.get("foto") else None
    with settings.LOCK:
        d = store.read()
        t, new_item = R.write_out(d, body, [who_uses] if who_uses and d["ajustes"]["quem"] else [], settings.now_iso())
        if photo:
            covers.write_cover(t, photo)
        elif body.get("sem_foto") is True:
            covers.delete_cover(t["capa"])
            t["capa"] = ""
        store.save_titles(d)
    return {"titulo": t, "novo": new_item, "rev": d["rev"]}


def refresh_titles(tid):
    """Os detalhes de novo pelo TMDB ou pelo IGDB (o próximo episódio, onde assistir, as plataformas, a capa)."""
    with settings.LOCK:
        t = R.find(store.read(), tid)
    kind, n = t["tipo"], R.ref(t)
    if not n:
        raise ValueError("Esse título não veio " + {"igdb": "do IGDB.", "ol": "de uma fonte de livros."}.get(R.source(kind), "do TMDB."))
    det = search.source_details(kind, n)
    before = t.get(covers.COVER_OF.get(kind, "capa_tmdb"))
    capa = None
    if det.get("capa") and (det["capa"] != before or not t.get("capa") or not os.path.exists(covers.cover_path(t["capa"]))):
        capa = covers.download_cover(kind, det["capa"])
    with settings.LOCK:
        d = store.read()
        t = next((x for x in d["titulos"] if x["id"] == tid), None)
        if not t:
            raise ValueError("Esse título não está mais na lista.")
        R.apply_details(t, det, settings.now_iso())
        if capa:
            covers.write_cover(t, capa)
        elif no_cover_on_disk(t):  # A fonte não tem mais a capa, ou três tentativas sem conseguir: fica o ícone do tipo
            COVER_TRIED[tid] = COVER_TRIED.get(tid, 0) + 1
            if not det.get("capa") or COVER_TRIED[tid] >= 3:
                t["capa"] = ""
        if capa or not t.get("capa"):
            COVER_TRIED.pop(tid, None)
        store.save_titles(d)
    return t


COVER_TRIED = {}  # título → quantas vezes o laço já tentou baixar de novo a capa que não está na pasta


def no_cover_on_disk(t):
    """A capa que o título diz ter e a pasta não tem (uma versão anterior traz a lista, não as capas)."""
    return bool(t.get("capa")) and not os.path.exists(covers.cover_path(t["capa"]))


def copies(d):
    """Os títulos como estão agora (pelo id), para o remove_completed; só com o Guardar o que foi concluído desligado."""
    return None if R.store_completed(d) else {t["id"]: t for t in json.loads(json.dumps(d["titulos"]))}


def covers_to_trash(they_leave, d):
    """As capas dos títulos que saíram vão para a pasta lixo (um dia): o Desfazer as traz de volta."""
    alive_items = {t["capa"] for t in d["titulos"] if t.get("capa")}
    os.makedirs(_garbage(), exist_ok=True)
    for t in they_leave:
        if t.get("capa") and t["capa"] not in alive_items and re.match(r"^t[0-9a-f]{8}\.(jpg|png)$", t["capa"]):
            with contextlib.suppress(OSError):
                os.replace(covers.cover_path(t["capa"]), os.path.join(_garbage(), t["capa"]))
                os.utime(os.path.join(_garbage(), t["capa"]))


def trash_cover(name):
    """A capa que o Apagar ou o Começar do zero guardou por um dia volta para a pasta. Devolve se voltou."""
    try:
        os.replace(os.path.join(_garbage(), name), covers.cover_path(name))
        return True
    except OSError:
        return False


def remove_completed(d, before):
    """Com o Guardar o que foi concluído desligado, o que acabou de ser concluído (visto agora, e não antes) sai da lista, como no Apagar: a
    capa vai para o lixo. antes: o copias de antes da mudança (None: nada sai). Devolve os títulos como estavam antes de concluir, para o
    Desfazer (o que entrou já concluído não volta)."""
    if before is None or R.store_completed(d):
        return []
    they_leave = [t for t in d["titulos"] if t["situacao"] == "visto" and (before.get(t["id"]) or {}).get("situacao") != "visto"]
    if not they_leave:
        return []
    ids = {t["id"] for t in they_leave}
    d["titulos"] = [t for t in d["titulos"] if t["id"] not in ids]
    covers_to_trash(they_leave, d)
    return [before[t["id"]] for t in they_leave if t["id"] in before]


def change_several(body):
    """O Alterar do Selecionar: {itens: [{id, campos: {categoria?, quem?, situacao?, visto_em?}, antes?}]} → {titulos, rev, concluidos, antes}.
    Antes: o andamento de cada um que mudou de situação ou de data, que o Desfazer manda de volta no item."""
    with settings.LOCK:
        d = store.read()
        before, was = copies(d), {t["id"]: progress_of(t) for t in d["titulos"]}
        ts = R.batch(d, body.get("itens"), {p["id"] for p in home_assistant.people_list()}, settings.now_iso())
        for t, it in zip(ts, body["itens"]):
            if "antes" in it:
                undo_progress(t, it["antes"])
        outside = remove_completed(d, before)
        store.save_titles(d)
    they_stay = {t["id"] for t in d["titulos"]}
    return {"titulos": [t for t in ts if t["id"] in they_stay], "rev": d["rev"], "concluidos": outside,
            "antes": {t["id"]: was[t["id"]] for t in ts if t["id"] in they_stay and was[t["id"]] != progress_of(t)}}


GARBAGE_DAYS = 1  # As capas do Apagar do Selecionar ficam um dia (o Desfazer as traz de volta)


def _garbage():
    return os.path.join(settings.COVERS, "lixo")


def delete_many(body):
    """O Apagar do Selecionar: {ids} → {apagados (os títulos inteiros, para o Desfazer), rev}. As capas vão para a
    pasta lixo das capas (o Desfazer as traz de volta); as de mais de um dia saem de vez."""
    ids = body.get("ids")
    if not isinstance(ids, list) or not ids or len(ids) > R.MAX_TITLES:
        raise ValueError("Mande os títulos para apagar.")
    os.makedirs(_garbage(), exist_ok=True)
    limit = time.time() - GARBAGE_DAYS * 86400
    for n in os.listdir(_garbage()):
        p = os.path.join(_garbage(), n)
        with contextlib.suppress(OSError):
            if os.path.getmtime(p) < limit:
                os.remove(p)
    with settings.LOCK:
        d = store.read()
        which_ones = set(map(str, ids))
        outside = [t for t in d["titulos"] if t["id"] in which_ones]
        if len(outside) != len(which_ones):
            raise ValueError("Um dos títulos não está mais na lista.")
        d["titulos"] = [t for t in d["titulos"] if t["id"] not in which_ones]
        covers_to_trash(outside, d)
        store.save_titles(d)
    return {"apagados": outside, "rev": d["rev"]}


def restore_titles(body):
    """O Desfazer do Apagar do Selecionar: {titulos} voltam à lista (com as capas da pasta lixo) → {titulos, rev}."""
    item_list = body.get("titulos")
    if not isinstance(item_list, list) or not item_list or len(item_list) > R.MAX_TITLES:
        raise ValueError("Mande os títulos para trazer de volta.")
    with settings.LOCK:
        d = store.read()
        has = {t["id"] for t in d["titulos"]}
        # o título que já voltou por outro caminho (adicionado de novo, com outro id, pelo mesmo número do TMDB, do IGDB ou da Open Library)
        # não entra duas vezes
        of_source = {(t["tipo"], R.ref(t)) for t in d["titulos"] if R.ref(t)}
        come_back = []
        for t in (R.clean_title(x) for x in item_list):
            k = (t["tipo"], R.ref(t)) if t else None
            if t and t["id"] not in has and k not in of_source:
                come_back.append(t)
                has.add(t["id"])
                if k[1]:
                    of_source.add(k)
        if len(d["titulos"]) + len(come_back) > R.MAX_TITLES:
            raise ValueError("A lista está cheia.")
        for t in come_back:
            if t.get("capa") and not trash_cover(t["capa"]):
                t["capa"] = ""  # sem a capa guardada: a do TMDB volta no laço
        d["titulos"] = come_back + d["titulos"]
        store.save_titles(d)
    return {"titulos": come_back, "rev": d["rev"]}


def change_title(body):
    action, tid = body.get("acao"), str(body.get("id") or "")
    if action == "lote":
        return change_several(body)
    if action == "apagar_varios":
        return delete_many(body)
    if action == "restaurar":
        return restore_titles(body)
    with settings.LOCK:
        d = store.read()
        t = next((x for x in d["titulos"] if x["id"] == tid), None)
        if not t:
            raise ValueError("Esse título não está mais na lista.")
        before, was = copies(d), progress_of(t)
        if action == "mudar":
            R.do_change(t, body.get("campos"), {p["id"] for p in home_assistant.people_list()} | set(t["quem"]), settings.now_iso(), d["categorias"][t["tipo"]])
        elif action == "proximo":
            # A tela diz qual episódio o botão mostrava: o segundo toque de um toque duplo não anda mais um
            person = body.get("pessoa") if isinstance(body.get("pessoa"), str) else None  # De quem, com o Cada um no seu
            if isinstance(body.get("ep"), list) and body["ep"] != list(R.following(R.sight(t, person)) or ()):
                return {"titulo": t, "rev": d["rev"], "concluidos": [], "antes": None}
            R.next_ep(t, settings.now_iso(), person)
        elif action == "desfazer":  # A situação, o episódio, a página e a data como estavam
            undo_progress(t, body.get("antes"))
        elif action == "apagar":
            d["titulos"] = [x for x in d["titulos"] if x["id"] != tid]
            covers.delete_cover(t.get("capa"))
        else:
            raise ValueError("Ação desconhecida.")
        outside = remove_completed(d, before)  # Concluído sem guardar o que foi concluído: sai da lista
        store.save_titles(d)
    changed = action in ("mudar", "proximo") and was != progress_of(t)
    return {"titulo": None if action == "apagar" or outside else t, "rev": d["rev"], "concluidos": outside, "antes": was if changed and not outside else None,
            **({"ritmo": RT.measure(progress.progress_read(), date.fromisoformat(settings.now_iso()[:10]))} if changed else {})}


# Onde a casa está num título: o que o Desfazer da Situação e do «Vi o episódio» põe de volta
PROGRESS = ("situacao", "visto_em", "temp", "ep", "cada", "pagina", "paginas_mes", "jogando", "acompanhando", "terminar")


def progress_of(t):
    return json.loads(json.dumps({k: t[k] for k in PROGRESS if k in t}))


def undo_progress(t, back):
    before = {k: v for k, v in t.items() if k != "cada"}  # O que não tinha o Cada um no seu volta sem ele
    new_item = R.clean_title(dict(before, **{k: back[k] for k in PROGRESS if k in back})) if isinstance(back, dict) else None
    if not new_item:
        raise ValueError("Mande o que desfazer.")
    progress.progress_undo(new_item, t)
    t.pop("cada", None)
    t.update(new_item, atualizado=settings.now_iso())


def needs_refresh(t, now):
    """No laço: as séries que a casa vê ou quer ver e os filmes e os jogos que ainda vão sair, de dia em dia (o próximo
    episódio, a data); o resto, de semana em semana."""
    if not R.ref(t):
        return False
    if no_cover_on_disk(t):
        return True
    try:
        age = now - datetime.fromisoformat(t.get(covers.IN_OF.get(t["tipo"], "tmdb_em")) or "2000-01-01T00:00:00")
    except ValueError:
        return True
    # O filme que a casa quer e que ainda vai estrear (ou sem a data) também
    if t["tipo"] == "serie" and t["situacao"] == "quero" or t["tipo"] in ("jogo", "filme") and t["situacao"] == "quero" and (t.get("data") or "9") > now.date().isoformat():
        return age > timedelta(hours=20)
    return age > timedelta(days=30 if t["tipo"] == "livro" else 7)  # um livro quase não muda: de mês em mês


def missing_age(t):
    """O título de antes da idade indicada: entra na volta, depois dos que já iam ser atualizados."""
    return t["tipo"] in ("filme", "serie") and bool(R.ref(t)) and t.get("idade") is None


def time_left(t, now):
    """O jogo de antes do tempo para terminar entra na volta do mesmo jeito; o que o IGDB não respondeu, no dia seguinte."""
    return t["tipo"] == "jogo" and bool(R.ref(t)) and t.get("tempo") is None and str(t.get("igdb_em") or "")[:10] < now.date().isoformat()


def missing_trailer(t):
    """O título de antes do trailer entra na volta do mesmo jeito; quem respondeu sem trailer fica com "" e não volta."""
    return t["tipo"] != "livro" and bool(R.ref(t)) and t.get("trailer") is None and str(t.get(covers.IN_OF.get(t["tipo"], "tmdb_em")) or "")[:10] < settings.now_iso()[:10]


def one_lap(now=None):
    """Uma passada do laço: até 30 títulos com os detalhes velhos. Uma fonte sem a conta (ou sem internet) para ali."""
    now = now or datetime.now()
    has = {"tmdb": bool(catalogs.tmdb_key()), "igdb": bool(catalogs.igdb_account()[0]), "ol": True}
    has_stopped = set()
    # Só os títulos à vista (os tipos ligados e, sem guardar o que foi concluído, os não concluídos): um tipo desligado não pede nada ao TMDB, ao
    # IGDB ou à Open Library
    ts = [(t, needs_refresh(t, now)) for t in R.visible(store.read()) if has[R.source(t["tipo"])]]
    queue = [(t["id"], R.source(t["tipo"])) for t in [t for t, stale in ts if stale] + [t for t, stale in ts if not stale and (missing_age(t) or time_left(t, now) or missing_trailer(t))]][:30]
    for tid, f in queue:
        if f in has_stopped:
            continue
        try:
            refresh_titles(tid)
        except (ValueError, *covers.ERRORS) as e:
            settings.log("Atualizar", tid, e)
            if isinstance(e, catalogs.L.BooksLimit) or any(p in str(e) for p in ("chave", "internet", "Client", "acesso", "esperar")):
                has_stopped.add(f)
        except Exception as e:  # noqa: BLE001 (a revisão: um título com um erro inesperado não para os outros da volta)
            settings.log("Atualizar", tid, f"{type(e).__name__}: {e}")
        time.sleep(0.5)


def loop():
    time.sleep(60)
    while True:
        pause = 30 * 60
        try:
            one_lap()
            if COVERS_NOW["ate"] > time.time() and any(map(no_cover_on_disk, R.visible(store.read()))):
                pause = 60  # Depois de restaurar uma versão, volta logo enquanto faltarem capas
        except Exception as e:  # noqa: BLE001 (o laço nunca para)
            settings.log("Laço:", e)
        wait(pause)


WAKES = threading.Event()
COVERS_NOW = {"ate": 0.0}


def wait(sec):
    """A espera entre duas voltas do laço, ou até alguém pedir a volta já."""
    WAKES.wait(sec)
    WAKES.clear()


def fetch_covers():
    """O laço busca já as capas que faltam (até uma hora de voltas seguidas)."""
    COVERS_NOW["ate"] = time.time() + 3600
    WAKES.set()

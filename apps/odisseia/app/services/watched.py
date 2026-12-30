"""Importar o que já vi: o histórico dos streamings."""
import base64
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from ai import ai_odisseia as IA
from ai import requests_odisseia as requests
from services import history_columns
from services import watch_history as AS
from services import title_rules as R
from integrations import tmdb as T
from data import progress
from data import store
from integrations import catalogs
from integrations import home_assistant
from services import covers
from services import search
from services import titles
import settings
from shared import safe_files
import contextlib

# ---------------------------------------------------------------- Importar o que já vi (o histórico dos streamings)
IMPORTED_FILE = os.path.join(settings.DATA_DIR, "importou.json")  # o que o Desfazer da última importação precisa
SEARCH = {"p": None}  # a procura de agora (uma por vez, só na memória)
SEARCH_LOCK = threading.Lock()
SEARCH_VALID = 24 * 3600  # sem ninguém olhar, um dia


def imported():
    try:
        with open(IMPORTED_FILE, encoding="utf-8") as f:
            r = json.load(f)
        return r if isinstance(r, dict) and all(isinstance(r.get(k), t) for k, t in (("novos", list), ("mudados", list), ("dias", dict))) else None
    except (OSError, ValueError):
        return None


def forget_import():
    """A lista virou outra (o Importar, o Restaurar, o Começar do zero): o Desfazer de antes não serve mais."""
    with contextlib.suppress(OSError):
        os.remove(IMPORTED_FILE)


def query():
    p = SEARCH["p"]
    if p and p.state != "gravando" and time.time() - p.has_touched > SEARCH_VALID:
        p.stop()
        p = SEARCH["p"] = None
    return p


def watched_screen():
    """O que o cartão e a janela mostram: a procura de agora e a última importação (para o Desfazer)."""
    p, r = query(), imported()
    return {"procura": p.summary() if p else None, "ultima": {k: r.get(k) for k in ("id", "em", "fonte", "quem")} | {"novos": len(r["novos"]), "mudados": len(r["mudados"])} if r else None}


def watched(body):
    action = body.get("acao")
    if action == "ler":
        return watched_read(body)
    if action == "desfazer":
        return watched_undo(body)
    p = query()
    if not p or body.get("id") != p.id:
        raise ValueError("Essa importação não está mais aberta. Escolha o arquivo de novo.")
    if action == "parar":
        p.stop()
    elif action == "continuar":
        p.start()
    elif action == "cancelar":
        with SEARCH_LOCK:
            if p.state == "gravando":
                raise ValueError("Já estou guardando. Dá para desfazer no fim.")
            p.stop()
            SEARCH["p"] = None
    elif action == "gravar":
        watched_write(p, body.get("escolhas"), body.get("certos") is not False)
    else:
        raise ValueError("Ação desconhecida.")
    return watched_screen()


def pergunta_das_colunas(e, is_enabled):
    """A pergunta de uma planilha que ninguém reconheceu: {nomes, linhas, escolha, ia}. escolha: o que a IA sugeriu, para a pessoa conferir; vazia sem ela."""
    names, rows = history_columns.sample(e)
    choice = {}
    if is_enabled:
        try:
            choice = history_columns.suggest(names, rows, lambda instr: IA.extract_json(requests.ai_call("historico", instr)))
        except (IA.AiError, ValueError) as error:  # sem a IA, a pessoa escolhe
            settings.log("Histórico: a IA não ajudou com as colunas:", error)
    return {"nomes": names, "linhas": rows, "escolha": choice, "ia": bool(choice)}


def watched_read(body):
    """O arquivo (ou o texto colado) → a procura começa, {pergunta} quando o dia e o mês se confundem ou {colunas} quando ninguém reconheceu as da planilha."""
    d = store.read()
    kinds = [k for k in R.enabled_kinds(d) if k in ("filme", "serie")]
    source, who = body.get("fonte"), body.get("quem") or []
    if source not in AS.SOURCES:
        raise ValueError("Escolha de onde vem o histórico.")
    if not kinds or not R.store_completed(d):
        raise ValueError(search.NO_HISTORY if kinds else "Ligue Filmes ou Séries em Opções › O que controlar.")
    if not catalogs.tmdb_key():
        raise ValueError("Falta a chave do TMDB. Cole a chave em Mais › Configurações › Integrações.")
    if not isinstance(who, list) or any(p not in [x["id"] for x in home_assistant.people_list()] for p in who):
        raise ValueError("Escolha as pessoas da casa.")
    who = list(dict.fromkeys(who)) if d["ajustes"]["quem"] else []
    if isinstance(body.get("texto"), str):
        datum = body["texto"].encode("utf-8")
    else:
        try:
            datum = base64.b64decode(str(body.get("arquivo") or ""), validate=True)
        except ValueError as e:
            raise ValueError("Não consegui ler o arquivo.") from e
    if len(datum) > AS.MAX_FILE:
        raise ValueError("O arquivo é grande demais. Mande só a planilha do histórico.")
    try:
        r = AS.read(datum, body.get("ordem"), R.day_of(settings.now_iso()), body.get("colunas"))
    except history_columns.Unknown as e:
        return {"colunas": pergunta_das_colunas(e, d["ajustes"]["ia"])}
    if "pergunta" in r:
        return r
    new_one = AS.Search(r["itens"], source, who, kinds, AS.index(d), lambda *a: catalogs.tmdb_did(catalogs.client().search_for, *a), lambda *a: catalogs.tmdb_did(catalogs.client().season, *a), search.details)
    if not new_one.items:
        raise ValueError("Neste arquivo só há " + ("séries" if kinds == ["filme"] else "filmes") + ", e o tipo está desligado em Opções › O que controlar.")
    with SEARCH_LOCK:
        p = query()
        if p and p.state in ("procurando", "gravando"):
            raise ValueError("Já há um histórico sendo lido. Espere terminar ou cancele.")
        SEARCH["p"] = new_one
    new_one.start()
    return watched_screen()


def watched_write(p, choices, correct):
    """Grava o que a pessoa conferiu, no fundo: os detalhes que faltam (três pedidos por vez) e, no fim, a lista de uma vez só."""
    xs = p.chosen(choices if isinstance(choices, dict) else {}, correct)
    if not xs:
        raise ValueError("Marque pelo menos um título.")
    with SEARCH_LOCK:
        if p.state not in ("pronto", "parado"):
            raise ValueError("Espere a procura terminar ou toque em Parar.")
        p.before, p.state, p.error, p.written, p.write_n = p.state, "gravando", "", 0, len(xs)
    threading.Thread(target=write_search, args=(p, xs), daemon=True).start()


def write_search(p, xs):
    try:
        has = AS.index(store.read())

        def one(x):
            try:
                return p.prepare(*x, has)
            except T.NotFound:  # saiu do TMDB
                return None
            finally:
                p.written += 1
        with ThreadPoolExecutor(max_workers=3) as ex:
            ready_items = [x for x in ex.map(one, xs) if x]
        with settings.LOCK:
            d = store.read()
            reg = AS.by(d, ready_items, p.who, settings.now_iso())
            if not reg["novos"] and not reg["mudados"]:
                raise ValueError("Nada para importar: estes títulos já estão na lista ou saíram do TMDB.")
            store.store_version("antes de trazer o que ja vi")
            store.save_titles(d, advanced=False)
            progress.progress_add(reg["dias"], 1)
            safe_files.write(IMPORTED_FILE, json.dumps(dict(reg, id=p.id, em=settings.now_iso(), fonte=p.source, quem=p.who), ensure_ascii=False), 0o600)
        SEARCH["p"] = None
    except Exception as e:  # noqa: BLE001 (a tela diz o que houve, e nada foi gravado)
        if not isinstance(e, (ValueError, *covers.ERRORS)):
            settings.log("Importar o que já vi:", type(e).__name__, e)
        p.error = str(e) if isinstance(e, (ValueError, *covers.ERRORS)) else "Não consegui guardar. Tente de novo."
        p.state = p.before
        return
    bring_covers(reg["novos"])


def bring_covers(ids, of_each=40):
    """As capas do que entrou, três por vez; de 40 em 40, a tela se atualiza. A que faltar fica para o laço das capas."""
    for i in range(0, len(ids), of_each):
        which_ones = set(ids[i:i + of_each])
        ts = [(t["id"], t["tipo"], t["capa_tmdb"]) for t in store.read()["titulos"] if t["id"] in which_ones and titles.no_cover_on_disk(t)]
        with ThreadPoolExecutor(max_workers=3) as ex:
            cover_list = dict(zip([t[0] for t in ts], ex.map(lambda t: covers.download_cover(t[1], t[2]), ts)))
        with settings.LOCK:
            d = store.read()
            for t in d["titulos"]:
                covers.write_cover(t, cover_list.get(t["id"]))
            if any(cover_list.values()):
                store.save_titles(d)


def watched_undo(body):
    with settings.LOCK:
        r = imported()
        if not r or body.get("id") != r.get("id"):
            raise ValueError("Essa importação já foi desfeita.")
        d = store.read()
        store.store_version("antes de desfazer o que ja vi")
        they_leave, came_back_list, stayed_list = AS.remove(d, r)
        titles.covers_to_trash(they_leave, d)
        store.save_titles(d, advanced=False)
        progress.progress_add(r["dias"], -1)
        forget_import()
    return dict(watched_screen(), sairam=len(they_leave), voltaram=came_back_list, ficaram=stayed_list)

"""Os trabalhos que demoram (a IA pesquisando na internet): um fio à parte para um item ou para vários em fila, e a tela pergunta o andamento
pelo id (web_pages.WEB_JOBS)."""
import secrets
import threading
import time

from ai import usage
from integrations import web_pages
import settings


def _create(kind: str, msg: str, extra: dict) -> str:
    jid = secrets.token_hex(8)
    web_pages.WEB_JOBS[jid] = {"stage": "busy", "msg": msg, "results": [], "at": time.time(), "kind": kind, **extra}
    return jid


def start(kind: str, msg: str, make, failed: str, **extra) -> dict:
    """Um item. fazer(job) devolve o que o trabalho pronto leva ({parecer: …}); falhou: a frase do erro que ninguém previu."""
    web_pages.web_jobs_cleanup()
    with web_pages.WEB_LOCK:
        jid = _create(kind, msg, extra)
    threading.Thread(target=_one, args=(jid, make, failed), daemon=True).start()
    return {"id": jid}


def _one(jid: str, make, failed: str):
    job = web_pages.WEB_JOBS[jid]
    try:
        is_ready = make(job)
        if not job.get("cancelled"):
            job.update(stage="done", msg="", **(is_ready or {}))
    except settings.ApiError as e:
        job.update(stage="error", msg=e.msg)
    except Exception:  # noqa: BLE001
        settings.log.exception(job["kind"])
        job.update(stage="error", msg=failed)


def stop(wants) -> None:
    """Para os trabalhos que combinam (wants(job)) e os esquece: o que ainda acharem não é gravado."""
    for jid, job in web_pages.web_jobs():
        if wants(job):
            job.update(cancelled=True, cleared=True)
            web_pages.WEB_JOBS.pop(jid, None)


def walking(kind: str) -> dict | None:
    """O lote deste tipo que já está andando: a tela acompanha o mesmo."""
    with web_pages.WEB_LOCK:
        jid = web_pages.running_batch(kind)
    return {"id": jid} if jid else None


def chosen(requests, all_items, has, que="os itens", one="um item"):
    """Os de todos que a pessoa marcou: pedidos é a lista de ids da tela; tem(x, ids) diz se x está nela."""
    if not isinstance(requests, list) or not all(isinstance(x, str) for x in requests):
        raise settings.ApiError(400, f"Mande {que} numa lista.")
    ids = set(requests)
    out = [x for x in all_items if has(x, ids)]
    if not out:
        raise settings.ApiError(400, f"Escolha pelo menos {one}.")
    return out


def batch(kind: str, items: list, maximum: int, make, verb_word: str, done: str, failed: str, alive, has_stopped=None, **extra) -> dict:
    """Vários em fila. alive(x): o item de x agora, ou None (apagado ou mudado de lado no meio: fica de fora). fazer(x, item) guarda já: o que
    chega depois do Parar também fica, porque a IA já foi usada. parou(e): o erro que se repetiria em todos, e o lote para.
    verbo: «Avaliando»; feito: «avaliado»."""
    if len(items) > maximum:
        raise settings.ApiError(400, f"Até {maximum} de uma vez.")
    web_pages.web_jobs_cleanup()
    with web_pages.WEB_LOCK:  # confere e cria na mesma trava: dois toques juntos não começam dois lotes
        if web_pages.running_batch(kind):
            return {"id": web_pages.running_batch(kind)}
        jid = _create(kind, "Começando…", {**extra, "progress": {"feitos": 0, "total": len(items), "atual": ""}})
    threading.Thread(target=_several, args=(jid, items, make, verb_word, done, failed, alive, has_stopped or usage.ai_stopped), daemon=True).start()
    return {"id": jid}


def _several(jid: str, items: list, make, verb_word: str, done: str, failed: str, alive, has_stopped):
    job, total, account = web_pages.WEB_JOBS[jid], len(items), {"feitos": 0, "erros": 0}

    def summary():
        return {done + "s": account["feitos"], "erros": account["erros"], "total": total}
    try:
        for n, x in enumerate(items):
            if job.get("cancelled"):
                break
            it = alive(x)
            if not it:
                continue
            job["progress"] = {"feitos": n, "total": total, "atual": it["name"]}
            job["msg"] = f"{verb_word} {n + 1} de {total}: {it['name']}"
            try:
                make(x, it)
            except settings.ApiError as e:
                if has_stopped(e):
                    raise
                account["erros"] += 1
                continue
            account["feitos"] += 1
        job.update(stage="done", msg="", summary=summary(), progress={"feitos": total, "total": total, "atual": ""})
    except settings.ApiError as e:
        before = f"{account['feitos']} {done if account['feitos'] == 1 else done + 's'} antes de parar. " if account["feitos"] else ""
        job.update(stage="error", msg=before + e.msg, summary=summary())
    except Exception:  # noqa: BLE001
        settings.log.exception(job["kind"])
        job.update(stage="error", msg=failed, summary=summary())

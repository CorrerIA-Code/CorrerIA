"""Os trabalhos que demoram (a IA pesquisando na internet): um fio à parte para um item ou para vários em fila, e a tela pergunta o andamento
pelo id (web_pages.WEB_JOBS)."""
import secrets
import threading
import time

from ai import usage
from integrations import web_pages
import settings


def _criar(kind: str, msg: str, extra: dict) -> str:
    jid = secrets.token_hex(8)
    web_pages.WEB_JOBS[jid] = {"stage": "busy", "msg": msg, "results": [], "at": time.time(), "kind": kind, **extra}
    return jid


def comecar(kind: str, msg: str, fazer, falhou: str, **extra) -> dict:
    """Um item. fazer(job) devolve o que o trabalho pronto leva ({parecer: …}); falhou: a frase do erro que ninguém previu."""
    web_pages.web_jobs_cleanup()
    with web_pages.WEB_LOCK:
        jid = _criar(kind, msg, extra)
    threading.Thread(target=_um, args=(jid, fazer, falhou), daemon=True).start()
    return {"id": jid}


def _um(jid: str, fazer, falhou: str):
    job = web_pages.WEB_JOBS[jid]
    try:
        pronto = fazer(job)
        if not job.get("cancelled"):
            job.update(stage="done", msg="", **(pronto or {}))
    except settings.ApiError as e:
        job.update(stage="error", msg=e.msg)
    except Exception:  # noqa: BLE001
        settings.log.exception(job["kind"])
        job.update(stage="error", msg=falhou)


def andando(kind: str) -> dict | None:
    """O lote deste tipo que já está andando: a tela acompanha o mesmo."""
    with web_pages.WEB_LOCK:
        jid = web_pages.lote_andando(kind)
    return {"id": jid} if jid else None


def escolhidos(pedidos, todos, tem, que="os itens", um="um item"):
    """Os de todos que a pessoa marcou: pedidos é a lista de ids da tela; tem(x, ids) diz se x está nela."""
    if not isinstance(pedidos, list) or not all(isinstance(x, str) for x in pedidos):
        raise settings.ApiError(400, f"Mande {que} numa lista.")
    ids = set(pedidos)
    out = [x for x in todos if tem(x, ids)]
    if not out:
        raise settings.ApiError(400, f"Escolha pelo menos {um}.")
    return out


def lote(kind: str, itens: list, maximo: int, fazer, verbo: str, feito: str, falhou: str, vivo, parou=None, **extra) -> dict:
    """Vários em fila. vivo(x): o item de x agora, ou None (apagado ou mudado de lado no meio: fica de fora). fazer(x, item) guarda já: o que
    chega depois do Parar também fica, porque a IA já foi usada. parou(e): o erro que se repetiria em todos, e o lote para.
    verbo: «Avaliando»; feito: «avaliado»."""
    if len(itens) > maximo:
        raise settings.ApiError(400, f"Até {maximo} de uma vez.")
    web_pages.web_jobs_cleanup()
    with web_pages.WEB_LOCK:  # confere e cria na mesma trava: dois toques juntos não começam dois lotes
        if web_pages.lote_andando(kind):
            return {"id": web_pages.lote_andando(kind)}
        jid = _criar(kind, "Começando…", {**extra, "progress": {"feitos": 0, "total": len(itens), "atual": ""}})
    threading.Thread(target=_varios, args=(jid, itens, fazer, verbo, feito, falhou, vivo, parou or usage.ia_parou), daemon=True).start()
    return {"id": jid}


def _varios(jid: str, itens: list, fazer, verbo: str, feito: str, falhou: str, vivo, parou):
    job, total, conta = web_pages.WEB_JOBS[jid], len(itens), {"feitos": 0, "erros": 0}

    def resumo():
        return {feito + "s": conta["feitos"], "erros": conta["erros"], "total": total}
    try:
        for n, x in enumerate(itens):
            if job.get("cancelled"):
                break
            it = vivo(x)
            if not it:
                continue
            job["progress"] = {"feitos": n, "total": total, "atual": it["name"]}
            job["msg"] = f"{verbo} {n + 1} de {total}: {it['name']}"
            try:
                fazer(x, it)
            except settings.ApiError as e:
                if parou(e):
                    raise
                conta["erros"] += 1
                continue
            conta["feitos"] += 1
        job.update(stage="done", msg="", summary=resumo(), progress={"feitos": total, "total": total, "atual": ""})
    except settings.ApiError as e:
        antes = f"{conta['feitos']} {feito if conta['feitos'] == 1 else feito + 's'} antes de parar. " if conta["feitos"] else ""
        job.update(stage="error", msg=antes + e.msg, summary=resumo())
    except Exception:  # noqa: BLE001
        settings.log.exception(job["kind"])
        job.update(stage="error", msg=falhou, summary=resumo())

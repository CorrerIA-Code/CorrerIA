"""Rotas: o manual, o recall e as peças."""
from datetime import datetime

from ai import web_search
from ai import web_photos
from data import clean, store
from helpers import dates
from integrations import notify
from services import manual_recall, recall_alerts
import settings


def r_pecas_procurar(h, iid, query):
    """POST /api/items/<id>/pecas/procurar {de_novo}: o que a pesquisa achou; nada é gravado no item."""
    body = h.read_body()
    h.send_json(manual_recall.buscar_pecas(manual_recall.item_de_pecas(iid), de_novo=body.get("de_novo") is True))


def r_pecas_guardar(h, iid, query):
    h.send_json(manual_recall.peca_guardar(iid, h.read_body(), h.user()))


def r_pecas_tirar(h, iid, pid, query):
    h.send_json(manual_recall.peca_tirar(iid, pid, h.user()))


def r_manual_get(h, query):
    """A resposta guardada do item (sem buscar): {em, r, fonte, cache} ou {r: None}."""
    it = manual_recall.busca_item((query.get("item") or [""])[0])
    k = web_search.chave_de(it.get("brand"), it.get("model"))
    with manual_recall.BUSCA_LOCK:
        e = web_search.do_cache(manual_recall.busca_estado(), k, datetime.now()) if k and manual_recall.busca_modo() != "desligado" else None
    # Com uma parte apagada pelo Limpar, a ficha busca de novo (a busca traz as duas)
    h.send_json({**e, "cache": True} if e and not e.get("limpo") else {"r": None})


def r_manual_post(h, query):
    body = h.read_body()
    h.send_json(manual_recall.buscar_manual(manual_recall.busca_item(body.get("item")), de_novo=body.get("de_novo") is True))


def r_manual_guardar(h, query):
    """«Guardar o link do manual»: só um link que a busca deste item trouxe; url vazia tira."""
    body = h.read_body()
    it = manual_recall.busca_item(body.get("item"))
    url = str(body.get("url") or "").strip()
    manual = None
    if url:
        k = web_search.chave_de(it.get("brand"), it.get("model"))
        with manual_recall.BUSCA_LOCK:
            e = (manual_recall.busca_estado().get("cache") or {}).get(k) if k else None
        if not isinstance(e, dict) or url not in web_search.links(e.get("r") or {}):
            raise settings.ApiError(400, "Este link não veio da busca deste item. Busque de novo.")
        manual = clean.clean_manual({"url": url, "titulo": body.get("titulo"), "em": dates.now_iso()})
    with store.STORE.lock:
        cur = store.STORE.item(it["id"])
        if manual:
            cur["manual"] = manual
        else:
            cur.pop("manual", None)
        cur["updatedAt"] = dates.now_iso()
        if h.user():
            cur["updatedBy"] = h.user()
        store.STORE.save()
        h.send_json({"item": cur, "rev": store.STORE.data["rev"]})


def r_busca_get(h, query):
    h.send_json(manual_recall.busca_info())


def r_manual_todos(h, query):
    h.send_json(manual_recall.manual_overview())


def r_manual_lote(h, query):
    h.send_json(manual_recall.manual_lote_start(h.read_body()), 202)


def r_manual_status(h, jid, query):
    job = web_photos.web_job(jid)
    h.send_json({"stage": job["stage"], "msg": job["msg"], "progress": job.get("progress"), "summary": job.get("summary")})


def r_manual_del(h, query):
    # ?so=manual ou ?so=recall, o Limpar de cada aba (sem, os dois)
    so = (query.get("so") or [""])[0]
    h.send_json(manual_recall.manual_limpar(so if so in web_search.PARTES else "") if (query.get("todos") or [""])[0] == "1"
                else manual_recall.manual_apagar((query.get("item") or [""])[0]))


def r_recall_notify_test(h, query):
    """Testar no meu celular, embaixo do Avisar no celular da conferência de recall."""
    h.send_json({"ok": True, "sent": recall_alerts.send_recall_notice("Geladeira de exemplo", "o fabricante troca uma peça de graça.", who=notify.pessoa_da_tela(h)["id"], test=True)})

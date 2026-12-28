"""Os gráficos, os indicadores e o ano da casa."""
import json
import logging
import os
import threading
import time

from services import ano
from ai import busca
from services import graficos
from data import files, store
from helpers import dates
from integrations import gerencia
from services import attachments as services_attachments, enabled, manual_recall, news, warranty
import settings

# ---- (; «Gostei de todas as sugestões, faça
# todas»): as contas dos gráficos que levam a uma ação (graficos.py), do que está ligado aqui: o PDF do relatório, a
# ferramenta indicadores do CorrerIA e o log de cada mês (/data/indicadores.json, 36 meses; gravado no máximo uma vez por
# hora, numa thread: nunca segura um pedido).
INDICADORES_ARQ = os.path.join(settings.DATA_DIR, "indicadores.json")
_indicadores_em = [0.0]


def graficos_ctx(hoje=None) -> dict:
    """{acaba, garantias, valiosos, gostos, deprec, consumo, recalls}: cada um None quando a chave dele está desligada ou não há o que mostrar
    (consumo, os consumíveis comprados este mês, só para o indicadores; Valiosos, os itens da casa de R$ 1 mil ou mais sem foto)."""
    hoje = hoje or news.news_today()
    with store.STORE.lock:
        cons_on, itens, bens = enabled.consumiveis_enabled(), enabled.itens_enabled(), enabled.bens_enabled()
        gar_on = warranty.garantia_enabled() and (itens or bens)
        _rooms, pat = enabled.visible_data(consumiveis=False)
        pat = json.loads(json.dumps(pat))
        room = store.STORE.consumiveis_room() if cons_on else None
        todos = [i for i in store.STORE.data.get("items") or [] if room and i.get("room") == room["id"]]
        todos = json.loads(json.dumps(todos))
        cats = {c["id"]: c["name"] for c in store.STORE.cons_cats()} if cons_on else {}
        amados, odiados = (store.STORE.amados(), store.STORE.odiados()) if cons_on else ([], [])
        bens_room = next((r for r in store.STORE.data.get("rooms") or [] if r.get("kind") == "bens"), None) if bens else None
        anx = services_attachments.anexos_enabled()
        salas = {r["id"]: r.get("name") or "" for r in store.STORE.data.get("rooms") or []}
        fora = {r["id"] for r in store.STORE.data.get("rooms") or [] if r.get("kind") in ("bens", "consumiveis")}
    taxas = gerencia.gerencia_taxas() if enabled.deprec_enabled() else None
    return {
        "acaba": graficos.acaba([i for i in todos if not i.get("archived")], hoje, dates.fim_de, dates.pela_validade) if cons_on else None,
        "garantias": graficos.garantias(pat, hoje, lambda it: warranty.warranty_days(it, hoje),
                                        lambda it: (it.get("anexos") or [None])[0] if anx else None, warranty.garantia_ate) if gar_on else None,
        "valiosos": graficos.valiosos([i for i in pat if i.get("room") not in fora],
                                      lambda it: enabled.item_hoje(it, taxas, hoje) if taxas else float(it.get("value") or 0),
                                      lambda it: salas.get(it.get("room"), "")) if itens else None,
        "gostos": graficos.gostos(todos, amados, odiados, cats) if cons_on else None,
        "deprec": graficos.depreciacao([i for i in pat if bens_room and i.get("room") == bens_room["id"]], hoje=hoje, valor_hoje=enabled.valor_hoje,
                                       taxa_de=lambda it: taxas.get(it.get("cat") or "outros", 10)) if taxas and bens_room else None,
        "consumo": graficos.consumo([i for i in todos if not i.get("archived")], hoje) if cons_on else None,
        "recalls": busca.recalls([i for i in pat if i.get("model")], manual_recall.busca_estado()) if manual_recall.recall_ligado() else None,  # A conferência sozinha
    }


def indicadores(com_graficos=False) -> dict:
    """A ferramenta indicadores do CorrerIA: {app, em, itens, mensal[, graficos]}."""
    hoje = news.news_today()
    return graficos.indicadores(graficos_ctx(hoje), hoje, files.read_json_ok(INDICADORES_ARQ, {}), com_graficos)


def ano_da_casa(qual: int, dinheiro: bool = False) -> dict:
    """O resumo de um ano, para O ano da casa do CorrerIA: do que aparece no app agora. Os vendidos contam com os
    Itens ou os Bens ligados."""
    with store.STORE.lock:
        comodos, itens = enabled.visible_data(arquivados=True)
        vendidos = store.STORE.sold() if enabled.itens_enabled() or enabled.bens_enabled() else []
        return ano.da_casa(comodos, itens, vendidos, qual, news.news_today(), dinheiro)


def indicadores_registrar() -> None:
    """Os números de hoje no log do mês (o último do mês fica)."""
    if store.STORE.ruim:
        return
    try:
        hoje = news.news_today()
        log = files.read_json_ok(INDICADORES_ARQ, {})
        log = log if isinstance(log, dict) else {}
        if graficos.registrar(log, graficos_ctx(hoje), hoje):
            files.write_json_atomic(INDICADORES_ARQ, log)
    except Exception:  # noqa: BLE001 — o log nunca derruba nada
        logging.getLogger("inventario").exception("indicadores")


def indicadores_talvez() -> None:
    """No /api/data: no máximo uma vez por hora, numa thread."""
    agora = time.monotonic()
    if _indicadores_em[0] and agora - _indicadores_em[0] < 3600:
        return
    _indicadores_em[0] = agora
    threading.Thread(target=indicadores_registrar, daemon=True).start()

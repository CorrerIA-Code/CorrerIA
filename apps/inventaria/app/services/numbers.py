"""Os gráficos, os indicadores e o ano da casa."""
import json
import logging
import os
import threading
import time

from services import year_inventaria as year
from ai import web_search
from services import charts_inventaria as charts
from data import files, store
from helpers import dates
from integrations import gerencia
from services import attachments as services_attachments, enabled, manual_recall, news, warranty
from services.number_options import number
import settings

# ----: as contas dos gráficos que levam a uma ação (graficos.py), do que está ligado aqui: o PDF do relatório, a ferramenta indicadores do
# CorrerIA e o log de cada mês (/data/indicadores.json, todos os meses; gravado no máximo uma vez por hora, numa thread: nunca segura um pedido).
INDICATORS_FILE = os.path.join(settings.DATA_DIR, "indicadores.json")
_indicators_at = [0.0]


def charts_ctx(today=None) -> dict:
    """{acaba, garantias, valiosos, gostos, deprec, consumo, recalls}: cada um None quando a chave dele está desligada ou não há o que mostrar
    (consumo, os consumíveis comprados este mês, só para o indicadores; Valiosos, os itens da casa de R$ 1 mil ou mais sem foto)."""
    today = today or news.news_today()
    with store.STORE.lock:
        cons_on, items, assets = enabled.consumables_enabled(), enabled.items_enabled(), enabled.assets_enabled()
        war_on = warranty.warranty_enabled() and (items or assets)
        _rooms, pat = enabled.visible_data(consumables=False)
        pat = json.loads(json.dumps(pat))
        room = store.STORE.consumables_room() if cons_on else None
        all_items = [i for i in store.STORE.data.get("items") or [] if room and i.get("room") == room["id"]]
        all_items = json.loads(json.dumps(all_items))
        cats = {c["id"]: c["name"] for c in store.STORE.cons_cats()} if cons_on else {}
        loved, disliked = (store.STORE.loved(), store.STORE.disliked()) if cons_on else ([], [])
        assets_room = next((r for r in store.STORE.data.get("rooms") or [] if r.get("kind") == "bens"), None) if assets else None
        atch = services_attachments.attachments_enabled()
        living_rooms = {r["id"]: r.get("name") or "" for r in store.STORE.data.get("rooms") or []}
        outside = {r["id"] for r in store.STORE.data.get("rooms") or [] if r.get("kind") in ("bens", "consumiveis")}
    rates = gerencia.gerencia_rates() if enabled.deprec_enabled() else None
    return {
        "acaba": charts.runs_out([i for i in all_items if not i.get("archived")], today, dates.end_of, dates.by_expiry) if cons_on else None,
        "garantias": charts.warranties(pat, today, lambda it: warranty.warranty_days(it, today),
                                        lambda it: (it.get("anexos") or [None])[0] if atch else None, warranty.warranty_until, number("garantia_grafico")) if war_on else None,
        "valiosos": charts.valuables([i for i in pat if i.get("room") not in outside],
                                      lambda it: enabled.item_today(it, rates, today) if rates else float(it.get("value") or 0),
                                      lambda it: living_rooms.get(it.get("room"), ""), number("valioso_reais")) if items else None,
        "gostos": charts.tastes(all_items, loved, disliked, cats) if cons_on else None,
        "deprec": charts.depreciation([i for i in pat if assets_room and i.get("room") == assets_room["id"]], today=today, today_value=enabled.today_value,
                                       rate_of=lambda it: rates.get(it.get("cat") or "outros", 10)) if rates and assets_room else None,
        "consumo": charts.consumption([i for i in all_items if not i.get("archived")], today) if cons_on else None,
        "recalls": web_search.recalls([i for i in pat if i.get("model")], manual_recall.search_state()) if manual_recall.recall_enabled() else None,  # A conferência sozinha
    }


def indicators(with_charts=False) -> dict:
    """A ferramenta indicadores do CorrerIA: {app, em, itens, mensal[, graficos]}."""
    today = news.news_today()
    return charts.indicators(charts_ctx(today), today, files.read_json_ok(INDICATORS_FILE, {}), with_charts)


def home_year(which: int, money: bool = False) -> dict:
    """O resumo de um ano, para O ano da casa do CorrerIA: do que aparece no app agora. Os vendidos contam com os
    Itens ou os Bens ligados."""
    with store.STORE.lock:
        rooms, items = enabled.visible_data(archived=True)
        sold_items = store.STORE.sold() if enabled.items_enabled() or enabled.assets_enabled() else []
        return year.of_home(rooms, items, sold_items, which, news.news_today(), money)


def record_indicators() -> None:
    """Os números de hoje no log do mês (o último do mês fica)."""
    if store.STORE.bad:
        return
    try:
        today = news.news_today()
        log = files.read_json_ok(INDICATORS_FILE, {})
        log = log if isinstance(log, dict) else {}
        if charts.record(log, charts_ctx(today), today):
            files.write_json_atomic(INDICATORS_FILE, log)
    except Exception:  # noqa: BLE001 — o log nunca derruba nada
        logging.getLogger("inventaria").exception("indicadores")


def maybe_indicators() -> None:
    """No /api/data: no máximo uma vez por hora, numa thread."""
    now = time.monotonic()
    if _indicators_at[0] and now - _indicators_at[0] < 3600:
        return
    _indicators_at[0] = now
    threading.Thread(target=record_indicators, daemon=True).start()

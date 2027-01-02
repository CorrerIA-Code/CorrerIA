"""Onde costuma sair mais barato: a loja que mais vezes teve o menor preço do dia, nos últimos três meses. A irmã da tela é o
web/helpers/usual-store.js: mudou uma, mude a outra (o tests/test_usual_store.py compara as duas)."""
from collections import Counter
from datetime import datetime, timedelta

from data import config, files as data_files
from helpers import dates, text_economia as text

USUAL_DAYS, USUAL_MINIMUM, USUAL_LIST_MINIMUM = 90, 4, 10


def kept_days():
    """{nome sem acento: {dia: [preço, loja]}} do histórico de preços."""
    from services import price_history  # noqa: PLC0415 (o histórico pergunta ao cheapest, que pergunta aqui)
    hist = data_files.read_json(price_history.DAY_PRICES, {}) or {}
    return {k: h.get("dias") or {} for k, h in hist.items() if isinstance(h, dict)} if isinstance(hist, dict) else {}


def _winners(days):
    since = (datetime.strptime(dates.today_br(), "%Y-%m-%d") - timedelta(days=USUAL_DAYS)).strftime("%Y-%m-%d")
    return [str(v[1]) for d, v in (days or {}).items() if d >= since and isinstance(v, list) and len(v) > 1 and v[1]]


def usual_of(days):
    """{"loja", "vezes", "de"}: a loja com mais da metade dos dias; None sem uma assim ou com poucos dias guardados."""
    won = Counter(_winners(days))
    total = sum(won.values())
    store, times = won.most_common(1)[0] if won else ("", 0)
    return {"loja": store, "vezes": times, "de": total} if total >= USUAL_MINIMUM and times * 2 > total else None


def usual_of_list(cfg, hist):
    """A mesma conta na lista inteira: a loja que mais ganhou, sem empate."""
    won = Counter(s for i in cfg.get("lista") or [] if config.name_of_item(i) for s in _winners(hist.get(text.norm(config.name_of_item(i)))))
    total, top = sum(won.values()), won.most_common(2)
    if total < USUAL_LIST_MINIMUM or len(top) > 1 and top[0][1] == top[1][1]:
        return None
    return {"loja": top[0][0], "vezes": top[0][1], "de": total}


def usual_txt(usual):
    return f'Nos últimos três meses, costuma sair mais barato no {usual["loja"]}: em {usual["vezes"]} de {usual["de"]} vezes.'


def usual_list_txt(usual):
    return f'Nos últimos três meses, a loja que mais vezes teve o menor preço dos itens da lista foi {usual["loja"]}: {usual["vezes"]} de {usual["de"]}.'

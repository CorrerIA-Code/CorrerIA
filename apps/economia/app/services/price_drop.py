"""O aviso do que baixou de preço."""
import os
from datetime import datetime, timedelta

from services import phone_notices
from data import config, documents, files as data_files
from helpers import dates, money, text_economia as text
from services import cheapest, notices, options, price_history, restock, shopping_list
import settings

# O item da lista que baixou de preço. No fim de uma busca que deu certo, uma mensagem só com os itens para comprar que estão a % das Opções ou
# mais abaixo da média do histórico (com DROPPED_DAYS dias ou mais de preço), a maior diferença primeiro. O que já foi dito fica no
# baixou.json, {produto sem acento: {preco, visto, voltou?}}: o mesmo preço (ou um maior) não avisa de novo, também depois de reiniciar. O
# que subiu e baixou outra vez avisa quando faz DROPPED_AGAIN dias que não se via o preço baixo: a loja que não respondeu numa busca não
# faz o aviso repetir.
DROPPED = os.path.join(settings.DATA, "baixou.json")
DROPPED_DAYS, DROPPED_AGAIN = 3, 7
DROPPED_NOTICE = ("economia-precos", "Preços que baixaram", "/agora")  # o grupo, o canal e a tela que o toque abre


def below_average(cfg, of=None):
    """([{produto, loja, preco, pct}] dos itens para comprar abaixo da média, a maior diferença primeiro; {os nomes, sem acento, dos que têm
    preço e não estão}). Sem o que já foi comprado. Só com os preços da última busca: o da loja que não respondeu é antigo, e não baixou. O Parecido é
    outro produto, e também não. O preço é o de uma unidade, no tamanho de sempre, como no histórico."""
    hist, missing, today = data_files.read_json(price_history.DAY_PRICES, {}) or {}, restock.names_to_buy(cfg), dates.today_br()
    lows, normal, least = [], set(), options.drop_pct(cfg)
    book = cheapest.house_prices(cfg, of)
    for i in book.cfg.get("lista") or []:
        prod = config.name_of_item(i)
        k, mb = text.norm(prod), next(iter(cheapest.seen_now(book.ranked(prod, usual=True))), None) if prod else None
        if not mb or mb.get("parecido"):
            continue
        r = price_history._prices_summary(hist[k]) if isinstance(hist, dict) and isinstance(hist.get(k), dict) else None
        if not r or k not in missing or isinstance(i, dict) and today in (i.get("compras") or []):
            continue
        pct = round((r[3] - mb["preco"]) / r[3] * 100)
        if len(r[0]) >= DROPPED_DAYS and pct >= least:
            lows.append({"produto": prod, "loja": mb["loja"], "preco": mb["preco"], "pct": pct})
        else:
            normal.add(k)
    return sorted(lows, key=lambda x: (-x["pct"], text.norm(x["produto"]))), normal


def price_drop_row(x):
    return f"{x['produto']}: {money.br_price(x['preco'])} em {x['loja']}, {x['pct']}% abaixo da média"


def notify_what_dropped():
    """Depois da busca: o aviso dos itens que baixaram de preço e que não foram ditos. Devolve os que entraram nele."""
    cfg = config.load_config()
    if cfg.get("baixou_aviso") is not True:
        return []
    lows, normal = below_average(cfg)
    in_list, today = {text.norm(n) for n in shopping_list.list_names(cfg)}, dates.today_br()
    before = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=DROPPED_AGAIN)).date().isoformat()
    already = data_files.read_json(DROPPED, {}) or {}
    already = {k: x for k, x in already.items() if k in in_list and isinstance(x, dict) and money.number(x.get("preco"))} if isinstance(already, dict) else {}
    for k in normal & set(already):
        already[k]["voltou"] = True
    new_ones = []
    for x in lows:
        y = already.get(text.norm(x["produto"]))
        if not y or x["preco"] < y["preco"] - 0.004 or (y.get("voltou") and str(y.get("visto") or "") <= before):
            new_ones.append(x)
        else:
            already[text.norm(x["produto"])] = {"preco": y["preco"], "visto": today}
    group, channel, full_path = DROPPED_NOTICE
    if new_ones and notices.notify(cfg, "baixou", phone_notices.dropped_text([price_drop_row(x) for x in new_ones]), group, channel, full_path):
        already.update({text.norm(x["produto"]): {"preco": x["preco"], "visto": today} for x in new_ones})
    else:
        new_ones = []  # o aviso que não foi fica para a próxima busca
    if already or documents.DATABASE.exists("baixou"):
        data_files.write_json(DROPPED, already)
    return new_ones

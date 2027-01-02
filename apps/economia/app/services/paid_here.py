"""O último preço que a casa pagou em cada loja vale como o preço dela, na loja que a busca não trouxe: o mercadinho sem site. A irmã da tela é o
web/helpers/last-paid.js: mudou uma, mude a outra (o tests/test_paid_here.py compara as duas)."""
from datetime import datetime, timedelta

from data import files as data_files
from helpers import dates, money, text_economia as text
from services import spending

COUNTS_DAYS, SHOWN_DAYS = 30, 365  # até quando entra na conta do mais barato, e até quando fica à vista com a data
OLD = "pago_antes"  # o a_parte do preço pago há mais de um mês
MISSING = "faltou"  # o a_parte da loja em que o item faltou hoje


def _since(days):
    return (datetime.strptime(dates.today_br(), "%Y-%m-%d") - timedelta(days=days)).strftime("%Y-%m-%d")


def last_by_store(rows):
    """[{dia, preco, loja}] do item, o último de cada loja, do mais novo ao mais velho; os de mais de um ano saem."""
    last = {}
    for row in rows if isinstance(rows, list) else []:
        store = str(row[2] if isinstance(row, list) and len(row) > 2 else "")
        if store and dates.data_ok(row[0]) and row[0] >= _since(SHOWN_DAYS) and money.number(row[1]) and row[0] >= last.get(text.norm(store), {"dia": ""})["dia"]:
            last[text.norm(store)] = {"dia": row[0], "preco": row[1], "loja": store}
    return sorted(last.values(), key=lambda p: (p["dia"], text.norm(p["loja"])), reverse=True)


def all_paid():
    kept = data_files.read_json(spending.PAID_ALL, {}) or {}
    return kept if isinstance(kept, dict) else {}


def paid_rows(rows, item):
    """Os de um item: fora a compra em que a embalagem foi outra, que o preço não é o do tamanho de sempre."""
    taken = (item.get("levou") or {}) if isinstance(item, dict) else {}
    return [p for p in last_by_store(rows) if not (taken.get(p["dia"]) or {}).get("x")]


def shelf_rows(item):
    """[{rede, dia, preco, oferta}]: o que alguém viu na prateleira e corrigiu no Comprar agora, ou a oferta que pôs na lista. Vale mais que o preço do
    site, pelos mesmos 30 dias ou até o dia da oferta."""
    kept = item.get("prateleira") if isinstance(item, dict) else None
    return [{"rede": r, "dia": p["em"], "preco": p["preco"], "oferta": p.get("oferta") is True} for r, p in (kept if isinstance(kept, dict) else {}).items()
            if isinstance(p, dict) and dates.data_ok(p.get("em")) and not is_paid_old(p["em"]) and str(p.get("ate") or dates.today_br()) >= dates.today_br() and money.number(p.get("preco"))]


def is_missing_today(item, network):
    """O Não tinha: hoje esta loja não tem o item, e ele vai para a próxima."""
    kept = item.get("faltou") if isinstance(item, dict) else None
    return isinstance(kept, dict) and kept.get(network) == dates.today_br()


def is_paid_old(day):
    return day < _since(COUNTS_DAYS)


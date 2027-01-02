"""O Quanto tenho hoje do Roteiro: primeiro o que acabou ou acaba antes, a embalagem comum no lugar da grande, e o que ainda dura fica para depois, até
caber. A mesma conta do web/screens/route-money.js."""
from datetime import date

from data import config
from helpers import dates, text_economia as text
from services import running_out, shopping_account


def days_left(cfg, today=None):
    """{nome sem acento: em quantos dias acaba}, do que se sabe."""
    today, out = today or dates.today_br(), {}
    for item in cfg.get("lista") or []:
        end = running_out.item_end(cfg, item) if isinstance(item, dict) else None
        if end:
            out[text.norm(config.name_of_item(item))] = (date.fromisoformat(end["quando"]) - date.fromisoformat(today)).days
    return out


def can_wait(lines, left):
    """Os nomes, o que mais pode esperar primeiro: o que dura mais, depois o que não se sabe (o mais caro antes) e, no fim, o que já acabou."""
    def order(line):
        name = text.norm(line["item"]["produto"])
        days = left.get(name)
        weight = 1 if days is None else 2 if days > 0 else 0
        return -weight, -days if weight == 2 else 0, -round(line["valor"], 2), name
    return [text.norm(x["item"]["produto"]) for x in sorted(lines, key=order)]


def _big_packs(book, lines):
    """Os que a pessoa escolheu numa embalagem maior que a de sempre, quando a comum custa menos."""
    chosen = {text.norm(config.name_of_item(i)): i for i in book.cfg.get("lista") or [] if isinstance(i, dict) and isinstance(i.get("escolha"), dict)}
    names = []
    for line in lines:
        name = text.norm(line["item"]["produto"])
        item = chosen.get(name)
        choice = item["escolha"] if item else {}
        if choice.get("sim") or not (choice.get("q") or 0) > (choice.get("q_base") or 10 ** 9):
            continue
        rows = shopping_account.take(book, {k: v for k, v in item.items() if k != "escolha"})["rows"]
        if rows and rows[0]["total"] < line["valor"] - 0.004:
            names.append(name)
    return names


def plan(book, money, **trip):
    """(o Roteiro que cabe, [os que ficam para depois], [os que vão na embalagem comum])."""
    now = shopping_account.itinerary(book, **trip)
    if not now or now["total"] <= money:
        return now, [], []
    common, out = _big_packs(book, now["linhas"]), []
    now = shopping_account.itinerary(book, common=common, **trip) if common else now
    line = can_wait(now["linhas"], days_left(book.cfg))
    while line and now and now["total"] > money:
        out.append(line.pop(0))
        now = shopping_account.itinerary(book, out=tuple(out), common=common, **trip)
    for name in reversed(list(out)):  # o que saiu antes e ainda cabe no que sobrou volta
        without = tuple(x for x in out if x != name)
        again = shopping_account.itinerary(book, out=without, common=common, **trip)
        if again and again["total"] <= money:
            out, now = list(without), again
    return now, out, common

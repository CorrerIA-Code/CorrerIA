"""A lista no papel, para riscar: uma folha de letra grande, com um quadradinho em cada item, por loja, em duas colunas."""
from data import config
from helpers import money, text_economia as text
from matching import aisles
from services import cheapest, item_fields, item_wait, shopping_account
from shared import pdf

MARGIN, GAP, TOP, BOTTOM = 36, 22, 84, 40
LETTER, SMALL, BOX = 15, 10.5, 12
INK, MUTED, LINE = (0.1, 0.1, 0.12), (0.4, 0.4, 0.44), (0.55, 0.55, 0.6)


def groups(cfg, of, ready=""):
    """[(a loja, quanto dá, [(o item, o recado, quanto custa)])] do que falta comprar, na ordem dos corredores: as paradas do Roteiro, o pedido online, a feira e o que está sem
    preço. ready: só desta lista pronta."""
    book = cheapest.Prices(cfg, of)
    plan = shopping_account.itinerary(book, lists=(ready,) if ready else ())
    notes = {text.norm(config.name_of_item(i)): i for i in cfg.get("lista") or [] if isinstance(i, dict)}

    def line(name, count, price=None):
        item = notes.get(text.norm(name)) or {}
        much = f'{item["quanto"]} de ' if item.get("quanto") else f"{count:g} × " if count > 1 else ""
        return much + name, str(item.get("recado") or ""), price

    out, usual = [], plan["costuma"] if plan else {}
    for network in dict.fromkeys([*(plan["lojas"] if plan else []), *usual, *(x["loja"]["rede"] for x in (plan["linhas"] if plan else []))]):
        here = aisles.in_order([x for x in plan["linhas"] if x["loja"]["rede"] == network], lambda x: x["item"]["produto"], cfg, network)
        shown = book.info[network]["nome"] + (" (online)" if here and here[0]["loja"]["online"] else "")
        out.append((shown, sum(x["valor"] for x in here) - (plan["cupons"].get(network) or {"vale": 0})["vale"], [line(x["item"]["produto"], x["item"]["n"], x["valor"]) for x in here]
                    + [line(t["produto"], t["n"]) for t, _ in usual.get(network) or []]))
    placed = [t["produto"] for rows in usual.values() for t, _ in rows]
    unpriced = plan["fora"] + [t for t in plan["sem_preco"] if t["produto"] not in placed] if plan else shopping_account.takes(book, True, (ready,) if ready else ())
    if unpriced:
        out.append(("Sem preço", 0, [line(t["produto"], t["n"]) for t in aisles.in_order(unpriced, lambda t: t["produto"], cfg)]))
    waits = item_wait.all_waiting(cfg)
    fair = [i for n, i in notes.items() if i.get("setor") == item_fields.FAIR and not waits.get(n) and shopping_account._times_in(i, (ready,) if ready else ())]
    return [*out, *([("Feira", 0, [line(i["produto"], config.item_qty(i)) for i in fair])] if fair else [])]


def _blocks(found, width):
    """Cada linha da folha: (o que é, o texto em linhas, o recado em linhas, o valor)."""
    for store, total, items in found:
        yield "loja", pdf.break_text(store, width - 80, LETTER, True), [], money.br_price(total) if total else ""
        for name, note, price in items:
            yield "item", pdf.break_text(name, width - BOX - 10 - (62 if price else 0), LETTER), pdf.break_text(note, width - BOX - 10, SMALL) if note else [], money.br_price(price) if price else ""


def _height(kind, rows, notes):
    return (26 if kind == "loja" else 9) + 18 * len(rows) + 13 * len(notes)


def sheet(found, title, when):
    """O PDF. found: o que o groups devolve."""
    doc = pdf.Document(title, author="EconomIA")
    width, end = (doc.page_width - 2 * MARGIN - GAP) / 2, doc.page_height - BOTTOM
    doc.text(MARGIN, 48, title, 22, True, INK, tag="H1")
    with doc.tag("P"):
        doc.text(MARGIN, 66, when, SMALL, False, MUTED)
    column, y = 0, TOP
    for kind, rows, notes, price in _blocks(found, width):
        if y + _height(kind, rows, notes) + (30 if kind == "loja" else 0) > end:  # o nome da loja não fica sozinho no fim da coluna
            column, y = column + 1, TOP
            if column > 1:
                doc.add_new_page()
                column, y = 0, 48
        y = _draw(doc, MARGIN + column * (width + GAP), y, width, (kind, rows, notes, price))
    return doc.bytes()


def _draw(doc, x, y, width, block):
    kind, rows, notes, price = block
    y += 26 if kind == "loja" else 9
    left = x if kind == "loja" else x + BOX + 10
    with doc.tag("H2" if kind == "loja" else "P"):
        for at, row in enumerate(rows):
            doc.text(left, y + 9 + 18 * at, row, LETTER, kind == "loja", INK)
        if price:
            doc.text(x + width, y + 9, price, SMALL, False, MUTED, "direita")
        for at, row in enumerate(notes):
            doc.text(left, y + 5 + 18 * len(rows) + 13 * at, row, SMALL, False, MUTED)
    if kind == "item":
        with doc.artifact():
            doc.rectangle(x, y - 2, BOX, BOX, border=LINE, esp=1.1, radius=2)
    else:
        with doc.artifact():
            doc.row(x, y + 14 + 18 * (len(rows) - 1), x + width, y + 14 + 18 * (len(rows) - 1), LINE, 0.8)
    return y + 18 * len(rows) + 13 * len(notes)

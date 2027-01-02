"""As compras do período no Relatório: as linhas da tela e a tabela do PDF."""
from helpers import dates
from shared import pdf

LINE, NAMES = 9, 8


def trip_rows(trips):
    """[{dia, loja, total, itens: [nome]}], só das compras de que se sabe o que veio ou quanto custou."""
    return [{"dia": t["dia"], "loja": t["loja"], "total": t["total"], "itens": [i["produto"] for i in t["itens"]]} for t in trips]


def _row(doc, sheet, frame, trip, y, money):
    left, right, end, text_color, muted = frame
    names = pdf.break_text(", ".join(trip["itens"]), (right - left) * 0.78, NAMES) if trip["itens"] else []
    if y + 15 + 11 * len(names) > end:
        y = sheet()
    y += 15
    doc.begin("TR")
    doc.text(left + 4, y, " · ".join(x for x in (dates.br_date(trip["dia"]), trip["loja"]) if x), LINE, True, text_color)
    doc.text(right - 4, y, money(trip["total"]) if trip["total"] else "sem preço", LINE, False, text_color, "direita")
    for line in names:
        y += 11
        doc.text(left + 4, y, line, NAMES, False, muted)
    doc.end()
    return y


def draw_trips(doc, sheet, frame, trips, y, money):
    """A tabela, uma linha por compra, com o que veio embaixo. Devolve onde acabou."""
    doc.begin("Table")
    for trip in trips:
        y = _row(doc, sheet, frame, trip, y, money)
    doc.end()
    return y

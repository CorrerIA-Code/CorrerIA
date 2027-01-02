"""O desenho de um PDF medido peça por peça, para os testes: nada fora da folha, nenhum texto em cima de outro, e cada coisa no lugar dela."""
import contextlib
import itertools
import types
import unittest
from unittest import mock

from reports import common
from shared import pdf, pdf_parts
from services import chart_output


def drawn(make):
    """As peças que make() desenha, na ordem: cada uma com page, kind (text, rect, row, polygon, icon, figure), part ("top" o cartão do alto, "foot" o pé, "" o resto), a
    caixa x, y, r, b (o y contado do alto) e o que ela tem (text, size, bold, color, border, background, inside: as peças de um gráfico)."""
    out, state = [], {"part": "", "inside": None, "sheet": None}

    def piece(doc, kind, corners, **more):
        xs, ys = [p[0] for p in corners], [p[1] for p in corners]
        p = types.SimpleNamespace(page=doc.current, kind=kind, part=state["part"], x=min(xs), y=min(ys), r=max(xs), b=max(ys), **{"text": "", "size": 0, "bold": False, "color": None, **more})
        (out if state["inside"] is None else state["inside"]).append(p)
        return p

    @contextlib.contextmanager
    def holding(**change):
        before = dict(state)
        state.update(change)
        try:
            yield
        finally:
            state.update(before)

    class Watched(pdf.Document):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            state["sheet"] = (self.page_width, self.page_height)

        def text(self, x, y, s, size=10, bold=False, color=(0, 0, 0), align="esquerda", space=0, tag=None):
            w = pdf.width(str(s), size, bold) + space * max(0, len(str(s)) - 1)
            left = x - w if align == "direita" else x - w / 2 if align == "centro" else x
            if s:
                piece(self, "text", [(left, y - size * 0.72), (left + w, y + size * 0.2)], text=str(s), size=size, bold=bold, color=color, base=y, align=align)
            super().text(x, y, s, size, bold, color, align, space, tag)

        def rectangle(self, x, y, w, h, border=None, background=None, esp=0.6, radius=0):
            piece(self, "rect", [(x, y), (x + w, y + h)], w=w, h=h, border=border, color=background, radius=radius)
            super().rectangle(x, y, w, h, border, background, esp, radius)

        def row(self, x1, y1, x2, y2, color=(0, 0, 0), esp=0.5):
            piece(self, "row", [(x1, y1), (x2, y2)], color=color, esp=esp, points=[(x1, y1), (x2, y2)])
            super().row(x1, y1, x2, y2, color, esp)

        def polygon(self, point_list, background=(0, 0, 0)):
            piece(self, "polygon", point_list, color=background, points=list(point_list))
            super().polygon(point_list, background)

        def board_icon(self, x, y, side, svg, color, background):
            piece(self, "icon", [(x, y), (x + side, y + side)], color=background)
            with holding(inside=[]):
                super().board_icon(x, y, side, svg, color, background)

    def parted(name, original):
        def call(*a, **k):
            with holding(part=name):
                return original(*a, **k)
        return call

    def app_icon(doc, x, y, size, color, original=common._pdf_icon):
        inside = []
        piece(doc, "icon", [(x, y), (x + size, y + size)], color=color, text="o ícone do app", inside=inside)
        with holding(inside=inside):
            original(doc, x, y, size, color)

    def figure(doc, g, x0, y0, app_color, label, scale=1.0, original=chart_output.no_pdf):
        inside = []
        piece(doc, "figure", [(x0, y0), (x0 + g["w"] * scale, y0 + g["h"] * scale)], text=label, inside=inside)
        with holding(inside=inside):
            original(doc, g, x0, y0, app_color, label, scale)
    with (mock.patch.object(pdf, "Document", Watched), mock.patch.object(pdf_parts, "foot", parted("foot", pdf_parts.foot)),
          mock.patch.object(pdf_parts, "top_edge", parted("top", pdf_parts.top_edge)), mock.patch.object(chart_output, "no_pdf", figure), mock.patch.object(common, "_pdf_icon", app_icon)):
        make()
    for p in out:
        p.sheet = state["sheet"]
    return out


def touches(a, b, slack=0.0):
    return a.page == b.page and a.x < b.r - slack and b.x < a.r - slack and a.y < b.b - slack and b.y < a.b - slack


def fits(p, box, slack=0.6):
    return p.page == box.page and p.x >= box.x - slack and p.r <= box.r + slack and p.y >= box.y - slack and p.b <= box.b + slack


def at(p):
    return f"página {p.page + 1}, {p.kind} «{p.text}» ({p.x:.1f}, {p.y:.1f}, {p.r:.1f}, {p.b:.1f})"


class Measured(unittest.TestCase):
    SIDE, FOOT = 36, 47  # a margem dos lados, e o pé: a linha dele fica a 46 pontos do fim da folha

    def measure(self, everything):
        """O corpo da folha: dentro das margens e acima do pé, sem nada em cima de um texto, e cada texto de um cartão inteiro nele. Devolve o corpo."""
        body = [p for p in everything if p.part == ""]
        width, height = everything[0].sheet
        for p in everything:
            if p.part != "foot":
                self.assertTrue(p.x >= self.SIDE - 0.6 and p.r <= width - self.SIDE + 0.6 and p.y >= 31 and p.b <= height - self.FOOT, "fora da folha: " + at(p))
        for p in (p for p in everything if p.part == "foot" and (p.kind == "row" or p.text.startswith("página "))):  # a linha vai de margem a margem, e o número da página acaba nela
            self.assertEqual((p.kind == "text" or round(p.x, 2) == self.SIDE, round(p.r - width + self.SIDE, 2)), (True, 0), at(p))
        cards = [p for p in everything if p.kind == "rect" and p.border and p.h > 20]
        for page in {p.page for p in everything}:
            here = [p for p in everything if p.page == page]
            texts, solid = [p for p in here if p.kind == "text"], [p for p in here if p.part != "foot" and (p.kind in ("icon", "figure", "row") or p.kind == "rect" and not p.border and p.h <= 8)]
            for a, b in itertools.combinations(texts, 2):
                if touches(a, b, 0.3):
                    self.fail(f"um em cima do outro: {at(a)} e {at(b)}")
            for p in texts:
                for s in solid:
                    if touches(p, s, 0.3) or s.kind == "row" and s.y == s.b and p.page == s.page and p.y < s.y < p.b and p.x < s.r and s.x < p.r:
                        self.fail(f"em cima do texto: {at(p)} e {at(s)}")
            for a, b in itertools.combinations([p for p in solid if p.kind in ("icon", "figure")], 2):
                self.assertFalse(touches(a, b, 0.3), f"um em cima do outro: {at(a)} e {at(b)}")
            for a, b in itertools.combinations([c for c in cards if c.page == page], 2):
                self.assertFalse(touches(a, b), f"dois cartões juntos: {at(a)} e {at(b)}")
            for c in cards:
                for p in here:
                    if p is not c and touches(p, c):
                        self.assertTrue(fits(p, c), f"fora do cartão: {at(p)} em {at(c)}")
        for f in (p for p in body if p.kind == "figure"):
            for p in f.inside:
                if p.color != (1, 1, 1):  # o papel atrás de um número
                    self.assertTrue(fits(p, f, 2), f"fora do gráfico {f.text}: {at(p)}")
        for page in {p.page for p in everything} - {0}:
            name = min((p for p in body if p.page == page), key=lambda p: p.y)
            self.assertEqual((name.text, round(name.x, 2)), ("Relatório · GerencIA", self.SIDE), "no alto de cada página, o nome do relatório")
            self.assertGreaterEqual(min(p.y for p in body if p.page == page and p is not name) - name.b, 8)
        return body

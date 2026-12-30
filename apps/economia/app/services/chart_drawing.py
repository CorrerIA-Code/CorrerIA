"""Os gráficos do EconomIA para quem vê e para quem ouve: as formas (charts_economia.py) em SVG, na página, e no PDF, com o nome e os números no
texto que o leitor de tela lê."""
import math

from shared import chart_svg, pdf

FIXED_COLORS = {"l0": "#3B8FD9", "l1": "#E8892B", "l2": "#8E6FD8", "outras": "#9AA5B1", "etanol": "#E8892B"}
# as cores do tema na página (as variáveis do CSS do app) e no papel (sempre claro)
SVG_COLOR = {"a": "var(--accent)", "traco": "var(--accent-text)", "ruim": "var(--deal)", "bom": "var(--accent)", "mut": "var(--muted)",
           "linha": "var(--line)", "txt": "var(--ink)"}
HALO = 'stroke="var(--surface)" stroke-width="4" paint-order="stroke"'
PDF_COLOR = {"ruim": "#cf222e", "bom": "#1a7f37", "mut": "#5b6573", "linha": "#e3e7ec", "txt": "#141a22"}


def spoken(b):
    """O que o leitor de tela lê no lugar do desenho de um bloco: o título e os números, um a um."""
    return f"{b['titulo']}: {b['numbers']}" if b["numbers"] else b["titulo"]


def svg(g, label=""):
    """As formas em SVG (a tela e o relatório da página)."""
    return chart_svg.svg(g, {**FIXED_COLORS, **SVG_COLOR}, label, HALO)


def calc_rgb(hexa):
    h = str(hexa or "#000000").lstrip("#")
    try:
        return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) if len(h) == 6 else (0, 0, 0)
    except ValueError:
        return (0, 0, 0)


def rgb(c, app_color, ink):
    return app_color if c == "a" else ink if c == "traco" else calc_rgb(PDF_COLOR.get(c) or FIXED_COLORS.get(c) or c)


def no_pdf(doc, b, x0, y0, app_color, ink):
    """O desenho de um bloco no PDF, a partir de (x0, y0); app_color e tinta: a cor do app e a da letra dela, já em RGB."""
    with doc.tag("Figure", alt=spoken(b)):
        _shapes_pdf(doc, b["desenho"], x0, y0, app_color, ink)


def _shapes_pdf(doc, g, x0, y0, app_color, ink):
    def X(v):
        return x0 + v

    def Y(v):
        return y0 + v
    for f in g["formas"]:
        k = f[0]
        if k == "lin":
            _, x1, y1, x2, y2, color, esp, _trac = f
            doc.row(X(x1), Y(y1), X(x2), Y(y2), rgb(color, app_color, ink), esp * 0.8)
        elif k == "txt":
            _, x, y, t, size, color, al, neg, *behind = f
            if behind:
                wid = pdf.width(t, size * 0.92, neg) + 3
                doc.rectangle(X(x) - wid / 2, Y(y) - size * 0.76, wid, size * 0.92, background=(1, 1, 1))
            doc.text(X(x), Y(y), str(t), size * 0.92, neg, rgb(color, app_color, ink), al)
        elif k == "ret":
            _, x, y, w, h, color, radius, _op = f
            doc.rectangle(X(x), Y(y), w, h, background=rgb(color, app_color, ink), radius=radius)
        elif k == "cam":
            _, pts, color, esp = f
            for (a, b), (c, e) in zip(pts, pts[1:]):
                doc.row(X(a), Y(b), X(c), Y(e), rgb(color, app_color, ink), esp)
        elif k == "cir":
            _, cx, cy, r, color = f
            doc.polygon([(X(cx + r * math.cos(t * math.pi / 8)), Y(cy + r * math.sin(t * math.pi / 8))) for t in range(16)], rgb(color, app_color, ink))

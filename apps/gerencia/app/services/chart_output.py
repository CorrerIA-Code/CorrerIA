"""As formas de um gráfico (as do charts_gerencia.py) em SVG, na página, e no PDF; o leitor de tela lê o nome dele e os números."""
import html
import math

from shared import pdf

FIXED_COLORS = {"fixos": "#62B5FF", "parcelas": "#FFA23E", "assinaturas": "#B99BFF"}


def spoken(g, label):
    """O nome do desenho com os números dele."""
    return f"{label}: {g['numbers']}" if g.get("numbers") else label


# as cores do tema na página (as variáveis do CSS do relatório) e no papel (sempre claro)
SVG_COLOR = {"a": "var(--a)", "ruim": "var(--poor-tone)", "bom": "var(--good-tone)", "mut": "var(--mut)", "linha": "var(--rule-line)", "txt": "var(--fg)"}
PDF_COLOR = {"ruim": "#cf222e", "bom": "#1a7f37", "mut": "#5b6573", "linha": "#e3e7ec", "txt": "#141a22"}


def _svg_color(c):
    return SVG_COLOR.get(c) or FIXED_COLORS.get(c) or c


def svg(g, label=""):
    """As formas em SVG (a página do relatório)."""
    e = html.escape
    p = []
    for s in g["formas"]:
        k = s[0]
        if k == "lin":
            _, x1, y1, x2, y2, color, esp, trac = s
            p.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{_svg_color(color)}" stroke-width="{esp}"'
                     + (' stroke-dasharray="5 4"' if trac else "") + "/>")
        elif k == "txt":
            _, x, y, t, size, color, al, neg = s[:8]
            anc = {"esquerda": "start", "centro": "middle", "direita": "end"}[al]
            p.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{_svg_color(color)}" text-anchor="{anc}"'
                     + (' font-weight="700"' if neg else "") + (' stroke="var(--card)" stroke-width="4" stroke-linejoin="round" paint-order="stroke"' if s[8:] else "")
                     + f">{e(str(t))}</text>")
        elif k == "ret":
            _, x, y, w, h, color, radius, op = s
            p.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{radius}" fill="{_svg_color(color)}"'
                     + (f' opacity="{op}"' if op != 1 else "") + "/>")
        elif k == "cam":
            _, pts, color, esp = s
            p.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="none" stroke="{_svg_color(color)}" '
                     f'stroke-width="{esp}" stroke-linejoin="round" stroke-linecap="round"/>')
        elif k == "cir":
            _, cx, cy, r, color = s
            p.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{_svg_color(color)}"/>')
        elif k == "anel":
            _, cx, cy, r, esp, pct, color = s
            comp = 2 * math.pi * r
            p.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{_svg_color(color)}" stroke-width="{esp}"'
                     + (f' stroke-dasharray="{comp * pct / 100:.2f} {comp:.2f}" stroke-linecap="round" transform="rotate(-90 {cx} {cy})"' if pct < 100 else "")
                     + "/>")
    return (f'<svg class="chart-figure" viewBox="0 0 {g["w"]} {g["h"]:.0f}" role="img" aria-label="{e(spoken(g, label))}" '
            f'style="max-width:{g["w"]}px">{"".join(p)}</svg>')


def _rgb(c, app_color):
    return calc_rgb(app_color if c == "a" else PDF_COLOR.get(c) or FIXED_COLORS.get(c) or c)


def calc_rgb(hexa):
    h = str(hexa or "#000000").lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) if len(h) == 6 else (0, 0, 0)


def _lighten(rgb, op):
    return tuple(1 - op * (1 - c) for c in rgb)


def no_pdf(doc, g, x0, y0, app_color, label, scale=1.0):
    """As formas no PDF, a partir de (x0, y0), na escala; o leitor de tela lê o nome e os números."""
    with doc.tag("Figure", alt=spoken(g, label)):
        _shapes_pdf(doc, g, x0, y0, app_color, scale)


def _shapes_pdf(doc, g, x0, y0, app_color, scale):
    s = scale

    def X(v):
        return x0 + v * s

    def Y(v):
        return y0 + v * s
    for f in g["formas"]:
        k = f[0]
        if k == "lin":
            _, x1, y1, x2, y2, color, esp, trac = f
            rgb = _rgb(color, app_color)
            if not trac:
                doc.row(X(x1), Y(y1), X(x2), Y(y2), rgb, esp * s * 0.8)
            else:
                comp = math.hypot(x2 - x1, y2 - y1) or 1
                t = 0.0
                while t < comp:
                    t2 = min(comp, t + 5)
                    doc.row(X(x1 + (x2 - x1) * t / comp), Y(y1 + (y2 - y1) * t / comp),
                              X(x1 + (x2 - x1) * t2 / comp), Y(y1 + (y2 - y1) * t2 / comp), rgb, esp * s * 0.8)
                    t += 9
        elif k == "txt":
            _, x, y, t, size, color, al, neg = f[:8]
            if f[8:]:  # o fundo do papel atrás do número
                wid = pdf.width(t, size * s * 0.92, neg) + 3
                doc.rectangle(X(x) - wid / 2, Y(y) - size * s * 0.76, wid, size * s * 0.92, background=(1, 1, 1))
            doc.text(X(x), Y(y), str(t), size * s * 0.92, neg, _rgb(color, app_color), al)
        elif k == "ret":
            _, x, y, w, h, color, radius, op = f
            doc.rectangle(X(x), Y(y), w * s, h * s, background=_lighten(_rgb(color, app_color), op), radius=radius * s)
        elif k == "cam":
            _, pts, color, esp = f
            for (a, b), (c, e) in zip(pts, pts[1:]):
                doc.row(X(a), Y(b), X(c), Y(e), _rgb(color, app_color), esp * s)
        elif k == "cir":
            _, cx, cy, r, color = f
            doc.polygon([(X(cx + r * math.cos(t * math.pi / 8)), Y(cy + r * math.sin(t * math.pi / 8))) for t in range(16)], _rgb(color, app_color))
        elif k == "anel":
            _, cx, cy, r, esp, pct, color = f
            n = max(8, int(64 * pct / 100))
            a0, a1 = -math.pi / 2, -math.pi / 2 + 2 * math.pi * pct / 100
            outside = [(X(cx + (r + esp / 2) * math.cos(a0 + (a1 - a0) * t / n)), Y(cy + (r + esp / 2) * math.sin(a0 + (a1 - a0) * t / n))) for t in range(n + 1)]
            inside = [(X(cx + (r - esp / 2) * math.cos(a0 + (a1 - a0) * t / n)), Y(cy + (r - esp / 2) * math.sin(a0 + (a1 - a0) * t / n))) for t in range(n, -1, -1)]
            doc.polygon(outside + inside, _rgb(color, app_color))

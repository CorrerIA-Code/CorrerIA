"""Os gráficos do EconomIA para quem vê e para quem ouve: as formas (graficos_economia.py) em SVG, na página, e no PDF, com o nome e os números no
texto que o leitor de tela lê."""
import html
import math

from shared import pdf

CORES_FIXAS = {"l0": "#3B8FD9", "l1": "#E8892B", "l2": "#8E6FD8", "outras": "#9AA5B1", "etanol": "#E8892B"}
# as cores do tema na página (as variáveis do CSS do app) e no papel (sempre claro)
SVG_COR = {"a": "var(--accent)", "traco": "var(--accent-text)", "ruim": "var(--deal)", "bom": "var(--accent)", "mut": "var(--muted)",
           "linha": "var(--line)", "txt": "var(--ink)"}
PDF_COR = {"ruim": "#cf222e", "bom": "#1a7f37", "mut": "#5b6573", "linha": "#e3e7ec", "txt": "#141a22"}


def spoken(b):
    """O que o leitor de tela lê no lugar do desenho de um bloco: o título e os números, um a um."""
    return f"{b['titulo']}: {b['numbers']}" if b["numbers"] else b["titulo"]


def _svg_cor(c):
    return SVG_COR.get(c) or CORES_FIXAS.get(c) or c


def svg(g, rotulo=""):
    """As formas em SVG (a tela e o relatório da página)."""
    e = html.escape
    p = []
    for s in g["formas"]:
        k = s[0]
        if k == "lin":
            _, x1, y1, x2, y2, cor, esp, trac = s
            p.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{_svg_cor(cor)}" stroke-width="{esp}"'
                     + (' stroke-dasharray="5 4"' if trac else "") + "/>")
        elif k == "txt":
            _, x, y, t, tam, cor, al, neg, *atras = s
            anc = {"esquerda": "start", "centro": "middle", "direita": "end"}[al]
            p.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{tam}" fill="{_svg_cor(cor)}" text-anchor="{anc}"'
                     + (' font-weight="700"' if neg else "") + (' stroke="var(--surface)" stroke-width="4" paint-order="stroke"' if atras else "") + f">{e(str(t))}</text>")
        elif k == "ret":
            _, x, y, w, h, cor, raio, op = s
            p.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{raio}" fill="{_svg_cor(cor)}"'
                     + (f' opacity="{op}"' if op != 1 else "") + "/>")
        elif k == "cam":
            _, pts, cor, esp = s
            p.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="none" stroke="{_svg_cor(cor)}" '
                     f'stroke-width="{esp}" stroke-linejoin="round" stroke-linecap="round"/>')
        elif k == "cir":
            _, cx, cy, r, cor = s
            p.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{_svg_cor(cor)}"/>')
    return (f'<svg class="graf" viewBox="0 0 {g["w"]} {g["h"]:.0f}" role="img" aria-label="{e(rotulo)}">{"".join(p)}</svg>')


def calc_rgb(hexa):
    h = str(hexa or "#000000").lstrip("#")
    try:
        return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) if len(h) == 6 else (0, 0, 0)
    except ValueError:
        return (0, 0, 0)


def rgb(c, cor_app, tinta):
    return cor_app if c == "a" else tinta if c == "traco" else calc_rgb(PDF_COR.get(c) or CORES_FIXAS.get(c) or c)


def no_pdf(doc, b, x0, y0, cor_app, tinta):
    """O desenho de um bloco no PDF, a partir de (x0, y0); cor_app e tinta: a cor do app e a da letra dela, já em RGB."""
    with doc.tag("Figure", alt=spoken(b)):
        _shapes_pdf(doc, b["desenho"], x0, y0, cor_app, tinta)


def _shapes_pdf(doc, g, x0, y0, cor_app, tinta):
    def X(v):
        return x0 + v

    def Y(v):
        return y0 + v
    for f in g["formas"]:
        k = f[0]
        if k == "lin":
            _, x1, y1, x2, y2, cor, esp, _trac = f
            doc.linha(X(x1), Y(y1), X(x2), Y(y2), rgb(cor, cor_app, tinta), esp * 0.8)
        elif k == "txt":
            _, x, y, t, tam, cor, al, neg, *atras = f
            if atras:
                larg = pdf.largura(t, tam * 0.92, neg) + 3
                doc.retangulo(X(x) - larg / 2, Y(y) - tam * 0.76, larg, tam * 0.92, fundo=(1, 1, 1))
            doc.texto(X(x), Y(y), str(t), tam * 0.92, neg, rgb(cor, cor_app, tinta), al)
        elif k == "ret":
            _, x, y, w, h, cor, raio, _op = f
            doc.retangulo(X(x), Y(y), w, h, fundo=rgb(cor, cor_app, tinta), raio=raio)
        elif k == "cam":
            _, pts, cor, esp = f
            for (a, b), (c, e) in zip(pts, pts[1:]):
                doc.linha(X(a), Y(b), X(c), Y(e), rgb(cor, cor_app, tinta), esp)
        elif k == "cir":
            _, cx, cy, r, cor = f
            doc.poligono([(X(cx + r * math.cos(t * math.pi / 8)), Y(cy + r * math.sin(t * math.pi / 8))) for t in range(16)], rgb(cor, cor_app, tinta))

"""As formas de um gráfico (as do graficos_gerencia.py) em SVG, na página, e no PDF; o leitor de tela lê o nome dele e os números."""
import html
import math

from shared import pdf

CORES_FIXAS = {"fixos": "#62B5FF", "parcelas": "#FFA23E", "assinaturas": "#B99BFF"}


def spoken(g, rotulo):
    """O nome do desenho com os números dele."""
    return f"{rotulo}: {g['numbers']}" if g.get("numbers") else rotulo


# as cores do tema na página (as variáveis do CSS do relatório) e no papel (sempre claro)
SVG_COR = {"a": "var(--a)", "ruim": "var(--ruim)", "bom": "var(--bom)", "mut": "var(--mut)", "linha": "var(--linha)", "txt": "var(--fg)"}
PDF_COR = {"ruim": "#cf222e", "bom": "#1a7f37", "mut": "#5b6573", "linha": "#e3e7ec", "txt": "#141a22"}


def _svg_cor(c):
    return SVG_COR.get(c) or CORES_FIXAS.get(c) or c


def svg(g, rotulo=""):
    """As formas em SVG (a página do relatório)."""
    e = html.escape
    p = []
    for s in g["formas"]:
        k = s[0]
        if k == "lin":
            _, x1, y1, x2, y2, cor, esp, trac = s
            p.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{_svg_cor(cor)}" stroke-width="{esp}"'
                     + (' stroke-dasharray="5 4"' if trac else "") + "/>")
        elif k == "txt":
            _, x, y, t, tam, cor, al, neg = s[:8]
            anc = {"esquerda": "start", "centro": "middle", "direita": "end"}[al]
            p.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{tam}" fill="{_svg_cor(cor)}" text-anchor="{anc}"'
                     + (' font-weight="700"' if neg else "") + (' stroke="var(--card)" stroke-width="4" stroke-linejoin="round" paint-order="stroke"' if s[8:] else "")
                     + f">{e(str(t))}</text>")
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
        elif k == "anel":
            _, cx, cy, r, esp, pct, cor = s
            comp = 2 * math.pi * r
            p.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{_svg_cor(cor)}" stroke-width="{esp}"'
                     + (f' stroke-dasharray="{comp * pct / 100:.2f} {comp:.2f}" stroke-linecap="round" transform="rotate(-90 {cx} {cy})"' if pct < 100 else "")
                     + "/>")
    return (f'<svg class="graf" viewBox="0 0 {g["w"]} {g["h"]:.0f}" role="img" aria-label="{e(spoken(g, rotulo))}" '
            f'style="max-width:{g["w"]}px">{"".join(p)}</svg>')


def _rgb(c, cor_app):
    return calc_rgb(cor_app if c == "a" else PDF_COR.get(c) or CORES_FIXAS.get(c) or c)


def calc_rgb(hexa):
    h = str(hexa or "#000000").lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) if len(h) == 6 else (0, 0, 0)


def _clarear(rgb, op):
    return tuple(1 - op * (1 - c) for c in rgb)


def no_pdf(doc, g, x0, y0, cor_app, rotulo, escala=1.0):
    """As formas no PDF, a partir de (x0, y0), na escala; o leitor de tela lê o nome e os números."""
    with doc.tag("Figure", alt=spoken(g, rotulo)):
        _shapes_pdf(doc, g, x0, y0, cor_app, escala)


def _shapes_pdf(doc, g, x0, y0, cor_app, escala):
    s = escala

    def X(v):
        return x0 + v * s

    def Y(v):
        return y0 + v * s
    for f in g["formas"]:
        k = f[0]
        if k == "lin":
            _, x1, y1, x2, y2, cor, esp, trac = f
            rgb = _rgb(cor, cor_app)
            if not trac:
                doc.linha(X(x1), Y(y1), X(x2), Y(y2), rgb, esp * s * 0.8)
            else:
                comp = math.hypot(x2 - x1, y2 - y1) or 1
                t = 0.0
                while t < comp:
                    t2 = min(comp, t + 5)
                    doc.linha(X(x1 + (x2 - x1) * t / comp), Y(y1 + (y2 - y1) * t / comp),
                              X(x1 + (x2 - x1) * t2 / comp), Y(y1 + (y2 - y1) * t2 / comp), rgb, esp * s * 0.8)
                    t += 9
        elif k == "txt":
            _, x, y, t, tam, cor, al, neg = f[:8]
            if f[8:]:  # o fundo do papel atrás do número
                larg = pdf.largura(t, tam * s * 0.92, neg) + 3
                doc.retangulo(X(x) - larg / 2, Y(y) - tam * s * 0.76, larg, tam * s * 0.92, fundo=(1, 1, 1))
            doc.texto(X(x), Y(y), str(t), tam * s * 0.92, neg, _rgb(cor, cor_app), al)
        elif k == "ret":
            _, x, y, w, h, cor, raio, op = f
            doc.retangulo(X(x), Y(y), w * s, h * s, fundo=_clarear(_rgb(cor, cor_app), op), raio=raio * s)
        elif k == "cam":
            _, pts, cor, esp = f
            for (a, b), (c, e) in zip(pts, pts[1:]):
                doc.linha(X(a), Y(b), X(c), Y(e), _rgb(cor, cor_app), esp * s)
        elif k == "cir":
            _, cx, cy, r, cor = f
            doc.poligono([(X(cx + r * math.cos(t * math.pi / 8)), Y(cy + r * math.sin(t * math.pi / 8))) for t in range(16)], _rgb(cor, cor_app))
        elif k == "anel":
            _, cx, cy, r, esp, pct, cor = f
            n = max(8, int(64 * pct / 100))
            a0, a1 = -math.pi / 2, -math.pi / 2 + 2 * math.pi * pct / 100
            fora = [(X(cx + (r + esp / 2) * math.cos(a0 + (a1 - a0) * t / n)), Y(cy + (r + esp / 2) * math.sin(a0 + (a1 - a0) * t / n))) for t in range(n + 1)]
            dentro = [(X(cx + (r - esp / 2) * math.cos(a0 + (a1 - a0) * t / n)), Y(cy + (r - esp / 2) * math.sin(a0 + (a1 - a0) * t / n))) for t in range(n, -1, -1)]
            doc.poligono(fora + dentro, _rgb(cor, cor_app))

"""As formas de um gráfico em SVG, na página: linhas, textos, barras, caminhos, bolinhas e o anel. As do GerencIA e do EconomIA."""
import html
import math


def svg(shape, colors, label="", halo="", style=""):
    """O <svg> das formas: colors é a cor de cada nome («a», «ruim», «txt»…); halo, o contorno do número que fica em cima do desenho; style, o que o módulo põe na folha dele."""
    def paint(c):
        return colors.get(c) or c

    e = html.escape
    p = []
    for s in shape["formas"]:
        k = s[0]
        if k == "lin":
            _, x1, y1, x2, y2, color, esp, trac = s
            p.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{paint(color)}" stroke-width="{esp}"'
                     + (' stroke-dasharray="5 4"' if trac else "") + "/>")
        elif k == "txt":
            _, x, y, t, size, color, al, neg = s[:8]
            anc = {"esquerda": "start", "centro": "middle", "direita": "end"}[al]
            p.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{paint(color)}" text-anchor="{anc}"'
                     + (' font-weight="700"' if neg else "") + (f" {halo}" if s[8:] else "")
                     + f">{e(str(t))}</text>")
        elif k == "ret":
            _, x, y, w, h, color, radius, op = s
            p.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{radius}" fill="{paint(color)}"'
                     + (f' opacity="{op}"' if op != 1 else "") + "/>")
        elif k == "cam":
            _, pts, color, esp = s
            p.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="none" stroke="{paint(color)}" '
                     f'stroke-width="{esp}" stroke-linejoin="round" stroke-linecap="round"/>')
        elif k == "cir":
            _, cx, cy, r, color = s
            p.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{paint(color)}"/>')
        elif k == "anel":
            _, cx, cy, r, esp, pct, color = s
            comp = 2 * math.pi * r
            p.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{paint(color)}" stroke-width="{esp}"'
                     + (f' stroke-dasharray="{comp * pct / 100:.2f} {comp:.2f}" stroke-linecap="round" transform="rotate(-90 {cx} {cy})"' if pct < 100 else "")
                     + "/>")
    return (f'<svg class="chart-figure" viewBox="0 0 {shape["w"]} {shape["h"]:.0f}" role="img" aria-label="{e(label)}"'
            + (f' style="{style}"' if style else "") + f'>{"".join(p)}</svg>')

"""As peças iguais nos relatórios em PDF dos apps: a marca CorrerIA Code, o cartão do alto, o pé de cada página, os gráficos em duas colunas
e a parte do total. O desenho de cada uma é o da tela (o Sobre e o Relatório). Só biblioteca padrão."""
import math
from decimal import ROUND_HALF_UP, Decimal

from shared import pdf

RADIUS = [(13, 2), (3, 14), (12, 14), (11, 22), (21, 10), (12, 10)]  # o zap do Lucide, numa caixa de 24
OFFICIAL_LETTER = "DESENVOLVIMENTO DE SOFTWARES"
TXT, MUT, LIN = pdf.rgb_color("#141a22"), pdf.rgb_color("#5b6573"), pdf.rgb_color("#e3e7ec")


def hue(color, k):
    """A cor misturada com o branco (k = quanto da cor fica)."""
    return tuple(1 - (1 - c) * k for c in color)


def half_up(value, places=0):
    """O número como a tela arredonda: o meio vai para cima (12,5 vira 13). O round do Python leva o meio para o par."""
    return float(Decimal(repr(float(value))).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def part(v, t):
    """A parte do total como na tela: 37%, 4,5% (uma casa decimal abaixo de 10)."""
    p = (v / t * 100) if t > 0 else 0
    if p >= 10 or p == 0:
        return f"{int(half_up(p))}%"
    return f"{half_up(p, 1):.1f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


def brand(doc, cx, cy, color, esc=1):
    """O raio no quadrado inclinado, com o centro em (cx, cy); esc=1 tem 16 de lado."""
    ang = math.radians(-8)

    def spins(x, y):
        return (cx + x * math.cos(ang) - y * math.sin(ang), cy + x * math.sin(ang) + y * math.cos(ang))
    corners = [(ox + 4 * math.cos(t), oy + 4 * math.sin(t)) for ox, oy, ini in ((4, 4, 0), (-4, 4, 90), (-4, -4, 180), (4, -4, 270))
              for t in (math.radians(ini + j * 15) for j in range(7))]
    doc.polygon([spins(x * esc, y * esc) for x, y in corners], color)
    doc.polygon([spins((x - 12) * 0.46 * esc, (y - 12) * 0.46 * esc) for x, y in RADIUS], pdf.rgb_color("#1a1210"))


def top_edge(doc, margin, width, color, letter, name, what_is, title, rows, icon_name, y=32):
    """O cartão do alto da primeira página: a faixa na cor do app, o ícone (icone(doc, x, y, tamanho, cor)), o nome (sem o IA), o que ele é,
    o título e as linhas de baixo. Devolve onde ele acaba."""
    h = 88 + 13 * (len(rows) - 1)
    doc.rectangle(margin, y, width, h, border=LIN, background=pdf.rgb_color("#f6f7f9"), radius=10)
    doc.rectangle(margin, y, 5, h, background=color)
    icon_name(doc, margin + 18, y + 18, 52, color)
    x, w = margin + 84, pdf.width(name, 15, True)
    with doc.tag("P"):  # o nome e o que ele é, numa frase só
        doc.text(x, y + 24, name, 15, True, TXT)
        doc.text(x + w, y + 24, "IA", 15, True, letter)
        doc.text(x + w + pdf.width("IA", 15, True) + 6, y + 24, f"· {what_is}", 10, False, MUT)
    doc.text(x, y + 52, title, 22, True, TXT, tag="H1")
    for i, row in enumerate(rows):
        doc.text(x, y + 72 + 13 * i, pdf.cut(row, width - 100, 10), 10, False, MUT)
    return y + h


def foot(doc, margin, right, color, letter, base=34):
    """No pé de cada página: a marca, como no Mais › Sobre, e, com mais de uma página, o número dela. O leitor de tela pula o pé."""
    n, together = len(doc.pages), pdf.width("CorrerIA", 10.5, True)
    block = 24 + max(pdf.width("CorrerIA Code", 10.5, True), pdf.width(OFFICIAL_LETTER, 6, True) + 0.9 * (len(OFFICIAL_LETTER) - 1))
    for k in range(n):
        doc.go_to_pos(k)
        with doc.artifact():
            _footer(doc, margin, right, color, letter, base, (k, n, block, together))


def _footer(doc, margin, right, color, letter, base, sizes):
    k, n, block, together = sizes
    y, x = doc.page_height - base, doc.page_width / 2 - block / 2
    doc.row(margin, y - 16, right, y - 16, LIN, 0.8)
    brand(doc, x + 8, y + 1, color)
    doc.text(x + 24, y, "Correr", 10.5, True, TXT)
    doc.text(x + 24 + pdf.width("Correr", 10.5, True), y, "IA", 10.5, True, letter)
    doc.text(x + 24 + together, y, " Code", 10.5, True, TXT)
    doc.text(x + 24, y + 9, OFFICIAL_LETTER, 6, True, MUT, space=0.9)
    if n > 1:
        doc.text(right, y + 4, f"página {k + 1} de {n}", 8, False, MUT, "direita")


def mosaic(heights, top, end, start, gap=12):
    """Onde vai cada cartão dos gráficos, em duas colunas: cada um na coluna mais curta (no empate, a da esquerda). O que não cabe no resto da
    página vai para a seguinte: nenhum cartão cortado. No fim de cada página, o último de cada coluna estica até o do lado. topo: onde
    começam na primeira página; inicio: numa página nova; fim: o pé. Devolve [(página, coluna, y, altura)], a página contada de 0."""
    pos, ys, page = [], [top, top], 0

    def closes():
        last = {c: k for k, (p, c, _y, _h) in enumerate(pos) if p == page}
        if len(last) == 2:
            background = max(pos[k][2] + pos[k][3] for k in last.values())
            for k in last.values():
                p, c, y, _h = pos[k]
                pos[k] = (p, c, y, background - y)
    for h in heights:
        c = 0 if ys[0] <= ys[1] else 1  # a mais curta: se lá não cabe, na outra também não
        if ys[c] + h > end and ys[c] > start:  # numa página nova há mais lugar
            closes()
            page += 1
            ys, c = [start, start], 0
        pos.append((page, c, ys[c], h))
        ys[c] += h + gap
    closes()
    return pos

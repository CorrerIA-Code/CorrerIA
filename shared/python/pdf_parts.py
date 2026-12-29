"""As peças iguais nos relatórios em PDF dos apps: a marca CorrerIA Code, o cartão do alto, o pé de cada página, os gráficos em duas colunas
e a parte do total. O desenho de cada uma é o da tela (o Sobre e o Relatório). Só biblioteca padrão."""
import math

from shared import pdf

RAIO = [(13, 2), (3, 14), (12, 14), (11, 22), (21, 10), (12, 10)]  # o zap do Lucide, numa caixa de 24
OFICIO = "DESENVOLVIMENTO DE SOFTWARES"
TXT, MUT, LIN = pdf.cor_rgb("#141a22"), pdf.cor_rgb("#5b6573"), pdf.cor_rgb("#e3e7ec")


def tom(cor, k):
    """A cor misturada com o branco (k = quanto da cor fica)."""
    return tuple(1 - (1 - c) * k for c in cor)


def parte(v, t):
    """A parte do total como na tela: 37%, 4,5% (uma casa decimal abaixo de 10)."""
    p = (v / t * 100) if t > 0 else 0
    if p >= 10 or p == 0:
        return f"{round(p)}%"
    return f"{p:.1f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


def marca(doc, cx, cy, cor, esc=1):
    """O raio no quadrado inclinado, com o centro em (cx, cy); esc=1 tem 16 de lado."""
    ang = math.radians(-8)

    def gira(x, y):
        return (cx + x * math.cos(ang) - y * math.sin(ang), cy + x * math.sin(ang) + y * math.cos(ang))
    cantos = [(ox + 4 * math.cos(t), oy + 4 * math.sin(t)) for ox, oy, ini in ((4, 4, 0), (-4, 4, 90), (-4, -4, 180), (4, -4, 270))
              for t in (math.radians(ini + j * 15) for j in range(7))]
    doc.poligono([gira(x * esc, y * esc) for x, y in cantos], cor)
    doc.poligono([gira((x - 12) * 0.46 * esc, (y - 12) * 0.46 * esc) for x, y in RAIO], pdf.cor_rgb("#1a1210"))


def alto(doc, margem, largura, cor, letra, nome, o_que_e, titulo, linhas, icone, y=32):
    """O cartão do alto da primeira página: a faixa na cor do app, o ícone (icone(doc, x, y, tamanho, cor)), o nome (sem o IA), o que ele é,
    o título e as linhas de baixo. Devolve onde ele acaba."""
    h = 88 + 13 * (len(linhas) - 1)
    doc.retangulo(margem, y, largura, h, borda=LIN, fundo=pdf.cor_rgb("#f6f7f9"), raio=10)
    doc.retangulo(margem, y, 5, h, fundo=cor)
    icone(doc, margem + 18, y + 18, 52, cor)
    x, w = margem + 84, pdf.largura(nome, 15, True)
    with doc.tag("P"):  # o nome e o que ele é, numa frase só
        doc.texto(x, y + 24, nome, 15, True, TXT)
        doc.texto(x + w, y + 24, "IA", 15, True, letra)
        doc.texto(x + w + pdf.largura("IA", 15, True) + 6, y + 24, f"· {o_que_e}", 10, False, MUT)
    doc.texto(x, y + 52, titulo, 22, True, TXT, tag="H1")
    for i, linha in enumerate(linhas):
        doc.texto(x, y + 72 + 13 * i, pdf.cortar(linha, largura - 100, 10), 10, False, MUT)
    return y + h


def pe(doc, margem, direita, cor, letra, base=34):
    """No pé de cada página: a marca, como no Mais › Sobre, e, com mais de uma página, o número dela. O leitor de tela pula o pé."""
    n, junto = len(doc.paginas), pdf.largura("CorrerIA", 10.5, True)
    bloco = 24 + max(pdf.largura("CorrerIA Code", 10.5, True), pdf.largura(OFICIO, 6, True) + 0.9 * (len(OFICIO) - 1))
    for k in range(n):
        doc.ir_para(k)
        with doc.artifact():
            _footer(doc, margem, direita, cor, letra, base, (k, n, bloco, junto))


def _footer(doc, margem, direita, cor, letra, base, sizes):
    k, n, bloco, junto = sizes
    y, x = doc.altura_pagina - base, doc.largura_pagina / 2 - bloco / 2
    doc.linha(margem, y - 16, direita, y - 16, LIN, 0.8)
    marca(doc, x + 8, y + 1, cor)
    doc.texto(x + 24, y, "Correr", 10.5, True, TXT)
    doc.texto(x + 24 + pdf.largura("Correr", 10.5, True), y, "IA", 10.5, True, letra)
    doc.texto(x + 24 + junto, y, " Code", 10.5, True, TXT)
    doc.texto(x + 24, y + 9, OFICIO, 6, True, MUT, espaco=0.9)
    if n > 1:
        doc.texto(direita, y + 4, f"página {k + 1} de {n}", 8, False, MUT, "direita")


def mosaico(alturas, topo, fim, inicio, vao=12):
    """Onde vai cada cartão dos gráficos, em duas colunas: cada um na coluna mais curta (no empate, a da esquerda). O que não cabe no resto da
    página vai para a seguinte: nenhum cartão cortado. No fim de cada página, o último de cada coluna estica até o do lado. topo: onde
    começam na primeira página; inicio: numa página nova; fim: o pé. Devolve [(página, coluna, y, altura)], a página contada de 0."""
    pos, ys, pagina = [], [topo, topo], 0

    def fecha():
        ult = {c: k for k, (p, c, _y, _h) in enumerate(pos) if p == pagina}
        if len(ult) == 2:
            fundo = max(pos[k][2] + pos[k][3] for k in ult.values())
            for k in ult.values():
                p, c, y, _h = pos[k]
                pos[k] = (p, c, y, fundo - y)
    for h in alturas:
        c = 0 if ys[0] <= ys[1] else 1  # a mais curta: se lá não cabe, na outra também não
        if ys[c] + h > fim and ys[c] > inicio:  # numa página nova há mais lugar
            fecha()
            pagina += 1
            ys, c = [inicio, inicio], 0
        pos.append((pagina, c, ys[c], h))
        ys[c] += h + vao
    fecha()
    return pos

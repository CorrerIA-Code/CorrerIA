"""O Relatório em PDF: o app do Home Assistant no Android não imprime a página, então o arquivo é feito aqui e baixado. É o da tela: os
números, os gráficos (em duas colunas, no mosaico, nenhum cortado entre as páginas) e um cômodo depois do outro, com a foto, o código, o
item, a zona, a quantidade e o valor (sem o Mostrar itens da tela, sem os cômodos). Sempre claro, A4 em pé. dados só monta os números,
sem tocar em arquivo; gerar_pdf desenha, lendo as miniaturas pela função que recebe."""
from shared import pdf_parts
import math
import re
from datetime import datetime

from shared import pdf

BENS_GROUPS = [("imoveis", "Imóveis"), ("veiculos", "Veículos"), ("", "Outros")]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
TOP = 10  # os mais valiosos, como na tela Gráficos
# o raio do CorrerIA (o zap do Lucide, numa caixa de 24), o mesmo do Mais > Sobre


# Os cartões do Relatório, na ordem de sempre (o REL_CARTOES da tela): os números, os gráficos, onde está o valor, os itens por cômodo, os bens e
# os consumíveis
CARTOES = ("kpis", "acaba", "garantias", "valiosos", "deprec", "valor", "comodos", "bens", "cons")


def _num(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _milhar(n):
    return f"{n:,}".replace(",", ".")


def brl(v, centavos=True):
    """R$ 1.234 (inteiro) ou R$ 1.234,50; centavos=False arredonda (os gráficos)."""
    v = _num(v)
    if not centavos or float(v).is_integer():
        return "R$ " + _milhar(int(round(v)))
    s = f"{v:,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def brl_k(v):
    """Nas colunas: R$ 900, R$ 1,2 mil, R$ 12 mil, R$ 1,2 mi."""
    v = round(_num(v))
    um = lambda x: f"{x:.1f}".rstrip("0").rstrip(".").replace(".", ",")  # noqa: E731
    if v >= 1e6:
        return f"R$ {um(v / 1e6)} mi"
    if v >= 1e4:
        return f"R$ {_milhar(round(v / 1000))} mil"
    if v >= 1000:
        return f"R$ {um(v / 1000)} mil"
    return f"R$ {_milhar(int(v))}"


def plural(n, um, varios):
    return f"{_milhar(n)} {um if n == 1 else varios}"


def qtd(q):
    return re.sub(r"^~\s*", "", str(q if q is not None else "1")).strip() or "1"


def _dur_txt(d):
    try:
        n = int(d or 0)
    except (TypeError, ValueError):
        return ""
    if n <= 0 or n > 3650:
        return ""
    prontos = {7: "1 semana", 15: "15 dias", 30: "1 mês", 90: "3 meses", 180: "6 meses", 365: "1 ano"}
    if n in prontos:
        return prontos[n]
    for tam, um, varios in ((365, "ano", "anos"), (30, "mês", "meses"), (7, "semana", "semanas"), (1, "dia", "dias")):
        if n % tam == 0:
            q = n // tam
            return f"{q} {um if q == 1 else varios}"
    return f"{n} dias"


def dados(rooms, items, cats, zonas=False, fotos=True, agora=None, hoje=False, cores=None, itens=True, consumiveis=None, cons_room=None, cons_cats=None, mostrar_cons=True,
          novos=None, cartoes=None):
    """Os números do relatório: o cabeçalho, os números, os gráficos, o valor (os cômodos, as categorias, os mais valiosos e os bens) e as
    seções (os cômodos na ordem da casa; os bens e consumíveis por último). rooms e items: os que contam; cats: {id: nome}; hoje: os
    valores já são os de hoje, com a depreciação do GerencIA; itens=False: sem as tabelas de cada cômodo; consumiveis: os ativos, quando
    Mostrar consumíveis está ligado; novos: os gráficos do graficos.para_pdf; cartoes: os CARTOES que aparecem, na ordem da casa (sem
    ela, todos)."""
    agora = agora or datetime.now()
    ordem = sorted(rooms, key=lambda r: r.get("order") or 0)
    area = next((r for r in ordem if r.get("kind") == "bens"), None)
    comodos = [r for r in ordem if r is not area]
    por = {r["id"]: [] for r in ordem}
    for it in items:
        por.setdefault(it.get("room"), []).append(it)
    for lista in por.values():
        lista.sort(key=lambda i: i.get("seq") or 0)
    tot = {rid: sum(_num(i.get("value")) for i in lista) for rid, lista in por.items()}
    code = {r["id"]: r.get("code") or "ITM" for r in ordem}
    bens = por.get(area["id"], []) if area else []
    bens_total = tot.get(area["id"], 0) if area else 0
    casa = [i for i in items if not (area and i.get("room") == area["id"])]
    casa_total = sum(_num(i.get("value")) for i in casa)
    cons_lista = sorted(list(consumiveis or []), key=lambda i: i.get("seq") or 0)
    ccats = cons_cats or {}

    # Onde está o valor, como na tela Gráficos
    g_comodos = sorted(({"nome": r["name"], "tag": r.get("code") or "", "sub": plural(len(por.get(r["id"], [])), "item", "itens"),
                         "v": tot.get(r["id"], 0), "n": len(por.get(r["id"], []))} for r in comodos if por.get(r["id"])),
                       key=lambda x: (-x["v"], -x["n"]))
    ct = {}
    for i in casa:
        k = i.get("cat") if i.get("cat") in cats else "outros"
        t = ct.setdefault(k, [0.0, 0])
        t[0] += _num(i.get("value"))
        t[1] += 1
    # cores: {id: #rrggbb}, a barra de cada categoria na cor dela
    g_cats = sorted(({"nome": cats.get(k, "Outros"), "sub": plural(n, "item", "itens"), "v": v, "n": n, **({"cor": cores[k]} if (cores or {}).get(k) else {})}
                     for k, (v, n) in ct.items()),
                    key=lambda x: (-x["v"], -x["n"]))
    valor = sorted(casa, key=lambda i: -_num(i.get("value")))
    com_valor = [i for i in valor if _num(i.get("value")) > 0]
    nomes = {r["id"]: r["name"] for r in ordem}
    g_top = [{"nome": i.get("name", ""), "sub": nomes.get(i.get("room"), ""), "v": _num(i.get("value"))} for i in com_valor[:TOP]]
    g_bens = [{"nome": i.get("name", ""), "sub": {"imoveis": "Imóvel", "veiculos": "Veículo"}.get(i.get("cat")) or cats.get(i.get("cat")) or "Outro",
               "v": _num(i.get("value"))} for i in sorted(bens, key=lambda i: -_num(i.get("value")))[:TOP]]

    secoes = []
    for r in comodos + ([area] if area and bens else []):
        lista = por.get(r["id"], [])
        if not lista:
            continue
        eh_bens = r is area
        secoes.append({
            "codigo": r.get("code") or "", "nome": r["name"], "bens": eh_bens, "cons": False, "zonas": zonas and not eh_bens, "total": tot.get(r["id"], 0),
            "resumo": (f"{plural(len(lista), 'bem', 'bens')} fora de casa" if eh_bens else plural(len(lista), "item", "itens")) + f", {brl(tot.get(r['id'], 0))}",
            "itens": [{"codigo": f"{code.get(i.get('room'), 'ITM')}-{int(i.get('seq') or 0):03d}", "nome": i.get("name", ""),
                       "detalhes": (i.get("details") or "").strip(), "zona": i.get("zone") or "", "qtd": qtd(i.get("qty")),
                       "valor": _num(i.get("value")), "foto": ((i.get("photos") or [None])[0] if fotos else None)} for i in lista],
        })
    secao_cons = None
    if cons_lista:
        ccod = (cons_room or {}).get("code") or "CON"
        secao_cons = {
            "codigo": ccod, "nome": (cons_room or {}).get("name") or "Consumíveis", "bens": False, "cons": True, "zonas": False, "total": len(cons_lista),
            "resumo": plural(len(cons_lista), "consumível", "consumíveis"),
            "itens": [{"codigo": f"{ccod}-{int(i.get('seq') or 0):03d}", "nome": i.get("name", ""),
                       "detalhes": (i.get("details") or "").strip(), "cat": ccats.get(i.get("cat"), "Outros"),
                       "dur": _dur_txt(i.get("dur")) or "–", "fim": str(i.get("fim") or ""), "foto": ((i.get("photos") or [None])[0] if fotos else None)} for i in cons_lista],
        }
    out_secoes = (secoes if itens else []) + ([secao_cons] if secao_cons and mostrar_cons else [])
    return {
        "quando": f"{agora.day:02d}/{agora.month:02d}/{agora.year} às {agora.hour:02d}:{agora.minute:02d}",
        "dia": agora.strftime("%Y-%m-%d"),
        "contagem": f"{plural(len(casa), 'item', 'itens')} em {plural(len(comodos), 'cômodo', 'cômodos')}" + (" · valor de hoje" if hoje else ""),
        "numeros": [("Na casa" if bens else "Patrimônio", brl(casa_total, False)), ("Itens", _milhar(len(casa))),
                    ("Cômodos", _milhar(len(comodos)))] + ([("Bens", brl(bens_total, False))] if bens else []) + ([("Consumíveis", _milhar(len(cons_lista)))] if cons_lista else []),
        "casa_total": casa_total, "bens_total": bens_total, "fotos": fotos, "vazio": not secoes and not secao_cons,
        "graficos": list(novos or []),
        "valor": [g for g in [
            {"titulo": "Cômodos", "linhas": g_comodos, "total": casa_total} if g_comodos else None,
            {"titulo": "Categorias", "linhas": g_cats, "total": casa_total} if g_cats else None,
            {"titulo": "Itens mais valiosos", "linhas": g_top, "total": casa_total} if g_top else None,
            {"titulo": "Bens", "linhas": g_bens, "total": bens_total} if g_bens else None,
        ] if g],
        "secoes": out_secoes, "cartoes": list(CARTOES if cartoes is None else cartoes),
    }


def nome_arquivo(d):
    return f"inventario-{d['dia']}.pdf"


LIN_G = 24  # a altura de cada linha de um gráfico de barras

# os ícones da tela do relatório (os do index.html), para o PDF ficar igual à tela
ICONES = {
    "wallet": '<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>',
    "package": '<path d="M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z"/><path d="M12 22V12"/><polyline points="3.29 7 12 12 20.71 7"/><path d="m7.5 4.27 9 5.15"/>',
    "rooms": '<path d="M11 20H2"/><path d="M11 4.562v16.157a1 1 0 0 0 1.242.97L19 20V5.562a2 2 0 0 0-1.515-1.94l-4-1A2 2 0 0 0 11 4.561z"/><path d="M11 4H8a2 2 0 0 0-2 2v14"/><path d="M14 12h.01"/><path d="M22 20h-3"/>',
    "car": '<path d="M19 17h2c.6 0 1-.4 1-1v-3c0-.9-.7-1.7-1.5-1.9C18.7 10.6 16 10 16 10s-1.3-1.4-2.2-2.3c-.5-.4-1.1-.7-1.8-.7H5c-.6 0-1.1.4-1.4.9l-1.4 2.9A3.7 3.7 0 0 0 2 12v4c0 .6.4 1 1 1h2"/><circle cx="7" cy="17" r="2"/><path d="M9 17h6"/><circle cx="17" cy="17" r="2"/>',
    "hourglass": '<path d="M5 22h14"/><path d="M5 2h14"/><path d="M17 22v-4.172a2 2 0 0 0-.586-1.414L12 12l-4.414 4.414A2 2 0 0 0 7 17.828V22"/><path d="M7 2v4.172a2 2 0 0 0 .586 1.414L12 12l4.414-4.414A2 2 0 0 0 17 6.172V2"/>',
    "receipt": '<path d="M12 17V7"/><path d="M16 8h-6a2 2 0 0 0 0 4h4a2 2 0 0 1 0 4H8"/><path d="M4 3a1 1 0 0 1 1-1 1.3 1.3 0 0 1 .7.2l.933.6a1.3 1.3 0 0 0 1.4 0l.934-.6a1.3 1.3 0 0 1 1.4 0l.933.6a1.3 1.3 0 0 0 1.4 0l.933-.6a1.3 1.3 0 0 1 1.4 0l.934.6a1.3 1.3 0 0 0 1.4 0l.933-.6A1.3 1.3 0 0 1 19 2a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1 1.3 1.3 0 0 1-.7-.2l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.934.6a1.3 1.3 0 0 1-1.4 0l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-1.4 0l-.934-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-.7.2 1 1 0 0 1-1-1z"/>',
    "heart": '<path d="M2 9.5a5.5 5.5 0 0 1 9.591-3.676.56.56 0 0 0 .818 0A5.49 5.49 0 0 1 22 9.5c0 2.29-1.5 4-3 5.5l-5.492 5.313a2 2 0 0 1-3 .019L5 15c-1.5-1.5-3-3.2-3-5.5"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "image": '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.1-3.1a2 2 0 0 0-2.8 0L6 21"/>',
    "drop": '<path d="M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5C6 11.1 5 13 5 15a7 7 0 0 0 7 7z"/>',
    "grid": '<rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/><rect width="7" height="7" x="3" y="14" rx="1"/>',
    "gem": '<path d="M6.8 4.5h10.4l3.3 4.8L12 19.8 3.5 9.3z"/><path d="M3.5 9.3h17M9.6 4.5 8.4 9.3 12 19.8l3.6-10.5-1.2-4.8"/>',
}
# o ícone de cada número e de cada gráfico, como no viewReport da tela (o kpiCard e o graf)
IC_NUMERO = {"Na casa": "wallet", "Patrimônio": "wallet", "Total": "wallet", "Itens": "package", "Cômodos": "rooms", "Bens": "car", "Consumíveis": "drop"}
IC_GRAFICO = {"Cômodos": "rooms", "Categorias": "grid", "Itens mais valiosos": "gem", "Bens": "car", "Consumíveis": "drop", "Onde está o valor": "wallet",
              "O que acaba e quando": "hourglass", "Garantias vencendo": "receipt",
              "Valiosos sem foto": "image", "Valor dos bens daqui a um ano": "clock"}


def icone_de(titulo, mapa):
    """O ícone de um número ou de um gráfico pelo título (sem o «(continuação)»); um título de fora, o pacote."""
    return ICONES[mapa.get(re.sub(r"\s*\(continuação\)$", "", titulo), "package")]


FRASE_W = 226  # a largura da frase de um gráfico (o miolo do cartão, nas duas colunas)
FRASE_T = 9
SERIE_H = 112  # a área da depreciação


def frase_linhas(g) -> list:
    """A frase que diz se a notícia é boa ou ruim, em até 3 linhas."""
    return pdf.quebrar(g["frase"], FRASE_W, FRASE_T, g.get("sinal") in ("bom", "ruim"))[:3] if g.get("frase") else []


def altura(g):
    """A altura do cartão de um gráfico no PDF: o título, a frase e as linhas (ou a série)."""
    f = len(frase_linhas(g)) * 12 + (4 if g.get("frase") else 0)
    if "serie" in g:
        return 34 + f + SERIE_H + 6
    return 34 + f + len(g["linhas"]) * LIN_G + 4


def partes(g, cabe):
    """Um gráfico de linhas mais alto que uma página inteira (cabe) vai em partes, cada uma num cartão que cabe numa página;
    as seguintes com «(continuação)» no título e as barras na escala do gráfico todo."""
    if "linhas" not in g or altura(g) <= cabe:
        return [g]
    por = max(1, int((cabe - 38) // LIN_G))
    mx = max([l["v"] for l in g["linhas"]] + [1])
    return [dict(g, linhas=g["linhas"][k:k + por], mx=mx, **({"titulo": g["titulo"] + " (continuação)"} if k else {}))
            for k in range(0, len(g["linhas"]), por)]


# O cabeçalho, os números e o pé são os mesmos no Relatório para o seguro (insurance.py)
M = 40  # a margem
FG, MUT, LIN, LIN2, CARD = pdf.cor_rgb("#141a22"), pdf.cor_rgb("#5b6573"), pdf.cor_rgb("#e3e7ec"), pdf.cor_rgb("#eef1f4"), pdf.cor_rgb("#f6f7f9")


def cores_do_app(cor, tinta) -> tuple:
    """A cor do app (#rrggbb) e a do texto em destaque (a cor do app escurecida, que se lê no branco)."""
    A = pdf.cor_rgb(cor if re.fullmatch(r"#[0-9a-fA-F]{6}", cor or "") else "#f5c400")
    return A, pdf.cor_rgb(tinta) if re.fullmatch(r"#[0-9a-fA-F]{6}", tinta or "") else tuple(c * 0.62 for c in A)


def fim_da_pagina(doc):
    return doc.altura_pagina - 64  # o pé: uma linha e a marca CorrerIA Code


def pagina_nova(doc):
    """Mais uma página, com o nome no alto. Devolve onde ela começa."""
    doc.nova_pagina()
    with doc.artifact():
        doc.texto(M, M + 10, "Relatório · InventarIA", 9, False, MUT)
    return M + 26


def cabecalho(doc, linha, A, T):
    """O cabeçalho dos relatórios dos apps: a faixa na cor do app, o ícone, o app, o título e a linha (a contagem e quando).
    Devolve onde começa o que vem embaixo."""
    def icone(_doc, x, top, s, _cor):
        """O ícone do app: a etiqueta com R$, na cor do app (em pé: o texto do PDF não gira)."""
        u = s / 32

        def P(px, py):
            return (x + px * u, top + py * u)
        doc.poligono([P(10, 8), P(28, 8), P(30.5, 10.5), P(30.5, 23.5), P(28, 26), P(10, 26), P(3, 19), P(3, 15)], A)
        doc.poligono([P(7 + 2.3 * math.cos(t / 10 * math.tau), 17 + 2.3 * math.sin(t / 10 * math.tau)) for t in range(10)], (1, 1, 1))
        rx, ry = P(20.5, 21.2)
        with doc.artifact():
            doc.texto(rx, ry, "R$", 10.5 * u * 0.92, True, FG, "centro")
    return pdf_parts.alto(doc, M, doc.largura_pagina - 2 * M, A, T, "Inventar", "inventário da casa", "Relatório", [linha], icone, M) + 14


def quadros(doc, y, numeros, A, T):
    """Os números do alto, um quadro para cada um. Devolve onde começa o que vem embaixo."""
    n = len(numeros)
    gap = 10
    tw = (doc.largura_pagina - 2 * M - gap * (n - 1)) / n
    # O valor aparece inteiro («R$ 1.529.680»): quando um não cabe, a letra dos números diminui, igual em todos
    letra = max(8, min([17] + [17 * (tw - 24) / max(1, pdf.largura(val, 17, True)) for _, val in numeros]))
    for k, (rot, val) in enumerate(numeros):
        x = M + k * (tw + gap)
        # como na tela: o ícone num quadrado na cor do app e o nome em cima, o número embaixo
        doc.retangulo(x, y, tw, 60, borda=LIN, raio=8)
        doc.icone_quadro(x + 10, y + 9, 17, icone_de(rot, IC_NUMERO), T, pdf_parts.tom(A, 0.16))
        with doc.tag("P"):
            doc.texto(x + 33, y + 21, pdf.cortar(rot, tw - 43, 9), 9, False, MUT)
            doc.texto(x + 12, y + 47, pdf.cortar(val, tw - 23, letra, True), letra, True, FG)
    return y + 74


def gerar_pdf(d, cor="#f5c400", tinta=None, ler_foto=lambda nome: None):
    """O PDF do relatório. cor e tinta: as do cores_do_app; ler_foto(nome): os bytes da miniatura (JPG) ou None."""
    A, T = cores_do_app(cor, tinta)
    doc = pdf.Documento("Relatório · InventarIA", "InventarIA")
    W = doc.largura_pagina - 2 * M
    FIM = fim_da_pagina(doc)

    def novo():
        y[0] = pagina_nova(doc)

    def cabe(h):
        if y[0] + h > FIM:
            novo()

    y = [cabecalho(doc, f"{d['contagem']} · {d['quando']}", A, T)]
    claro = pdf_parts.tom(A, 0.16)

    def numeros():
        cabe(60)
        y[0] = quadros(doc, y[0], d["numeros"], A, T)

    # os gráficos em duas colunas, cada um num cartão (como na tela Gráficos), no mosaico: cada um na coluna mais curta
    def grafico(g, x, top, w, h, nivel):
        doc.retangulo(x, top, w, h, borda=LIN, raio=8)
        ix, iw = x + 12, w - 24
        doc.icone_quadro(ix, top + 7, 17, icone_de(g["titulo"], IC_GRAFICO), T, claro)
        doc.texto(ix + 24, top + 20, pdf.cortar(g["titulo"], iw - 24, 12.5, True), 12.5, True, FG, tag=nivel)
        cy = top + 32
        cor_f = {"ruim": pdf.cor_rgb("#b3261e"), "bom": pdf.cor_rgb("#1f6b45")}.get(g.get("sinal"), MUT)
        doc.begin("P")
        for t in frase_linhas(g):
            doc.texto(ix, cy + 9, t, FRASE_T, g.get("sinal") in ("bom", "ruim"), cor_f)
            cy += 12
        doc.end()
        if g.get("frase"):
            cy += 4
        if "serie" in g:
            s = g["serie"]
            mx = max([p["v"] for p in s] + [1])
            x0, larg, base = ix + 4, iw - 8, cy + SERIE_H - 30
            px = lambda k: x0 + k * larg / max(1, len(s) - 1)  # noqa: E731
            py = lambda v: base - (v / mx) * (SERIE_H - 44)  # noqa: E731
            doc.linha(ix, base, ix + iw, base, LIN, 0.8)
            doc.begin("Figure", alt=f"{g['titulo']}: " + "; ".join(f"{p['rotulo']}, {brl_k(p['v'])}" + (" (previsão)" if p.get("previsao") else "") for p in s))
            for k in range(1, len(s)):
                doc.linha(px(k - 1), py(s[k - 1]["v"]), px(k), py(s[k]["v"]), MUT if s[k].get("previsao") else T, 1.2 if s[k].get("previsao") else 1.8)
            kh = next((k - 1 for k, p in enumerate(s) if p.get("previsao")), len(s) - 1)
            for k, alinhar in ((0, "esquerda"), (kh, "centro"), (len(s) - 1, "direita")):
                doc.poligono([(px(k) + 2.6 * math.cos(t / 8 * math.tau), py(s[k]["v"]) + 2.6 * math.sin(t / 8 * math.tau)) for t in range(8)], T if k <= kh else MUT)
                doc.texto(px(k), py(s[k]["v"]) - 6, brl_k(s[k]["v"]), 7.5, True, FG, alinhar)
                doc.texto(px(k), base + 11, "hoje" if k == kh else s[k]["rotulo"], 7.5, False, MUT, alinhar)
            doc.end()
            doc.texto(ix, base + 24, "Depois de hoje, a previsão (a linha cinza).", 7.5, False, MUT)
            return
        mx = g.get("mx") or max([l["v"] for l in g["linhas"]] + [1])
        for l in g["linhas"]:
            val = l["txt"] if "txt" in l else _milhar(int(l["v"])) if g.get("conta") else brl(l["v"], False)
            pv = l["pv"] if "pv" in l else pdf_parts.parte(l["v"], g["total"])
            vw = max(pdf.largura(val, 10, True), pdf.largura(pv, 7.5)) + 10
            nome = (l.get("tag") + "  " if l.get("tag") else "") + l["nome"]
            nome = pdf.cortar(nome, iw - vw - 4, 9.5, True)
            doc.begin("P")
            doc.texto(ix, cy + 9, nome, 9.5, True, FG)
            if l.get("sub"):
                sx = ix + pdf.largura(nome, 9.5, True) + 6
                if sx + pdf.largura(l["sub"], 8) < ix + iw - vw:
                    doc.texto(sx, cy + 9, l["sub"], 8, False, MUT)
            doc.texto(ix + iw, cy + 9, val, 10, True, FG, "direita")
            doc.texto(ix + iw, cy + 18.5, pv, 7, False, MUT, "direita")
            doc.end()
            bw = iw - vw
            doc.retangulo(ix, cy + 13.5, bw, 4, fundo=LIN2, raio=2)
            doc.retangulo(ix, cy + 13.5, max(2, bw * l["v"] / mx), 4, fundo=pdf.cor_rgb(l["cor"]) if l.get("cor") else A, raio=2)
            cy += LIN_G

    INICIO = M + 26  # numa página nova, depois do título do alto (o novo)

    def em_mosaico(lista, nivel="H2"):
        gs = [p for g in lista for p in partes(g, FIM - INICIO)]
        cw = (W - 12) / 2
        pag, fundo = 0, y[0]
        for g, (p, c, top, h) in zip(gs, pdf_parts.mosaico([altura(g) for g in gs], y[0], FIM, INICIO)):
            while pag < p:
                novo()
                pag, fundo = pag + 1, y[0]
            grafico(g, M + c * (cw + 12), top, cw, h, nivel)
            fundo = max(fundo, top + h + 12)
        if gs:
            y[0] = fundo + 6

    # Onde está o valor, como no fim da tela Gráficos (lá fechado de início; aqui aberto): o título na largura toda e os cômodos, as categorias, os
    # mais valiosos e os bens no mosaico, embaixo (o título nunca fica sozinho no pé da página)
    def onde_valor():
        cabe(34 + altura(partes(d["valor"][0], FIM - INICIO)[0]))
        doc.icone_quadro(M, y[0] + 2, 20, ICONES["wallet"], T, claro)
        doc.texto(M + 28, y[0] + 17, "Onde está o valor", 15, True, FG, tag="H2")
        y[0] += 34
        em_mosaico(d["valor"], "H3")

    # um cômodo (ou os bens, ou os consumíveis)
    FOTO = 30
    TOTAL = 26

    def secao(s):
        def cabeca(cont=False):
            cw_ = pdf.largura(s["codigo"], 9, True) + 10
            doc.retangulo(M, y[0] + 2, cw_, 15, borda=LIN, fundo=CARD, raio=3)
            with doc.tag("H2"):
                doc.texto(M + 5, y[0] + 13, s["codigo"], 9, True, MUT)
                doc.texto(M + cw_ + 7, y[0] + 14, s["nome"] + (" (continuação)" if cont else ""), 14, True, FG)
            doc.texto(M + W, y[0] + 14, s["resumo"], 9, False, MUT, "direita")
            doc.linha(M, y[0] + 22, M + W, y[0] + 22, A, 1.5)
            y[0] += 30
            # os títulos das colunas
            cols = ([(x_cod, "CÓDIGO", "esquerda"), (x_nome, "CONSUMÍVEL", "esquerda"), (x_qtd, "CATEGORIA", "direita"), (x_val, "DURAÇÃO", "direita")]
                    if s.get("cons") else
                    [(x_cod, "CÓDIGO", "esquerda"), (x_nome, "ITEM", "esquerda")] + ([(x_zona, "ZONA", "esquerda")] if s["zonas"] else [])
                    + [(x_qtd, "QTD.", "direita"), (x_val, "VALOR", "direita")])
            if not cont:
                doc.begin("Table")
            with doc.tag("TR", cell="TH"):
                for xx, t, al in cols:
                    doc.texto(xx, y[0] + 6, t, 7, True, MUT, al, espaco=0.6)
            y[0] += 10
        com_foto = d["fotos"]
        x_cod = M + (FOTO + 10 if com_foto else 0)
        x_nome = x_cod + 56
        x_val = M + W
        x_qtd = x_val - 92
        x_zona = x_qtd - 86
        larg_nome = (x_zona if s["zonas"] else x_qtd - (64 if s.get("cons") else 0)) - x_nome - 22
        prontos = []
        for it in s["itens"]:
            linhas = pdf.quebrar(it["nome"], larg_nome, 10.5)[:3]
            det = pdf.quebrar(it["detalhes"], larg_nome, 8.5)[:2] if it["detalhes"] else []
            prontos.append((it, linhas, det, max(FOTO + 8 if com_foto else 0, 8 + len(linhas) * 13 + len(det) * 10.5 + 6, 32 if it.get("fim") else 0)))
        # O título leva o primeiro item, e o total fica com a última linha: sozinho na folha, não diria de qual cômodo é
        cabe(max(80, 40 + (prontos[0][3] if prontos else 0) + (TOTAL if len(prontos) < 2 else 0)))
        cabeca()
        for k, (it, linhas, det, h) in enumerate(prontos):
            if k and y[0] + h + (TOTAL if k == len(prontos) - 1 else 0) > FIM:
                novo()
                with doc.artifact():  # o título e as colunas de novo são só para os olhos
                    cabeca(True)
            doc.begin("TR", "TD")
            if com_foto:
                jpg = ler_foto(it["foto"]) if it["foto"] else None
                with doc.tag("Figure", alt=f"Foto de {it['nome']}"):
                    saiu_foto = jpg and doc.imagem(M, y[0] + 4, FOTO, FOTO, jpg, raio=4)
                if not saiu_foto:
                    doc.retangulo(M, y[0] + 4, FOTO, FOTO, fundo=LIN2, raio=4)
            doc.texto(x_cod, y[0] + 15, it["codigo"], 8.5, True, MUT)
            doc.end()
            doc.begin("TD")
            for j, t in enumerate(linhas):
                doc.texto(x_nome, y[0] + 15 + j * 13, t, 10.5, False, FG)
            for j, t in enumerate(det):
                doc.texto(x_nome, y[0] + 13 + len(linhas) * 13 + j * 10.5, t, 8.5, False, MUT)
            doc.end()
            if s.get("cons"):
                doc.texto(x_qtd, y[0] + 15, pdf.cortar(it["cat"], 110, 9), 9, False, MUT, "direita")
                with doc.tag("TD"):
                    doc.texto(x_val, y[0] + 15, it["dur"], 9.5, True, FG, "direita")
                    if it["fim"]:  # A data, como na tela: até quando dura ou quando vence
                        doc.texto(x_val, y[0] + 26, it["fim"], 8.5, False, MUT, "direita")
            else:
                if s["zonas"]:
                    doc.texto(x_zona, y[0] + 15, pdf.cortar(it["zona"], 80, 9), 9, False, FG)
                doc.texto(x_qtd, y[0] + 15, it["qtd"], 9.5, False, FG, "direita")
                doc.texto(x_val, y[0] + 15, brl(it["valor"]), 10, True, FG, "direita")
            doc.end()
            y[0] += h
            doc.linha(x_cod if com_foto else M, y[0], M + W, y[0], LIN2, 0.6)
        doc.end()  # a tabela
        with doc.tag("P"):
            doc.texto(M, y[0] + 16, "Total dos consumíveis" if s.get("cons") else ("Total dos bens" if s["bens"] else "Subtotal"), 10, True, FG)
            doc.texto(M + W, y[0] + 16, s["resumo"] if s.get("cons") else brl(s["total"]), 10.5, True, FG, "direita")
        y[0] += 36

    # Na ordem da casa. Os gráficos seguidos ficam juntos no mosaico (um cartão sem nada para mostrar não os separa)
    juntos, saiu = [], False
    for c in d["cartoes"]:
        meus = [g for g in d["graficos"] if g["id"] == c]
        secoes = [s for s in d["secoes"] if c == ("cons" if s.get("cons") else "bens" if s["bens"] else "comodos")]
        sozinho = bool(c == "kpis" or c == "valor" and d.get("valor") or secoes)
        saiu = saiu or sozinho or bool(meus)
        juntos += meus
        if not sozinho:
            continue
        em_mosaico(juntos)
        juntos = []
        if c == "kpis":
            numeros()
        elif c == "valor":
            onde_valor()
        for s in secoes:
            secao(s)
    em_mosaico(juntos)
    if d.get("vazio", not d["secoes"]):  # a casa sem nenhum item (sem o Mostrar itens, as seções não vêm e a frase não aparece)
        doc.texto(M, y[0] + 12, "Nenhum item cadastrado.", 11, False, MUT)
    elif not saiu:
        doc.texto(M, y[0] + 12, "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.", 11, False, MUT)
    pdf_parts.pe(doc, M, doc.largura_pagina - M, A, T)
    return doc.bytes()

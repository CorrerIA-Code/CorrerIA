"""O Relatório em PDF: o app do Home Assistant no Android não imprime a página, então o arquivo é feito aqui e baixado. É o da tela: os
números, os gráficos (em duas colunas, no mosaico, nenhum cortado entre as páginas) e um cômodo depois do outro, com a foto, o código, o
item, a zona, a quantidade e o valor (sem o Mostrar itens da tela, sem os cômodos). Sempre claro, A4 em pé. dados só monta os números,
sem tocar em arquivo; generate_pdf desenha, lendo as miniaturas pela função que recebe."""
from shared import pdf_parts
import math
import re
from datetime import datetime

from shared import pdf

TOP = 10  # os mais valiosos, como na tela Gráficos
# o raio do CorrerIA (o zap do Lucide, numa caixa de 24), o mesmo do Mais > Sobre


# Os cartões do Relatório, na ordem de sempre (o REL_CARDS da tela): os números, os gráficos, onde está o valor, os itens por cômodo, os bens e
# os consumíveis
CARDS = ("kpis", "acaba", "garantias", "valiosos", "deprec", "valor", "comodos", "bens", "cons")


def _num(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _thousands(n):
    return f"{n:,}".replace(",", ".")


def brl(v, cents_br=True):
    """R$ 1.234 (inteiro) ou R$ 1.234,50; centavos=False arredonda (os gráficos)."""
    v = _num(v)
    if not cents_br or float(v).is_integer():
        return "R$ " + _thousands(int(round(v)))
    s = f"{v:,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def brl_k(v):
    """Nas colunas: R$ 900, R$ 1,2 mil, R$ 12 mil, R$ 1,2 mi."""
    v = round(_num(v))
    one = lambda x: f"{x:.1f}".rstrip("0").rstrip(".").replace(".", ",")  # noqa: E731
    if v >= 1e6:
        return f"R$ {one(v / 1e6)} mi"
    if v >= 1e4:
        return f"R$ {_thousands(round(v / 1000))} mil"
    if v >= 1000:
        return f"R$ {one(v / 1000)} mil"
    return f"R$ {_thousands(int(v))}"


def plural(n, one, several):
    return f"{_thousands(n)} {one if n == 1 else several}"


def qty_count(q):
    return re.sub(r"^~\s*", "", str(q if q is not None else "1")).strip() or "1"


def _dur_txt(d):
    try:
        n = int(d or 0)
    except (TypeError, ValueError):
        return ""
    if n <= 0 or n > 3650:
        return ""
    ready_items = {7: "1 semana", 15: "15 dias", 30: "1 mês", 90: "3 meses", 180: "6 meses", 365: "1 ano"}
    if n in ready_items:
        return ready_items[n]
    for size, one, several in ((365, "ano", "anos"), (30, "mês", "meses"), (7, "semana", "semanas"), (1, "dia", "dias")):
        if n % size == 0:
            q = n // size
            return f"{q} {one if q == 1 else several}"
    return f"{n} dias"


def data(rooms, items, cats, zone_list=False, photos=True, now=None, today=False, colors=None, entries=True, consumables=None, cons_room=None, cons_cats=None, show_cons=True,
          new_ones=None, card_list=None, has_items=True):
    """Os números do relatório: o cabeçalho, os números, os gráficos, o valor (os cômodos, as categorias, os mais valiosos e os bens) e as
    seções (os cômodos na ordem da casa; os bens e consumíveis por último). rooms e items: os que contam; cats: {id: nome}; hoje: os
    valores já são os de hoje, com a depreciação do GerencIA; itens=False: sem as tabelas de cada cômodo; consumiveis: os ativos, quando
    Mostrar consumíveis está ligado; novos: os gráficos do graficos.para_pdf; cartoes: os CARTOES que aparecem, na ordem da casa (sem
    ela, todos); has_items: os itens da casa ligados: sem eles, nada de itens nem de cômodos, só os bens e os consumíveis."""
    now = now or datetime.now()
    order = sorted(rooms, key=lambda r: r.get("order") or 0)
    area = next((r for r in order if r.get("kind") == "bens"), None)
    room_list = [r for r in order if r is not area]
    by = {r["id"]: [] for r in order}
    for it in items:
        by.setdefault(it.get("room"), []).append(it)
    for item_list in by.values():
        item_list.sort(key=lambda i: i.get("seq") or 0)
    tot = {rid: sum(_num(i.get("value")) for i in item_list) for rid, item_list in by.items()}
    code = {r["id"]: r.get("code") or "ITM" for r in order}
    assets = by.get(area["id"], []) if area else []
    assets_total = tot.get(area["id"], 0) if area else 0
    home = [i for i in items if not (area and i.get("room") == area["id"])]
    home_total = sum(_num(i.get("value")) for i in home)
    cons_list = sorted(list(consumables or []), key=lambda i: i.get("seq") or 0)
    ccats = cons_cats or {}

    # Onde está o valor, como na tela Gráficos
    g_rooms = sorted(({"nome": r["name"], "tag": r.get("code") or "", "sub": plural(len(by.get(r["id"], [])), "item", "itens"),
                         "v": tot.get(r["id"], 0), "n": len(by.get(r["id"], []))} for r in room_list if by.get(r["id"])),
                       key=lambda x: (-x["v"], -x["n"]))
    ct = {}
    for i in home:
        k = i.get("cat") if i.get("cat") in cats else "outros"
        t = ct.setdefault(k, [0.0, 0])
        t[0] += _num(i.get("value"))
        t[1] += 1
    # cores: {id: #rrggbb}, a barra de cada categoria na cor dela
    g_cats = sorted(({"nome": cats.get(k, "Outros"), "sub": plural(n, "item", "itens"), "v": v, "n": n, **({"cor": colors[k]} if (colors or {}).get(k) else {})}
                     for k, (v, n) in ct.items()),
                    key=lambda x: (-x["v"], -x["n"]))
    value = sorted(home, key=lambda i: -_num(i.get("value")))
    with_value = [i for i in value if _num(i.get("value")) > 0]
    names = {r["id"]: r["name"] for r in order}
    g_top = [{"nome": i.get("name", ""), "sub": names.get(i.get("room"), ""), "v": _num(i.get("value"))} for i in with_value[:TOP]]
    g_assets = [{"nome": i.get("name", ""), "sub": {"imoveis": "Imóvel", "veiculos": "Veículo"}.get(i.get("cat")) or cats.get(i.get("cat")) or "Outro",
               "v": _num(i.get("value"))} for i in sorted(assets, key=lambda i: -_num(i.get("value")))[:TOP]]

    sections = []
    for r in room_list + ([area] if area and assets else []):
        item_list = by.get(r["id"], [])
        if not item_list:
            continue
        is_assets = r is area
        sections.append({
            "codigo": r.get("code") or "", "nome": r["name"], "bens": is_assets, "cons": False, "zonas": zone_list and not is_assets, "total": tot.get(r["id"], 0),
            "resumo": (f"{plural(len(item_list), 'bem', 'bens')} fora de casa" if is_assets else plural(len(item_list), "item", "itens")) + f", {brl(tot.get(r['id'], 0))}",
            "itens": [{"codigo": f"{code.get(i.get('room'), 'ITM')}-{int(i.get('seq') or 0):03d}", "nome": i.get("name", ""),
                       "detalhes": (i.get("details") or "").strip(), "zona": i.get("zone") or "", "qtd": qty_count(i.get("qty")),
                       "valor": _num(i.get("value")), "foto": ((i.get("photos") or [None])[0] if photos else None)} for i in item_list],
        })
    consumable_section = None
    if cons_list:
        ccod = (cons_room or {}).get("code") or "CON"
        consumable_section = {
            "codigo": ccod, "nome": (cons_room or {}).get("name") or "Consumíveis", "bens": False, "cons": True, "zonas": False, "total": len(cons_list),
            "resumo": plural(len(cons_list), "consumível", "consumíveis"),
            "itens": [{"codigo": f"{ccod}-{int(i.get('seq') or 0):03d}", "nome": i.get("name", ""),
                       "detalhes": (i.get("details") or "").strip(), "cat": ccats.get(i.get("cat"), "Outros"),
                       "dur": _dur_txt(i.get("dur")) or "–", "fim": str(i.get("fim") or ""), "foto": ((i.get("photos") or [None])[0] if photos else None)} for i in cons_list],
        }
    house = [("Na casa" if assets else "Patrimônio", brl(home_total, False)), ("Itens", _thousands(len(home))), ("Cômodos", _thousands(len(room_list)))] if has_items else []
    counted = f"{plural(len(home), 'item', 'itens')} em {plural(len(room_list), 'cômodo', 'cômodos')}" if has_items else plural(len(assets), "bem", "bens") if assets or not cons_list else plural(len(cons_list), "consumível", "consumíveis")
    out_sections = (sections if entries else []) + ([consumable_section] if consumable_section and show_cons else [])
    return {
        "quando": f"{now.day:02d}/{now.month:02d}/{now.year} às {now.hour:02d}:{now.minute:02d}",
        "dia": now.strftime("%Y-%m-%d"),
        "contagem": counted + (" · valor de hoje" if today else ""), "vazio_diz": f"Nenhum {'item' if has_items else 'bem' if area else 'consumível'} cadastrado.",
        "numeros": house + ([("Bens", brl(assets_total, False))] if assets or not (house or cons_list) else []) + ([("Consumíveis", _thousands(len(cons_list)))] if cons_list else []),
        "casa_total": home_total, "bens_total": assets_total, "fotos": photos, "vazio": not sections and not consumable_section,
        "graficos": list(new_ones or []),
        "valor": [g for g in [
            {"titulo": "Cômodos", "linhas": g_rooms, "total": home_total} if g_rooms else None,
            {"titulo": "Categorias", "linhas": g_cats, "total": home_total} if g_cats else None,
            {"titulo": "Itens mais valiosos", "linhas": g_top, "total": home_total} if g_top else None,
            {"titulo": "Bens", "linhas": g_assets, "total": assets_total} if g_assets else None,
        ] if g],
        "secoes": out_sections, "cartoes": list(CARDS if card_list is None else card_list),
    }


def file_name(d):
    return f"inventario-{d['dia']}.pdf"


LIN_G = 24  # a altura de cada linha de um gráfico de barras

# os ícones da tela do relatório (os do index.html), para o PDF ficar igual à tela
ICON_SET = {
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
# o ícone de cada número e de cada gráfico, como no viewReport da tela (o kpi_card e o graf)
IC_NUMBER = {"Na casa": "wallet", "Patrimônio": "wallet", "Total": "wallet", "Itens": "package", "Cômodos": "rooms", "Bens": "car", "Consumíveis": "drop"}
IC_CHART = {"Cômodos": "rooms", "Categorias": "grid", "Itens mais valiosos": "gem", "Bens": "car", "Consumíveis": "drop", "Onde está o valor": "wallet",
              "O que acaba e quando": "hourglass", "Garantias vencendo": "receipt",
              "Valiosos sem foto": "image", "Valor dos bens daqui a um ano": "clock"}


def icon_of(title, map_data):
    """O ícone de um número ou de um gráfico pelo título (sem o «(continuação)»); um título de fora, o pacote."""
    return ICON_SET[map_data.get(re.sub(r"\s*\(continuação\)$", "", title), "package")]


SENTENCE_W = 226  # a largura da frase de um gráfico (o miolo do cartão, nas duas colunas)
SENTENCE_T = 9
SERIES_H = 112  # a área da depreciação


def sentence_rows(g) -> list:
    """A frase que diz se a notícia é boa ou ruim, em até 3 linhas."""
    return pdf.break_text(g["frase"], SENTENCE_W, SENTENCE_T, g.get("sinal") in ("bom", "ruim"))[:3] if g.get("frase") else []


def height(g):
    """A altura do cartão de um gráfico no PDF: o título, a frase e as linhas (ou a série)."""
    f = len(sentence_rows(g)) * 12 + (4 if g.get("frase") else 0)
    if "serie" in g:
        return 34 + f + SERIES_H + 6
    return 34 + f + len(g["linhas"]) * LIN_G + 4


def parts(g, fits):
    """Um gráfico de linhas mais alto que uma página inteira (cabe) vai em partes, cada uma num cartão que cabe numa página;
    as seguintes com «(continuação)» no título e as barras na escala do gráfico todo."""
    if "linhas" not in g or height(g) <= fits:
        return [g]
    by = max(1, int((fits - 38) // LIN_G))
    mx = max([l["v"] for l in g["linhas"]] + [1])
    return [dict(g, linhas=g["linhas"][k:k + by], mx=mx, **({"titulo": g["titulo"] + " (continuação)"} if k else {}))
            for k in range(0, len(g["linhas"]), by)]


# O cabeçalho, os números e o pé são os mesmos no Relatório para o seguro (insurance.py)
M = 40  # a margem
FG, MUT, LIN, LIN2, CARD = pdf.rgb_color("#141a22"), pdf.rgb_color("#5b6573"), pdf.rgb_color("#e3e7ec"), pdf.rgb_color("#eef1f4"), pdf.rgb_color("#f6f7f9")


def app_colors(color, ink) -> tuple:
    """A cor do app (#rrggbb) e a do texto em destaque (a cor do app escurecida, que se lê no branco)."""
    A = pdf.rgb_color(color if re.fullmatch(r"#[0-9a-fA-F]{6}", color or "") else "#f5c400")
    return A, pdf.rgb_color(ink) if re.fullmatch(r"#[0-9a-fA-F]{6}", ink or "") else tuple(c * 0.62 for c in A)


def page_end(doc):
    return doc.page_height - 64  # o pé: uma linha e a marca CorrerIA Code


def new_page(doc):
    """Mais uma página, com o nome no alto. Devolve onde ela começa."""
    doc.add_new_page()
    with doc.artifact():
        doc.text(M, M + 10, "Relatório · InventarIA", 9, False, MUT)
    return M + 26


def header(doc, row, A, T):
    """O cabeçalho dos relatórios dos apps: a faixa na cor do app, o ícone, o app, o título e a linha (a contagem e quando).
    Devolve onde começa o que vem embaixo."""
    def icon_name(_doc, x, top, s, _color):
        """O ícone do app: a etiqueta com R$, na cor do app (em pé: o texto do PDF não gira)."""
        u = s / 32

        def P(px, py):
            return (x + px * u, top + py * u)
        doc.polygon([P(10, 8), P(28, 8), P(30.5, 10.5), P(30.5, 23.5), P(28, 26), P(10, 26), P(3, 19), P(3, 15)], A)
        doc.polygon([P(7 + 2.3 * math.cos(t / 10 * math.tau), 17 + 2.3 * math.sin(t / 10 * math.tau)) for t in range(10)], (1, 1, 1))
        rx, ry = P(20.5, 21.2)
        with doc.artifact():
            doc.text(rx, ry, "R$", 10.5 * u * 0.92, True, FG, "centro")
    return pdf_parts.top_edge(doc, M, doc.page_width - 2 * M, A, T, "Inventar", "inventário da casa", "Relatório", [row], icon_name, M) + 14


def boards(doc, y, numbers, A, T):
    """Os números do alto, um quadro para cada um. Devolve onde começa o que vem embaixo."""
    n = len(numbers)
    gap = 10
    tw = (doc.page_width - 2 * M - gap * (n - 1)) / n
    # O valor aparece inteiro («R$ 1.529.680»): quando um não cabe, a letra dos números diminui, igual em todos
    letter = max(8, min([17] + [17 * (tw - 24) / max(1, pdf.width(val, 17, True)) for _, val in numbers]))
    for k, (label_text, val) in enumerate(numbers):
        x = M + k * (tw + gap)
        # como na tela: o ícone num quadrado na cor do app e o nome em cima, o número embaixo
        doc.rectangle(x, y, tw, 60, border=LIN, radius=8)
        doc.board_icon(x + 10, y + 9, 17, icon_of(label_text, IC_NUMBER), T, pdf_parts.hue(A, 0.16))
        with doc.tag("P"):
            doc.text(x + 33, y + 21, pdf.cut(label_text, tw - 43, 9), 9, False, MUT)
            doc.text(x + 12, y + 47, pdf.cut(val, tw - 23, letter, True), letter, True, FG)
    return y + 74


def generate_pdf(d, color="#f5c400", ink=None, read_photo=lambda name: None):
    """O PDF do relatório. cor e tinta: as do app_colors; read_photo(nome): os bytes da miniatura (JPG) ou None."""
    A, T = app_colors(color, ink)
    doc = pdf.Document("Relatório · InventarIA", "InventarIA")
    W = doc.page_width - 2 * M
    END = page_end(doc)

    def new_item():
        y[0] = new_page(doc)

    def fits(h):
        if y[0] + h > END:
            new_item()

    y = [header(doc, f"{d['contagem']} · {d['quando']}", A, T)]
    light = pdf_parts.hue(A, 0.16)

    def numbers():
        fits(60)
        y[0] = boards(doc, y[0], d["numeros"], A, T)

    # os gráficos em duas colunas, cada um num cartão (como na tela Gráficos), no mosaico: cada um na coluna mais curta
    def chart(g, x, top, w, h, level):
        doc.rectangle(x, top, w, h, border=LIN, radius=8)
        ix, iw = x + 12, w - 24
        doc.board_icon(ix, top + 7, 17, icon_of(g["titulo"], IC_CHART), T, light)
        doc.text(ix + 24, top + 20, pdf.cut(g["titulo"], iw - 24, 12.5, True), 12.5, True, FG, tag=level)
        cy = top + 32
        color_f = {"ruim": pdf.rgb_color("#b3261e"), "bom": pdf.rgb_color("#1f6b45")}.get(g.get("sinal"), MUT)
        doc.begin("P")
        for t in sentence_rows(g):
            doc.text(ix, cy + 9, t, SENTENCE_T, g.get("sinal") in ("bom", "ruim"), color_f)
            cy += 12
        doc.end()
        if g.get("frase"):
            cy += 4
        if "serie" in g:
            s = g["serie"]
            mx = max([p["v"] for p in s] + [1])
            x0, wid, base = ix + 4, iw - 8, cy + SERIES_H - 30
            px = lambda k: x0 + k * wid / max(1, len(s) - 1)  # noqa: E731
            py = lambda v: base - (v / mx) * (SERIES_H - 44)  # noqa: E731
            doc.row(ix, base, ix + iw, base, LIN, 0.8)
            doc.begin("Figure", alt=f"{g['titulo']}: " + "; ".join(f"{p['rotulo']}, {brl_k(p['v'])}" + (" (previsão)" if p.get("previsao") else "") for p in s))
            for k in range(1, len(s)):
                doc.row(px(k - 1), py(s[k - 1]["v"]), px(k), py(s[k]["v"]), MUT if s[k].get("previsao") else T, 1.2 if s[k].get("previsao") else 1.8)
            kh = next((k - 1 for k, p in enumerate(s) if p.get("previsao")), len(s) - 1)
            for k, align in ((0, "esquerda"), (kh, "centro"), (len(s) - 1, "direita")):
                doc.polygon([(px(k) + 2.6 * math.cos(t / 8 * math.tau), py(s[k]["v"]) + 2.6 * math.sin(t / 8 * math.tau)) for t in range(8)], T if k <= kh else MUT)
                doc.text(px(k), py(s[k]["v"]) - 6, brl_k(s[k]["v"]), 7.5, True, FG, align)
                doc.text(px(k), base + 11, "hoje" if k == kh else s[k]["rotulo"], 7.5, False, MUT, align)
            doc.end()
            doc.text(ix, base + 24, "Depois de hoje, a previsão (a linha cinza).", 7.5, False, MUT)
            return
        mx = g.get("mx") or max([l["v"] for l in g["linhas"]] + [1])
        for l in g["linhas"]:
            val = l["txt"] if "txt" in l else _thousands(int(l["v"])) if g.get("conta") else brl(l["v"], False)
            pv = l["pv"] if "pv" in l else pdf_parts.part(l["v"], g["total"])
            vw = max(pdf.width(val, 10, True), pdf.width(pv, 7.5)) + 10
            name = (l.get("tag") + "  " if l.get("tag") else "") + l["nome"]
            name = pdf.cut(name, iw - vw - 4, 9.5, True)
            doc.begin("P")
            doc.text(ix, cy + 9, name, 9.5, True, FG)
            if l.get("sub"):
                sx = ix + pdf.width(name, 9.5, True) + 6
                if sx + pdf.width(l["sub"], 8) < ix + iw - vw:
                    doc.text(sx, cy + 9, l["sub"], 8, False, MUT)
            doc.text(ix + iw, cy + 9, val, 10, True, FG, "direita")
            doc.text(ix + iw, cy + 18.5, pv, 7, False, MUT, "direita")
            doc.end()
            bw = iw - vw
            doc.rectangle(ix, cy + 13.5, bw, 4, background=LIN2, radius=2)
            doc.rectangle(ix, cy + 13.5, max(2, bw * l["v"] / mx), 4, background=pdf.rgb_color(l["cor"]) if l.get("cor") else A, radius=2)
            cy += LIN_G

    START = M + 26  # numa página nova, depois do título do alto (o novo)

    def as_mosaic(item_list, level="H2"):
        gs = [p for g in item_list for p in parts(g, END - START)]
        cw = (W - 12) / 2
        page_no, background = 0, y[0]
        for g, (p, c, top, h) in zip(gs, pdf_parts.mosaic([height(g) for g in gs], y[0], END, START)):
            while page_no < p:
                new_item()
                page_no, background = page_no + 1, y[0]
            chart(g, M + c * (cw + 12), top, cw, h, level)
            background = max(background, top + h + 12)
        if gs:
            y[0] = background + 6

    # Onde está o valor, como no fim da tela Gráficos (lá fechado de início; aqui aberto): o título na largura toda e os cômodos, as categorias, os
    # mais valiosos e os bens no mosaico, embaixo (o título nunca fica sozinho no pé da página)
    def where_value():
        fits(34 + height(parts(d["valor"][0], END - START)[0]))
        doc.board_icon(M, y[0] + 2, 20, ICON_SET["wallet"], T, light)
        doc.text(M + 28, y[0] + 17, "Onde está o valor", 15, True, FG, tag="H2")
        y[0] += 34
        as_mosaic(d["valor"], "H3")

    # um cômodo (ou os bens, ou os consumíveis)
    PHOTO = 30
    TOTAL = 26

    def section(s):
        def head(cont=False):
            cw_ = pdf.width(s["codigo"], 9, True) + 10
            doc.rectangle(M, y[0] + 2, cw_, 15, border=LIN, background=CARD, radius=3)
            with doc.tag("H2"):
                doc.text(M + 5, y[0] + 13, s["codigo"], 9, True, MUT)
                doc.text(M + cw_ + 7, y[0] + 14, s["nome"] + (" (continuação)" if cont else ""), 14, True, FG)
            doc.text(M + W, y[0] + 14, s["resumo"], 9, False, MUT, "direita")
            doc.row(M, y[0] + 22, M + W, y[0] + 22, A, 1.5)
            y[0] += 30
            # os títulos das colunas
            cols = ([(x_code, "CÓDIGO", "esquerda"), (x_name, "CONSUMÍVEL", "esquerda"), (x_qty, "CATEGORIA", "direita"), (x_val, "DURAÇÃO", "direita")]
                    if s.get("cons") else
                    [(x_code, "CÓDIGO", "esquerda"), (x_name, "ITEM", "esquerda")] + ([(x_zone, "ZONA", "esquerda")] if s["zonas"] else [])
                    + [(x_qty, "QTD.", "direita"), (x_val, "VALOR", "direita")])
            if not cont:
                doc.begin("Table")
            with doc.tag("TR", cell="TH"):
                for xx, t, al in cols:
                    doc.text(xx, y[0] + 6, t, 7, True, MUT, al, space=0.6)
            y[0] += 10
        with_photo = d["fotos"]
        x_code = M + (PHOTO + 10 if with_photo else 0)
        x_name = x_code + 56
        x_val = M + W
        x_qty = x_val - 92
        x_zone = x_qty - 86
        name_width = (x_zone if s["zonas"] else x_qty - (64 if s.get("cons") else 0)) - x_name - 22
        ready_items = []
        for it in s["itens"]:
            rows = pdf.break_text(it["nome"], name_width, 10.5)[:3]
            det = pdf.break_text(it["detalhes"], name_width, 8.5)[:2] if it["detalhes"] else []
            ready_items.append((it, rows, det, max(PHOTO + 8 if with_photo else 0, 8 + len(rows) * 13 + len(det) * 10.5 + 6, 32 if it.get("fim") else 0)))
        # O título leva o primeiro item, e o total fica com a última linha: sozinho na folha, não diria de qual cômodo é
        fits(max(80, 40 + (ready_items[0][3] if ready_items else 0) + (TOTAL if len(ready_items) < 2 else 0)))
        head()
        for k, (it, rows, det, h) in enumerate(ready_items):
            if k and y[0] + h + (TOTAL if k == len(ready_items) - 1 else 0) > END:
                new_item()
                with doc.artifact():  # o título e as colunas de novo são só para os olhos
                    head(True)
            doc.begin("TR", "TD")
            if with_photo:
                jpg = read_photo(it["foto"]) if it["foto"] else None
                with doc.tag("Figure", alt=f"Foto de {it['nome']}"):
                    saiu_foto = jpg and doc.image(M, y[0] + 4, PHOTO, PHOTO, jpg, radius=4)
                if not saiu_foto:
                    doc.rectangle(M, y[0] + 4, PHOTO, PHOTO, background=LIN2, radius=4)
            doc.text(x_code, y[0] + 15, it["codigo"], 8.5, True, MUT)
            doc.end()
            doc.begin("TD")
            for j, t in enumerate(rows):
                doc.text(x_name, y[0] + 15 + j * 13, t, 10.5, False, FG)
            for j, t in enumerate(det):
                doc.text(x_name, y[0] + 13 + len(rows) * 13 + j * 10.5, t, 8.5, False, MUT)
            doc.end()
            if s.get("cons"):
                doc.text(x_qty, y[0] + 15, pdf.cut(it["cat"], 110, 9), 9, False, MUT, "direita")
                with doc.tag("TD"):
                    doc.text(x_val, y[0] + 15, it["dur"], 9.5, True, FG, "direita")
                    if it["fim"]:  # A data, como na tela: até quando dura ou quando vence
                        doc.text(x_val, y[0] + 26, it["fim"], 8.5, False, MUT, "direita")
            else:
                if s["zonas"]:
                    doc.text(x_zone, y[0] + 15, pdf.cut(it["zona"], 80, 9), 9, False, FG)
                doc.text(x_qty, y[0] + 15, it["qtd"], 9.5, False, FG, "direita")
                doc.text(x_val, y[0] + 15, brl(it["valor"]), 10, True, FG, "direita")
            doc.end()
            y[0] += h
            doc.row(x_code if with_photo else M, y[0], M + W, y[0], LIN2, 0.6)
        doc.end()  # a tabela
        with doc.tag("P"):
            doc.text(M, y[0] + 16, "Total dos consumíveis" if s.get("cons") else ("Total dos bens" if s["bens"] else "Subtotal"), 10, True, FG)
            doc.text(M + W, y[0] + 16, s["resumo"] if s.get("cons") else brl(s["total"]), 10.5, True, FG, "direita")
        y[0] += 36

    # Na ordem da casa. Os gráficos seguidos ficam juntos no mosaico (um cartão sem nada para mostrar não os separa)
    together_list, has_left = [], False
    for c in d["cartoes"]:
        mine_list = [g for g in d["graficos"] if g["id"] == c]
        sections = [s for s in d["secoes"] if c == ("cons" if s.get("cons") else "bens" if s["bens"] else "comodos")]
        alone = bool(c == "kpis" or c == "valor" and d.get("valor") or sections)
        has_left = has_left or alone or bool(mine_list)
        together_list += mine_list
        if not alone:
            continue
        as_mosaic(together_list)
        together_list = []
        if c == "kpis":
            numbers()
        elif c == "valor":
            where_value()
        for s in sections:
            section(s)
    as_mosaic(together_list)
    if d.get("vazio", not d["secoes"]):  # a casa sem nenhum item (sem o Mostrar itens, as seções não vêm e a frase não aparece)
        doc.text(M, y[0] + 12, d["vazio_diz"], 11, False, MUT)
    elif not has_left:
        doc.text(M, y[0] + 12, "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.", 11, False, MUT)
    pdf_parts.foot(doc, M, doc.page_width - M, A, T)
    return doc.bytes()

"""A etiqueta de um cômodo ou de uma zona: folhas A4 com o nome grande, o código do cômodo e o QR Code que abre a lista no Home Assistant. Os
tamanhos e o lugar de cada uma são os das folhas de etiqueta A4 de 21, 8 e 2 por folha; na folha comum, o contorno claro mostra onde recortar."""
import ipaddress
import re
import urllib.parse

from shared import pdf
from shared import qr

MM = 72 / 25.4  # um milímetro, em pontos
GAP = 2.5       # entre uma coluna e a outra
MAX = 200       # etiquetas de uma vez
# (largura, altura, colunas, linhas, o quadro do QR Code com a margem clara dele, a beirada), em milímetros; e as letras (em pontos):
# a maior e a menor do nome, o código, o cômodo de uma zona
SIZES = {
    "pequena": ((63.5, 38.1, 3, 7, 33, 3), (15, 7, 8, 7.5)),
    "media": ((99.1, 67.7, 2, 4, 55, 5), (25, 10, 11, 10.5)),
    "grande": ((199.6, 143.5, 1, 2, 108, 12), (54, 18, 20, 18)),
}
ADDRESS_RE = re.compile(r"https?://(?:[A-Za-z0-9_](?:[A-Za-z0-9_.-]{0,250}[A-Za-z0-9])?|\[[0-9A-Fa-f:.]{2,45}\])(?::\d{1,5})?")
AT_HOME = (".local", ".lan", ".home", ".internal", ".localdomain", ".home.arpa", ".fritz.box")


def clean_address(v):
    """«https://casa.exemplo.com/» → sem a barra do fim; "" se não for só o protocolo, o nome e a porta."""
    v = str(v or "").strip().rstrip("/")
    return v if ADDRESS_RE.fullmatch(v) else ""


def _ip(url):
    try:
        return ipaddress.ip_address(urllib.parse.urlsplit(url).hostname or "")
    except ValueError:
        return None


def only_here(url):
    """O endereço que só vale no próprio aparelho (localhost): num celular, abriria o celular."""
    ip, name = _ip(url), urllib.parse.urlsplit(url).hostname or ""
    return name == "localhost" or name.endswith(".localhost") or bool(ip and (ip.is_loopback or ip.is_unspecified))


def only_at_home(url):
    """O endereço que só abre na rede da casa: um IP de dentro, um nome sem ponto ou um .local."""
    ip, name = _ip(url), (urllib.parse.urlsplit(url).hostname or "").lower()
    return not ip.is_global if ip else "." not in name or name.endswith(AT_HOME)


def addresses(*findings):
    """[{url, casa}] sem repetidos e sem os que não servem, na ordem recebida, os que abrem fora de casa primeiro."""
    out = []
    for v in findings:
        u = clean_address(v)
        if u and not only_here(u) and u.lower() not in [e["url"].lower() for e in out]:
            out.append({"url": u, "casa": only_at_home(u)})
    return sorted(out, key=lambda e: e["casa"])


def link(base, full_path, room, zone=""):
    """O endereço de uma lista: o do app no Home Assistant (o do Atalho no celular) com o cômodo e a zona."""
    return f"{base}{full_path}/comodo/{room}" + (f"/zona/{urllib.parse.quote(zone, safe='')}" if zone else "")


def per_sheet(dimension):
    (_, _, cols, lins, _, _), _ = SIZES[dimension]
    return cols * lins


def fits(text, wid, alt, larger, smaller):
    """(tamanho, linhas) da maior letra em que o nome cabe sem partir palavra, em até 3 linhas enquanto a letra é grande; na menor,
    o que sobra sai com «…»."""
    t = larger
    while t > smaller:
        rows = pdf.break_text(text, wid, t, True)
        if (len(rows) <= 3 or t <= larger * 0.6) and len(rows) * t * 1.14 <= alt and max(pdf.width(x, t, True) for x in rows) <= wid:
            return t, rows
        t = round(t - 0.5, 1)
    rows, n = pdf.break_text(text, wid, smaller, True), max(1, int(alt / (smaller * 1.14)))
    if len(rows) > n:
        rows = [*rows[:n - 1], " ".join(rows[n - 1:])]
    return smaller, [pdf.cut(x, wid, smaller, True) for x in rows]


def generate_pdf(tags, dimension="media", how_many_of=1):
    """etiquetas: [{nome, comodo (só na de uma zona), codigo, url}]; quantas de cada uma, uma depois da outra."""
    (lw, lh, cols, lins, side, edge), (larger, smaller, t_code, t_sub) = SIZES[dimension]
    doc = pdf.Document("Etiqueta · InventarIA", "InventarIA")
    ink, gray, border, background = (pdf.rgb_color(c) for c in ("#141a22", "#5b6573", "#d5dae1", "#f6f7f9"))
    w, h, q, b = lw * MM, lh * MM, side * MM, edge * MM
    x0 = (doc.page_width - (cols * lw + (cols - 1) * GAP) * MM) / 2
    y0 = (doc.page_height - lins * h) / 2
    ready = [(e, qr.bands(m), len(m)) for e in tags for m in [qr.matrix(e["url"])]]
    for n, (e, bands, modules) in enumerate(p for p in ready for _ in range(how_many_of)):
        k = n % (cols * lins)
        if n and not k:
            doc.add_new_page()
        x, y = x0 + (k % cols) * (lw + GAP) * MM, y0 + (k // cols) * h
        doc.rectangle(x, y, w, h, border=border, esp=0.4, radius=2 * MM)
        # o QR Code à direita, com 4 quadradinhos de margem clara em volta
        u, qx, qy = q / (modules + 8), x + w - q - (b - 3 * MM) / 2, y + (h - q) / 2
        with doc.tag("Figure", alt=f"QR Code da etiqueta {e['codigo']}"):
            for fx, fy, fw in bands:
                doc.rectangle(qx + (fx + 4) * u, qy + (fy + 4) * u, fw * u, u * 1.02, background=ink)
        # à esquerda, o código, o nome na maior letra que cabe e, numa zona, o cômodo
        tx, tw = x + b, qx - (x + b)
        alt_code, alt_sub = t_code * 1.75, t_sub * 1.5 if e.get("comodo") else 0
        gap = t_code * 0.75
        t, rows = fits(e["nome"], tw, h - 2 * b - alt_code - gap - alt_sub, larger, smaller)
        ty = y + (h - (alt_code + gap + len(rows) * t * 1.14 + alt_sub)) / 2
        doc.rectangle(tx, ty, pdf.width(e["codigo"], t_code, True) + t_code * 1.1, alt_code, border=border, background=background, radius=t_code * 0.4)
        doc.text(tx + t_code * 0.55, ty + t_code * 1.23, e["codigo"], t_code, True, gray)
        ty += alt_code + gap
        doc.begin("P")
        for row in rows:
            doc.text(tx, ty + t * 0.86, row, t, True, ink)
            ty += t * 1.14
        doc.end()
        if e.get("comodo"):
            doc.text(tx, ty + t_sub * 1.15, pdf.cut(e["comodo"], tw, t_sub), t_sub, False, gray)
    return doc.bytes()

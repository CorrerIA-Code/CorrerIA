"""Um PDF simples, feito à mão: páginas A4 com texto (Helvetica e Helvetica-Bold, que todo leitor de PDF tem), linhas, retângulos, figuras e
fotos JPG. Para os relatórios, que precisam ser um arquivo para baixar: o app do Home Assistant no Android não imprime nem salva PDF pela
página.

Os acentos do português entram pela codificação WinAnsi (cp1252). As setas e os sinais de conta que a Helvetica não tem saem com a
Symbol, e o emoji, que nenhuma das duas tem, sai do texto (legivel).

O arquivo sai marcado para o leitor de tela (pdf_tags.py): a língua, o título, os títulos em níveis, as tabelas e as figuras."""
import hashlib
import itertools
import math
import re
import unicodedata
import zlib

from shared import other_letters
from shared.pdf_tags import Tags, catalog

A4 = (595.28, 841.89)

# larguras (em milésimos do tamanho da letra) dos caracteres de 32 a 126, das métricas oficiais da Adobe
_W = {
    False: [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556,
            556, 556, 278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
            667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556, 278, 556,
            556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584],
    True: [278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556,
           556, 556, 333, 333, 584, 584, 584, 611, 975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
           667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556, 333, 556, 611, 556, 611, 556, 333, 611,
           611, 278, 278, 556, 278, 889, 611, 611, 611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584],
}
_EXTRA = {"·": 278, "…": 1000, "—": 1000, "–": 556, "º": 365, "ª": 370, "°": 400, "€": 556, "“": 333, "”": 333, "‘": 222, "’": 222,
          "•": 350, "‹": 333, "›": 333, "™": 1000, "×": 584, "\xa0": 278}
# os sinais que a Helvetica não tem e a Symbol tem (outra letra que todo leitor de PDF traz): o código e a largura
_SYMBOL = {"→": (174, 987), "←": (172, 987), "↑": (173, 603), "↓": (175, 603), "↔": (171, 1042), "≥": (179, 549), "≤": (163, 549),
           "≠": (185, 549), "∞": (165, 713)}
# os sinais que só a ZapfDingbats tem (a outra letra de desenhos que todo leitor de PDF traz)
_DINGBATS = {"✓": (51, 755), "✔": (52, 846), "✕": (53, 762), "✖": (54, 761), "✗": (55, 571), "✘": (56, 677), "★": (72, 816), "☆": (73, 823)}
_SIGNS = {**_SYMBOL, **_DINGBATS}
# o que nenhuma das duas tem, trocado por um parecido (o sinal de menos e o "aproximadamente" dos rótulos do app)
_SWAPS = str.maketrans({**{i: " " for i in range(32)}, "−": "–", "≈": "~", "‐": "-", "‑": "-", "⁄": "/", "′": "'", "″": '"',
                         "⋯": "…", "‣": "•", "◦": "•", "▪": "•", "●": "•", "\xad": None})
_HAS = frozenset(bytes([*range(32, 127), *range(128, 256)]).decode("cp1252", "ignore")) | set(_SIGNS)
_NO_LETTER = {"So", "Sk", "Mn", "Me", "Cf", "Cc", "Cs", "Co", "Cn"}  # o emoji, os desenhos e as marcas que não aparecem


def readable(text):
    """O texto como o PDF consegue escrever: o sinal sem letra vira um parecido, a letra de fora perde o enfeite («ș» vira
    «s») e o emoji sai com o espaço dele. O russo, o grego, o coreano e
    o japonês saem nas letras comuns (other_letters.py)."""
    t = unicodedata.normalize("NFC", str(text)).translate(_SWAPS)
    if _HAS.issuperset(t):
        return t
    t = other_letters.spell(t, _HAS)
    letters = []
    for c in t:
        if c not in _HAS:
            b = "".join(x for x in unicodedata.normalize("NFKD", c).translate(_SWAPS) if not unicodedata.combining(x))
            if b and _HAS.issuperset(b):
                c = b
            else:
                c = "\0" if unicodedata.category(c) in _NO_LETTER else "?"  # "\0": o lugar do que sai
        letters.append(c)

    def space(m):  # entre duas palavras fica um espaço; no começo e no fim do texto, nenhum
        middle = 0 < m.start() and m.end() < len(m.string)
        return " " if m[1] and m[2] or middle and (m[1] or m[2]) else ""
    return re.sub(r"( ?)\0(?:[\0 ]*\0)?( ?)", space, "".join(letters))


def width(text, size, bold=False):
    """Largura do texto em pontos."""
    t = 0
    for c in readable(text):
        o = ord(c)
        if 32 <= o <= 126:
            t += _W[bold][o - 32]
        elif c in _EXTRA:
            t += _EXTRA[c]
        elif c in _SIGNS:
            t += _SIGNS[c][1]
        else:  # letra acentuada: a largura da letra sem acento
            b = unicodedata.normalize("NFD", c)[:1]
            t += _W[bold][ord(b) - 32] if b and 32 <= ord(b) <= 126 else 556
    return t * size / 1000


def cut(text, wid, size, bold=False):
    """O texto inteiro se couber; senão, cortado com "…"."""
    text = str(text)
    if width(text, size, bold) <= wid:
        return text
    while text and width(text + "…", size, bold) > wid:
        text = text[:-1]
    return text.rstrip() + "…"


def break_text(text, wid, size, bold=False):
    """O texto em linhas que cabem na largura (quebra nos espaços)."""
    rows = []
    for pair in str(text).split("\n"):
        current = ""
        for p in pair.split(" "):
            tries_to = (current + " " + p).strip()
            if current and width(tries_to, size, bold) > wid:
                rows.append(current)
                current = p
            else:
                current = tries_to
        rows.append(current)
    return rows


def jpeg_info(data):
    """(largura, altura, componentes) de um JPG, ou None se não for um."""
    if not data or data[:2] != b"\xff\xd8":
        return None
    i, n = 2, len(data)
    while i + 9 < n:
        if data[i] != 0xFF:
            i += 1
            continue
        m = data[i + 1]
        if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7 or m == 0xFF:
            i += 1 if m == 0xFF else 2
            continue
        size = int.from_bytes(data[i + 2:i + 4], "big")
        if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
            alt, wid, comp = int.from_bytes(data[i + 5:i + 7], "big"), int.from_bytes(data[i + 7:i + 9], "big"), data[i + 9]
            return (wid, alt, comp) if wid and alt and comp in (1, 3, 4) else None
        i += 2 + size
    return None


def rgb_color(hexa):
    h = str(hexa or "").lstrip("#")
    if len(h) != 6:
        return (0, 0, 0)
    try:
        return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return (0, 0, 0)


def _text_of_pdf(s):
    b = readable(s).encode("cp1252", "replace")
    return b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


# ---------- os ícones da tela no PDF: um ícone de traço de 24 x 24 (os mesmos do app) em curvas do PDF. Vale path (com os arcos), circle, ellipse,
# rect (com os cantos), line, polyline e polygon; a forma com fill fica cheia, com stroke="none" sem o traço.
_SVG_NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_SVG_ARC = re.compile(r"[\s,]*(NUM)[\s,]*(NUM)[\s,]*(NUM)[\s,]*([01])[\s,]*([01])[\s,]*(NUM)[\s,]*(NUM)".replace("NUM", _SVG_NUM.pattern))  # os dois sinais podem vir colados: «0 012 2»
_SVG_CMD = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])([^MmLlHhVvCcSsQqTtAaZz]*)")
_SVG_ATTR = re.compile(r'([a-zA-Z][\w-]*)\s*=\s*"([^"]*)"')
_SVG_TAG = re.compile(r"<(path|circle|rect|line|polyline|polygon|ellipse)\b([^>]*)/?>")


def _arc_svg(x1, y1, rx, ry, label_text, big, schedule, x2, y2):
    """Um arco elíptico do SVG em curvas de Bézier cúbicas: [(c1x, c1y, c2x, c2y, x, y)]."""
    if (x1, y1) == (x2, y2):
        return []
    if rx == 0 or ry == 0:
        return [(x1, y1, x2, y2, x2, y2)]
    rx, ry = abs(rx), abs(ry)
    fi = math.radians(label_text % 360)
    cf, sf = math.cos(fi), math.sin(fi)
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    x1p, y1p = cf * dx + sf * dy, -sf * dx + cf * dy
    lam = x1p * x1p / (rx * rx) + y1p * y1p / (ry * ry)
    if lam > 1:
        k = math.sqrt(lam)
        rx, ry = rx * k, ry * k
    num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    co = math.sqrt(max(0.0, num / den)) if den else 0.0
    if big == schedule:
        co = -co
    cxp, cyp = co * rx * y1p / ry, -co * ry * x1p / rx
    cx, cy = cf * cxp - sf * cyp + (x1 + x2) / 2, sf * cxp + cf * cyp + (y1 + y2) / 2

    def ang(ux, uy, vx, vy):
        a = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
        return a

    t1 = ang(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dt = ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not schedule and dt > 0:
        dt -= 2 * math.pi
    elif schedule and dt < 0:
        dt += 2 * math.pi
    n = max(1, math.ceil(abs(dt) / (math.pi / 2) - 1e-9))
    step = dt / n
    k = 4 / 3 * math.tan(step / 4)
    out = []
    t = t1
    for _ in range(n):
        c1, s1 = math.cos(t), math.sin(t)
        c2, s2 = math.cos(t + step), math.sin(t + step)
        p = [(c1 - k * s1, s1 + k * c1), (c2 + k * s2, s2 - k * c2), (c2, s2)]
        pts = []
        for ex, ey in p:
            ex, ey = ex * rx, ey * ry
            pts += [cf * ex - sf * ey + cx, sf * ex + cf * ey + cy]
        out.append(tuple(pts))
        t += step
    return out


def svg_path(d):
    """O d de um path do SVG em [('m'|'l'|'c'|'h', números)], tudo absoluto (Q, T, S, H, V e A viram C e L)."""
    ops, x, y, sx, sy = [], 0.0, 0.0, 0.0, 0.0
    lc = None  # o último ponto de controle (para o S e o T) e de que tipo
    for cmd, rest in _SVG_CMD.findall(d):
        rel = cmd.islower()
        C = cmd.upper()
        nums = [float(n) for n in (itertools.chain.from_iterable(_SVG_ARC.findall(rest)) if C == "A" else _SVG_NUM.findall(rest))]
        if C == "Z":
            ops.append(("h", ()))
            x, y, lc = sx, sy, None
            continue
        size = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7}[C]
        prim = True
        while len(nums) >= size:
            a, nums = nums[:size], nums[size:]
            if C == "M":
                nx, ny = (x + a[0], y + a[1]) if rel else (a[0], a[1])
                if prim:
                    ops.append(("m", (nx, ny)))
                    sx, sy = nx, ny
                else:
                    ops.append(("l", (nx, ny)))
                x, y, lc = nx, ny, None
            elif C in ("L", "H", "V"):
                if C == "L":
                    nx, ny = (x + a[0], y + a[1]) if rel else (a[0], a[1])
                elif C == "H":
                    nx, ny = (x + a[0] if rel else a[0]), y
                else:
                    nx, ny = x, (y + a[0] if rel else a[0])
                ops.append(("l", (nx, ny)))
                x, y, lc = nx, ny, None
            elif C in ("C", "S"):
                if C == "C":
                    p = [a[i] + (x if i % 2 == 0 else y) if rel else a[i] for i in range(6)]
                else:
                    p = [a[i] + (x if i % 2 == 0 else y) if rel else a[i] for i in range(4)]
                    p = [*((2 * x - lc[1][0], 2 * y - lc[1][1]) if lc and lc[0] == "c" else (x, y)), *p]
                ops.append(("c", (p[0], p[1], p[2], p[3], p[4], p[5])))
                lc = ("c", (p[2], p[3]))
                x, y = p[4], p[5]
            elif C in ("Q", "T"):
                if C == "Q":
                    q = [a[i] + (x if i % 2 == 0 else y) if rel else a[i] for i in range(4)]
                    qc, end = (q[0], q[1]), (q[2], q[3])
                else:
                    end = (x + a[0], y + a[1]) if rel else (a[0], a[1])
                    qc = (2 * x - lc[1][0], 2 * y - lc[1][1]) if lc and lc[0] == "q" else (x, y)
                c1 = (x + 2 / 3 * (qc[0] - x), y + 2 / 3 * (qc[1] - y))
                c2 = (end[0] + 2 / 3 * (qc[0] - end[0]), end[1] + 2 / 3 * (qc[1] - end[1]))
                ops.append(("c", (c1[0], c1[1], c2[0], c2[1], end[0], end[1])))
                lc = ("q", qc)
                x, y = end
            else:  # A
                fx, fy = (x + a[5], y + a[6]) if rel else (a[5], a[6])
                for sec in _arc_svg(x, y, a[0], a[1], a[2], bool(a[3]), bool(a[4]), fx, fy):
                    ops.append(("c", sec))
                x, y, lc = fx, fy, None
            prim = False
            if C == "M":
                C = "L"  # os pares depois do primeiro de um M são linhas
                size = 2
    return ops


def _circle_svg(cx, cy, rx, ry):
    k = 0.5523
    return [("m", (cx + rx, cy)), ("c", (cx + rx, cy + k * ry, cx + k * rx, cy + ry, cx, cy + ry)),
            ("c", (cx - k * rx, cy + ry, cx - rx, cy + k * ry, cx - rx, cy)), ("c", (cx - rx, cy - k * ry, cx - k * rx, cy - ry, cx, cy - ry)),
            ("c", (cx + k * rx, cy - ry, cx + rx, cy - k * ry, cx + rx, cy)), ("h", ())]


def svg_shapes(svg):
    """As formas de dentro de um ícone (o miolo do <svg>, ou o <svg> inteiro), na ordem: [(operações, cheia, com traço)]."""
    item_list = []
    for tag, attrs in _SVG_TAG.findall(svg):
        a = {k: v for k, v in _SVG_ATTR.findall(attrs)}
        f = lambda k, p=0.0: float(a.get(k, p))
        out = []
        if tag == "path":
            out += svg_path(a.get("d", ""))
        elif tag == "circle":
            out += _circle_svg(f("cx"), f("cy"), f("r"), f("r"))
        elif tag == "ellipse":
            out += _circle_svg(f("cx"), f("cy"), f("rx"), f("ry"))
        elif tag == "line":
            out += [("m", (f("x1"), f("y1"))), ("l", (f("x2"), f("y2")))]
        elif tag in ("polyline", "polygon"):
            p = [float(n) for n in _SVG_NUM.findall(a.get("points", ""))]
            pts = list(zip(p[0::2], p[1::2]))
            if pts:
                out += [("m", pts[0])] + [("l", q) for q in pts[1:]] + ([("h", ())] if tag == "polygon" else [])
        else:  # rect
            x, y, w, h = f("x"), f("y"), f("width"), f("height")
            r = f("rx", f("ry", 0))
            if r:
                d = (f"M{x + r} {y}H{x + w - r}A{r} {r} 0 0 1 {x + w} {y + r}V{y + h - r}A{r} {r} 0 0 1 {x + w - r} {y + h}"
                     f"H{x + r}A{r} {r} 0 0 1 {x} {y + h - r}V{y + r}A{r} {r} 0 0 1 {x + r} {y}Z")
                out += svg_path(d)
            else:
                out += [("m", (x, y)), ("l", (x + w, y)), ("l", (x + w, y + h)), ("l", (x, y + h)), ("h", ())]
        full_screen = a.get("fill", "none") not in ("none", "")
        item_list.append((out, full_screen, a.get("stroke", "") != "none"))
    return item_list


class Document:
    """Páginas A4 (em pé ou deitadas). As posições são em pontos, com y contado de cima para baixo (como numa tela)."""

    def __init__(self, title="", author="GerencIA", horizontal=False):
        self.title, self.author = title, author
        self.dimension = (A4[1], A4[0]) if horizontal else A4
        self.pages = []
        self.image_list = []  # (bytes do JPG, (largura, altura, componentes)), na ordem: /Im1, /Im2...
        self._img_k = {}
        self.current = 0  # a página em que se desenha
        self.tags = Tags()  # o que o leitor de tela lê
        self.tag, self.artifact, self.begin, self.end = self.tags.tag, self.tags.artifact, self.tags.begin, self.tags.end
        self.add_new_page()

    @property
    def page_width(self):
        return self.dimension[0]

    @property
    def page_height(self):
        return self.dimension[1]

    def add_new_page(self):
        self.pages.append([])
        self.tags.new_page()
        self.current = len(self.pages) - 1

    def go_to_pos(self, k):
        """Volta a desenhar numa página já criada (k a partir de 0), para o rodapé com "Página k de n"."""
        self.current = k

    def _op(self, s, is_text=False, tag=None):
        self.pages[self.current].append(s if isinstance(s, bytes) else s.encode("ascii"))
        self.tags.put(self.current, is_text, tag)

    def text(self, x, y, s, size=10, bold=False, color=(0, 0, 0), align="esquerda", space=0, tag=None):
        """y é a linha de base do texto. alinhar: esquerda, direita (x é a ponta direita) ou centro. espaco: pontos entre
        as letras (como o letter-spacing). tag: o que ele é para o leitor de tela (H1, H2, TH…); sem ela, um parágrafo."""
        s = "" if s is None else readable(s)
        if not s:
            self.tags.blank_cell()
            return
        w = width(s, size, bold) + space * max(0, len(s) - 1)
        if align == "direita":
            x -= w
        elif align == "centro":
            x -= w / 2
        r, g, b = color
        tc = f"{space:.2f} Tc " if space else ""
        letter = f"/{'F2' if bold else 'F1'} {size:.2f} Tf"
        parts = []
        for signal, cs in itertools.groupby(s, lambda c: "F3" if c in _SYMBOL else "F4" if c in _DINGBATS else ""):
            if signal:  # a letra troca para a dos sinais e volta
                parts.append(f"/{signal} {size:.2f} Tf (".encode("ascii") + bytes(_SIGNS[c][0] for c in cs) + f") Tj {letter}".encode("ascii"))
            else:
                parts.append(b"(" + _text_of_pdf("".join(cs)) + b") Tj")
        op = (f"BT {letter} {tc}{r:.3f} {g:.3f} {b:.3f} rg {x:.2f} {self.dimension[1] - y:.2f} Td ".encode("ascii") + b" ".join(parts) + b" ET")
        # o espaço entre as letras fica no estado gráfico: q … Q o devolve para os próximos textos
        self._op(b"q " + op + b" Q" if space else op, True, tag)

    def row(self, x1, y1, x2, y2, color=(0, 0, 0), esp=0.5):
        r, g, b = color
        self._op(f"{r:.3f} {g:.3f} {b:.3f} RG {esp:.2f} w {x1:.2f} {self.dimension[1] - y1:.2f} m {x2:.2f} {self.dimension[1] - y2:.2f} l S")

    def rectangle(self, x, y, w, h, border=None, background=None, esp=0.6, radius=0):
        """Retângulo com o canto de cima à esquerda em (x, y); raio arredonda os cantos."""
        ops = []
        if background:
            ops.append("{:.3f} {:.3f} {:.3f} rg".format(*background))
        if border:
            ops.append("{:.3f} {:.3f} {:.3f} RG {:.2f} w".format(*border, esp))
        b = self.dimension[1] - y - h  # a base, contada de baixo (como o PDF conta)
        r = max(0, min(radius, w / 2, h / 2))
        if r:
            k = r * 0.5523  # o arco de um quarto de círculo em curva de Bézier
            ops.append(" ".join([
                f"{x + r:.2f} {b:.2f} m", f"{x + w - r:.2f} {b:.2f} l",
                f"{x + w - r + k:.2f} {b:.2f} {x + w:.2f} {b + r - k:.2f} {x + w:.2f} {b + r:.2f} c", f"{x + w:.2f} {b + h - r:.2f} l",
                f"{x + w:.2f} {b + h - r + k:.2f} {x + w - r + k:.2f} {b + h:.2f} {x + w - r:.2f} {b + h:.2f} c", f"{x + r:.2f} {b + h:.2f} l",
                f"{x + r - k:.2f} {b + h:.2f} {x:.2f} {b + h - r + k:.2f} {x:.2f} {b + h - r:.2f} c", f"{x:.2f} {b + r:.2f} l",
                f"{x:.2f} {b + r - k:.2f} {x + r - k:.2f} {b:.2f} {x + r:.2f} {b:.2f} c", "h"]))
        else:
            ops.append(f"{x:.2f} {b:.2f} {w:.2f} {h:.2f} re")
        ops.append("B" if background and border else "f" if background else "S")
        self._op(" ".join(ops))

    def _rect_path(self, x, y, w, h, radius):
        b = self.dimension[1] - y - h
        r = max(0, min(radius, w / 2, h / 2))
        if not r:
            return f"{x:.2f} {b:.2f} {w:.2f} {h:.2f} re"
        k = r * 0.5523
        return " ".join([
            f"{x + r:.2f} {b:.2f} m", f"{x + w - r:.2f} {b:.2f} l",
            f"{x + w - r + k:.2f} {b:.2f} {x + w:.2f} {b + r - k:.2f} {x + w:.2f} {b + r:.2f} c", f"{x + w:.2f} {b + h - r:.2f} l",
            f"{x + w:.2f} {b + h - r + k:.2f} {x + w - r + k:.2f} {b + h:.2f} {x + w - r:.2f} {b + h:.2f} c", f"{x + r:.2f} {b + h:.2f} l",
            f"{x + r - k:.2f} {b + h:.2f} {x:.2f} {b + h - r + k:.2f} {x:.2f} {b + h - r:.2f} c", f"{x:.2f} {b + r:.2f} l",
            f"{x:.2f} {b + r - k:.2f} {x + r - k:.2f} {b:.2f} {x + r:.2f} {b:.2f} c", "h"])

    def image(self, x, y, w, h, jpg, radius=0):
        """Uma foto JPG na caixa (x, y, w, h), cobrindo a caixa toda (cortada no meio, como object-fit: cover), com os
        cantos arredondados por raio. Devolve False se não for um JPG."""
        info = jpeg_info(jpg)
        if not info:
            return False
        key = hashlib.sha1(jpg).hexdigest()
        if key not in self._img_k:
            self.image_list.append((jpg, info))
            self._img_k[key] = len(self.image_list)
        k = self._img_k[key]
        iw, ih = info[0], info[1]
        esc = max(w / iw, h / ih)
        dw, dh = iw * esc, ih * esc
        dx, dy = x + (w - dw) / 2, y + (h - dh) / 2
        self._op(f"q {self._rect_path(x, y, w, h, radius)} W n {dw:.2f} 0 0 {dh:.2f} {dx:.2f} {self.dimension[1] - dy - dh:.2f} cm /Im{k} Do Q")
        return True

    def polygon(self, point_list, background=(0, 0, 0)):
        """Uma figura cheia pelos pontos [(x, y),...] (y de cima para baixo), como o raio do CorrerIA."""
        if len(point_list) < 3:
            return
        alt = self.dimension[1]
        full_path = " ".join(f"{x:.2f} {alt - y:.2f} {'m' if k == 0 else 'l'}" for k, (x, y) in enumerate(point_list))
        self._op("{:.3f} {:.3f} {:.3f} rg ".format(*background) + full_path + " h f")

    def icon_name(self, x, y, size, svg, color=(0, 0, 0), esp=2.0):
        """Um ícone de 24 x 24 (o miolo do <svg>, como o da tela) na caixa (x, y, tam, tam), com o traço de esp (na escala
        do ícone, como o stroke-width), as pontas e as juntas redondas."""
        s, (r, g, b) = size / 24, color
        parts = [f"q {s:.4f} 0 0 {-s:.4f} {x:.2f} {self.dimension[1] - y:.2f} cm {r:.3f} {g:.3f} {b:.3f} RG {r:.3f} {g:.3f} {b:.3f} rg {esp:.2f} w 1 J 1 j"]
        for ops, full_screen, dash in svg_shapes(svg):
            if not ops or not (full_screen or dash):
                continue
            for op, v in ops:
                parts.append("h" if op == "h" else " ".join(f"{n:.3f}".rstrip("0").rstrip(".") for n in v) + " " + op)
            parts.append("B" if full_screen and dash else "f" if full_screen else "S")
        self._op(" ".join([*parts, "Q"]))

    def board_icon(self, x, y, side, svg, color, background):
        """O ícone num quadrado de cantos redondos (o dos cartões e das seções da tela): o fundo claro e o ícone na cor."""
        self.rectangle(x, y, side, side, background=background, radius=side * 0.27)
        self.icon_name(x + side * 0.2, y + side * 0.2, side * 0.6, svg, color, 2.2)

    def bytes(self):
        objs = []  # objetos na ordem: 1 catálogo, 2 páginas, 3 a 5 fontes, depois (página, conteúdo) de cada página

        def obj(content):
            objs.append(content)
            return len(objs)

        obj(b"")  # o catálogo, preenchido depois
        obj(b"")  # as páginas, preenchido depois
        f1 = obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        f2 = obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
        f3 = obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Symbol >>")
        f4 = obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /ZapfDingbats >>")
        imgs = []
        for jpg, (iw, ih, comp) in self.image_list:
            cs = {1: "/DeviceGray", 3: "/DeviceRGB", 4: "/DeviceCMYK /Decode [1 0 1 0 1 0 1 0]"}[comp]
            imgs.append(obj(("<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace %s /BitsPerComponent 8 /Filter /DCTDecode /Length %d >>\nstream\n"
                             % (iw, ih, cs, len(jpg))).encode("ascii") + jpg + b"\nendstream"))
        xobj = (" /XObject << " + " ".join(f"/Im{k + 1} {n} 0 R" for k, n in enumerate(imgs)) + " >>") if imgs else ""
        kids = []
        for k, ops in enumerate(self.pages):
            data = zlib.compress(self.tags.content(k, ops))
            c = obj(b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(data) + data + b"\nendstream")
            p = obj(("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] /Resources << /Font << /F1 %d 0 R /F2 %d 0 R /F3 %d 0 R /F4 %d 0 R >>%s >> /Contents %d 0 R /StructParents %d /Tabs /S >>"
                     % (self.dimension[0], self.dimension[1], f1, f2, f3, f4, xobj, c, k)).encode("ascii"))
            kids.append(p)
        objs[1] = ("<< /Type /Pages /Kids [%s] /Count %d >>" % (" ".join(f"{k} 0 R" for k in kids), len(kids))).encode("ascii")

        def fill(number, content):
            objs[number - 1] = content
        fill(1, catalog(self.tags.write(lambda: obj(b""), fill, kids)))
        info = obj(b"<< /Title (" + _text_of_pdf(self.title) + b") /Producer (" + _text_of_pdf(self.author) + b") >>")

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        pos = []
        for i, o in enumerate(objs, 1):
            pos.append(len(out))
            out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
        xref = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
        out += b"".join(b"%010d 00000 n \n" % p for p in pos)
        out += b"trailer\n<< /Size %d /Root 1 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, info, xref)
        return bytes(out)

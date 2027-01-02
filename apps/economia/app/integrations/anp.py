"""O preço dos combustíveis pela ANP: o levantamento semanal dos postos, dos dados abertos (as quatro últimas semanas, um CSV com o país
todo). Daqui só se guarda o que é da cidade da casa. A pesquisa é por amostra: nem todo posto aparece toda semana.

O arquivo: separado por ponto e vírgula, com «Estado - Sigla», «Municipio», «Revenda», «Bairro», «Produto», «Data da Coleta»
(DD/MM/AAAA), «Valor de Venda» (vírgula decimal) e «Bandeira». O nome dele não está aqui: a página dos dados abertos diz, embaixo de «Quatro últimas semanas»."""
import html
import re
import unicodedata
import urllib.parse
import urllib.request
from datetime import date, timedelta

from integrations import web

LIMIT = 40 * 1024 * 1024  # o arquivo tem uns 4 MB; bem mais que isso não é ele
MAX_PAGE = 4 * 1024 * 1024
RECENT = re.compile(r"(?i)(?:quatro|4)\s+últimas\s+semanas")
KINDS = ("gasolina", "diesel")  # os dois arquivos: o da gasolina leva o etanol, e o do diesel, o GNV
GAS_KIND = "glp"  # o do botijão de gás; sem ele na página, os outros valem
NEAR = 8  # quantos links depois do título ainda são da lista dele
GAS = "gas de cozinha"  # o botijão de 13 kg, que o arquivo chama de GLP
# como a pessoa fala → o nome do produto no arquivo (sem acento, minúsculo)
PRODUCTS_LIST = (("gasolina", "Gasolina"), ("gasolina aditivada", "Gasolina aditivada"), ("etanol", "Etanol"), ("diesel", "Diesel"),
            ("diesel s10", "Diesel S10"), ("gnv", "GNV"), (GAS, "Gás de cozinha"))
CAR_FUELS = tuple(p for p in PRODUCTS_LIST if p[0] != GAS)
NICKNAMES = {"alcool": "etanol", "aditivada": "gasolina aditivada", "gasolina comum": "gasolina", "comum": "gasolina", "s10": "diesel s10",
            "diesel s-10": "diesel s10", "oleo diesel": "diesel", "gas natural": "gnv", "gas natural veicular": "gnv", "gas veicular": "gnv", "gas do carro": "gnv",
            **dict.fromkeys(("gas", "glp", "glp p13", "gas glp", "p13", "botijao", "botijao de gas", "gas de botijao", "botijao de gas de cozinha", "bujao", "bujao de gas"), GAS)}


def key(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 -]", " ", s)).strip()


def product(v):
    """O produto como o arquivo chama (em chave), pelo jeito que a pessoa fala; "" se não é um deles."""
    k = key(v)
    k = NICKNAMES.get(k, k)
    return k if k in dict(PRODUCTS_LIST) else ""


def product_name(k):
    return dict(PRODUCTS_LIST).get(k, str(k).capitalize())


def files_in_page(text, page):
    """[os endereços dos arquivos das quatro últimas semanas], pelos links que a página põe embaixo do título: o da gasolina, o do diesel e, quando a
    página o tem, o do botijão. ValueError sem um dos dois primeiros."""
    text = html.unescape(text)
    out = []
    for title in RECENT.finditer(text):
        links = re.findall(r"""(?is)<a\b[^>]*?\bhref\s*=\s*["']([^"'<>]{1,500})["'][^>]*>(.*?)</a>""", text[title.end():title.end() + 20000])[:NEAR]
        urls = [(urllib.parse.urljoin(page, url.strip()), key(re.sub(r"<[^>]*>", " ", name) + " " + url.rsplit("/", 1)[-1])) for url, name in links]
        *out, gas = [next((url for url, name in urls if kind in name and _is_file(url, page)), "") for kind in (*KINDS, GAS_KIND)]
        if all(out):
            return [*out, gas] if gas else out
    raise ValueError("não achei os arquivos das quatro últimas semanas na página da ANP")


def _is_file(url, page):
    """Um CSV do mesmo site da página."""
    a, b = urllib.parse.urlsplit(url), urllib.parse.urlsplit(page)
    return (a.scheme, a.netloc) == (b.scheme, b.netloc) and a.path.lower().endswith(".csv") and not a.query


def find_files(page, timeout=30):
    req = urllib.request.Request(page, headers={"User-Agent": "EconomIA (Home Assistant)", "Accept": "text/html,*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return files_in_page(web._read_it(r, MAX_PAGE).decode("utf-8", "replace"), page)


def _columns(hdr):
    names = [key(c) for c in hdr]
    find = lambda *parts: next((i for i, n in enumerate(names) if all(p in n for p in parts)), None)  # noqa: E731
    return {"uf": find("estado"), "cidade": find("municipio"), "posto": find("revenda"), "bairro": find("bairro"),
            "rua": find("nome", "rua"), "numero": find("numero"), "produto": find("produto"), "data": find("data"),
            "preco": find("valor", "venda"), "bandeira": find("bandeira")}


def _data(v):
    m = re.match(r"^\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*$", str(v or ""))
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat() if m else ""
    except ValueError:
        return ""


def _price(v, kind=""):
    """O preço do litro ou, no botijão, o dele inteiro; 0 fora do que faz sentido."""
    try:
        n = float(str(v or "").strip().replace(".", "").replace(",", ".")) if "," in str(v) else float(str(v).strip())
    except ValueError:
        return 0.0
    lowest, highest = (30, 500) if kind == GAS else (0.5, 50)
    return round(n, 3) if lowest <= n <= highest else 0.0


def read(rows, city, uf, other_ones=()):
    """As linhas do arquivo (um iterável de texto) que são da cidade: [{posto, bairro, rua, bandeira, produto, data, preco}]. outras: as cidades
    vizinhas do mesmo estado que o mapa achou no raio; as linhas delas levam a `cidade`."""
    cid, est = key(city), key(uf)
    neighbors = {key(o) for o in other_ones or ()} - {cid}
    col, out = None, []
    for raw in rows:
        fields = [c.strip().strip('"').strip() for c in str(raw).rstrip("\r\n").lstrip("﻿").split(";")]
        if col is None:
            c = _columns(fields)
            if None not in (c["uf"], c["cidade"], c["produto"], c["data"], c["preco"]):
                col = c
            continue
        grab = lambda k: fields[col[k]] if col[k] is not None and col[k] < len(fields) else ""  # noqa: E731
        c = key(grab("cidade"))
        if (c != cid and c not in neighbors) or (est and key(grab("uf")) != est):
            continue
        p, dt = product(grab("produto")) or key(grab("produto")), _data(grab("data"))
        pr = _price(grab("preco"), p)
        if not p or not dt or not pr:
            continue
        street = " ".join(x for x in (grab("rua").title(), grab("numero")) if x)
        out.append({"posto": grab("posto").title()[:80], "bairro": grab("bairro").title()[:40], "rua": street[:80], "bandeira": grab("bandeira").title()[:30],
                    "produto": p, "data": dt, "preco": pr})
        if c != cid:
            out[-1]["cidade"] = grab("cidade").title()[:60]
    if col is None:
        raise ValueError("O arquivo da ANP veio num formato que eu não conheço.")
    return out


def download(url, city, uf, timeout=60, other_ones=()):
    """Lê o arquivo da ANP linha a linha (sem guardar o país todo) e devolve só as linhas da cidade."""
    req = urllib.request.Request(url, headers={"User-Agent": "EconomIA (Home Assistant)", "Accept": "text/csv,*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        read_data = [0]

        def rows():
            for b in r:
                read_data[0] += len(b)
                if read_data[0] > LIMIT:
                    raise ValueError("O arquivo da ANP veio grande demais.")
                try:
                    yield b.decode("utf-8")
                except UnicodeDecodeError:
                    yield b.decode("latin-1")
            if getattr(r, "length", None):  # linha a linha, o que falta não dá erro: a lista saía pela metade, sem a cidade
                raise OSError(f"resposta cortada: faltaram {r.length} bytes")
        return read(rows(), city, uf, other_ones)


def summary(rows, today=None, days=10):
    """Por produto, na coleta mais recente (e as de até `dias` antes dela): {produto: {data, media, postos: [do mais barato], n}}."""
    out = {}
    for p in dict.fromkeys(x["produto"] for x in rows):
        do_p = [x for x in rows if x["produto"] == p]
        last = max(x["data"] for x in do_p)
        cutoff = (date.fromisoformat(last) - timedelta(days=days)).isoformat()
        is_valid = {}
        for x in sorted(do_p, key=lambda x: x["data"]):
            if x["data"] > cutoff:
                is_valid[(x["posto"], x["rua"])] = x  # de cada posto, a coleta mais nova
        gas_stations = sorted(is_valid.values(), key=lambda x: (x["preco"], x["posto"]))
        out[p] = {"data": last, "media": round(sum(x["preco"] for x in gas_stations) / len(gas_stations), 3), "n": len(gas_stations), "postos": gas_stations}
    return out

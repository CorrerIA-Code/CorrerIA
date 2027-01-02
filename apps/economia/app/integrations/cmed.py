"""O mesmo remédio, mais barato: a tabela de preços da CMED, que a Anvisa publica.

A planilha (xlsx, uns 13 MB, 80 MB aberta) tem uma linha por apresentação: a substância, o laboratório, os códigos de barras, a dose com
a embalagem, o tipo (genérico, similar, novo…) e o preço máximo ao consumidor (PMC) por alíquota do ICMS. Ela é lida aos pedaços, num
processo à parte (`python3 -I cmed.py planilha base`), e só as colunas usadas ficam, num banco pequeno (`monta`).

`consulta` acha o remédio pelo código de barras ou, sem ele, pelo nome com a dose, e só com certeza: a mesma substância, a mesma dose, a
mesma forma e a mesma quantidade. Na dúvida, nada: um preço máximo errado é pior que nenhum."""
import codecs
import hashlib
import html
import json
import os
import re
import sys
import unicodedata
import urllib.parse
import zipfile
from array import array
from functools import lru_cache

OLD_DAYS = 60  # a Anvisa põe uma tabela nova quase todo mês: com mais que isso, o preço máximo pode ser outro
LOW_MAX = 60 * 1024 * 1024  # a planilha tem uns 13 MB
OPEN_MAX = 400 * 1024 * 1024  # cada parte dela, aberta: a maior tem uns 70 MB
TEXTS_MAX, MAX_ROWS, CHUNK = 3_000_000, 200_000, 1 << 18


# ---------- a página e a planilha ----------

LINK = re.compile(r"""(?is)<a\b[^>]*?\bhref\s*=\s*["']([^"'<>]{1,500})["'][^>]*>(.*?)</a>""")
SHEET = re.compile(r"(?i)(.+\.xlsx)(?:/@@download/file|/view)?")


CONSUMER = re.compile(r"(?<![a-z])(?:pmc|precos? maximos? (?:de venda )?(?:ao|do|para o) consumidor)(?![a-z])")
GOVERNMENT = re.compile(r"(?<![a-z])(?:pmvg|governo)(?![a-z])")


def _version(file, text):
    """O dia e a hora do arquivo, «20261224112947124», pelo nome dele ou pelo que o link diz. Sem um dia, um código do nome, que muda quando sai outro arquivo."""
    for year, month, day, hour in [*re.findall(r"(?<!\d)(20\d\d)[-_.]?([01]\d)[-_.]?([0-3]\d)(?:_(\d{1,12}))?(?!\d)", file),
                                   *((y, m, d, "") for d, m, y in re.findall(r"(?<!\d)([0-3]\d)[-_./]?([01]\d)[-_./]?(20\d\d)(?!\d)", f"{file} {text}"))]:
        if 1 <= int(month) <= 12 and 1 <= int(day) <= 31:
            return year + month + day + hour
    return "x" + hashlib.sha256(file.encode()).hexdigest()[:12]


def find_link(page, address):
    """(endereço, versão) da lista do consumidor mais nova que a página mostra; (None, "") sem nenhuma. Acha pelo que o link diz que é, no texto ou no nome do arquivo: a Anvisa muda o
    jeito do nome. Só uma planilha do mesmo site."""
    found = []
    for href, text in LINK.findall(page):
        url, text = urllib.parse.urljoin(address, html.unescape(href).strip()), html.unescape(re.sub(r"<[^>]*>", " ", text))
        sheet = SHEET.fullmatch(urllib.parse.urlsplit(url).path)
        if sheet and urllib.parse.urlsplit(url)[:2] == urllib.parse.urlsplit(address)[:2]:
            file = urllib.parse.unquote(sheet[1].rsplit("/", 1)[-1])
            name = re.sub(r"[_-]+", " ", _cleaned(f"{text} {file}"))
            if CONSUMER.search(name) and not GOVERNMENT.search(name):
                found.append((url, _version(file, text)))
    return max(found, key=lambda x: x[1] if x[1][0] != "x" else "", default=(None, ""))


def _chunks(z, name, end):
    """O texto de uma parte da planilha, aos pedaços que terminam em `fim`."""
    if z.getinfo(name).file_size > OPEN_MAX:
        raise ValueError("planilha grande demais")
    rest, src, total = "", codecs.getincrementaldecoder("utf-8")("replace"), 0
    with z.open(name) as f:
        while True:
            b = f.read(CHUNK)
            total += len(b)
            if total > OPEN_MAX or len(rest) > 8 * CHUNK:
                raise ValueError("planilha grande demais")
            rest += src.decode(b, not b)
            i = rest.rfind(end)
            if i >= 0:
                yield rest[:i + len(end)]
                rest = rest[i + len(end):]
            if not b:
                return


class _Texts:
    """Os textos da planilha (uns 340 mil), num bloco só: cada um numa string do Python gastaria muito mais memória."""

    def __init__(self, z):
        self.datum, self.ini = bytearray(), array("L", [0])
        if "xl/sharedStrings.xml" not in z.namelist():
            return
        for p in _chunks(z, "xl/sharedStrings.xml", "</si>"):
            for m in re.finditer(r"<si(?:\s[^>]*)?>(.*?)</si>|<si/>", p, re.S):
                self.datum += html.unescape("".join(re.findall(r"<t(?:\s[^>]*)?>([^<]*)</t>", m.group(1) or "")))[:2000].encode("utf-8")
                self.ini.append(len(self.datum))
                if len(self.ini) > TEXTS_MAX:
                    raise ValueError("planilha grande demais")

    def __getitem__(self, i):
        return self.datum[self.ini[i]:self.ini[i + 1]].decode("utf-8") if 0 <= i < len(self.ini) - 1 else ""


def _rows(z, name, texts):
    """Cada linha de uma aba: {coluna: valor}."""
    n = 0
    for p in _chunks(z, name, "</row>"):
        for m in re.finditer(r"<row(?:\s[^>]*)?>(.*?)</row>", p, re.S):
            n += 1
            if n > MAX_ROWS:
                raise ValueError("planilha grande demais")
            out = {}
            for col, attrs, inside in re.findall(r'<c\s+r="([A-Z]{1,3})\d+"([^>]*?)(?:/>|>(.*?)</c>)', m.group(1), re.S):
                v = re.search(r"<v>([^<]*)</v>", inside)
                if v:
                    out[col] = texts[int(v.group(1))] if 't="s"' in attrs and v.group(1).isdigit() else html.unescape(v.group(1))
                elif 't="inlineStr"' in attrs:
                    out[col] = html.unescape("".join(re.findall(r"<t(?:\s[^>]*)?>([^<]*)</t>", inside)))
            yield out


FIELDS = {"SUBSTANCIA": "subst", "CNPJ": "cnpj", "LABORATORIO": "lab", "EAN 1": "ean1", "EAN 2": "ean2", "EAN 3": "ean3", "PRODUTO": "produto",
          "APRESENTACAO": "apres", "REGIME DE PRECO": "regime", "RESTRICAO HOSPITALAR": "hosp", "ICMS 0%": "icms0", "TARJA": "tarja"}
NEEDS = {"subst", "lab", "ean1", "produto", "apres", "tipo", "regime"}


def _header(row):
    """{coluna: campo} da linha do cabeçalho (os preços máximos viram «pmc 18», «pmc 19.5»); None se não é ela."""
    out = {}
    for col, v in row.items():
        t = re.sub(r"\s+", " ", _strip_accent(v)).upper().strip()
        pmc = re.fullmatch(r"PMC (\d{1,2}(?:,\d)?) ?%", t)
        field = FIELDS.get(t) or ("tipo" if t.startswith("TIPO DE PRODUTO") else "vendido" if t.startswith("COMERCIALIZACAO")
                                  else "pmc " + pmc.group(1).replace(",", ".") if pmc else None)
        if field:
            out[col] = field
    return out if NEEDS <= set(out.values()) and any(c.startswith("pmc ") for c in out.values()) else None


def read_spreadsheet(full_path):
    """Cada apresentação da planilha: {campo: valor}. ValueError quando não é a planilha da CMED."""
    with zipfile.ZipFile(full_path) as z:
        tabs = sorted((n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)), key=lambda n: int(re.search(r"\d+", n).group()))
        texts = _Texts(z)
        for tab in tabs:
            fields = None
            for i, row in enumerate(_rows(z, tab, texts)):
                if fields is None:
                    fields = _header(row)
                    if fields is None and i >= 300:
                        break
                    continue
                yield {field: re.sub(r"\s+", " ", row.get(col, "")).strip() for col, field in fields.items()}
            if fields:
                return
    raise ValueError("a planilha não tem as colunas da CMED")


# ---------- a substância, a dose, a forma e a quantidade ----------

def _strip_accent(t):
    t = unicodedata.normalize("NFKD", str(t or ""))
    return "".join(c for c in t if not unicodedata.combining(c))


def _cleaned(t):
    return re.sub(r"\s+", " ", _strip_accent(str(t or "").lower().replace("µ", "u").replace("μ", "u"))).strip()


_WATER = re.compile(r"(?:mono|di|tri|tetra|penta|hexa|hepta|hemi|sesqui|seski)?-?(?:h?idratad[oa])|hidrat[oa]|anidr[oa]")
_METAL = re.compile(r"(?:mono|di|dis)?(?:sodic[oa]|potassic[oa]|calcic[oa]|magnesic[oa])|(?:mono|di)?(?:sodio|potassio|calcio|magnesio)|zinco|zincic[oa]")
_SALT = re.compile(r"(?:di|hemi|mono)?\w{3,}ato|(?:di|mono)?(?:cloridrato|bromidrato)|brometo|iodeto|cloreto|fluoreto|trometamol|arginina|olamina|medoxomila|cilexetila"
                  r"|axetila?|etexilato|pivoxila")
# os sais que são só o par do metal: «cloreto de sódio» é o nome inteiro; «clavulanato de potássio» é o clavulanato
_COMMON = re.compile(r"cloreto|brometo|iodeto|fluoreto|(?:bi)?carbonato|sulfato|(?:hidrogeno)?fosfato|citrato|gluconato|lactato|acetato|nitrato|glicerofosfato|aspartato"
                    r"|ascorbato|pidolato|estearato|silicato|oxido|hidroxido")
_LINKS = {"de", "do", "da", "dos", "das", "e", "com", "em", "a", "o"}


def actives(substance):
    """(as palavras do princípio ativo, as do sal) de uma substância já limpa."""
    ps = [p for p in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", substance) if p not in _LINKS and not _WATER.fullmatch(p) and not p.isdigit()]
    salt = {p for p in ps if _METAL.fullmatch(p) or _SALT.fullmatch(p)}
    core = set(ps) - salt
    if not core:
        anion = {p for p in ps if not _METAL.fullmatch(p)}
        core = set(ps) if not anion or any(_COMMON.fullmatch(p) for p in anion) else anion
    return core, salt - core


def key(substance):
    """A substância sem a água (monoidratada, tri-hidratada) e sem a ordem: «amoxicilina;clavulanato potassio»."""
    parts = []
    for s in re.split(r"[;+]", _cleaned(substance)):
        core, salt = actives(s)
        if core:
            parts.append(" ".join(sorted(core) + sorted(salt)))
    return ";".join(sorted(set(parts)))


_NUM = r"(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"
_UNI = {"mcg": 1, "ug": 1, "mg": 1000, "g": 1_000_000}
# «50 mg», «(50 + 1000) mg», «250/25 mg», «500 mg/ml», «250 mg/5 ml», «100 mcg/dose»
_DOSE = re.compile(rf"\(?((?:{_NUM}\s*(?:mcg|ug|mg|g|ui)?\s*[+/]\s*)*)({_NUM})\s*\)?\s*(mcg|ug|mg|g|ui)(?![a-z0-9])(?:\s*/\s*({_NUM})?\s*(ml|g|dose|h)(?![a-z]))?")


def _number(n):
    if "," in n or (re.fullmatch(r"\d{1,3}(\.\d{3})+", n) and not n.startswith("0")):
        n = n.replace(".", "").replace(",", ".")
    return float(n)


def _a_single(n, uni, by, how_much):
    v = _number(n) * _UNI.get(uni, 1) / (_number(by) if by else 1)
    return f"{v:.6g}{'ui' if uni == 'ui' else ''}" + (f"/{how_much}" if how_much else "")


def doses(t):
    """As doses de um texto limpo, em ordem («50000», «500000/ml»), e o texto sem elas."""
    out = []

    def strip(m):
        before, n, uni, by, how_much = m.groups()
        for a, u in re.findall(rf"({_NUM})\s*(mcg|ug|mg|g|ui)?", before):
            out.append(_a_single(a, u or uni, by, how_much))
        out.append(_a_single(n, uni, by, how_much))
        return " "
    rest = _DOSE.sub(strip, t)
    return sorted(out), rest


_SHAPE = re.compile(r"\b(com|cap|caps|drg|drag|sol|sus|po|xpe|xarope|crem|creme|pom|gel|gran|elx|loc|emu|ades|pas|ovl|sup|aer|spr|xam|sab|col|pasta|esm|past|tint|imp|filme|fil)\b")
_PACKS = re.compile(r"\b(?:ct|cx|fr|bl|bg|env|envol|envs?|pote|pt|est|estj|disp|cart|car|sach|sache|vd|lat|kit|str|strip|fa|amp|tb|dispens|flac|bis|seringa|ser|carp|can|caneta"
                      r"|al|plas|display)\b")
_SHAPE_IGNORE = {"rev", "dura", "gel", "gela", "derm", "sulc", "or", "got", "simples", "de", "p", "po", "gran"}


def _shape(t):
    """«COM REV LIB PROL» → «com lib prol»; «PO SUS OR» → «sus»; «CAP GEL DURA» → «cap»."""
    ps = [p for p in re.findall(r"[a-z]+", t)]
    if not ps:
        return ""
    if "sus" in ps[1:]:  # o pó para suspensão é a suspensão; o comprimido para suspensão continua comprimido
        if ps[0] in ("po", "gran"):
            ps = ["sus", *(p for p in ps if p not in ("sus", ps[0]))]
    elif "sol" in ps[1:] and ps[0] in ("po", "gran"):
        ps = ["sol", *ps[:1], *(p for p in ps[1:] if p != "sol")]
        return " ".join(dict.fromkeys(ps[:1] + [p for p in ps[1:] if p not in ("or", "de")]))
    rest = [p for p in ps[1:] if p not in _SHAPE_IGNORE]
    return " ".join([{"caps": "cap", "creme": "crem", "drag": "drg"}.get(ps[0], ps[0]), *sorted(set(rest))])


def presents(text):
    """A apresentação da planilha em partes: {doses, forma, quant, dose}. «50 MG COM REV CT BL AL PLAS OPC X 30» → 50 mg, com, 30 unidades."""
    t = _cleaned(text)
    f = _SHAPE.search(t)
    if not f:
        return None
    ds, rest = doses(t[:f.start()])
    body = t[f.start():]
    e = _PACKS.search(body)
    if not ds or re.search(r"\d", rest) or not e:  # sobrou número na dose: ela não foi entendida
        return None
    pac = re.split(r"\s*\+|\(", body[e.start():])[0]
    qs = re.findall(rf"\bx\s*({_NUM})\s*([a-z]*)", pac)
    several = re.search(r"\b(?:ct|cx)\s+(\d+)\s+[a-z]", pac)
    quant = ""
    if len(qs) == 1 and not (several and int(several.group(1)) > 1) and qs[0][1] in ("", "ml", "g"):
        quant = f"{_number(qs[0][0]):g}{qs[0][1]}"
    return {"doses": "+".join(ds), "forma": _shape(body[:e.start()]), "quant": quant, "dose": re.sub(r"\s*,0+(?=\D)", "", t[:f.start()]).strip()}


# ---------- a base ----------

def _cents(v):
    v = str(v or "").strip()
    try:
        x = float(v.replace(".", "").replace(",", ".")) if "," in v else float(v)
    except ValueError:
        return 0
    return round(x * 100) if 0 < x < 10_000_000 else 0


def _ean(v):
    v = re.sub(r"\D", "", str(v or "")).lstrip("0")
    return v.zfill(13) if 7 <= len(v) <= 14 else ""


KINDS = {"generico": "g", "similar": "s"}


def assemble(spreadsheet, destination, version=""):
    """A planilha no banco pequeno: uma linha por apresentação que a farmácia vende. Devolve quantas."""
    import sqlite3
    tmp = destination + ".novo"
    if os.path.exists(tmp):
        os.remove(tmp)
    con = sqlite3.connect(tmp)
    try:
        con.executescript("PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; PRAGMA temp_store=MEMORY;"
                          "CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT);"
                          "CREATE TABLE ap(id INTEGER PRIMARY KEY, subst TEXT, nome_subst TEXT, produto TEXT, lab TEXT, cnpj TEXT, tipo TEXT, livre INT, icms0 INT, vendido INT,"
                          " tarja TEXT, doses TEXT, forma TEXT, quant TEXT, dose TEXT, pmc TEXT);"
                          "CREATE TABLE eans(ean TEXT, ap INT);")
        n, there = 0, None
        for x in read_spreadsheet(spreadsheet):
            if there is None:
                there = sorted((k[4:] for k in x if k.startswith("pmc ")), key=float)
            if _cleaned(x.get("hosp")) == "sim":
                continue
            a = presents(x["apres"]) or {"doses": "", "forma": "", "quant": "", "dose": ""}
            kind, stripe_band = _cleaned(x["tipo"]), _cleaned(x.get("tarja"))
            n += 1
            con.execute("INSERT INTO ap VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (n, key(x["subst"]), x["subst"][:200], x["produto"][:120], x["lab"][:120], re.sub(r"\D", "", x.get("cnpj") or "") or x["lab"][:60], KINDS.get(kind, "n"),
                         int(_cleaned(x["regime"]) != "regulado"), int(_cleaned(x.get("icms0")) == "sim"), int(_cleaned(x.get("vendido", "sim")) == "sim"),
                         "s" if "sem tarja" in stripe_band else "p" if "preta" in stripe_band else "v" if "vermelha" in stripe_band else "", a["doses"], a["forma"], a["quant"], a["dose"][:80],
                         ",".join(str(_cents(x.get("pmc " + k))) for k in there)))
            con.executemany("INSERT INTO eans VALUES(?,?)", [(e, n) for e in {_ean(x.get(c)) for c in ("ean1", "ean2", "ean3")} if e])
        if not n:
            raise ValueError("a planilha veio vazia")
        con.executescript("CREATE INDEX ap_s ON ap(subst, doses); CREATE INDEX ean_i ON eans(ean);")
        con.executemany("INSERT INTO meta VALUES(?,?)", [("versao", version), ("aliquotas", json.dumps(there)), ("linhas", str(n))])
        con.commit()
    except BaseException:
        con.close()
        os.remove(tmp)
        raise
    con.close()
    os.replace(tmp, destination)
    return n


# ---------- o nome do item ----------

_OUTSIDES = {"vet", "veterinario", "veterinaria", "pet", "cao", "caes", "cachorro", "cachorros", "gato", "gatos", "canino", "felino", "manipulado", "manipulada", "manipulados"}
# a forma no nome do item → como a planilha começa a dela
_NAME_SHAPES = ((r"comp(?:rimidos?|rs?|s)?|cprs?|cps?|drageas?", ("com", "drg", "pas")), (r"caps?|capsulas?", ("cap",)), (r"xarope", ("xpe",)), (r"gotas?", ("sol", "sus", "emu")),
                (r"suspensao", ("sus",)), (r"solucao", ("sol",)), (r"creme", ("crem",)), (r"pomada", ("pom",)), (r"gel", ("gel",)), (r"locao", ("loc",)), (r"adesivos?", ("ades",)),
                (r"injetavel|ampolas?|canetas?|injecao", ("sol", "sus", "po")), (r"colirio", ("sol", "sus")), (r"spray|aerossol", ("sol", "sus", "aer", "spr")))
_UNITS = r"(?:comp(?:rimidos?|rs?|s)?|cprs?|cps?|caps?|capsulas?|drageas?|un|und|unid|unidades?|pastilhas?|adesivos?)"
_NO_WAY = {"prol": r"xr|sr|er|xl|lp|ap|cr|od|retard|prolongada", "orodisp": r"odt|orodispersive(?:l|is)|flash|zydis", "mast": r"mastigave(?:l|is)", "efev": r"efervescentes?",
             "subl": r"sublingua(?:l|is)", "mole": r"mole|liquigel|gelatinosas?", "vag": r"vagina(?:l|is)", "oft": r"colirio|oftalmic[oa]", "nas": r"nasa(?:l|is)", "inj": r"injetavel|ampolas?|canetas?|injecao",
             "sus": r"dispersive(?:l|is)|para suspensao"}
_WAYS = {"prol", "orodisp", "mast", "efev", "subl", "mole", "vag", "oft", "nas", "inj", "retard", "mod", "sus"}
# as palavras do laboratório que não dizem qual é ele
_COMMON_LAB = set("laboratorio laboratorios industria industrial comercio produtos farmaceutica farmaceutico farmaceuticos farmaceuticas quimica quimico quimicos farmoquimica brasil brasileiro"
                 " nacional instituto pharma ltda limitada cia fundacao para remedio popular universidade federal grande norte estado cientifica biologica medicamentos importadora importacao"
                 " exportacao distribuidora uniao nova saude vida biociencias com ind sul rio sao paulo minas geral".split())
LAB_NAMES = {}  # {o nome que a farmácia usa: o da empresa que registra}, da tabela das lojas (stores/store_list.py)
# o nome que é o do próprio produto, de qualquer laboratório: não é marca
_NOT_A_BRAND = set("vitamina vitaminas complexo soro agua alcool polivitaminico calcio ferro sal oleo extrato xarope pomada creme gel acido colageno magnesio zinco glicose lactulose".split())
# o fim do nome de outros princípios ativos: com um deles sobrando, o item é uma combinação
_OTHER = re.compile(r"\w*(?:sartana|pril|gliptina|gliflozina|statina|tiazida|dipino|olol|formina|glitazona|terol|sona|solona|mida|talidona|lorida|pirida|mibe|fibrato|dopa"
                    r"|lactona|tropio|amol|onida|diol|gestrel|sterona|lukaste|parina|cilina|floxacino|micina|azol|feno|triptana|pirona)|hctz?|composto|plus|duo|cafeina")


_MANY = re.compile(r"\b(?:kit|combo|leve)\b|(?<![\d.,])(?:[2-9]|[1-9]\d)\s*(?:x\s*)?(?:caixas|cxs|cx|embalagens|emb|frascos|bisnagas|tubos|kits|pacotes)\b|(?<![\d.,])[2-9]\s*x\s*\d+\s*(?:comp|caps|cpr|drag|ml|g)")


def many_packs(name):
    """O nome diz mais de uma caixa («2 caixas com 30 comprimidos», «leve 2 pague 1»): o máximo por lei é de uma."""
    return bool(_MANY.search(_cleaned(name)))


@lru_cache(maxsize=4096)
def of_name(name):
    """O que o nome de um item (ou de um produto da loja) diz: {doses, palavras, formas, jeitos, quant, mais}; None sem a dose."""
    t = _cleaned(name)
    net = re.search(r"/\s*\d*\s*(?:ml|g)\b|\b(?:creme|pomada|gel|locao|xarope|gotas?|suspensao|solucao)\b", t)
    qs = set()

    def quant(m):
        qs.add(f"{_number(m.group(1)):g}{m.group(2) if m.lastindex and m.lastindex > 1 and m.group(2) else ''}")
        return " "
    # primeiro o que é claramente a quantidade: «30 comprimidos», «c/ 30», «20 ml» (o «/5 ml» é da dose) e, no creme, «30 g»
    t2 = re.sub(rf"(?<![\d.,/])({_NUM})\s*{_UNITS}\b\.?", quant, t)
    t2 = re.sub(rf"(?:\bc/|\bcom\b|\bcx\b|\bx\b)\s*({_NUM})(?!\s*(?:mg|mcg|ug|g|ui|ml|[.,/\d]))\b", quant, t2)
    t2 = re.sub(rf"(?<![\d.,/])(?<!/ )({_NUM})\s*(ml)\b(?!\s*/)", quant, t2)
    if net:
        last = list(re.finditer(rf"(?<![\d.,/])(?<!/ )({_NUM})\s*(g)\b(?!\s*/)", t2))
        if last:
            quant(last[-1])
            t2 = t2[:last[-1].start()] + " " + t2[last[-1].end():]
    ds, rest = doses(t2)
    if not ds:
        return None
    shapes = [f for r, f in _NAME_SHAPES if re.search(rf"(?<![a-z])(?:{r})(?![a-z])", t)]
    return {"doses": "+".join(ds), "palavras": re.findall(r"[a-z]+(?:-[a-z]+)*", rest), "formas": shapes, "quant": qs.pop() if len(qs) == 1 else "", "mais": "+" in t and len(ds) == 1,
            "jeitos": {j for j, r in _NO_WAY.items() if re.search(rf"\b(?:{r})\b", t)}}


def _fits_shape(n, shape):
    """A forma da planilha cabe no que o nome diz?"""
    ps = shape.split()
    if not ps:
        return False
    return all(ps[0] in fs for fs in n["formas"])


def _choose_method(n, shapes):
    """Das formas que cabem, a que o nome diz; None na dúvida. Sem dizer (XR, mastigável…), a comum vem antes; só há uma, é ela."""
    shapes = sorted({f for f in shapes if _fits_shape(n, f)})
    has = {f: _WAYS & set(f.split()[1:]) for f in shapes}
    if n["jeitos"]:
        shapes = [f for f in shapes if any(j in has[f] or (j == "prol" and has[f] & {"mod", "retard"}) for j in n["jeitos"])]
    elif any(not has[f] for f in shapes):
        shapes = [f for f in shapes if not has[f]]
        shapes = [f for f in shapes if " " not in f] or shapes
    return shapes[0] if len(shapes) == 1 else None


_SPELLED_OUT = {"com": ("comprimido", "comprimidos"), "cap": ("cápsula", "cápsulas"), "drg": ("drágea", "drágeas"), "pas": ("pastilha", "pastilhas"),
                "ades": ("adesivo", "adesivos")}


def quant_txt(quant, shape):
    """«30 comprimidos», «20 ml»; "" sem a quantidade."""
    m = re.fullmatch(r"([\d.]+)(ml|g)?", quant or "")
    if not m:
        return ""
    n = m.group(1).replace(".", ",")
    return f"{n} {m.group(2) or _SPELLED_OUT.get(shape.split()[0] if shape else '', ('unidade', 'unidades'))[n != '1']}"


_WAY_TXT = {"prol": "XR", "orodisp": "orodispersível", "mast": "mastigável", "efev": "efervescente", "subl": "sublingual", "vag": "vaginal", "oft": "oftálmico", "nas": "nasal"}


def search_name(substance, dose, shape, quant):
    """O nome com que o genérico se procura nas farmácias: «Losartana 50 mg 30 comprimidos», sem o sal e sem a água."""
    parts = []
    for s in substance.split(";"):
        core = actives(_cleaned(s))[0]
        ps = [p for p in s.lower().split() if set(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", _cleaned(p))) & (core | _LINKS)]
        while ps and _cleaned(ps[-1]) in _LINKS:
            ps.pop()
        while ps and _cleaned(ps[0]) in _LINKS:  # «cloridrato de metformina» sem o sal
            ps.pop(0)
        parts.append(" ".join(ps))
    name, dose = " + ".join(p for p in parts if p), dose.lower()
    m = re.fullmatch(r"\(([^()]+)\)\s*([a-z/]+)", dose)  # «(875 + 125) mg» → «875 mg + 125 mg»
    if m:
        dose = " + ".join(f"{x.strip()} {m.group(2)}" for x in m.group(1).split("+"))
    manner = " ".join(_WAY_TXT[j] for j in shape.split()[1:] if j in _WAY_TXT)
    return " ".join(f"{name[:1].upper()}{name[1:]} {dose} {manner} {quant}".split())


def sentence(x, brl):
    """O remédio para a Conversa e o CorrerIA; reais: como escrever um preço."""
    ps = []
    if x["genericos"]:
        ps.append(("há 1 genérico" if x["genericos"] == 1 else f"há {x['genericos']} genéricos") + " com a mesma substância e dose"
                  + (f", o mais barato por {brl(x['mais_barato']['preco'])} no {x['mais_barato']['loja']} ({x['mais_barato']['nome']})" if x.get("mais_barato") else ""))
        if x["receita"]:
            ps.append("com receita, a troca é com o farmacêutico ou o médico")
    if x["maximo"]:
        ps.append(f"preço máximo por lei {brl(x['maximo'])}" + (f", pela tabela da Anvisa de {x['tabela_velha']}, que tem mais de {OLD_DAYS} dias" if x.get("tabela_velha") else "") + (f" ({x['quantos']})" if x.get("quantos") else "")
                  + (f", e passa dele o preço de {', '.join(x['acima_nomes'])}" + ("; confirmar se é o mesmo laboratório" if x["conferir"] else "") if x.get("acima_nomes") else ""))
    return "; ".join(ps)


class Base:
    """A base aberta para ler. Os nomes das substâncias e das marcas ficam na memória (uns 8 mil); o resto, no banco."""

    def __init__(self, full_path):
        import sqlite3
        self.con = sqlite3.connect("file:" + urllib.parse.quote(os.path.abspath(full_path).replace("\\", "/")) + "?mode=ro&immutable=1", uri=True, check_same_thread=False)
        try:
            self._read()
        except BaseException:
            self.con.close()
            raise

    def _read(self):
        meta = dict(self.con.execute("SELECT k, v FROM meta"))
        self.version, self.tax_rates = meta.get("versao", ""), json.loads(meta["aliquotas"])
        self.substances, self.brands = [], {}
        salts = {}
        for s, p in self.con.execute("SELECT DISTINCT subst, produto FROM ap WHERE tipo='g'"):  # «dipirona sódica» é como a farmácia chama a dipirona
            salts.setdefault(s, set()).update(actives(_cleaned(p).replace("+", " "))[1])
        for (s,) in self.con.execute("SELECT DISTINCT subst FROM ap WHERE subst<>''"):
            ns = [actives(x) for x in s.split(";")]
            self.substances.append((s, frozenset().union(*(n for n, _ in ns)), frozenset().union(salts.get(s, ()), *(x for _, x in ns))))
        for p, s in self.con.execute("SELECT DISTINCT produto, subst FROM ap WHERE tipo<>'g' AND subst<>''"):
            ps = tuple(re.findall(r"[a-z]+(?:-[a-z]+)*", _cleaned(p)))
            core, salt = next(((a, x) for y, a, x in self.substances if y == s), (set(), set()))
            if ps and len(ps[0]) > 2 and ps[0] not in _NOT_A_BRAND and not set(ps) <= core | salt | _LINKS:
                self.brands.setdefault(ps[0], {}).setdefault(ps, set()).add((p, s))

    def closes(self):
        self.con.close()

    COLS = "id, subst, nome_subst, produto, lab, cnpj, tipo, livre, icms0, vendido, tarja, doses, forma, quant, dose, pmc"

    def _ap(self, where, *vals):
        return [dict(zip(self.COLS.split(", "), r)) for r in self.con.execute(f"SELECT {self.COLS} FROM ap WHERE {where}", vals)]

    def _brand(self, ps):
        """A marca mais comprida que está no nome, com as palavras juntas."""
        best = None
        for i, p in enumerate(ps):
            for m, which_ones in self.brands.get(p, {}).items():
                if tuple(ps[i:i + len(m)]) == m and (best is None or len(m) > len(best[0])):
                    best = (m, which_ones)
        return best

    def _by_name(self, name):
        """(as apresentações do nome, o que ele diz, se ele diz de que laboratório é); None sem certeza da substância ou da forma."""
        n = of_name(name)
        if not n or set(n["palavras"]) & _OUTSIDES or n["mais"]:
            return None
        ps = set(n["palavras"])
        brand = self._brand(n["palavras"])
        if brand:
            rs = [r for p, s in brand[1] for r in self._ap("subst=? AND doses=? AND produto=?", s, n["doses"], p)]
            if not rs:
                brand = None
        if not brand:
            fits = [s for s in self.substances if s[1] <= ps and not {p for p in ps - s[1] if _METAL.fullmatch(p) or _SALT.fullmatch(p)} - s[2]
                    and not any(_OTHER.fullmatch(p) for p in ps - s[1] - s[2])]
            larger = max((len(s[1]) for s in fits), default=0)
            rs = [r for s in fits if len(s[1]) == larger for r in self._ap("subst=? AND doses=? AND tipo='g'", s[0], n["doses"])]
            if not rs:  # sem genérico, o nome da substância vale pelo que houver
                rs = [r for s in fits if len(s[1]) == larger for r in self._ap("subst=? AND doses=?", s[0], n["doses"])]
        shape = _choose_method(n, {r["forma"] for r in rs})
        rs = [r for r in rs if r["forma"] == shape and (not n["quant"] or r["quant"] == n["quant"])]
        if not rs or len({r["subst"] for r in rs}) > 1:
            return None
        # o laboratório no nome («Losartana 50 mg EMS») escolhe o genérico dele
        who = ps | {lab for its_name, lab in LAB_NAMES.items() if its_name in " ".join(n["palavras"])}
        from_lab = [] if brand else [r for r in rs if {p for p in re.findall(r"[a-z]{3,}", _cleaned(r["lab"])) if p not in _COMMON_LAB} & who]
        return from_lab or rs, n, bool(brand or from_lab)

    def finds(self, name, ean=""):
        """{"linhas": as apresentações iguais ao item, "codigo": achou pelo código, "quant": a quantidade certa ou ""}; None na dúvida."""
        e = _ean(ean)
        rs = self._ap("id IN (SELECT ap FROM eans WHERE ean=?) AND doses<>'' AND subst<>''", e) if e else []
        if rs and len({(r["subst"], r["doses"], r["forma"], r["quant"]) for r in rs}) == 1:
            n = of_name(name)
            return {"linhas": rs, "codigo": True, "quant": rs[0]["quant"], "nome_diz": bool(n and n["quant"] and n["quant"] == rs[0]["quant"]),
                    "lab": bool((x := self._by_name(name)) and x[2])}
        x = self._by_name(name)
        if not x:
            return None
        return {"linhas": x[0], "codigo": False, "quant": x[1]["quant"], "nome_diz": bool(x[1]["quant"]), "lab": x[2]}

    def query(self, name, ean="", rates=("", "")):
        """rates: o ICMS do estado, como as colunas da planilha: (o geral, o dos genéricos ou ""). O que a tela e as ferramentas dizem do remédio: {genericos (quantos laboratórios), maximo, receita, quant, nome_diz (a quantidade), lab (o nome
        diz de quem é), codigo (achou por ele), generico, substancia, dose, quantos («30 comprimidos»),
        busca (o nome para procurar o genérico), alvo}; None sem certeza."""
        a = self.finds(name, ean)
        if not a:
            return None
        r = a["linhas"][0]
        equal = self._ap("subst=? AND doses=? AND forma=?", r["subst"], r["doses"], r["forma"])
        generics = {x["cnpj"] for x in equal if x["tipo"] == "g" and x["vendido"] and (not a["quant"] or x["quant"] == a["quant"])}
        # o preço máximo é de cada laboratório: só com o código de barras, a marca ou o laboratório no nome
        maximums = {self._pmc(x, rates) for x in a["linhas"]} if a["quant"] and (a["codigo"] or a["lab"]) else {0}
        maximum = maximums.pop() if len(maximums) == 1 else 0
        stripe_bands = [x["tarja"] for x in equal if x["tarja"]]
        subst = " + ".join(x.strip().capitalize() for x in r["nome_subst"].split(";"))
        return {"genericos": len(generics), "maximo": maximum / 100 if maximum else None, "receita": stripe_bands.count("s") * 2 <= len(stripe_bands), "quant": a["quant"], "nome_diz": a["nome_diz"], "lab": a["lab"],
                "codigo": a["codigo"], "generico": r["tipo"] == "g", "substancia": subst, "dose": r["dose"], "quantos": quant_txt(a["quant"], r["forma"]),
                "busca": search_name(r["nome_subst"], r["dose"], r["forma"], quant_txt(a["quant"], r["forma"])),
                "alvo": {k: r[k] for k in ("subst", "doses", "forma")} | {"quant": a["quant"]}}

    def _pmc(self, r, rates):
        """O preço máximo da apresentação com o ICMS do estado, em centavos; 0 sem ele: o liberado, o isento de ICMS (depende do estado) e o estado que não se sabe."""
        there = (rates[1] if r["tipo"] == "g" else "") or rates[0]
        if r["livre"] or r["icms0"] or there not in self.tax_rates:
            return 0
        return int(r["pmc"].split(",")[self.tax_rates.index(there)])

    def is_generic(self, product, target):
        """O produto da loja é um genérico deste remédio, com a mesma dose, forma e quantidade?"""
        n = of_name(product)
        if not target.get("quant") or not n or n["quant"] != target["quant"] or n["doses"] != target["doses"] or self._brand(n["palavras"]):
            return False
        x = self._by_name(product)
        return bool(x and x[0][0]["tipo"] == "g" and x[0][0]["subst"] == target["subst"] and x[0][0]["forma"] == target["forma"])


if __name__ == "__main__":  # o processo à parte do servidor: planilha, base e versão
    print(assemble(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ""))

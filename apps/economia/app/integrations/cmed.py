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
BAIXA_MAX = 60 * 1024 * 1024  # a planilha tem uns 13 MB
ABERTA_MAX = 400 * 1024 * 1024  # cada parte dela, aberta: a maior tem uns 70 MB
TEXTOS_MAX, LINHAS_MAX, PEDACO = 3_000_000, 200_000, 1 << 18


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


def acha_link(pagina, endereco):
    """(endereço, versão) da lista do consumidor mais nova que a página mostra; (None, "") sem nenhuma. Acha pelo que o link diz que é, no texto ou no nome do arquivo: a Anvisa muda o
    jeito do nome. Só uma planilha do mesmo site."""
    found = []
    for href, text in LINK.findall(pagina):
        url, text = urllib.parse.urljoin(endereco, html.unescape(href).strip()), html.unescape(re.sub(r"<[^>]*>", " ", text))
        sheet = SHEET.fullmatch(urllib.parse.urlsplit(url).path)
        if sheet and urllib.parse.urlsplit(url)[:2] == urllib.parse.urlsplit(endereco)[:2]:
            file = urllib.parse.unquote(sheet[1].rsplit("/", 1)[-1])
            name = re.sub(r"[_-]+", " ", _limpo(f"{text} {file}"))
            if CONSUMER.search(name) and not GOVERNMENT.search(name):
                found.append((url, _version(file, text)))
    return max(found, key=lambda x: x[1] if x[1][0] != "x" else "", default=(None, ""))


def _pedacos(z, nome, fim):
    """O texto de uma parte da planilha, aos pedaços que terminam em `fim`."""
    if z.getinfo(nome).file_size > ABERTA_MAX:
        raise ValueError("planilha grande demais")
    resto, de, total = "", codecs.getincrementaldecoder("utf-8")("replace"), 0
    with z.open(nome) as f:
        while True:
            b = f.read(PEDACO)
            total += len(b)
            if total > ABERTA_MAX or len(resto) > 8 * PEDACO:
                raise ValueError("planilha grande demais")
            resto += de.decode(b, not b)
            i = resto.rfind(fim)
            if i >= 0:
                yield resto[:i + len(fim)]
                resto = resto[i + len(fim):]
            if not b:
                return


class _Textos:
    """Os textos da planilha (uns 340 mil), num bloco só: cada um numa string do Python gastaria muito mais memória."""

    def __init__(self, z):
        self.dado, self.ini = bytearray(), array("L", [0])
        if "xl/sharedStrings.xml" not in z.namelist():
            return
        for p in _pedacos(z, "xl/sharedStrings.xml", "</si>"):
            for m in re.finditer(r"<si(?:\s[^>]*)?>(.*?)</si>|<si/>", p, re.S):
                self.dado += html.unescape("".join(re.findall(r"<t(?:\s[^>]*)?>([^<]*)</t>", m.group(1) or "")))[:2000].encode("utf-8")
                self.ini.append(len(self.dado))
                if len(self.ini) > TEXTOS_MAX:
                    raise ValueError("planilha grande demais")

    def __getitem__(self, i):
        return self.dado[self.ini[i]:self.ini[i + 1]].decode("utf-8") if 0 <= i < len(self.ini) - 1 else ""


def _linhas(z, nome, textos):
    """Cada linha de uma aba: {coluna: valor}."""
    n = 0
    for p in _pedacos(z, nome, "</row>"):
        for m in re.finditer(r"<row(?:\s[^>]*)?>(.*?)</row>", p, re.S):
            n += 1
            if n > LINHAS_MAX:
                raise ValueError("planilha grande demais")
            out = {}
            for col, attrs, dentro in re.findall(r'<c\s+r="([A-Z]{1,3})\d+"([^>]*?)(?:/>|>(.*?)</c>)', m.group(1), re.S):
                v = re.search(r"<v>([^<]*)</v>", dentro)
                if v:
                    out[col] = textos[int(v.group(1))] if 't="s"' in attrs and v.group(1).isdigit() else html.unescape(v.group(1))
                elif 't="inlineStr"' in attrs:
                    out[col] = html.unescape("".join(re.findall(r"<t(?:\s[^>]*)?>([^<]*)</t>", dentro)))
            yield out


CAMPOS = {"SUBSTANCIA": "subst", "CNPJ": "cnpj", "LABORATORIO": "lab", "EAN 1": "ean1", "EAN 2": "ean2", "EAN 3": "ean3", "PRODUTO": "produto",
          "APRESENTACAO": "apres", "REGIME DE PRECO": "regime", "RESTRICAO HOSPITALAR": "hosp", "ICMS 0%": "icms0", "TARJA": "tarja"}
PRECISA = {"subst", "lab", "ean1", "produto", "apres", "tipo", "regime"}


def _cabecalho(linha):
    """{coluna: campo} da linha do cabeçalho (os preços máximos viram «pmc 18», «pmc 19.5»); None se não é ela."""
    out = {}
    for col, v in linha.items():
        t = re.sub(r"\s+", " ", _sem_acento(v)).upper().strip()
        pmc = re.fullmatch(r"PMC (\d{1,2}(?:,\d)?) ?%", t)
        campo = CAMPOS.get(t) or ("tipo" if t.startswith("TIPO DE PRODUTO") else "vendido" if t.startswith("COMERCIALIZACAO")
                                  else "pmc " + pmc.group(1).replace(",", ".") if pmc else None)
        if campo:
            out[col] = campo
    return out if PRECISA <= set(out.values()) and any(c.startswith("pmc ") for c in out.values()) else None


def le_planilha(caminho):
    """Cada apresentação da planilha: {campo: valor}. ValueError quando não é a planilha da CMED."""
    with zipfile.ZipFile(caminho) as z:
        abas = sorted((n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)), key=lambda n: int(re.search(r"\d+", n).group()))
        textos = _Textos(z)
        for aba in abas:
            campos = None
            for i, linha in enumerate(_linhas(z, aba, textos)):
                if campos is None:
                    campos = _cabecalho(linha)
                    if campos is None and i >= 300:
                        break
                    continue
                yield {campo: re.sub(r"\s+", " ", linha.get(col, "")).strip() for col, campo in campos.items()}
            if campos:
                return
    raise ValueError("a planilha não tem as colunas da CMED")


# ---------- a substância, a dose, a forma e a quantidade ----------

def _sem_acento(t):
    t = unicodedata.normalize("NFKD", str(t or ""))
    return "".join(c for c in t if not unicodedata.combining(c))


def _limpo(t):
    return re.sub(r"\s+", " ", _sem_acento(str(t or "").lower().replace("µ", "u").replace("μ", "u"))).strip()


_AGUA = re.compile(r"(?:mono|di|tri|tetra|penta|hexa|hepta|hemi|sesqui|seski)?-?(?:h?idratad[oa])|hidrat[oa]|anidr[oa]")
_METAL = re.compile(r"(?:mono|di|dis)?(?:sodic[oa]|potassic[oa]|calcic[oa]|magnesic[oa])|(?:mono|di)?(?:sodio|potassio|calcio|magnesio)|zinco|zincic[oa]")
_SAL = re.compile(r"(?:di|hemi|mono)?\w{3,}ato|(?:di|mono)?(?:cloridrato|bromidrato)|brometo|iodeto|cloreto|fluoreto|trometamol|arginina|olamina|medoxomila|cilexetila"
                  r"|axetila?|etexilato|pivoxila")
# os sais que são só o par do metal: «cloreto de sódio» é o nome inteiro; «clavulanato de potássio» é o clavulanato
_COMUM = re.compile(r"cloreto|brometo|iodeto|fluoreto|(?:bi)?carbonato|sulfato|(?:hidrogeno)?fosfato|citrato|gluconato|lactato|acetato|nitrato|glicerofosfato|aspartato"
                    r"|ascorbato|pidolato|estearato|silicato|oxido|hidroxido")
_LIGA = {"de", "do", "da", "dos", "das", "e", "com", "em", "a", "o"}


def ativos(substancia):
    """(as palavras do princípio ativo, as do sal) de uma substância já limpa."""
    ps = [p for p in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", substancia) if p not in _LIGA and not _AGUA.fullmatch(p) and not p.isdigit()]
    sal = {p for p in ps if _METAL.fullmatch(p) or _SAL.fullmatch(p)}
    nucleo = set(ps) - sal
    if not nucleo:
        anion = {p for p in ps if not _METAL.fullmatch(p)}
        nucleo = set(ps) if not anion or any(_COMUM.fullmatch(p) for p in anion) else anion
    return nucleo, sal - nucleo


def chave(substancia):
    """A substância sem a água (monoidratada, tri-hidratada) e sem a ordem: «amoxicilina;clavulanato potassio»."""
    partes = []
    for s in re.split(r"[;+]", _limpo(substancia)):
        nucleo, sal = ativos(s)
        if nucleo:
            partes.append(" ".join(sorted(nucleo) + sorted(sal)))
    return ";".join(sorted(set(partes)))


_NUM = r"(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"
_UNI = {"mcg": 1, "ug": 1, "mg": 1000, "g": 1_000_000}
# «50 mg», «(50 + 1000) mg», «250/25 mg», «500 mg/ml», «250 mg/5 ml», «100 mcg/dose»
_DOSE = re.compile(rf"\(?((?:{_NUM}\s*(?:mcg|ug|mg|g|ui)?\s*[+/]\s*)*)({_NUM})\s*\)?\s*(mcg|ug|mg|g|ui)(?![a-z0-9])(?:\s*/\s*({_NUM})?\s*(ml|g|dose|h)(?![a-z]))?")


def _numero(n):
    if "," in n or (re.fullmatch(r"\d{1,3}(\.\d{3})+", n) and not n.startswith("0")):
        n = n.replace(".", "").replace(",", ".")
    return float(n)


def _uma(n, uni, por, quanto):
    v = _numero(n) * _UNI.get(uni, 1) / (_numero(por) if por else 1)
    return f"{v:.6g}{'ui' if uni == 'ui' else ''}" + (f"/{quanto}" if quanto else "")


def doses(t):
    """As doses de um texto limpo, em ordem («50000», «500000/ml»), e o texto sem elas."""
    out = []

    def tira(m):
        antes, n, uni, por, quanto = m.groups()
        for a, u in re.findall(rf"({_NUM})\s*(mcg|ug|mg|g|ui)?", antes):
            out.append(_uma(a, u or uni, por, quanto))
        out.append(_uma(n, uni, por, quanto))
        return " "
    resto = _DOSE.sub(tira, t)
    return sorted(out), resto


_FORMA = re.compile(r"\b(com|cap|caps|drg|drag|sol|sus|po|xpe|xarope|crem|creme|pom|gel|gran|elx|loc|emu|ades|pas|ovl|sup|aer|spr|xam|sab|col|pasta|esm|past|tint|imp|filme|fil)\b")
_EMBALA = re.compile(r"\b(?:ct|cx|fr|bl|bg|env|envol|envs?|pote|pt|est|estj|disp|cart|car|sach|sache|vd|lat|kit|str|strip|fa|amp|tb|dispens|flac|bis|seringa|ser|carp|can|caneta"
                      r"|al|plas|display)\b")
_FORMA_IGNORA = {"rev", "dura", "gel", "gela", "derm", "sulc", "or", "got", "simples", "de", "p", "po", "gran"}


def _forma(t):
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
    resto = [p for p in ps[1:] if p not in _FORMA_IGNORA]
    return " ".join([{"caps": "cap", "creme": "crem", "drag": "drg"}.get(ps[0], ps[0]), *sorted(set(resto))])


def apresenta(texto):
    """A apresentação da planilha em partes: {doses, forma, quant, dose}. «50 MG COM REV CT BL AL PLAS OPC X 30» → 50 mg, com, 30 unidades."""
    t = _limpo(texto)
    f = _FORMA.search(t)
    if not f:
        return None
    ds, resto = doses(t[:f.start()])
    corpo = t[f.start():]
    e = _EMBALA.search(corpo)
    if not ds or re.search(r"\d", resto) or not e:  # sobrou número na dose: ela não foi entendida
        return None
    pac = re.split(r"\s*\+|\(", corpo[e.start():])[0]
    qs = re.findall(rf"\bx\s*({_NUM})\s*([a-z]*)", pac)
    varios = re.search(r"\b(?:ct|cx)\s+(\d+)\s+[a-z]", pac)
    quant = ""
    if len(qs) == 1 and not (varios and int(varios.group(1)) > 1) and qs[0][1] in ("", "ml", "g"):
        quant = f"{_numero(qs[0][0]):g}{qs[0][1]}"
    return {"doses": "+".join(ds), "forma": _forma(corpo[:e.start()]), "quant": quant, "dose": re.sub(r"\s*,0+(?=\D)", "", t[:f.start()]).strip()}


# ---------- a base ----------

def _centavos(v):
    v = str(v or "").strip()
    try:
        x = float(v.replace(".", "").replace(",", ".")) if "," in v else float(v)
    except ValueError:
        return 0
    return round(x * 100) if 0 < x < 10_000_000 else 0


def _ean(v):
    v = re.sub(r"\D", "", str(v or "")).lstrip("0")
    return v.zfill(13) if 7 <= len(v) <= 14 else ""


TIPOS = {"generico": "g", "similar": "s"}


def monta(planilha, destino, versao=""):
    """A planilha no banco pequeno: uma linha por apresentação que a farmácia vende. Devolve quantas."""
    import sqlite3
    tmp = destino + ".novo"
    if os.path.exists(tmp):
        os.remove(tmp)
    con = sqlite3.connect(tmp)
    try:
        con.executescript("PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; PRAGMA temp_store=MEMORY;"
                          "CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT);"
                          "CREATE TABLE ap(id INTEGER PRIMARY KEY, subst TEXT, nome_subst TEXT, produto TEXT, lab TEXT, cnpj TEXT, tipo TEXT, livre INT, icms0 INT, vendido INT,"
                          " tarja TEXT, doses TEXT, forma TEXT, quant TEXT, dose TEXT, pmc TEXT);"
                          "CREATE TABLE eans(ean TEXT, ap INT);")
        n, ali = 0, None
        for x in le_planilha(planilha):
            if ali is None:
                ali = sorted((k[4:] for k in x if k.startswith("pmc ")), key=float)
            if _limpo(x.get("hosp")) == "sim":
                continue
            a = apresenta(x["apres"]) or {"doses": "", "forma": "", "quant": "", "dose": ""}
            tipo, tarja = _limpo(x["tipo"]), _limpo(x.get("tarja"))
            n += 1
            con.execute("INSERT INTO ap VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (n, chave(x["subst"]), x["subst"][:200], x["produto"][:120], x["lab"][:120], re.sub(r"\D", "", x.get("cnpj") or "") or x["lab"][:60], TIPOS.get(tipo, "n"),
                         int(_limpo(x["regime"]) != "regulado"), int(_limpo(x.get("icms0")) == "sim"), int(_limpo(x.get("vendido", "sim")) == "sim"),
                         "s" if "sem tarja" in tarja else "p" if "preta" in tarja else "v" if "vermelha" in tarja else "", a["doses"], a["forma"], a["quant"], a["dose"][:80],
                         ",".join(str(_centavos(x.get("pmc " + k))) for k in ali)))
            con.executemany("INSERT INTO eans VALUES(?,?)", [(e, n) for e in {_ean(x.get(c)) for c in ("ean1", "ean2", "ean3")} if e])
        if not n:
            raise ValueError("a planilha veio vazia")
        con.executescript("CREATE INDEX ap_s ON ap(subst, doses); CREATE INDEX ean_i ON eans(ean);")
        con.executemany("INSERT INTO meta VALUES(?,?)", [("versao", versao), ("aliquotas", json.dumps(ali)), ("linhas", str(n))])
        con.commit()
    except BaseException:
        con.close()
        os.remove(tmp)
        raise
    con.close()
    os.replace(tmp, destino)
    return n


# ---------- o nome do item ----------

_FORAS = {"vet", "veterinario", "veterinaria", "pet", "cao", "caes", "cachorro", "cachorros", "gato", "gatos", "canino", "felino", "manipulado", "manipulada", "manipulados"}
# a forma no nome do item → como a planilha começa a dela
_FORMAS_NOME = ((r"comp(?:rimidos?|rs?|s)?|cprs?|cps?|drageas?", ("com", "drg", "pas")), (r"caps?|capsulas?", ("cap",)), (r"xarope", ("xpe",)), (r"gotas?", ("sol", "sus", "emu")),
                (r"suspensao", ("sus",)), (r"solucao", ("sol",)), (r"creme", ("crem",)), (r"pomada", ("pom",)), (r"gel", ("gel",)), (r"locao", ("loc",)), (r"adesivos?", ("ades",)),
                (r"injetavel|ampolas?|canetas?|injecao", ("sol", "sus", "po")), (r"colirio", ("sol", "sus")), (r"spray|aerossol", ("sol", "sus", "aer", "spr")))
_UNIDADES = r"(?:comp(?:rimidos?|rs?|s)?|cprs?|cps?|caps?|capsulas?|drageas?|un|und|unid|unidades?|pastilhas?|adesivos?)"
_DE_JEITO = {"prol": r"xr|sr|er|xl|lp|ap|cr|od|retard|prolongada", "orodisp": r"odt|orodispersive(?:l|is)|flash|zydis", "mast": r"mastigave(?:l|is)", "efev": r"efervescentes?",
             "subl": r"sublingua(?:l|is)", "mole": r"mole|liquigel|gelatinosas?", "vag": r"vagina(?:l|is)", "oft": r"colirio|oftalmic[oa]", "nas": r"nasa(?:l|is)", "inj": r"injetavel|ampolas?|canetas?|injecao",
             "sus": r"dispersive(?:l|is)|para suspensao"}
_JEITOS = {"prol", "orodisp", "mast", "efev", "subl", "mole", "vag", "oft", "nas", "inj", "retard", "mod", "sus"}
# as palavras do laboratório que não dizem qual é ele; e o nome que a farmácia usa no lugar do da empresa
_LAB_COMUM = set("laboratorio laboratorios industria industrial comercio produtos farmaceutica farmaceutico farmaceuticos farmaceuticas quimica quimico quimicos farmoquimica brasil brasileiro"
                 " nacional instituto pharma ltda limitada cia fundacao para remedio popular universidade federal grande norte estado cientifica biologica medicamentos importadora importacao"
                 " exportacao distribuidora uniao nova saude vida biociencias com ind sul rio sao paulo minas geral".split())
_LAB_NOME = {"neo quimica": "brainfarma"}
# o nome que é o do próprio produto, de qualquer laboratório: não é marca
_NAO_MARCA = set("vitamina vitaminas complexo soro agua alcool polivitaminico calcio ferro sal oleo extrato xarope pomada creme gel acido colageno magnesio zinco glicose lactulose".split())
# o fim do nome de outros princípios ativos: com um deles sobrando, o item é uma combinação
_OUTRO = re.compile(r"\w*(?:sartana|pril|gliptina|gliflozina|statina|tiazida|dipino|olol|formina|glitazona|terol|sona|solona|mida|talidona|lorida|pirida|mibe|fibrato|dopa"
                    r"|lactona|tropio|amol|onida|diol|gestrel|sterona|lukaste|parina|cilina|floxacino|micina|azol|feno|triptana|pirona)|hctz?|composto|plus|duo|cafeina")


@lru_cache(maxsize=4096)
def do_nome(nome):
    """O que o nome de um item (ou de um produto da loja) diz: {doses, palavras, formas, jeitos, quant, mais}; None sem a dose."""
    t = _limpo(nome)
    liquido = re.search(r"/\s*\d*\s*(?:ml|g)\b|\b(?:creme|pomada|gel|locao|xarope|gotas?|suspensao|solucao)\b", t)
    qs = set()

    def quant(m):
        qs.add(f"{_numero(m.group(1)):g}{m.group(2) if m.lastindex and m.lastindex > 1 and m.group(2) else ''}")
        return " "
    # primeiro o que é claramente a quantidade: «30 comprimidos», «c/ 30», «20 ml» (o «/5 ml» é da dose) e, no creme, «30 g»
    t2 = re.sub(rf"(?<![\d.,/])({_NUM})\s*{_UNIDADES}\b\.?", quant, t)
    t2 = re.sub(rf"(?:\bc/|\bcom\b|\bcx\b|\bx\b)\s*({_NUM})(?!\s*(?:mg|mcg|ug|g|ui|ml|[.,/\d]))\b", quant, t2)
    t2 = re.sub(rf"(?<![\d.,/])(?<!/ )({_NUM})\s*(ml)\b(?!\s*/)", quant, t2)
    if liquido:
        ultimo = list(re.finditer(rf"(?<![\d.,/])(?<!/ )({_NUM})\s*(g)\b(?!\s*/)", t2))
        if ultimo:
            quant(ultimo[-1])
            t2 = t2[:ultimo[-1].start()] + " " + t2[ultimo[-1].end():]
    ds, resto = doses(t2)
    if not ds:
        return None
    formas = [f for r, f in _FORMAS_NOME if re.search(rf"(?<![a-z])(?:{r})(?![a-z])", t)]
    return {"doses": "+".join(ds), "palavras": re.findall(r"[a-z]+(?:-[a-z]+)*", resto), "formas": formas, "quant": qs.pop() if len(qs) == 1 else "", "mais": "+" in t and len(ds) == 1,
            "jeitos": {j for j, r in _DE_JEITO.items() if re.search(rf"\b(?:{r})\b", t)}}


def _serve_forma(n, forma):
    """A forma da planilha cabe no que o nome diz?"""
    ps = forma.split()
    if not ps:
        return False
    return all(ps[0] in fs for fs in n["formas"])


def _escolhe_forma(n, formas):
    """Das formas que cabem, a que o nome diz; None na dúvida. Sem dizer (XR, mastigável…), a comum vem antes; só há uma, é ela."""
    formas = sorted({f for f in formas if _serve_forma(n, f)})
    tem = {f: _JEITOS & set(f.split()[1:]) for f in formas}
    if n["jeitos"]:
        formas = [f for f in formas if any(j in tem[f] or (j == "prol" and tem[f] & {"mod", "retard"}) for j in n["jeitos"])]
    elif any(not tem[f] for f in formas):
        formas = [f for f in formas if not tem[f]]
        formas = [f for f in formas if " " not in f] or formas
    return formas[0] if len(formas) == 1 else None


_POR_EXTENSO = {"com": ("comprimido", "comprimidos"), "cap": ("cápsula", "cápsulas"), "drg": ("drágea", "drágeas"), "pas": ("pastilha", "pastilhas"),
                "ades": ("adesivo", "adesivos")}


def quant_txt(quant, forma):
    """«30 comprimidos», «20 ml»; "" sem a quantidade."""
    m = re.fullmatch(r"([\d.]+)(ml|g)?", quant or "")
    if not m:
        return ""
    n = m.group(1).replace(".", ",")
    return f"{n} {m.group(2) or _POR_EXTENSO.get(forma.split()[0] if forma else '', ('unidade', 'unidades'))[n != '1']}"


_JEITO_TXT = {"prol": "XR", "orodisp": "orodispersível", "mast": "mastigável", "efev": "efervescente", "subl": "sublingual", "vag": "vaginal", "oft": "oftálmico", "nas": "nasal"}


def nome_da_busca(substancia, dose, forma, quant):
    """O nome com que o genérico se procura nas farmácias: «Losartana 50 mg 30 comprimidos», sem o sal e sem a água."""
    partes = []
    for s in substancia.split(";"):
        nucleo = ativos(_limpo(s))[0]
        ps = [p for p in s.lower().split() if set(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", _limpo(p))) & (nucleo | _LIGA)]
        while ps and _limpo(ps[-1]) in _LIGA:
            ps.pop()
        while ps and _limpo(ps[0]) in _LIGA:  # «cloridrato de metformina» sem o sal
            ps.pop(0)
        partes.append(" ".join(ps))
    nome, dose = " + ".join(p for p in partes if p), dose.lower()
    m = re.fullmatch(r"\(([^()]+)\)\s*([a-z/]+)", dose)  # «(875 + 125) mg» → «875 mg + 125 mg»
    if m:
        dose = " + ".join(f"{x.strip()} {m.group(2)}" for x in m.group(1).split("+"))
    jeito = " ".join(_JEITO_TXT[j] for j in forma.split()[1:] if j in _JEITO_TXT)
    return " ".join(f"{nome[:1].upper()}{nome[1:]} {dose} {jeito} {quant}".split())


def frase(x, reais):
    """O remédio para a Conversa e o CorrerIA; reais: como escrever um preço."""
    ps = []
    if x["genericos"]:
        ps.append(("há 1 genérico" if x["genericos"] == 1 else f"há {x['genericos']} genéricos") + " com a mesma substância e dose"
                  + (f", o mais barato por {reais(x['mais_barato']['preco'])} no {x['mais_barato']['loja']} ({x['mais_barato']['nome']})" if x.get("mais_barato") else ""))
        if x["receita"]:
            ps.append("com receita, a troca é com o farmacêutico ou o médico")
    if x["maximo"]:
        ps.append(f"preço máximo por lei {reais(x['maximo'])}" + (f", pela tabela da Anvisa de {x['tabela_velha']}, que tem mais de {OLD_DAYS} dias" if x.get("tabela_velha") else "") + (f" ({x['quantos']})" if x.get("quantos") else "")
                  + (f", e passa dele o preço de {', '.join(x['acima_nomes'])}" + ("; confirmar se é o mesmo laboratório" if x["conferir"] else "") if x.get("acima_nomes") else ""))
    return "; ".join(ps)


class Base:
    """A base aberta para ler. Os nomes das substâncias e das marcas ficam na memória (uns 8 mil); o resto, no banco."""

    def __init__(self, caminho):
        import sqlite3
        self.con = sqlite3.connect("file:" + urllib.parse.quote(os.path.abspath(caminho).replace("\\", "/")) + "?mode=ro&immutable=1", uri=True, check_same_thread=False)
        try:
            self._le()
        except BaseException:
            self.con.close()
            raise

    def _le(self):
        meta = dict(self.con.execute("SELECT k, v FROM meta"))
        self.versao, self.aliquotas = meta.get("versao", ""), json.loads(meta["aliquotas"])
        self.substancias, self.marcas = [], {}
        sais = {}
        for s, p in self.con.execute("SELECT DISTINCT subst, produto FROM ap WHERE tipo='g'"):  # «dipirona sódica» é como a farmácia chama a dipirona
            sais.setdefault(s, set()).update(ativos(_limpo(p).replace("+", " "))[1])
        for (s,) in self.con.execute("SELECT DISTINCT subst FROM ap WHERE subst<>''"):
            ns = [ativos(x) for x in s.split(";")]
            self.substancias.append((s, frozenset().union(*(n for n, _ in ns)), frozenset().union(sais.get(s, ()), *(x for _, x in ns))))
        for p, s in self.con.execute("SELECT DISTINCT produto, subst FROM ap WHERE tipo<>'g' AND subst<>''"):
            ps = tuple(re.findall(r"[a-z]+(?:-[a-z]+)*", _limpo(p)))
            nucleo, sal = next(((a, x) for y, a, x in self.substancias if y == s), (set(), set()))
            if ps and len(ps[0]) > 2 and ps[0] not in _NAO_MARCA and not set(ps) <= nucleo | sal | _LIGA:
                self.marcas.setdefault(ps[0], {}).setdefault(ps, set()).add((p, s))

    def fecha(self):
        self.con.close()

    COLS = "id, subst, nome_subst, produto, lab, cnpj, tipo, livre, icms0, vendido, tarja, doses, forma, quant, dose, pmc"

    def _ap(self, onde, *vals):
        return [dict(zip(self.COLS.split(", "), r)) for r in self.con.execute(f"SELECT {self.COLS} FROM ap WHERE {onde}", vals)]

    def _marca(self, ps):
        """A marca mais comprida que está no nome, com as palavras juntas."""
        melhor = None
        for i, p in enumerate(ps):
            for m, quais in self.marcas.get(p, {}).items():
                if tuple(ps[i:i + len(m)]) == m and (melhor is None or len(m) > len(melhor[0])):
                    melhor = (m, quais)
        return melhor

    def _pelo_nome(self, nome):
        """(as apresentações do nome, o que ele diz, se ele diz de que laboratório é); None sem certeza da substância ou da forma."""
        n = do_nome(nome)
        if not n or set(n["palavras"]) & _FORAS or n["mais"]:
            return None
        ps = set(n["palavras"])
        marca = self._marca(n["palavras"])
        if marca:
            rs = [r for p, s in marca[1] for r in self._ap("subst=? AND doses=? AND produto=?", s, n["doses"], p)]
            if not rs:
                marca = None
        if not marca:
            cabe = [s for s in self.substancias if s[1] <= ps and not {p for p in ps - s[1] if _METAL.fullmatch(p) or _SAL.fullmatch(p)} - s[2]
                    and not any(_OUTRO.fullmatch(p) for p in ps - s[1] - s[2])]
            maior = max((len(s[1]) for s in cabe), default=0)
            rs = [r for s in cabe if len(s[1]) == maior for r in self._ap("subst=? AND doses=? AND tipo='g'", s[0], n["doses"])]
            if not rs:  # sem genérico, o nome da substância vale pelo que houver
                rs = [r for s in cabe if len(s[1]) == maior for r in self._ap("subst=? AND doses=?", s[0], n["doses"])]
        forma = _escolhe_forma(n, {r["forma"] for r in rs})
        rs = [r for r in rs if r["forma"] == forma and (not n["quant"] or r["quant"] == n["quant"])]
        if not rs or len({r["subst"] for r in rs}) > 1:
            return None
        # o laboratório no nome («Losartana 50 mg EMS») escolhe o genérico dele
        quem = ps | {lab for nome_dele, lab in _LAB_NOME.items() if nome_dele in " ".join(n["palavras"])}
        do_lab = [] if marca else [r for r in rs if {p for p in re.findall(r"[a-z]{3,}", _limpo(r["lab"])) if p not in _LAB_COMUM} & quem]
        return do_lab or rs, n, bool(marca or do_lab)

    def acha(self, nome, ean=""):
        """{"linhas": as apresentações iguais ao item, "codigo": achou pelo código, "quant": a quantidade certa ou ""}; None na dúvida."""
        e = _ean(ean)
        rs = self._ap("id IN (SELECT ap FROM eans WHERE ean=?) AND doses<>'' AND subst<>''", e) if e else []
        if rs and len({(r["subst"], r["doses"], r["forma"], r["quant"]) for r in rs}) == 1:
            n = do_nome(nome)
            return {"linhas": rs, "codigo": True, "quant": rs[0]["quant"], "nome_diz": bool(n and n["quant"] and n["quant"] == rs[0]["quant"]),
                    "lab": bool((x := self._pelo_nome(nome)) and x[2])}
        x = self._pelo_nome(nome)
        if not x:
            return None
        return {"linhas": x[0], "codigo": False, "quant": x[1]["quant"], "nome_diz": bool(x[1]["quant"]), "lab": x[2]}

    def consulta(self, nome, ean="", rates=("", "")):
        """rates: o ICMS do estado, como as colunas da planilha: (o geral, o dos genéricos ou ""). O que a tela e as ferramentas dizem do remédio: {genericos (quantos laboratórios), maximo, receita, quant, nome_diz (a quantidade), lab (o nome
        diz de quem é), codigo (achou por ele), generico, substancia, dose, quantos («30 comprimidos»),
        busca (o nome para procurar o genérico), alvo}; None sem certeza."""
        a = self.acha(nome, ean)
        if not a:
            return None
        r = a["linhas"][0]
        iguais = self._ap("subst=? AND doses=? AND forma=?", r["subst"], r["doses"], r["forma"])
        genericos = {x["cnpj"] for x in iguais if x["tipo"] == "g" and x["vendido"] and (not a["quant"] or x["quant"] == a["quant"])}
        # o preço máximo é de cada laboratório: só com o código de barras, a marca ou o laboratório no nome
        maximos = {self._pmc(x, rates) for x in a["linhas"]} if a["quant"] and (a["codigo"] or a["lab"]) else {0}
        maximo = maximos.pop() if len(maximos) == 1 else 0
        tarjas = [x["tarja"] for x in iguais if x["tarja"]]
        subst = " + ".join(x.strip().capitalize() for x in r["nome_subst"].split(";"))
        return {"genericos": len(genericos), "maximo": maximo / 100 if maximo else None, "receita": tarjas.count("s") * 2 <= len(tarjas), "quant": a["quant"], "nome_diz": a["nome_diz"], "lab": a["lab"],
                "codigo": a["codigo"], "generico": r["tipo"] == "g", "substancia": subst, "dose": r["dose"], "quantos": quant_txt(a["quant"], r["forma"]),
                "busca": nome_da_busca(r["nome_subst"], r["dose"], r["forma"], quant_txt(a["quant"], r["forma"])),
                "alvo": {k: r[k] for k in ("subst", "doses", "forma")} | {"quant": a["quant"]}}

    def _pmc(self, r, rates):
        """O preço máximo da apresentação com o ICMS do estado, em centavos; 0 sem ele: o liberado, o isento de ICMS (depende do estado) e o estado que não se sabe."""
        ali = (rates[1] if r["tipo"] == "g" else "") or rates[0]
        if r["livre"] or r["icms0"] or ali not in self.aliquotas:
            return 0
        return int(r["pmc"].split(",")[self.aliquotas.index(ali)])

    def e_generico(self, produto, alvo):
        """O produto da loja é um genérico deste remédio, com a mesma dose, forma e quantidade?"""
        n = do_nome(produto)
        if not alvo.get("quant") or not n or n["quant"] != alvo["quant"] or n["doses"] != alvo["doses"] or self._marca(n["palavras"]):
            return False
        x = self._pelo_nome(produto)
        return bool(x and x[0][0]["tipo"] == "g" and x[0][0]["subst"] == alvo["subst"] and x[0][0]["forma"] == alvo["forma"])


if __name__ == "__main__":  # o processo à parte do servidor: planilha, base e versão
    print(monta(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ""))

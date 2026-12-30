"""A leitura da nota fiscal (NFC-e e NF-e): da página aberta no Chrome virtual ou de um arquivo XML ou HTML.

Não burla CAPTCHA nem lê em massa: a pessoa abre a nota no Chrome virtual, resolve a verificação da SEFAZ e manda ler a página aberta, ou
importa o arquivo baixado. Só biblioteca padrão."""
from html.parser import HTMLParser
import ipaddress
import re
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET

from shared import payment_codes, receipt_portals
from shared.strip_ids import without_ids

ITEM_WORDS = (
    "pano copa", "pano de prato", "jarra", "pote", "potes", "conj.potes", "conjunto de potes",
    "panela", "frigideira", "copo", "copos", "taca", "taça", "prato", "talher", "garfo", "faca",
    "colher", "toalha", "travesseiro", "lencol", "lençol", "cobertor", "edredom", "lampada", "lâmpada",
    "cabo ", "adaptador", "carregador", "extensao", "extensão", "regua", "régua", "tomada", "fone ",
    "ferramenta", "chave de fenda", "martelo", "alicate", "balde", "vassoura", "rodo", "cabide",
    "organizador", "caixa plast", "lixeira", "escorredor", "forma ", "assadeira", "garrafa term",
    "garrafa térm", "mop ", "tapete", "cortina", "vaso ", "tesoura", "pilha recarreg",
    "notebook", "monitor", "teclado", "mouse", "ssd", "hd externo", "roteador", "impressora",
    "smartphone", "celular", "tablet", "smartwatch", "relogio", "relógio", "televis", "smart tv",
    "geladeira", "fogao", "fogão", "microondas", "micro-ondas", "air fryer", "airfryer", "cafeteira",
    "liquidificador", "aspirador", "furadeira", "parafusadeira", "ventilador", "ar condicionado",
    "cadeira", "mesa ", "sofa", "sofá", "colchao", "colchão", "armario", "armário", "estante",
    "mochila", "mala ", "bicicleta", "camera", "câmera", "caixa de som", "fechadura", "interruptor",
    "sensor ", "placa ", "memoria ram", "memória ram", "gabinete", "fonte atx", "nobreak",
)

CONSUMABLE_WORDS = (
    "racao", "ração", "petisco", "areia higien", "tapete higien", "detergente", "sabao", "sabão",
    "amaciante", "desinfetante", "agua sanitaria", "água sanitária", "papel higien", "papel toalha",
    "guardanapo", "shampoo", "xampu", "condicionador", "sabonete", "creme dental", "pasta de dente",
    "desodorante", "protetor solar", "fralda", "lenco umed", "lenço umed", "cafe ", "café ",
    "leite ", "arroz", "feijao", "feijão", "macarrao", "macarrão", "azeite", "oleo ", "óleo ",
    "acucar", "açúcar", "farinha", "biscoito", "chocolate", "refrigerante", "cerveja", "vinho ",
    "suco ", "agua mineral", "água mineral", "whey", "creatina", "vitamina", "suplemento",
    "comprimido", "capsula", "cápsula", "pomada", "colirio", "colírio", "xarope", "remedio",
    "remédio", "medicamento", "pilha alcalina", "cartucho tinta", "toner ", "filtro de agua",
    "filtro de água", "refil ", "saco de lixo", "esponja", "alcool", "álcool",
)

SHORT_ACRONYMS = {"KG", "G", "MG", "ML", "L", "UN", "CX", "PC", "PCT", "LT", "GF", "LED", "USB", "HDMI", "UV", "TV", "HD", "SSD", "PET", "BOV", "FGO", "SC", "RS", "PR", "SP", "RJ", "MG"}
PREPOSITIONS = {"de", "da", "do", "das", "dos", "e", "em", "com", "sem", "para", "por", "a", "ao", "na", "no"}
DISCRETE_UNITS = {"UN", "UND", "UNID", "CX", "PC", "PÇ", "PCT", "FR", "LT", "GF", "FD", "DZ", "PT", "EMB", "BD", "SC"}
INVOICE_URL_RE = re.compile(r"(nfce|nfe|sefaz|sef\.|fazenda\.|sat\.sef|svrs|dfe\.|sefin|sefa\.|danfe)", re.I)

def _sa(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


def ignore_rules(v) -> list:
    """A lista do Nunca controlar: um NCM (de 2 a 8 números: vale para os que começam com ele), um EAN (de 12 a 14 números, o código de barras
    inteiro) ou um pedaço do nome. Até 100, cada um com até 60 letras, sem repetir."""
    out = []
    for x in v if isinstance(v, list) else []:
        t = " ".join(str(x or "").split())[:60]
        so = re.sub(r"[\s.]", "", t)
        t = so if so.isdigit() else t
        if (t.isdigit() and (2 <= len(t) <= 8 or 12 <= len(t) <= 14)) or (not t.isdigit() and len(_sa(t)) >= 2):
            if _sa(t) not in {_sa(y) for y in out}:
                out.append(t)
    return out[:100]


def ignored(it, rule_list) -> str:
    """A regra do Nunca controlar que pega este item da nota ('' se nenhuma)."""
    ncm = re.sub(r"\D", "", str((it or {}).get("ncm") or ""))
    ean = re.sub(r"\D", "", str((it or {}).get("ean") or ""))
    names = " | ".join(_sa((it or {}).get(k)) for k in ("nome", "nome_original"))
    for r in rule_list or []:
        if r.isdigit() and len(r) >= 12:  # O EAN, o código inteiro
            if ean and ean.lstrip("0") == r.lstrip("0"):
                return r
        elif r.isdigit():
            if ncm and ncm.startswith(r):
                return r
        elif re.search(r"(?<![a-z0-9])" + re.escape(_sa(r)), names):
            return r
    return ""


def mark_ignored(items, rule_list) -> int:
    n = 0
    for it in items or []:
        r = ignored(it, rule_list)
        if r:
            it["ignorado"] = r
            n += 1
        else:
            it.pop("ignorado", None)
    return n


def valid_ean(code_id) -> str:
    """Confere se um código é um GTIN/EAN válido (8, 12, 13 ou 14 dígitos com dígito verificador GS1). Normaliza GTIN-14 com zero à esquerda (ex.
    0789… usado na SEFAZ) para EAN-13."""
    dig = re.sub(r"\D", "", str(code_id or ""))
    if len(dig) not in (8, 12, 13, 14) or dig == "0" * len(dig):
        return ""
    total = 0
    for i, ch in enumerate(reversed(dig[:-1])):
        total += int(ch) * (3 if i % 2 == 0 else 1)
    dv = (10 - (total % 10)) % 10
    if dv != int(dig[-1]):
        return ""
    if len(dig) == 14 and dig.startswith("0"):
        return dig[1:]
    return dig


def is_invoice_url(url):
    """Diz se um endereço parece ser de portal de consulta de NFC-e ou NF-e."""
    u = str(url or "").strip()
    return bool(u.startswith(("http://", "https://")) and INVOICE_URL_RE.search(u))


def _safe_url(url):
    p = urllib.parse.urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValueError("Endereço inválido. Cole um link http:// ou https:// da nota fiscal.")
    host = p.hostname.lower().strip("[]")
    if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0") or host.endswith((".local", ".internal")):
        raise ValueError("Endereço local não é aceito.")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError("Endereço de rede interna não é aceito.")
    except ValueError as e:
        if "rede interna" in str(e):
            raise
    return url


# a chave de acesso: UF, ano e mês, CNPJ, modelo, série, número, tipo, código e o dígito. Desde julho de 2026 há CNPJ com letras nas 12 primeiras posições
_KEY = re.compile(r"\d{6}[0-9A-Z]{12}\d{26}")


def key_digit_ok(key):
    """O último dígito da chave: o módulo 11, com cada letra valendo o código dela menos 48 (Nota Técnica 2026.004)."""
    rest = sum((ord(c) - 48) * (2 + i % 8) for i, c in enumerate(reversed(key[:43]))) % 11
    return int(key[43]) == (0 if rest < 2 else 11 - rest)


def access_key(text):
    """A chave de acesso que está no texto, sem espaços nem pontos, ou "". A que tem letras só vale com o dígito certo: sem ele, seria um texto qualquer."""
    t = str(text or "")
    digits = re.sub(r"\D", "", t)
    if len(digits) == 44:
        return digits
    m = _KEY.search(re.sub(r"[\s./-]", "", t).upper())
    return m[0] if m and (m[0].isdigit() or key_digit_ok(m[0])) else ""


def normalize_destination(text):
    """Recebe o link do QR Code ou a chave de acesso, de 44 letras e números (NF-e 55 ou NFC-e 65), e devolve {url, chave, modelo}."""
    t = " ".join(str(text or "").split())
    if not t:
        raise ValueError("Cole o link do QR Code ou a chave de 44 caracteres da nota.")
    if re.match(r"^https?://", t, re.I):
        url = _safe_url(t)
        m = _KEY.search(url.upper())
        key = access_key(m[0]) if m else ""
        model = key[20:22] if len(key) == 44 else ("55" if "nfe.fazenda.gov.br" in url.lower() else "")
        return {"url": url, "chave": key, "modelo": model}
    key = access_key(t)
    if key:
        uf, model = key[:2], key[20:22]
        if model == "55":
            return {"url": receipt_portals.national(), "chave": key, "modelo": "55"}
        return {"url": receipt_portals.of_state(uf), "chave": key, "modelo": model}
    raise ValueError("Cole o link inteiro do QR Code (https://…) ou a chave de 44 caracteres da nota.")


def _num_br(txt):
    s = re.sub(r"[^\d.,-]", "", str(txt or ""))
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def sanitize_name(name):
    """Transforma nomes em CAIXA ALTA de cupom fiscal em texto legível, preservando siglas e medidas."""
    t = " ".join(str(name or "").split())
    if not t:
        return ""
    letters = [c for c in t if c.isalpha()]
    if not letters or sum(1 for c in letters if c.isupper()) / len(letters) < 0.75:
        return t[:140]
    words = t.split(" ")
    out = []
    for i, w in enumerate(words):
        clean = re.sub(r"[^A-Za-zÀ-ÿ0-9]", "", w)
        up = clean.upper()
        if up in SHORT_ACRONYMS or re.match(r"^\d+[A-Z]{1,3}$", up):
            out.append(w.upper())
        elif i > 0 and w.lower() in PREPOSITIONS:
            out.append(w.lower())
        else:
            out.append(w.capitalize())
    return " ".join(out)[:140]


def suggest_destination(name, model=""):
    s = " " + str(name or "").lower() + " "
    if str(model or "") == "55":
        for kw in CONSUMABLE_WORDS:
            if kw in s:
                return "consumivel"
        return "item"
    for kw in ITEM_WORDS:
        if kw in s:
            return "item"
    return "consumivel"


def _group_items(items):
    grouped, by_key = [], {}
    for it in items:
        code_id = str(it.get("ean") or it.get("codigo") or "").strip()
        unit = str(it.get("un") or "UN").upper().strip() or "UN"
        pu = round(float(it.get("preco_unit") or 0), 4)
        key = (code_id, str(it.get("nome_original") or "").upper(), unit, pu) if code_id and unit in DISCRETE_UNITS else None
        if key and key in by_key:
            dest = by_key[key]
            dest["qtd"] = round(dest["qtd"] + float(it["qtd"]), 3)
            dest["preco_total"] = round(dest["preco_total"] + float(it["preco_total"]), 2)
        else:
            backup = dict(it)
            grouped.append(backup)
            if key:
                by_key[key] = backup
    return grouped


def _finish_item(orig_name, code="", ean="", qty_count=1.0, unit="UN", unit_price=0.0, total_price=0.0, model="", ncm=""):
    orig = " ".join(str(orig_name or "").split())
    if not orig:
        return None
    orig, has_left = without_ids(orig)  # Muita loja escreve o IMEI ou a série no nome do produto
    orig = orig or "Item da nota"
    q = round(float(qty_count), 3) if qty_count and qty_count > 0 else 1.0
    if q == int(q):
        q = int(q)
    pu = round(float(unit_price or 0), 2)
    pt = round(float(total_price or 0), 2)
    if not pt and pu:
        pt = round(pu * float(q), 2)
    if not pu and pt and q:
        pu = round(pt / float(q), 2)
    ean_ok = valid_ean(ean) or valid_ean(code)
    return {
        "nome": sanitize_name(orig),
        "nome_original": orig[:160],
        "codigo": str(code or "").strip()[:40],
        "ean": ean_ok,
        "qtd": q,
        "un": (str(unit or "UN").strip().upper() or "UN")[:10],
        "preco_unit": pu,
        "preco_total": pt,
        "destino": suggest_destination(orig, model=model),
        **({"tirei": has_left} if has_left else {}),  # o que saiu do nome, para a tela dizer; não vai para a nota guardada
        **({"ncm": re.sub(r"\D", "", str(ncm))[:8]} if re.sub(r"\D", "", str(ncm or "")) else {}),
    }


def parse_xml(content):
    """Lê um XML oficial de NF-e ou NFC-e (nfeProc / NFe / infNFe)."""
    txt = str(content or "").strip()
    if "<!DOCTYPE" in txt.upper() or "<!ENTITY" in txt.upper():
        raise ValueError("XML com declarações externas não é aceito.")
    try:
        root = ET.fromstring(txt)
    except ET.ParseError as e:
        raise ValueError("Não consegui ler este XML. Baixe o arquivo da nota de novo.") from e

    def tag(el):
        return el.tag.rsplit("}", 1)[-1] if isinstance(el.tag, str) else ""

    def find(el, full_path):
        current = el
        for part in full_path.split("/"):
            if current is None:
                return None
            current = next((c for c in current if tag(c) == part), None)
        return current

    def txt_of(el, full_path):
        n = find(el, full_path)
        return " ".join((n.text or "").split()) if n is not None and n.text else ""

    inf = next((el for el in root.iter() if tag(el) == "infNFe"), None)
    if inf is None:
        raise ValueError("Este XML não é de uma nota fiscal.")

    key = access_key(str(inf.attrib.get("Id") or "").removeprefix("NFe"))
    emit = find(inf, "emit")
    ide = find(inf, "ide")
    tot = find(inf, "total/ICMSTot")
    emitter = txt_of(emit, "xFant") or txt_of(emit, "xNome")
    cnpj = txt_of(emit, "CNPJ")
    if len(cnpj) == 14:
        cnpj = f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}"
    dh = txt_of(ide, "dhEmi") or txt_of(ide, "dEmi")
    br_date = f"{dh[8:10]}/{dh[5:7]}/{dh[:4]}" if re.match(r"^\d{4}-\d{2}-\d{2}", dh) else dh[:10]
    number = txt_of(ide, "nNF")
    series = txt_of(ide, "serie")
    model = txt_of(ide, "mod") or (key[20:22] if len(key) == 44 else "")
    total = _num_br(txt_of(tot, "vNF")) or 0.0
    page_no = find(inf, "pag/detPag")
    payment = payment_codes.read(txt_of(page_no, "tPag"), txt_of(page_no, "card/tBand")) if page_no is not None else {"meio": "", "rotulo": ""}

    items = []
    for det in (c for c in inf if tag(c) == "det"):
        prod = find(det, "prod")
        if prod is None:
            continue
        ean = txt_of(prod, "cEAN")
        if ean.upper() == "SEM GTIN":
            ean = ""
        item = _finish_item(
            txt_of(prod, "xProd"),
            code=txt_of(prod, "cProd"),
            ean=ean,
            qty_count=_num_br(txt_of(prod, "qCom")) or 1.0,
            unit=txt_of(prod, "uCom") or "UN",
            unit_price=_num_br(txt_of(prod, "vUnCom")) or 0.0,
            total_price=_num_br(txt_of(prod, "vProd")) or 0.0,
            model=model,
            ncm=txt_of(prod, "NCM"),
        )
        if item:
            items.append(item)
    if not items:
        raise ValueError("Nenhum item encontrado no XML da nota.")
    items = _group_items(items)
    if not total:
        total = round(sum(i["preco_total"] for i in items), 2)
    return {
        "origem": "xml",
        "modelo": model,
        "emitente": sanitize_name(emitter) or "Estabelecimento",
        "cnpj": cnpj,
        "data": br_date,
        "numero": number,
        "serie": series,
        "chave": key,
        "total": round(total, 2),
        "pagamento": payment,
        "qtd_linhas": len(items),
        "itens": items,
    }


_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


class _DanfeHtmlParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.emitter = ""
        self.key = ""
        self.total = None
        self.items = []
        self.all_text = []
        self._in_script = False
        self._battery = []
        self._in_table = False
        self._tab_prof = 0
        self._current_tr = None
        self._target_span = None
        self._buf = []

    def _has_class(self, attrs, *names):
        cls = set((attrs.get("class") or "").split())
        return any(n in cls for n in names)

    def handle_starttag(self, tag, attrs_list):
        attrs = dict(attrs_list)
        t = tag.lower()
        if t in ("script", "style"):
            self._in_script = True
            return
        if t in _VOID_TAGS:
            return
        self._battery.append(t)
        aid = attrs.get("id") or ""
        if t == "table" and (aid in ("tabResult", "myTable") or "tabResult" in aid):
            self._in_table = True
            self._tab_prof = len(self._battery)
        elif t == "tr" and (self._in_table or aid.lower().startswith("item")):
            self._current_tr = {"nome": "", "cod": "", "qtd": "", "un": "", "unit": "", "valor": ""}
        elif self._current_tr is not None and t in ("span", "td"):
            if self._has_class(attrs, "txtTit", "txtTit2") and not self._current_tr["nome"]:
                self._target_span, self._buf = "nome", []
            elif self._has_class(attrs, "RCod"):
                self._target_span, self._buf = "cod", []
            elif self._has_class(attrs, "Rqtd"):
                self._target_span, self._buf = "qtd", []
            elif self._has_class(attrs, "RUN"):
                self._target_span, self._buf = "un", []
            elif self._has_class(attrs, "RvlUnit"):
                self._target_span, self._buf = "unit", []
            elif self._has_class(attrs, "valor"):
                self._target_span, self._buf = "valor", []
        elif not self.emitter and (aid == "u20" or self._has_class(attrs, "txtTopo")):
            self._target_span, self._buf = "emitente", []
        elif not self.key and self._has_class(attrs, "chave"):
            self._target_span, self._buf = "chave", []
        elif self.total is None and self._has_class(attrs, "txtMax"):
            self._target_span, self._buf = "total", []

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ("script", "style"):
            self._in_script = False
            return
        if t in _VOID_TAGS:
            return
        if self._target_span and t in ("span", "div", "td"):
            val = " ".join("".join(self._buf).split())
            if self._target_span == "emitente" and val:
                self.emitter = val
            elif self._target_span == "chave" and val:
                self.key = access_key(val) or self.key
            elif self._target_span == "total" and val:
                self.total = _num_br(val)
            elif self._current_tr is not None and self._target_span in self._current_tr and val:
                self._current_tr[self._target_span] = val
            self._target_span, self._buf = None, []
        if t == "tr" and self._current_tr is not None:
            r = self._current_tr
            if r["nome"]:
                self.items.append(r)
            self._current_tr = None
        if self._in_table and len(self._battery) == self._tab_prof and t == "table":
            self._in_table = False
        if self._battery:
            self._battery.pop()

    def handle_data(self, data):
        if self._in_script:
            return
        if self._target_span:
            self._buf.append(data)
        if data.strip():
            self.all_text.append(data.strip())


class _NfePortalHtmlParser(HTMLParser):
    """Lê o HTML da consulta pública de NF-e (modelo 55) do Portal Nacional (nfe.fazenda.gov.br — #Prod)."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []
        self.pairs = []  # (label, span_val) globais para emitente/cnpj/data/total/chave
        self._in_script = False
        self._in_prod = False
        self._prod_prof = 0
        self._battery = []
        self._tab_mode = ""  # "toggle" | "toggable"
        self._tab_prof = 0
        self._current = None
        self._td_target = None
        self._in_label = False
        self._in_span = False
        self._lbl_buf = []
        self._val_buf = []
        self._last_lbl = ""

    def handle_starttag(self, tag, attrs_list):
        attrs = dict(attrs_list)
        t = tag.lower()
        if t in ("script", "style"):
            self._in_script = True
            return
        if t in _VOID_TAGS:
            return
        self._battery.append(t)
        aid = attrs.get("id") or ""
        cls = set((attrs.get("class") or "").split())
        if aid == "Prod":
            self._in_prod = True
            self._prod_prof = len(self._battery)
        if t == "table" and self._in_prod:
            if "toggle" in cls:
                self._tab_mode, self._tab_prof = "toggle", len(self._battery)
                self._current = {"nome": "", "qtd": "", "un": "", "valor": "", "codigo": "", "ean": "", "unit": "", "ncm": ""}
            elif "toggable" in cls and self.items:
                self._tab_mode, self._tab_prof = "toggable", len(self._battery)
                self._current = self.items[-1]
        elif self._tab_mode == "toggle" and self._current is not None and t == "td":
            for c, field in (("fixo-prod-serv-descricao", "nome"), ("fixo-prod-serv-qtd", "qtd"),
                             ("fixo-prod-serv-uc", "un"), ("fixo-prod-serv-vb", "valor")):
                if c in cls:
                    self._td_target, self._val_buf = field, []
                    break
        elif t == "label":
            self._in_label, self._lbl_buf = True, []
        elif t == "span" and not self._td_target:
            self._in_span, self._val_buf = True, []

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ("script", "style"):
            self._in_script = False
            return
        if t in _VOID_TAGS:
            return
        if t == "td" and self._td_target and self._current is not None:
            val = " ".join("".join(self._val_buf).split())
            if val:
                self._current[self._td_target] = val
            self._td_target, self._val_buf = None, []
        elif t == "label" and self._in_label:
            self._last_lbl = " ".join("".join(self._lbl_buf).split())
            self._in_label, self._lbl_buf = False, []
        elif t == "span" and self._in_span:
            val = " ".join("".join(self._val_buf).split())
            self._in_span, self._val_buf = False, []
            if self._last_lbl and val:
                lbl_l = self._last_lbl.lower()
                if self._tab_mode == "toggable" and self._current is not None:
                    if "ean comercial" in lbl_l:
                        self._current["ean"] = val
                    elif "ean tribut" in lbl_l and (not self._current.get("ean") or str(self._current.get("ean")).upper() == "SEM GTIN"):
                        self._current["ean"] = val
                    elif "código do produto" in lbl_l or "codigo do produto" in lbl_l:
                        self._current["codigo"] = val
                    elif "código ncm" in lbl_l or "codigo ncm" in lbl_l or lbl_l == "ncm":  # Para o Nunca controlar
                        self._current["ncm"] = val
                    elif "valor unitário de comercialização" in lbl_l or "valor unitario de comercializacao" in lbl_l:
                        self._current["unit"] = val
                else:
                    self.pairs.append((lbl_l, val))
                self._last_lbl = ""
        if t == "table" and self._tab_mode and len(self._battery) == self._tab_prof:
            if self._tab_mode == "toggle" and self._current and self._current["nome"]:
                self.items.append(self._current)
            self._tab_mode, self._current = "", None
        if self._in_prod and len(self._battery) == self._prod_prof:
            self._in_prod = False
        if self._battery:
            self._battery.pop()

    def handle_data(self, data):
        if self._in_script:
            return
        if self._td_target or self._in_span:
            self._val_buf.append(data)
        elif self._in_label:
            self._lbl_buf.append(data)


def parse_html(html, url=""):
    """Lê o HTML renderizado de uma página pública de NFC-e (XSLT 2.07) ou NF-e (Portal Nacional)."""
    raw = str(html or "")
    if not raw.strip():
        raise ValueError("A página aberta está vazia.")
    p = _DanfeHtmlParser()
    p.feed(raw)
    text = " ".join(p.all_text)

    model = ""
    emitter = p.emitter
    key = p.key
    total_html = p.total
    cnpj_extra, data_extra, num_extra, ser_extra = "", "", "", ""
    pay_method_txt, pay_brand_txt = "", ""
    items = []
    for r in p.items:
        m_cod = re.search(r"(\d+)", r["cod"])
        m_qty = re.search(r"(\d[\d.,]*)", r["qtd"])
        unit = re.sub(r"^UN\s*:\s*", "", r["un"], flags=re.I).strip() or "UN"
        m_unit = re.search(r"(\d[\d.,]*)", r["unit"])
        m_val = re.search(r"(\d[\d.,]*)", r["valor"])
        item = _finish_item(
            r["nome"],
            code=m_cod.group(1) if m_cod else "",
            qty_count=_num_br(m_qty.group(1)) if m_qty else 1.0,
            unit=unit,
            unit_price=_num_br(m_unit.group(1)) if m_unit else 0.0,
            total_price=_num_br(m_val.group(1)) if m_val else 0.0,
            model="65",
        )
        if item:
            items.append(item)

    if items:
        model = "65"
    else:
        # Tenta o formato detalhado (Portal Nacional da NF-e 55 e consulta detalhada da NFC-e 65, ex. SC)
        pn = _NfePortalHtmlParser()
        pn.feed(raw)
        if pn.items:
            model_pn = ""
            for lbl, val in pn.pairs:
                if not emitter and ("nome / razão social" in lbl or "nome / razao social" in lbl or "nome fantasia" in lbl):
                    emitter = val
                elif not cnpj_extra and lbl == "cnpj":
                    cnpj_extra = val
                elif not data_extra and ("data de emissão" in lbl or "data de emissao" in lbl):
                    data_extra = val[:10]
                elif not num_extra and lbl in ("número", "numero"):
                    num_extra = val
                elif not ser_extra and lbl in ("série", "serie"):
                    ser_extra = val
                elif not model_pn and lbl == "modelo" and val.strip() in ("55", "65"):
                    model_pn = val.strip()
                elif total_html is None and (
                    "valor total da nfe" in lbl or "valor total da nf-e" in lbl or "valor total da nota fiscal" in lbl
                ):
                    total_html = _num_br(val)
                elif not key and "chave de acesso" in lbl:
                    key = access_key(val)
                elif not pay_method_txt and "meio de pagamento" in lbl:
                    pay_method_txt = val
                elif not pay_brand_txt and "bandeira" in lbl:
                    pay_brand_txt = val
            model = model_pn or (key[20:22] if len(key) == 44 else "") or "55"
            for r in pn.items:
                ean = "" if str(r.get("ean") or "").upper() == "SEM GTIN" else r.get("ean") or ""
                item = _finish_item(
                    r["nome"],
                    code=r.get("codigo") or "",
                    ean=ean,
                    qty_count=_num_br(r.get("qtd")) or 1.0,
                    unit=r.get("un") or "UN",
                    unit_price=_num_br(r.get("unit")) or 0.0,
                    total_price=_num_br(r.get("valor")) or 0.0,
                    model=model,
                    ncm=r.get("ncm") or "",
                )
                if item:
                    items.append(item)

    if not items:
        low = text.lower()
        if any(k in low for k in ("captcha", "não sou um robô", "nao sou um robo", "recaptcha", "hcaptcha", "verificação", "digite o código")):
            raise ValueError("A página ainda pede a verificação. Resolva no Chrome virtual, espere os itens aparecerem e toque em Ler nota aberta.")
        if "nfe.fazenda.gov.br" in str(url or "").lower() or ("dados da nf-e" in low and "produtos e serviços" in low):
            raise ValueError("No Chrome virtual, abra Produtos e Serviços e toque em Ler nota aberta. Ou importe o XML da nota.")
        raise ValueError("Não achei os itens na página aberta. Abra a nota no Chrome virtual e espere a lista aparecer.")

    items = _group_items(items)
    m_cnpj = re.search(r"CNPJ\s*:\s*([0-9A-Z]{2}[0-9A-Z./-]*\d)", text, re.I)
    m_data = re.search(r"Emiss[ãa]o\s*:\s*(\d{2}/\d{2}/\d{4})", text, re.I)
    m_num = re.search(r"N[úu]mero\s*:\s*(\d+)", text, re.I)
    m_ser = re.search(r"S[ée]rie\s*:\s*(\d+)", text, re.I)
    if not key:
        blocks = re.finditer(r"(?<![0-9A-Z])[0-9A-Z]{4}(?:\s*[0-9A-Z]{4}){10}(?![0-9A-Z])", text)
        key = next(filter(None, (access_key(m[0]) for m in blocks)), "") or access_key((_KEY.search(str(url or "").upper()) or [""])[0])
    if not model and len(key) == 44:
        model = key[20:22]
    if not pay_method_txt:
        m_pag = re.search(r"Forma\s+de\s+pagamento\s*:?\s*([^\n]+)", text, re.I)
        if m_pag:
            pay_method_txt = m_pag.group(1)[:60]
    payment = payment_codes.read(pay_method_txt, pay_brand_txt)
    total = total_html if total_html is not None else round(sum(i["preco_total"] for i in items), 2)
    return {
        "origem": "html",
        "modelo": model,
        "emitente": sanitize_name(emitter) or "Estabelecimento",
        "cnpj": cnpj_extra or (m_cnpj.group(1) if m_cnpj else ""),
        "data": data_extra or (m_data.group(1) if m_data else ""),
        "numero": num_extra or (m_num.group(1) if m_num else ""),
        "serie": ser_extra or (m_ser.group(1) if m_ser else ""),
        "chave": key,
        "total": round(float(total), 2),
        "pagamento": payment,
        "qtd_linhas": len(items),
        "itens": items,
    }


def parse_content(content, url=""):
    txt = str(content or "").lstrip("\ufeff \t\r\n")
    if not txt:
        raise ValueError("Nenhum conteúdo recebido da nota.")
    start = txt[:600].lower()
    if "<nfeproc" in start or "<infnfe" in start or (start.startswith("<?xml") and "<html" not in start and "<!doctype" not in start):
        return parse_xml(txt)
    return parse_html(txt, url=url)



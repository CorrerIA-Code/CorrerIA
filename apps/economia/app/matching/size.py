"""A medida escrita no nome do produto: quantos vêm, quanto tem cada um e o total."""
import re
from functools import lru_cache
from typing import NamedTuple

from helpers import money

NUM = r"\d+(?:[.,]\d+)?"
MEASURES = r"mls?|lts?|l|litros?|kgs?|kilos?|quilos?|g|grs?|gramas?|m|mts?|metros?"
UNITS = r"un|und|unid|unidades?"
# As palavras de quem conta embalagens («12 latas», «10 sachês»), e as do remédio, em que o peso é a dose
BOXES = r"latas?|latinhas?|garrafas?|garrafinhas?|caixas?|cxs?|caixinhas?|pacotes?|pacotinhos?|frascos?"
SACHETS = r"sach[eê]s?"
PILLS = r"comp(?:rimidos?|rs?|s)?|cprs?|cps?|c[aá]psulas?|caps?|dr[aá]geas?"
ROLLS = r"rolos?"

UNIT_NAME = re.compile(rf"({NUM})\s*({MEASURES}|{UNITS})\b", re.I)
COUNTED = re.compile(rf"(?<![\d.,])(?:(?P<times>\d{{1,3}})\s*x\s*)?(?P<q>{NUM})\s*(?:(?P<measure>{MEASURES})|(?P<un>{UNITS})|(?P<box>{BOXES})|(?P<sachet>{SACHETS})"
                     rf"|(?P<pill>{PILLS})|(?P<roll>{ROLLS})|(?P<held>sacos?|copos?))\b", re.I)
# "com 12", "c/ 6", "cx com 4", "pack 12", "350ml x 6": quantas embalagens. "com 10% de desconto", "com 20 off" e "com 500 mg" não são pacote
PACK = re.compile(r"(?:\bc/\s*|\bcom\s+|\bcx\.?\s*(?:com\s*)?|\b(?:pack|fardo|kit)\s*|\bx\s*)(\d{1,3})(?![\d,.])(?!\s*(?:%|(?:por\s*cento|mc?g|ui|reais|off|em|de\s+desc\w*)\b))", re.I)
# Sem medida nenhuma no nome, só conta o «c/ 30» que fecha o nome ou que diz em que vem: «Pão com 7 grãos» e «Pizza com 4 queijos» não são quantos vêm
HOLDER = re.compile(r"\b(?:bandeja|cartela|caixa|cx|pacote|pct|estojo|estoj|blister|tubo|frasco|pote|embalagem|kit|fardo|pack)\.?\s*(?:com\s*|c/\s*)?(\d{1,4})(?![\d,.])"
                    r"(?!\s*(?:%|(?:mc?g|ui|cm|mm|reais|off|anos|em)\b))", re.I)
AT_THE_END = re.compile(r"(?:\bc/\s*|\bcom\s+)(\d{1,4})\s*(?:$|[,;()\-])", re.I)

# "1kg Leve 3 Pague 2" são 3 kg; "Pague 5 Unidades" e "Pague 620g" não são o que vem
TAKE_PAY = re.compile(rf"\bleve\s*(\d{{1,2}})\s*pague\s*(\d{{1,2}})(?![\d,.])(\s*(?:{UNITS})\b)?", re.I)
PAY = re.compile(rf"\bpague\s*{NUM}\s*(?:{MEASURES}|{UNITS}|{ROLLS}|{BOXES}|{SACHETS}|{PILLS})\b", re.I)
# O que o concentrado rende, e não o que vem: "rende 3L", "faz até 5 litros", "equivale a 2L", "para diluir em 2 L"
YIELDS = re.compile(rf"\b(?:rend(?:e|em|imento)|faz(?:em)?|equival\w+|prepar[ao]\w*|dilu\w+\s+em)\b\s*:?\s*(?:(?:de|at[eé]|a|em|para|cerca|aproximadamente|mais)\s+)*{NUM}\s*"
                    rf"(?:{MEASURES})\b", re.I)
DOSE = re.compile(r"mg\s*/\s*\d*\s*(?:ml|g)\b", re.I)  # "100 mg/5 ml": os 5 ml são da dose
NAMED = re.compile(r"\b(?:[oô]mega\s*-?\s*\d+|[bdk]\d{1,2})\b", re.I)  # o 3 do «Ômega 3» e o 12 do «B12» são do nome
# A largura e as medidas de um tapete, uma toalha ou um saco: "7,5m x 30cm", "80 x 60 cm", "1,40 x 2,20 m"
WIDTHS = (re.compile(rf"(?<![\d.,]){NUM}\s*(?:cm|mm)?\s*x\s*(?={NUM}\s*(?:x\s*{NUM}\s*)?(?:cm|mm)\b)", re.I), re.compile(rf"(?:\bx\s*)?(?<![\d.,]){NUM}\s*(?:cm|mm)\b(?:\s*x(?=\s*\d))?", re.I),
          re.compile(rf"(?<![\d.,])0[.,]\d+\s*m?\s*x(?=\s*{NUM}\s*m\b)", re.I), re.compile(rf"(?<![\d.,])\d+[.,]\d+\s*m?\s*x\s*{NUM}\s*m\b", re.I))
FOIL = re.compile(r"\b(?:alum[ií]nio|filme|pvc|manteiga)\b", re.I)
FOIL_WIDTH = re.compile(rf"(?<![\d.,])[2-6]\d\s*x(?=\s*{NUM}\s*m\b)", re.I)  # no papel alumínio, o 30 de "30x7,5m" são centímetros
DOZEN = re.compile(r"(?:(?P<half>\bmeia|\b1/2|½)|(?<![\d.,/])(?P<n>\d{1,2}))?\s*\bd[uú]zias?\b", re.I)
# "15 kg + 1,5 kg grátis", "500g grátis 100g", "30 + 10 comprimidos": o que vem é a soma
ANY_UNIT = rf"(?:{MEASURES}|{UNITS}|{BOXES}|{SACHETS}|{PILLS}|{ROLLS})\b"
BONUS = re.compile(rf"(?<![\d.,])(?P<a>{NUM})\s*(?P<ua>{ANY_UNIT})?\s*(?P<link>\+|\bmais\b|\bgr[aá]tis\b(?:\s*\+)?)\s*(?P<b>{NUM})(?![\d.,])\s*(?P<ub>{ANY_UNIT})?(?P<free>\s*(?:gr[aá]tis|de\s+b[oô]nus))?", re.I)

# A palavra da caixa logo antes de quantos vêm ("1L Pack 12 Unidades", "50 Unidades Pack 3 Unidades")
BOX_BEFORE = re.compile(r"(?:\bcaixa(?:\s+com)?|\bcx\.?(?:\s*com)?|\bfardo|\bpack|\bkit|\bcom|\bc/)\s*$", re.I)
COUNT_FIRST = re.compile(r"\b(?:fardo|pack|caixa|cx|kit)\.?\s*(?:com\s*|c/\s*)?$", re.I)
COUNT_LOOSE = re.compile(r"\b(?:fardo|pack|caixa|cx|kit)\.?\s*(?:com\s*|c/\s*)?(\d{1,3})(?![\d.,])\s*(?:x\b|de\b|(?=\s))\s*$", re.I)
BOX_WORD = re.compile(r"\b(?:caixa|cx|fardo|pack|kit|com)\b", re.I)
# O peso logo depois de "Pacote" ou "Envoltório" é o do pacote ("Pacote 510g 6 Unidades": os 6 pesam 510 g)
PACK_BEFORE = re.compile(r"\b(?:pacote|pct|envolt[oó]rio|embalagem)\.?\s*$", re.I)
EACH = re.compile(r"\bcada\b", re.I)

# No saco de lixo e no copo, os litros são o que cabe: o que se compra são as unidades
HOLDS = re.compile(r"^(?:(?:kit|pacote|pct|rolo|\d+|com|de|c/)\s+)*(?:sacos?\b(?=.*\b(?:lixo|freezer|congelar|pl[aá]sticos?|herm[eé]ticos?|zip\w*)\b)|lixo\s+sacos?\b|copos?\b(?!\s+(?:de\s+|d['’]\s*)?[aá]gua\b))", re.I)
DOSED = re.compile(r"\bvitamina|\bcomprim|\befervesc|\bc[aá]psul|\bdr[aá]gea|\bdipirona|\bparacetamol|\bamoxicilina", re.I)
DOSE_MAX = 0.002  # kg: até 2 g, num remédio, é a dose
BREWED = re.compile(r"^(?:ch[aá]|infus[aã]o|caf[eé]|ado[cç]ante|a[cç][uú]car)\b", re.I)  # o peso é o da caixa, e não o de cada sachê
PAPER = re.compile(r"higi[eê]nico|toalha", re.I)
BIG_ROLL = re.compile(r"\b(?:rol[aã]o|jumbo|institucional|cada)\b|\brolos?\s+(?:de|com|c/)\s*\d", re.I)
HOME_ROLL = (10, 60)  # metros: o rolo de papel de casa. «12 rolos 360 metros» é o total

# "1.000 ml", "1.600 g", "2.500 unidades": o ponto é o do milhar. Em litro, quilo e metro, "1.500" pode ser 1,5
THOUSANDS = re.compile(r"[1-9]\d{0,2}\.\d{3}")


class Reading(NamedTuple):
    total: tuple | None = None     # (quantidade, unidade) de tudo o que vem; None sem medida no nome
    count: int = 1                 # quantas embalagens, rolos ou unidades
    each: tuple | None = None      # a medida de cada um, quando o nome diz
    capacity: tuple | None = None  # o que cabe no saco de lixo e no copo


def written_size(q, u):
    """A medida de um número e uma unidade como estão escritos no nome: ("1.000", "ml") → 1 L."""
    unit = money.UNITS.get(u.lower(), (None, 1))
    whole = unit[0] == "un" or unit[1] == 0.001
    return money.measurement(q.replace(".", "") if whole and THOUSANDS.fullmatch(q) else q.replace(",", "."), u)


def _joined(name):
    """O nome com a soma do que vem a mais: "15 kg + 1,5 kg grátis" → "16,5 kg"."""
    def total(m):
        ua, ub, free = m["ua"], m["ub"], m["free"] or "gr" in m["link"].lower()
        if not (ua or ub) or (not free and (m["link"] != "+" or not ub)):
            return m[0]
        ua, ub = ua or ub, ub or ua
        a, b = (written_size(q, u if u.lower() in money.UNITS else "un") for q, u in ((m["a"], ua), (m["b"], ub)))
        if not a or not b or a[1] != b[1] or (a[1] == "un" and ua.lower() != ub.lower()):
            return m[0]
        word = a[1] if a[1] != "un" else ub
        return f"{round(a[0] + b[0], 4):g} {word} ".replace(".", ",")
    return BONUS.sub(total, str(name or ""))


def several_products(name):
    """Mais de um produto no mesmo preço ("Xampu + Condicionador"). O "+" do que vem a mais do mesmo ("15 kg + 1,5 kg grátis") não conta."""
    return "+" in _joined(name)


def _dozens(s):
    rest = DOZEN.sub(" ", s)
    if rest == s or any(m["un"] for m in COUNTED.finditer(rest)) or HOLDER.search(rest) or AT_THE_END.search(rest):
        return rest
    return DOZEN.sub(lambda m: f" {6 if m['half'] else 12 * int(m['n'] or 1)} unidades ", s)


def _only_what_comes(name):
    s = NAMED.sub(" ", DOSE.sub("mg ", YIELDS.sub(" ", PAY.sub(" ", _joined(name)))))
    if FOIL.search(s):
        s = FOIL_WIDTH.sub(" ", s)
    for width in WIDTHS:
        s = width.sub(" ", s)
    return _dozens(s)


def _take(name):
    """(o nome sem o Leve e Pague, quantos se leva, se a loja conta em unidades)."""
    m = TAKE_PAY.search(name)
    if not m:
        return name, 1, False
    return name[:m.start()] + " " + name[m.end():], int(m[1]), bool(m[3]) and not EACH.search(name)


def _number(m):
    return int(float(m["q"].replace(".", "").replace(",", ".")))


LINK = re.compile(r"^\s*(?:com|de|c/)\s*$", re.I)


def _with_outer(s, tokens, one):
    """Quantos vêm em `one`, vezes as caixas que os trazem: "2 caixas com 12 garrafas" → 24."""
    n, start = _number(one) * int(one["times"] or 1), one.start()
    for m in reversed([m for m in tokens if m.end() <= one.start() and not m["measure"]]):
        if LINK.search(s[m.end():start]):
            n, start = n * _number(m), m.start()
    return n


def _bare_count(s, tokens, loose):
    """Quantos vêm sem a palavra do que se conta ("c/ 6"), fora dos números que já têm unidade."""
    taken = {m.start("q") for m in tokens} | {m.start("times") for m in tokens if m["times"]}
    for shape in (PACK,) if loose else (HOLDER, AT_THE_END):
        m = next((m for m in shape.finditer(s) if m.start(1) not in taken), None)
        if m and int(m[1]) > 1:
            return int(m[1])
    return 1


def _pieces(s, tokens):
    """Sem peso nem volume no nome: (quantas unidades vêm, se o nome diz)."""
    units = [m for m in tokens if m["un"] or m["held"]]
    boxes = next((_number(m) for m in tokens if m["box"] and _number(m) > 1), 1)
    if units:
        last, n = units[-1], _number(units[-1])
        outer = _with_outer(s, tokens, last)
        if outer > n:
            return outer
        before = s[:last.start()]
        if len(units) > 1 and (BOX_BEFORE.search(before) or COUNT_FIRST.search(s[:units[-2].start()])):  # "50 Unidades Pack 3 Unidades"
            return n * _number(units[-2])
        first = COUNT_LOOSE.search(before)
        if first:
            return n * int(first[1])
        return n * (boxes if boxes > 1 else _bare_count(s, tokens, True))
    bare = _bare_count(s, tokens, False)
    if bare > 1:
        return bare * boxes
    other = next((m for m in tokens if m["roll"] or m["sachet"] or m["box"]), None)
    return _with_outer(s, tokens, other) if other else None


def _how_many(s, tokens, one, size):
    """(quantas embalagens do peso, do volume ou do metro `one`, se ele é o de tudo junto, se só as unidades contam)."""
    if one["times"]:
        return int(one["times"]), False, False
    counts = {k: next((m for m in reversed(tokens) if m[k] and _number(m) > 1), None) for k in ("un", "box", "sachet", "roll")}
    units, boxes, sachets, rolls = counts.values()
    before = s[:one.start()]
    first = COUNT_LOOSE.search(before)
    if first and int(first[1]) > 1:
        return int(first[1]), False, False
    if size[1] == "m":
        found = rolls or units or boxes
        return (_number(found) if found else _bare_count(s, tokens, True)), False, False
    if boxes:
        linked = units and units.start() > boxes.end() and _with_outer(s, tokens, units) > _number(units)
        return _with_outer(s, tokens, units if linked else boxes), False, False
    if sachets and (size[1] == "L" or not (BREWED.search(s) or size[0] >= 0.5)):
        return _number(sachets), False, False
    if sachets:
        return _number(sachets), True, False
    if units:
        if size[1] == "L" or COUNT_FIRST.search(s[:units.start()]) or BOX_BEFORE.search(s[:units.start()]):
            return _number(units), False, False
        if PACK_BEFORE.search(before):
            return _number(units), True, False
        return _number(units), False, not BOX_WORD.search(s)
    return _bare_count(s, tokens, True), False, False


@lru_cache(maxsize=8192)
def read(name):
    """A medida que o nome do produto (ou do item da lista) diz."""
    plain, take, take_in_units = _take(" ".join(str(name or "").split()))
    s = _only_what_comes(plain)
    tokens = [m for m in COUNTED.finditer(s) if m["measure"] or 0 < _number(m) < 100000]
    pills = [m for m in tokens if m["pill"]]
    if pills:
        n, inner = _with_outer(s, tokens, pills[-1]) * take, _number(pills[-1]) * take
        if n == inner:
            n *= next((_number(m) for m in tokens if m["box"] and _number(m) > 1), 1)
        return Reading((float(n), "un"), n)
    weights = [m for m in tokens if m["measure"]]
    one = weights[-1] if weights else None
    size = written_size(one["q"], one["measure"]) if one else None
    capacity = None
    if size and size[1] in ("L", "kg") and HOLDS.search(s):
        capacity, size = size, None
        tokens = [m for m in tokens if m["un"] or m["held"] or m["box"]]
    elif size and size[1] == "kg" and size[0] <= DOSE_MAX and DOSED.search(s):
        size = None
    if not size:
        n = _pieces(s, tokens)
        if n is None and take > 1:
            n = take
        if n is None and not capacity and not weights and re.search(r"\b(?:kg|quilo)\b", s, re.I):  # "Banana Prata Kg": o preço é o do quilo
            return Reading((1.0, "kg"))
        return Reading((float(n), "un") if n else None, n or 1, None, capacity)
    n, whole, only_units = _how_many(s, tokens, one, size)
    if only_units:
        return Reading((float(n), "un"), n, size)
    if n == 1 and take > 1 and (size[1] == "m" or not take_in_units):
        n = take
    if size[1] == "m" and n > 1 and size[0] > HOME_ROLL[1] and HOME_ROLL[0] <= size[0] / n <= HOME_ROLL[1] and PAPER.search(s) and not BIG_ROLL.search(s):
        whole = True
    if whole:
        return Reading(size, n, (round(size[0] / n, 4), size[1]))
    return Reading((round(size[0] * n, 4), size[1]), n, size)


def name_size(name):
    """Quantidade total do produto pelo nome: "Leite 1L" → 1 L; "Leite 1L Caixa com 12" → 12 L."""
    return read(name).total


def stated(name):
    """A medida que a pessoa lê no nome: o total ou, no saco de lixo e no copo sem quantos vêm, o que cabe."""
    got = read(name)
    return got.total or got.capacity


def same_capacity(wanted, got):
    """O saco de 50 L não é o de 100 L. Sem dizer o que cabe, pode ser."""
    return not wanted.capacity or not got.capacity or wanted.capacity[1] != got.capacity[1] or money.same_size(got.capacity[0], wanted.capacity[0])


def in_units(wanted, got, total):
    """O total do produto do jeito que o item é contado: no «Cerveja 12 unidades», as «12 latas 350ml» são 12 unidades."""
    if in_pieces(wanted) and total and total[1] in ("L", "kg") and got.count > 1:
        return float(got.count), "un"
    return total


def fits(wanted, got, total):
    """O produto é do tamanho do item? Sem tamanho num dos dois, é. `total` é o do produto, que a loja pode dizer fora do nome."""
    if not same_capacity(wanted, got):
        return False
    total = in_units(wanted, got, total)
    if not wanted.total or not total:
        return True
    if total[1] == wanted.total[1]:
        return money.same_size(total[0], wanted.total[0])
    if in_pieces(wanted):
        return got.count > 1 and got.count == wanted.total[0]
    return bool(got.each) and total[1] == "un" and got.each[1] == wanted.total[1] and money.same_size(got.each[0], wanted.total[0])


def in_pieces(wanted):
    """O item é contado em unidades («Ovos 30 unidades», «Papel higiênico 12 rolos»)?"""
    return bool(wanted.total) and wanted.total[1] == "un"


def sold_otherwise(wanted, base):
    """A loja vende por quilo ou por litro o item que a pessoa conta em unidades: o preço precisa dizer de quanto é."""
    return in_pieces(wanted) and base[1] in ("kg", "L")

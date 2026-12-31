"""O tamanho escrito no nome do produto."""
import re

from helpers import money
from stores import direct as stores_direct

# "com 12", "c/ 6", "cx com 4": quantas embalagens. "com 10% de desconto" e "com 20 off" não são pacote.
PACK_NAME = re.compile(r"(?:\bc/\s*|\bcom\s+|\bcx\.?\s*(?:com\s*)?|\bpack\s*|\bx\s*)(\d{1,2})(?![\d,.])(?!\s*(?:%|por\s*cento|(?:ml|l|lt|g|gr|kg|m|un|und|unid|unidades?|reais|off|de\s+desc\w*)\b))", re.I)


# "1kg Leve 3 Pague 2" são 3 kg; "Pague 5 Unidades" não é o tamanho; "Leve 770g Pague 620g": vêm 770 g
TAKE_PAY = re.compile(r"\bleve\s*(\d{1,2})\s*pague\s*(\d{1,2})(?![\d,.])(\s*(?:un|und|unid|unidades?)\b)?", re.I)
PAY_SIZE = re.compile(r"\bpague\s*\d+(?:[.,]\d+)?\s*(?:ml|l|lt|litros?|kg|g|gr)\b", re.I)
# "Fardo 27 Unidades 200ml", "Pack 6 Unidades 1,5L", "Caixa com 12 unidades de 1L": quantos vêm, antes do tamanho de cada um
COUNT_BEFORE = re.compile(r"\b(?:fardo|pack|caixa|cx|kit)\.?\s*(?:com\s*|c/\s*)?(\d{1,3})(?![\d.,])\s*(?:x|(?:un|und|unid|unidades?)\b(?:\s*de\b)?|de\b|(?=\s))"
                         r"\s*(\d+(?:[.,]\d+)?)\s*(ml|l|lt|litros?|kg|g|gr|m|metros?|un|und|unid|unidades?)\b", re.I)
# a palavra da caixa logo antes de quantos vêm ("1L Pack 12 Unidades", "30m Pack 12 Unidades", "1 L caixa com 12 unidades")
BOX_BEFORE = re.compile(r"(?:\bcaixa(?:\s+com)?|\bcx\.?(?:\s*com)?|\bfardo|\bpack|\bkit|\bcom|\bc/)\s*$", re.I)
# o peso logo depois de "Pacote" ou "Envoltório" é o do pacote ("Pacote 510g 6 Unidades": os 6 pesam 510 g)
PACK_BEFORE = re.compile(r"\b(?:pacote|pct|envolt[oó]rio|embalagem)\.?\s*$", re.I)


# "30m 12 Rolos", "4 rolos de 30 metros": o metro é o de cada rolo. O "Pague 11 Rolos" é a promoção, não quantos vêm
ROLLS = re.compile(r"(?<!pague )\b(\d{1,3})\s*rolos?\b", re.I)


def _unit_name(u):
    u = u.lower()
    return "L" if u in ("l", "lt", "litro", "litros") else "un" if u.startswith("un") else "m" if u.startswith("metro") else "g" if u == "gr" else u


# "1.000 ml", "1.600 g", "2.500 unidades": o ponto é o do milhar. Em litro, quilo e metro, "1.500" pode ser 1,5
THOUSANDS = re.compile(r"[1-9]\d{0,2}\.\d{3}")


def written_size(q, u):
    """A medida de um número e uma unidade como estão escritos no nome: ("1.000", "ml") → 1 L."""
    u = _unit_name(u)
    return money.measurement(q.replace(".", "") if u in ("ml", "g", "un") and THOUSANDS.fullmatch(q) else q.replace(",", "."), u)


def name_size(name):
    """Quantidade total do produto pelo nome: "Leite 1L" → 1 L; "Leite 1L Caixa com 12" → 12 L."""
    s = str(name or "")
    # O Leve sem "Unidades" é quantos de cada vêm ("1kg Leve 3 Pague 2"). Com "Unidades", a loja conta as unidades, e o peso já é o do
    # pacote ("Envoltório 510g Leve 6 Pague 5 Unidades"), a não ser com "cada" ("Caixa 70g Cada Leve 6 Pague 5 Unidades"). Sem tamanho, as
    # unidades do Leve ("Escova Leve 3 Pague 2 Unidades"). Quem já foi contado não conta de novo.
    lp = TAKE_PAY.search(s)
    light_tap = 1
    if lp:
        s = s[:lp.start()] + " " + s[lp.end():]
        if not lp.group(3) or re.search(r"\bcada\b", s, re.I):
            light_tap = int(lp.group(1))
    t, counted = _name_size(PAY_SIZE.sub(" ", s))
    if lp and not t:
        return (float(lp.group(1)), "un")
    if t and light_tap > 1 and not counted and t[1] != "un":
        t = (round(t[0] * light_tap, 4), t[1])
    return t


def _name_size(s):
    """(tamanho, se veio de uma conta de quantos) do nome sem o Leve e Pague."""
    ca = COUNT_BEFORE.search(s)
    if ca and int(ca.group(1)) > 1:
        t1 = written_size(ca.group(2), ca.group(3))
        if t1:
            return (round(t1[0] * int(ca.group(1)), 4), t1[1]), True
    ms = list(stores_direct.UNIT_NAME.finditer(s))
    if not ms:
        return None, False
    q, u = ms[-1].groups()
    t = written_size(q, u)
    # "12x1L", "6 x 200 ml": a quantidade de cada um vezes quantos (também "12x30m" e "3x50 Unidades")
    nx = re.search(r"\b(\d{1,2})\s*x\s*(\d+(?:[.,]\d+)?)\s*(ml|l|lt|g|gr|kg|m|metros?|un|und|unid|unidades?)\b", s, re.I)
    if nx and int(nx.group(1)) > 1:
        t1 = written_size(nx.group(2), nx.group(3))
        if t1:
            return (round(t1[0] * int(nx.group(1)), 4), t1[1]), True
    n = int(t[0]) if t and t[1] == "un" else 0
    if n > 1 and len(ms) > 1:
        q0, u0 = ms[-2].groups()
        t0 = written_size(q0, u0)
        if t0 and BOX_BEFORE.search(s[:ms[-1].start()]):  # "1L Pack 12 Unidades", "50 Unidades Pack 3 Unidades"
            return (round(t0[0] * n, 4), t0[1]), True
        if t0 and t0[1] != "un" and PACK_BEFORE.search(s[:ms[-2].start()]):  # "Pacote 510g 6 Unidades": o total
            return t0, True
        if t0 and t0[1] in ("L", "kg") and re.search(r"\b(?:caixa|cx|fardo|pack|kit|com)\b", s, re.I):  # "1 L... 12 unidades"
            return (round(t0[0] * n, 4), t0[1]), True
    rolls = ROLLS.search(s) if t and t[1] == "m" else None
    if rolls and int(rolls.group(1)) > 1:
        return (round(t[0] * int(rolls.group(1)), 4), t[1]), True
    pac = PACK_NAME.search(s)
    if t and pac and int(pac.group(1)) > 1:  # Também "50 Unidades c/ 3"
        return (round(t[0] * int(pac.group(1)), 4), t[1]), True
    return t, False

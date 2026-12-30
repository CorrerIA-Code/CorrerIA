"""O que a lista pede e a casa já tem, pelos itens do InventarIA; e o que a escola não pode pedir. finds(pedido, itens, consumiveis, hoje):
{"txt", "quais"} ou None; escola(produto): material de uso coletivo, que a Lei 12.886/2013 deixa por conta da escola."""
import re
import unicodedata

BLANKS = {"x", "n", "de", "da", "do", "das", "dos", "com", "para", "pra", "e", "em", "a", "o", "as", "os", "um", "uma", "no", "na"}
MEASUREMENT = re.compile(r"\b\d+(?: \d+)?(?: ?(?:kg|g|mg|ml|l|lts?|litros?|cm|mm|m|metros?|un|unidades?|folhas?|pacotes?|caixas?|pares|par|w|v|x))?\b")
SLACK = 7  # o consumível que acaba em uma semana já é para comprar
# as palavras dos cômodos que enganam: terminam sem «a», mas são «a garagem», «a suíte»
FEMININE = {"garagem", "suite", "area", "torre", "parede", "estante", "lavanderia"}
SCHOOL = re.compile(
    r"\balcool\b|\balgodao\b|\bpape(?:l|is) (?:higienico|toalha)|\bguardanapos?\b|\bdescartave(?:l|is)\b"
    r"|\b(?:detergente|desinfetante|agua sanitaria|sabao|limpador|multiuso|saco(?:s)? (?:de|para) lixo|materia(?:l|is) de limpeza)\b"
    r"|\b(?:caneta|canetao|pincel|pinceis|marcador)\w* .*\b(?:lousa|quadro)\b|\bgiz (?:de|para) (?:lousa|quadro)\b|\b(?:cartucho|tonn?er)s?\b"
    r"|^fitas?$|\bfitas? (?:adesiva|crepe|dupla|durex|larga|transparente)|\bdurex\b")
SCHOOL_LIST = re.compile(r"\bmateria(?:l|is) escolar|\blista (?:escolar|da escola|de materia(?:l|is))")


def simple(s):
    s = unicodedata.normalize("NFD", str(s or "").lower())
    return " ".join(re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if unicodedata.category(c) != "Mn")).split())


def _one(p):
    """A palavra no singular, o bastante para comparar: «pincéis» e «pincel», «botões» e «botão», «tesouras» e «tesoura»."""
    for end, swap in (("oes", "ao"), ("aes", "ao"), ("eis", "el"), ("ais", "al"), ("ns", "m"), ("res", "r"), ("zes", "z")):
        if len(p) > len(end) + 1 and p.endswith(end):
            return p[:-len(end)] + swap
    return p[:-1] if len(p) > 3 and p.endswith("s") else p


def words(name):
    """As palavras que dizem o que é, sem a medida nem a quantidade: «Fita crepe 18 mm × 50 m» é [fita, crepe]."""
    return [_one(p) for p in MEASUREMENT.sub(" ", simple(name)).split() if p not in BLANKS]


def matches(request, name):
    """O nome começa pela mesma palavra (o que a coisa é), e um dos dois diz tudo o que o outro diz: «Fita crepe» e «Fita crepe Lume».
    O da casa com uma palavra só não serve para um pedido mais certo («Caneta» não é a «Caneta para lousa»)."""
    a, b = words(request), words(name)
    if not a or not b or a[0] != b[0]:
        return False
    return set(a) <= set(b) or (len(set(b)) > 1 and set(b) <= set(a))


def no(room):
    """«no Escritório», «na Sala», «em Bens»."""
    p = (simple(room).split() or [""])[0]
    return ("em " if p == "bens" else "na " if p.endswith("a") or p in FEMININE else "no ") + room


def _places(rooms):
    cs = list(dict.fromkeys(c for c in rooms if c))
    return "" if not cs else no(cs[0]) if len(cs) == 1 else f"{no(cs[0])} e {no(cs[1])}" if len(cs) == 2 else f"{no(cs[0])} e em mais {len(cs) - 1} cômodos"


def finds(request, items, consumables=(), from_here=""):
    """itens: [{nome, onde, q?}] (q: quantos, desde o InventarIA); consumiveis: os da Reposição, com o dura_ate; daqui: o dia
     (AAAA-MM-DD) até onde o consumível tem de durar para contar. {"txt": «Tem 2, no Escritório», "quais": os nomes, se dizem mais}."""
    cs = [c for c in consumables if str(c.get("dura_ate") or "") >= (from_here or "9") and matches(request, c.get("nome"))]
    if cs:
        c = max(cs, key=lambda x: x["dura_ate"])
        where, until = _places([c.get("comodo")]), c["dura_ate"]
        did_find, txt = [c], f"Tem em casa{', ' + where + ',' if where else ''} e dura até {until[8:10]}/{until[5:7]}"
    else:
        did_find = [x for x in items if matches(request, x["nome"])]
        if not did_find:
            return None
        where = _places([x.get("onde") for x in did_find])
        txt = (f"Tem {sum(x['q'] for x in did_find)}" if all(x.get("q") for x in did_find) else "Tem em casa") + (f", {where}" if where else "")
    names = list(dict.fromkeys(x["nome"] for x in did_find if simple(x["nome"]) != simple(request)))
    return {"txt": txt, "quais": names[0] if len(names) == 1 else f"{names[0]} e {names[1]}" if len(names) == 2 else f"{names[0]}, {names[1]} e mais {len(names) - 2}" if names else ""}


def school(product):
    return bool(SCHOOL.search(simple(product)))


def school_list(text):
    return bool(SCHOOL_LIST.search(simple(text)))

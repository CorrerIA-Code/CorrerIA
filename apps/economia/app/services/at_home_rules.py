"""O que a lista pede e a casa já tem, pelos itens do InventarIA; e o que a escola não pode pedir. finds(pedido, itens, consumiveis, hoje):
{"txt", "quais"} ou None; escola(produto): material de uso coletivo, que a Lei 12.886/2013 deixa por conta da escola."""
import re

from matching import same_item
from shared.text import fold_words

SLACK = 7  # o consumível que acaba em uma semana já é para comprar
# as palavras dos cômodos que enganam: terminam sem «a», mas são «a garagem», «a suíte»
FEMININE = {"garagem", "suite", "area", "torre", "parede", "estante", "lavanderia"}
SCHOOL = re.compile(
    r"\balcool\b|\balgodao\b|\bpape(?:l|is) (?:higienico|toalha)|\bguardanapos?\b|\bdescartave(?:l|is)\b"
    r"|\b(?:detergente|desinfetante|agua sanitaria|sabao|limpador|multiuso|saco(?:s)? (?:de|para) lixo|materia(?:l|is) de limpeza)\b"
    r"|\b(?:caneta|canetao|pincel|pinceis|marcador)\w* .*\b(?:lousa|quadro)\b|\bgiz (?:de|para) (?:lousa|quadro)\b|\b(?:cartucho|tonn?er)s?\b"
    r"|^fitas?$|\bfitas? (?:adesiva|crepe|dupla|durex|larga|transparente)|\bdurex\b")
SCHOOL_LIST = re.compile(r"\bmateria(?:l|is) escolar|\blista (?:escolar|da escola|de materia(?:l|is))")


def matches(request, name, certain=False):
    """O que há em casa é o que a lista pede? O que só pode ser também serve, quando diz mais que o pedido (Tesoura de jardim, para Tesoura): a frase leva o nome, e
    a pessoa decide. certain: só o que é. O da casa com uma palavra só não serve para um pedido mais certo («Caneta» não é a «Caneta azul»)."""
    a, b, answer = set(same_item.words(request)), set(same_item.words(name)), same_item.compare(request, name)
    return answer == same_item.SAME and (a <= b or len(b) > 1) or answer == same_item.MAYBE and not certain and a < b


def no(room):
    """«no Escritório», «na Sala», «em Bens»."""
    p = (fold_words(room).split() or [""])[0]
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
    names = list(dict.fromkeys(x["nome"] for x in did_find if fold_words(x["nome"]) != fold_words(request)))
    return {"txt": txt, "quais": names[0] if len(names) == 1 else f"{names[0]} e {names[1]}" if len(names) == 2 else f"{names[0]}, {names[1]} e mais {len(names) - 2}" if names else ""}


def school(product):
    return bool(SCHOOL.search(fold_words(product)))


def school_list(text):
    return bool(SCHOOL_LIST.search(fold_words(text)))

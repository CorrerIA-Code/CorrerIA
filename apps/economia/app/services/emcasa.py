"""O que a lista pede e a casa já tem, pelos itens do InventarIA; e o que a escola não pode pedir.

bate(pedido, nome): o item da casa é o que a lista pede; acha(pedido, itens, consumiveis, hoje): {"txt", "quais"} ou None; escola(produto): material
de uso coletivo, que a Lei 12.886/2013 deixa por conta da escola."""
import re
import unicodedata

VAZIAS = {"x", "n", "de", "da", "do", "das", "dos", "com", "para", "pra", "e", "em", "a", "o", "as", "os", "um", "uma", "no", "na"}
MEDIDA = re.compile(r"\b\d+(?: \d+)?(?: ?(?:kg|g|mg|ml|l|lts?|litros?|cm|mm|m|metros?|un|unidades?|folhas?|pacotes?|caixas?|pares|par|w|v|x))?\b")
FOLGA = 7  # o consumível que acaba em uma semana já é para comprar
# as palavras dos cômodos que enganam: terminam sem «a», mas são «a garagem», «a suíte»
FEMININAS = {"garagem", "suite", "area", "torre", "parede", "estante", "lavanderia"}
ESCOLA = re.compile(
    r"\balcool\b|\balgodao\b|\bpape(?:l|is) (?:higienico|toalha)|\bguardanapos?\b|\bdescartave(?:l|is)\b"
    r"|\b(?:detergente|desinfetante|agua sanitaria|sabao|limpador|multiuso|saco(?:s)? (?:de|para) lixo|materia(?:l|is) de limpeza)\b"
    r"|\b(?:caneta|canetao|pincel|pinceis|marcador)\w* .*\b(?:lousa|quadro)\b|\bgiz (?:de|para) (?:lousa|quadro)\b|\b(?:cartucho|tonn?er)s?\b"
    r"|^fitas?$|\bfitas? (?:adesiva|crepe|dupla|durex|larga|transparente)|\bdurex\b")
LISTA_ESCOLAR = re.compile(r"\bmateria(?:l|is) escolar|\blista (?:escolar|da escola|de materia(?:l|is))")


def simples(s):
    s = unicodedata.normalize("NFD", str(s or "").lower())
    return " ".join(re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if unicodedata.category(c) != "Mn")).split())


def _um(p):
    """A palavra no singular, o bastante para comparar: «pincéis» e «pincel», «botões» e «botão», «tesouras» e «tesoura»."""
    for fim, troca in (("oes", "ao"), ("aes", "ao"), ("eis", "el"), ("ais", "al"), ("ns", "m"), ("res", "r"), ("zes", "z")):
        if len(p) > len(fim) + 1 and p.endswith(fim):
            return p[:-len(fim)] + troca
    return p[:-1] if len(p) > 3 and p.endswith("s") else p


def palavras(nome):
    """As palavras que dizem o que é, sem a medida nem a quantidade: «Fita crepe 18 mm × 50 m» é [fita, crepe]."""
    return [_um(p) for p in MEDIDA.sub(" ", simples(nome)).split() if p not in VAZIAS]


def bate(pedido, nome):
    """O nome começa pela mesma palavra (o que a coisa é), e um dos dois diz tudo o que o outro diz: «Fita crepe» e «Fita crepe Lume».
    O da casa com uma palavra só não serve para um pedido mais certo («Caneta» não é a «Caneta para lousa»)."""
    a, b = palavras(pedido), palavras(nome)
    if not a or not b or a[0] != b[0]:
        return False
    return set(a) <= set(b) or (len(set(b)) > 1 and set(b) <= set(a))


def no(comodo):
    """«no Escritório», «na Sala», «em Bens»."""
    p = (simples(comodo).split() or [""])[0]
    return ("em " if p == "bens" else "na " if p.endswith("a") or p in FEMININAS else "no ") + comodo


def _lugares(comodos):
    cs = list(dict.fromkeys(c for c in comodos if c))
    return "" if not cs else no(cs[0]) if len(cs) == 1 else f"{no(cs[0])} e {no(cs[1])}" if len(cs) == 2 else f"{no(cs[0])} e em mais {len(cs) - 1} cômodos"


def acha(pedido, itens, consumiveis=(), daqui=""):
    """itens: [{nome, onde, q?}] (q: quantos, desde o InventarIA 1.231.0); consumiveis: os da Reposição, com o dura_ate; daqui: o dia
    (AAAA-MM-DD) até onde o consumível tem de durar para contar. {"txt": «Tem 2, no Escritório», "quais": os nomes, se dizem mais}."""
    cs = [c for c in consumiveis if str(c.get("dura_ate") or "") >= (daqui or "9") and bate(pedido, c.get("nome"))]
    if cs:
        c = max(cs, key=lambda x: x["dura_ate"])
        onde, ate = _lugares([c.get("comodo")]), c["dura_ate"]
        achou, txt = [c], f"Tem em casa{', ' + onde + ',' if onde else ''} e dura até {ate[8:10]}/{ate[5:7]}"
    else:
        achou = [x for x in itens if bate(pedido, x["nome"])]
        if not achou:
            return None
        onde = _lugares([x.get("onde") for x in achou])
        txt = (f"Tem {sum(x['q'] for x in achou)}" if all(x.get("q") for x in achou) else "Tem em casa") + (f", {onde}" if onde else "")
    nomes = list(dict.fromkeys(x["nome"] for x in achou if simples(x["nome"]) != simples(pedido)))
    return {"txt": txt, "quais": nomes[0] if len(nomes) == 1 else f"{nomes[0]} e {nomes[1]}" if len(nomes) == 2 else f"{nomes[0]}, {nomes[1]} e mais {len(nomes) - 2}" if nomes else ""}


def escola(produto):
    return bool(ESCOLA.search(simples(produto)))


def lista_escolar(texto):
    return bool(LISTA_ESCOLAR.search(simples(texto)))

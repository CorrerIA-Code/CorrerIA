"""O produto que leva as palavras do item e é outra coisa («Batata palha», «Vassoura sanitária»), e o mesmo produto com outro nome na loja («Pasta de dente», «Bolacha»,
«Pap. Hig.»). São regras do português do mercado, por família: nada daqui é uma marca nem um produto de uma loja só."""
import re

from helpers import text_economia as text

# O que se compra fresco: frito, seco, em conserva ou em pó já é outro produto
FRESH = set("""abacate abacaxi abobora abobrinha acelga alface alho ameixa aspargo banana batata berinjela beterraba brocolis caju caqui cebola cenoura cereja chuchu coentro cogumelo couve
 damasco espinafre figo framboesa gengibre goiaba inhame jilo kiwi laranja limao maca mamao mandioca aipim macaxeira manga maracuja melancia melao milho mirtilo morango nabo pepino pera pessego
 pimentao quiabo rabanete repolho rucula salsinha tangerina tomate uva vagem ovo carne frango peixe""".split())
PROCESSED = set("""frito frita fritos fritas palha palito chips seco seca secos secas desidratado desidratada cristalizado cristalizada pelado pelada conserva calda po granulado granulada extrato molho polpa
 suco geleia recheado recheada empanado empanada defumado defumada enlatado enlatada lata pure farinha tropeiro temperado temperada""".split())
# tipo do item: as palavras que, no produto, fazem dele outro. Só valem quando o item não as diz
OTHER_OF = {
    "achocolatado": "liquido lactea bebida", "agua": "sanitaria oxigenada micelar tonica colonia rosas coco", "alcool": "gel isopropilico combustivel", "amaciante": "carne carnes", "arranhador": "pele costas",
    "assadeira": "pets pet", "aveia": "barra barras", "azeite": "dende", "babador": "adulto adultos", "carne": "soja seca", "cereal": "barra barras", "chocolate": "barra_de_cereal",
    "coleira": "antipulgas antiparasitaria", "comedouro": "passaro passaros aves beija", "desentupidor": "liquido po granulado gel", "detergente": "maquina po automotivo desengordurante",
    "esmalte": "sintetico madeira metal spray", "feijao": "tropeiro pronto cozido", "fralda": "geriatrica geriatrico pano adulto", "garrafa": "bolsa", "granola": "barra barras", "guardanapo": "tecido pano",
    "isqueiro": "fogao macarico", "leite": "po condensado fermentado", "maionese": "batata", "maquina": "brinquedo", "mascara": "descartavel cirurgica", "ovo": "codorna chocolate pascoa", "ovos": "codorna chocolate pascoa",
    "perfume": "roupa roupas carro carros ambiente", "racao": "umida umido", "repelente": "eletrico tomada", "rodo": "pia limpa", "sabonete": "liquido", "salame": "chocolate", "shampoo": "automotivo automotiva carpete",
    "varal": "teto parede", "vassoura": "sanitaria sanitario eletrica magica", "sal": "banho grosso", "pilha": "recarregavel", "tapete": "higienico", "torneira": "filtro", "goiabada": "goiaba"}
# «X de A» contra «X de B»: o uso muda o produto; o que ele é feito, não («Tábua de madeira» serve de tábua de carne)
MATERIALS = set("latex borracha silicone madeira plastico bambu vidro algodao microfibra inox aluminio papel nylon vinil pvc pp polipropileno luxo melhor boa dupla fibra".split())
ONE_USE = {"agua", "barra", "cola", "esponja", "garrafa", "limpador", "lixa", "luva", "mascara", "prendedor", "tabua", "escova", "papel", "fita", "pano", "saco", "touca", "bolsa", "sabonete", "refrigerante", "cha", "creme", "sache",
           "areia", "refil", "filtro", "suporte", "peito", "racao"}
ANIMALS = {"gato", "gatos", "cao", "caes", "cachorro", "cachorros", "passaros", "peixes"}
LINKS = {"de", "do", "da", "dos", "das", "para", "d", "em", "com", "e", "sem", "a", "o", "ao", "sabor"}
# os jeitos de dizer o mesmo produto: o do item vale para o da loja
SAME = tuple(tuple(g.split("|")) for g in (
    "creme dental|pasta de dente|pasta dental|pasta de dentes|gel dental", "escova de dentes|escova dental|escova de dente", "enxaguante bucal|antisseptico bucal|enxague bucal", "biscoito|bolacha", "papel filme|filme de pvc|filme pvc|rolopac",
    "lava roupas liquido|sabao liquido para roupas|sabao liquido roupas|detergente liquido para roupas", "tabua de carne|tabua de corte|tabua para carne", "alicate de unha|alicate de cuticula|alicate para unhas",
    "hidratante corporal|locao hidratante corporal|locao corporal|creme hidratante corporal", "leite de amendoas|bebida vegetal de amendoas|bebida de amendoas", "leite de coco|bebida vegetal de coco", "leite de aveia|bebida vegetal de aveia",
    "leite de soja|bebida vegetal de soja|bebida de soja", "achocolatado liquido|bebida lactea uht achocolatada|bebida lactea achocolatada", "bisnaguinha|pao bisnaguinha", "sache para gatos|racao umida sache para gatos|racao umida para gatos sache|alimento umido para gatos",
    "sache para caes|racao umida sache para caes|racao umida para caes sache", "racao umida para gatos|sache para gatos", "mandioca|aipim|macaxeira", "papel aluminio|folha de aluminio", "agua sanitaria|candida|alvejante com cloro",
    "esponja de louca|esponja dupla face|esponja multiuso|esponja para louca|esponja de limpeza", "absorvente|absorvente intimo", "tangerina|mexerica|bergamota", "barbeador|aparelho de barbear", "cotonete|hastes flexiveis|haste flexivel",
    "papel toalha|toalha de papel", "pano de chao|pano para chao", "sabao em po|lava roupas em po|detergente em po para roupas", "sabao em barra|sabao em pedra", "mucarela|mussarela|muzarela", "iogurte|bebida lactea fermentada"))
# as abreviações das lojas (só com o ponto, ou as que não são outra palavra)
SHORT = ((r"\bcr\.? dental\b", "creme dental"), (r"\bpap\.? hig\.?(?=\s|$)", "papel higiênico"), (r"\blte\b\.?", "leite"), (r"\bqjo\b\.?", "queijo"), (r"\bsab\.? (?=em p[óo]\b|p[óo]\b|l[ií]q)", "sabão "), (r"\bsab\.(?= )|\bsab (?=em barra)", "sabonete"),
         (r"\bdeterg\.?(?=\s|$)", "detergente"), (r"\bamac\.?(?=\s|$)", "amaciante"), (r"\brefrig\.?(?=\s|$)", "refrigerante"), (r"\bbisc\.?(?=\s|$)", "biscoito"), (r"\bdesinf\.?(?=\s|$)", "desinfetante"), (r"\bcond\.(?=\s|$)", "condicionador"),
         (r"\bsh(?:amp)?\.(?=\s|$)", "shampoo"), (r"\bdesod\.?(?=\s|$)", "desodorante"), (r"\bmac\.(?=\s|$)", "macarrão"), (r"\bachoc\.?(?=\s|$)", "achocolatado"), (r"\bmarg\.?(?=\s|$)", "margarina"), (r"\bfar\.(?=\s|$)", "farinha"))
SHORT = tuple((re.compile(a, re.I), b) for a, b in SHORT)


def _has(words, w):
    """A palavra, no singular ou no plural («Ovos» e «ovo»)."""
    return w in words or w + "s" in words or (w.endswith("s") and w[:-1] in words)


def _phrase(t, phrase):
    return re.search(rf"(?<!\w){phrase}(?!\w)", t) is not None


def _content(ws):
    return [w for w in ws if w not in LINKS and len(w) > 1 and not any(ch.isdigit() for ch in w)]


def as_item(item, product):
    """O nome do produto com as palavras que o item usa: «Pasta de Dente Menta 90 g», para o item «Creme dental», vira «creme dental menta 90 g»."""
    name = str(product or "")
    for short, whole in SHORT:
        name = short.sub(whole, name)
    it = None
    for group in SAME:
        it = text.norm(item) if it is None else it
        mine = [p for p in group if _phrase(it, p)]
        if not mine:
            continue
        mine, t = max(mine, key=len), text.norm(name)
        if _phrase(t, mine):  # «Loção hidratante corporal»: o nome comprido do mesmo produto
            longer = next((p for p in sorted(group, key=len, reverse=True) if mine in p and p != mine and _phrase(t, p)), None)
            name = re.sub(rf"(?<!\w){longer}(?!\w)", mine, t, count=1) if longer else name
            continue
        other = next((p for p in sorted(group, key=len, reverse=True) if p != mine and _phrase(t, p) and p not in mine), None)
        if other:
            name = re.sub(rf"(?<!\w){other}(?!\w)", mine, t, count=1)
    return name


def as_items(item, texts, names=None):
    """(os textos, os nomes) com as palavras do item. O texto de uma busca é o nome, a marca e a seção: só o nome troca, porque a seção «Biscoitos» não diz que o nome já tem «biscoito»."""
    if names is None or len(names) != len(texts):
        return [as_item(item, t) for t in texts], names
    new = [as_item(item, n) for n in names]
    return [f"{k}{str(t)[len(str(n)):]}" if str(t).startswith(str(n)) else as_item(item, t) for t, n, k in zip(texts, names, new)], new


# a abreviação que a busca da loja precisa receber para achar o produto escrito assim
TYPED_SHORT = {"leite": "lte", "papel higienico": "pap hig", "sabao em po": "sab em po", "sabonete": "sab em barra", "creme dental": "cr dental", "queijo": "qjo", "detergente": "deterg"}
SEARCHES = 3


def other_terms(item):
    """Os outros jeitos de procurar o item, para quando o nome dele não acha nada: «Bolacha maisena», «Pasta de dente», «Pap hig»."""
    it, out = text.norm(item), []
    for group in SAME:
        mine = max((p for p in group if _phrase(it, p)), key=len, default="")
        out += [re.sub(rf"(?<!\w){mine}(?!\w)", p, it, count=1) for p in group if mine and p != mine and mine not in p]
    short = [re.sub(rf"(?<!\w){whole}(?!\w)", s, it, count=1) for whole, s in TYPED_SHORT.items() if _phrase(it, whole)]
    return list(dict.fromkeys(out[:SEARCHES] + short[:1]))


def _opposite(its, pps):
    """Com contra sem: «Água sem gás» para «Água com gás», e o «Leite integral» para o «Leite sem lactose»."""
    for a, b in zip(its, its[1:]):
        if a == "com" and any(x in ("sem", "zero") and y == b for x, y in zip(pps, pps[1:])):
            return True
        if a in ("sem", "zero") and b in ("lactose", "gluten", "acucar", "alcool", "gas") and not (_has(pps, "zero") or any(x in ("sem", "zero", "nao", "0") and y.startswith(b[:5]) for x, y in zip(pps, pps[1:])) or f"{b}free" in pps or "diet" in pps):
            return True
    return False


def _use(ws):
    """(o tipo, para que serve): «Esponja de louça» → ("esponja", {"louca"})."""
    k = next((k for k, w in enumerate(ws[1:3], 1) if w in ("de", "para", "d", "do", "da")), None)
    return {w for w in _content(ws[k + 1:k + 3])[:1]} if k else set(_content(ws[1:2]))


def is_another(item, product):
    """O produto é outro, mesmo com as palavras do item no nome."""
    its, pps = text.norm(item).split(), text.norm(product).split()
    words, names = _content(its), _content(pps)
    if not words or not names:
        return False
    kind = words[0]
    single = kind[:-1] if kind.endswith("s") and len(kind) > 4 else kind
    if _opposite(its, pps):
        return True
    extra = set(names) - set(words)
    if "para" in its and ANIMALS & set(words) and not _has(names, kind) and not _has(names, single):  # «Areia para gatos» para o «Sachê para gatos»: só serve para o mesmo
        return True
    at = next((k for k, w in enumerate(names) if _has((w,), kind)), None)
    changes = set(OTHER_OF.get(kind, OTHER_OF.get(single, "")).split()) - ({"liquido"} if len(words) > 1 else set())  # «Sabonete líquido íntimo» é o sabonete íntimo
    if any(_has(extra, w) and not _has(its, w) for w in changes):
        return True
    grades = [{w for w in ws if w in ("46", "54", "70", "92")} for ws in (its, pps)]
    if kind == "alcool" and all(grades) and not grades[0] & grades[1]:  # «Álcool 70» não é o 46
        return True
    if (kind in FRESH or single in FRESH) and len(words) == 1 and extra & PROCESSED:
        return True
    if kind == "creme" and "leite" in words:  # «Creme de leite»: o de passar na pele e, no fresco, o de caixinha
        return bool(extra & {"corporal", "hidratante", "cabra", "rosas", "maos", "facial"}) or _has(its, "fresco") and "uht" in pps
    if len(words) >= 2 and words[1] not in names and not _has(names, words[1]) and single in ONE_USE | {"cereal", "frango", "carne"}:
        use = _use(pps[pps.index(names[at]):]) if at is not None else set()
        return at is None or bool(use and not use & MATERIALS and not use & set(words))
    return False

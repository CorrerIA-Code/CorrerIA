"""Este nome é aquele item? Uma regra só para o módulo inteiro, com três respostas: SAME (é), MAYBE (pode ser) e OTHER (não é). Cada parte diz o que faz
com o «pode ser». A irmã dela na tela é o web/helpers/same-item.js, e o tests/test_same_item.py compara as duas."""
import re
from functools import lru_cache

from helpers import text_economia as text

SAME, MAYBE, OTHER = "same", "maybe", "other"

# O que liga uma palavra à seguinte, e de que jeito
LINKS = {"de": "de", "da": "de", "do": "de", "das": "de", "dos": "de", "para": "para", "pra": "para", "pro": "para", "p": "para", "com": "com", "c": "com",
         "sem": "sem", "zero": "sem", "em": "em", "no": "em", "na": "em", "e": "e", "ou": "e"}
BLANKS = {"a", "o", "as", "os", "um", "uma", "ao", "por", "tipo", "sabor"}
# A letra sozinha que diz qual é: a da Vitamina C e a da Fralda P, e não o «c» de «com» nem o «e» que junta
LETTERED = {"vitamina", "vitaminas", "vit", "complexo", "tipo", "tamanho", "tam", "pilha", "pilhas"}
DIAPERS = {"fralda", "fraldas"}
CODE = re.compile(r"[a-z]|[pgrx]?[pg]|xx?g|rn|aaa?")
SLASH = re.compile(r"(?<!\w)([cps])/\s*(?=\w\w|[0-9])", re.I)
DOSE = re.compile(r"\b(\d+(?: \d+)?) ?(mg|mcg|ui)\b", re.A)
IN_ONE = re.compile(r"\b\d+ em \d+\b", re.A)
MEASURE = re.compile(r"\b(?:x )?\d+(?: \d+)? ?(?:kg|quilos?|kilos?|g|gr|gramas?|ml|l|lts?|litros?|cm|mm|m|metros?|un|und|unid|unidades?|folhas?|pacotes?|pct|caixas?|cx|"
                     r"pares|par|rolos?|saches?|comprimidos?|capsulas?|x)\b", re.A)
NUMBER = re.compile(r"\b(?:x )?(\d+[vw]?)\b", re.A)

# A palavra a mais que faz outro produto: o Leite condensado não é o Leite. A que vem sem «de» e só diz qual deles é (integral, a marca) não está aqui
CHANGES = {"condensado", "fermentado", "evaporado", "vegetal", "lactea", "sanitaria", "oxigenada", "micelar", "tonica", "termica", "hidratante", "higienico", "toalha",
           "geriatrica", "aluminio", "dental", "isolante", "corrida", "poro", "doce", "palha", "flor", "solar", "mascavo", "motor"}
CHANGING_PAIRS = {("leite", "po"), ("alcool", "gel")}
# O nome que, sozinho, não diz o que é: Vitamina pode ser a C ou a D; Papel, o higiênico ou o toalha
VAGUE = {"vitamina", "papel", "creme", "pasta", "massa", "fita", "protetor"}
# O jeito comum de vender, que é o próprio item: quem escreve Óleo compra o de soja
USUAL_PAIRS = {("oleo", "soja"), ("farinha", "trigo"), ("sal", "cozinha"), ("acucar", "cana"), ("manteiga", "sal"), ("agua", "gas")}
SHAPES = {"po", "grao", "gel", "capsula", "barra", "tablete", "pastilha", "spray", "creme"}


def singular(w):
    """A palavra sem o plural, só para comparar: os dois lados passam por aqui. «pães» e «pão» → «pao», «limões» → «limao», «papéis» → «papel»,
    «flores» → «flor», «bombons» → «bombom»."""
    for end, least, swap in (("oes", 4, "ao"), ("aes", 4, "ao"), ("eis", 5, "el"), ("ais", 5, "al"), ("ois", 5, "ol"), ("uis", 5, "ul"), ("ns", 4, "m"),
                             ("eses", 6, "e"), ("res", 5, "r"), ("zes", 5, "z"), ("re", 4, "r"), ("ze", 4, "z")):
        if len(w) >= least and w.endswith(end):
            return w[:-len(end)] + swap
    return w[:-1] if len(w) > 2 and w.endswith("s") and (w.endswith(("xis", "wis", "quis")) or not w.endswith(("ss", "us", "is"))) else w


def _is_code_letter(tokens, i):
    """A letra i diz qual é o item («Vitamina C», «Fralda Pompom P»), e não é uma ligação («bolo c cobertura», «arroz e feijão»)."""
    return i > 0 and (i == len(tokens) - 1 or tokens[i - 1] in LETTERED or tokens[i] == "p" and tokens[0] in DIAPERS)


def _dose(m):
    """A dose numa palavra só: «500 mg» → «500mg», «1.000 UI» → «1000ui», «7,5 mg» → «7_5mg»."""
    whole, _, rest = m.group(1).partition(" ")
    return whole + ("" if len(rest) in (0, 3) else "_") + rest + m.group(2)


@lru_cache(maxsize=8192)
def _parse(name):
    """({palavra: o que a liga}, na ordem, {os números soltos}) de um nome, sem a medida."""
    t = text.norm(SLASH.sub(lambda m: {"c": " com ", "p": " para ", "s": " sem "}[m.group(1).lower()], str(name)))
    t = MEASURE.sub(" ", IN_ONE.sub(" ", DOSE.sub(_dose, re.sub(r"(\d)x(?=\d)", r"\1 x ", t))))
    numbers = frozenset(NUMBER.findall(t))
    tokens, words, link = NUMBER.sub(" ", t).split(), {}, ""
    for i, w in enumerate(tokens):
        if (w in LINKS or w in BLANKS) and not (len(w) == 1 and _is_code_letter(tokens, i)) and (w != "zero" or i < len(tokens) - 1):
            link = LINKS.get(w, link)
            continue
        if w == "n" and i < len(tokens) - 1:
            continue
        words.setdefault(("!" if link == "sem" else "") + singular(w), link)
        link = ""
    return words, numbers


def words(name):
    """As palavras que dizem o que é, sem a medida, o plural nem as ligações: «Creme de mãos 50 g» → [creme, mao]. O «sem lactose» vira «!lactose»."""
    return list(_parse(name)[0])


def every_word(name):
    """As palavras do nome inteiro, com a medida, sem o plural nem as ligações: «Pães de queijo 1 kg» → [pao, queijo, 1, kg]."""
    tokens = text.norm(name).split()
    return [singular(w) for i, w in enumerate(tokens) if w not in LINKS and w not in BLANKS or len(w) == 1 and _is_code_letter(tokens, i)]


def _is_changed_by(short, long_one):
    """O que o nome comprido diz a mais faz dele outro produto?"""
    head = next(iter(short))
    for w, link in long_one.items():
        if w in short or link == "sem":
            continue
        if (head, w) in USUAL_PAIRS or link == "em" and w in SHAPES and (head, w) not in CHANGING_PAIRS:
            continue
        if link or w in CHANGES or (head, w) in CHANGING_PAIRS or head in VAGUE and len(short) == 1:
            return True
    return False


def _compare(a, b, same_word):
    (wa, na), (wb, nb) = a, b
    if not wa or not wb:
        return OTHER
    if same_word:
        wa = {next((y for y in wb if same_word(w, y)), w): link for w, link in wa.items()}
    if next(iter(wa)) != next(iter(wb)):
        return MAYBE if set(wa) == set(wb) else OTHER
    if not (set(wa) <= set(wb) or set(wb) <= set(wa)):
        return OTHER
    short, long_one = (wa, wb) if len(wa) <= len(wb) else (wb, wa)
    return MAYBE if _is_changed_by(short, long_one) or na and nb and na != nb else SAME


def _joined(name):
    """O nome numa palavra só: «1L» e «1 L» são iguais; «7,5» e «75», não."""
    return re.sub(r"(\d) (?=\d)", r"\1_", text.norm(name)).replace(" ", "")


def compare(a, b, same_word=None):
    """SAME, MAYBE ou OTHER. O nome mais curto que só diz menos é o mesmo item (Leite e Leite integral 1 L); quando o que o outro diz a mais muda o produto
    (Leite de coco), pode ser; quando os dois dizem coisas diferentes (Vitamina C e Vitamina D), não é. O tamanho não conta.
    same_word(x, y): quando duas palavras escritas diferente valem como uma (o erro de digitação)."""
    joined = _joined(a)
    return SAME if joined and joined == _joined(b) else _compare(_parse(a), _parse(b), same_word)


def closest(name, names):
    """Qual dos nomes é este item, só com certeza; None sem nenhum. Entre vários: o igual, o que tem todas as palavras dele e o que diz menos coisas a
    mais. Empatados, o primeiro."""
    joined, mine, best = _joined(name), set(words(name)), None
    for n in names:
        if compare(name, n) != SAME:
            continue
        theirs = set(words(n))
        distance = (0 if joined == _joined(n) else 1, 0 if mine <= theirs else 1, abs(len(theirs) - len(mine)))
        if best is None or distance < best[0]:
            best = (distance, n)
    return best[1] if best else None


def resembling(name, names):
    """O nome que pode já ser este, para perguntar: o que é, ou, sem ele, o primeiro que pode ser. None: nenhum."""
    return closest(name, names) or next((n for n in names if compare(name, n) == MAYBE), None)


def is_part_of(name, whole):
    """O nome é uma parte do outro, em palavras inteiras, sem começar por ele: «queijo» no «Pão de queijo». Serve para perguntar, nunca para escolher."""
    mine = words(name)
    return bool(mine) and set(mine) <= set(words(whole))


def find(name, names, same_word=None):
    """(SAME, [índices]) de quem é este item, ou (MAYBE, [índices]) de quem pode ser, também por ser só um pedaço do nome; (OTHER, []) sem nenhum."""
    equal = [i for i, n in enumerate(names) if _joined(n) and _joined(n) == _joined(name)]
    if equal:
        return SAME, equal[:1]
    answers = [compare(name, n) for n in names]
    same = [i for i, x in enumerate(answers) if x == SAME]
    maybe = [i for i, x in enumerate(answers) if x == MAYBE or x == OTHER and is_part_of(name, names[i])]
    if same or maybe:
        return (SAME, same) if same else (MAYBE, maybe)
    near = [i for i, n in enumerate(names) if same_word and compare(name, n, same_word) == SAME]
    return (SAME, near) if near else (OTHER, [])


def _codes(name):
    return {w for w in words(name) if CODE.fullmatch(w)}


def lacks_code(item, product):
    """O item diz a letra ou o tamanho de vestir, e o produto da loja não diz o mesmo: a Vitamina C não é a Vitamina E, nem a Fralda G a Fralda P."""
    return not _codes(item) <= _codes(product)

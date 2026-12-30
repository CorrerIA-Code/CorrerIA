"""O nome do item sem a marca e o tamanho, e o que cada palavra diz."""
import re

from helpers import text_economia as text
from matching import match, suggestions, vocabulary
from stores import direct as stores_direct

# O que não é o item ("Pacote", "IQF", "Preço por quilo"): sai do nome que vai para a lista
ITEM_NOISE = {"iqf", "preco", "quilo", "kg", "kilo", "granel", "aprox", "aproximadamente", "peso", "variavel"}


def item_label(name):
    """O item sem a marca, o tamanho e a embalagem, para pôr na lista e ainda comparar as lojas (Similares › Pôr na
    lista): "Frango a Passarinho Congelado IQF Pratinho Pacote 1kg" → "Frango a passarinho congelado"."""
    ws = [w for w in re.findall(r"[^\W_]+", re.sub(stores_direct.UNIT_NAME, " ", str(name or ""))) if not w.isdigit()]
    ns, brands = [text.norm(w) for w in ws], vocabulary.vocab()["marcas"]
    cutoff = next((j for j in range(1, len(ws)) if suggestions._brand_in(ns, j, brands)), len(ws))
    stays = []
    for w, n in zip(ws[:cutoff], ns[:cutoff]):
        if n == "preco":  # "Preço por quilo" e o que vem depois
            break
        if n not in suggestions.PACKAGING_SUG and n not in ITEM_NOISE:
            stays.append(w)
    while stays and text.norm(stays[-1]) in suggestions.LINKS_SUG:
        stays.pop()
    t = " ".join(stays).lower()
    return (t[:1].upper() + t[1:]) if t else text.clipped_text(name, 80)


def linked(w):
    """Palavras que, nos nomes de produto vistos, aparecem bem mais junto de w do que no resto (variantes, não tipos nem marcas)."""
    v = vocabulary.vocab()
    if w in v["assoc"]:
        return v["assoc"][w]
    names, out = v["nomes"], set()
    if len(names) >= 200:
        df, first = vocabulary.stats_vocab()
        root, k, with_ = (w[:-1] if len(w) >= 5 else w), 0, {}
        for n in names:
            u = set(n.split())
            if w in u or (len(w) >= 5 and any(x.startswith(root) and len(x) <= len(w) + 1 for x in u)):
                k += 1
                for t in u:
                    with_[t] = with_.get(t, 0) + 1
        total = len(names)
        if k >= 3:
            for t, c in with_.items():
                if (c < 3 or t.startswith(root) or t in stores_direct.EMPTY_SEARCHES or t in v["marcas"] or len(t) < 4
                        or first.get(t, 0) > 0.3 * df[t] or df[t] > 0.05 * total):
                    continue  # tipo de produto (limpador, papel), marca ou palavra comum demais
                if (c / k) / (df[t] / total) >= 4:
                    out.add(t)
    v["assoc"][w] = out
    return out


# vocabulário inicial do varejo (o aprendido soma a ele): "perfumado" é o nome da fragrância
FRAGRANCES = {"perfumado", "perfumada", "perfumados", "perfumadas", "aromatizado", "aromatizada", "fragrancia", "lavanda", "eucalipto",
               "eucaliptus", "floral", "flores", "citrus", "citrico", "citrica", "campestre", "talco", "pinho", "laranja", "limao", "alecrim",
               "menta", "hortela", "baunilha", "jasmim", "rosas", "lirio", "violeta", "frutas", "tropical", "coco", "algodao", "brisa",
               "marine", "primavera", "cereja", "bouquet", "citronela", "capim", "maca", "morango", "erva", "carinho", "aconchego"}
EQUIVALENTS = {w: FRAGRANCES for w in ("perfumado", "perfumada", "perfumados", "perfumadas", "aromatizado", "aromatizada",
                                         "cheiroso", "cheirosa")}


def word_matches(w, pp):
    if w in EQUIVALENTS:
        return any(x in EQUIVALENTS[w] for x in pp)
    return any(x == w or (len(w) >= 4 and (x.startswith(w) or (len(x) >= 4 and w.startswith(x)))) for x in pp)


def combines(item, product):
    """O produto do site é o item da lista? O tipo (primeira palavra) precisa estar no nome ou nas categorias
    ("JIMO Secante..." está em Limpeza › Lava-Louças); das outras palavras, todas (até 3) ou 3 de cada 4."""
    return match.home_list(item, [product], translate=False)[0]


# palavras que mudam o que a pessoa pode comer ou usar: nunca ficam de fora num casamento "parecido"
RESTRICTIONS = {"lactose", "gluten", "acucar", "diet", "light", "zero", "integral", "desnatado", "semidesnatado", "vegano", "vegana",
              "organico", "organica", "sodio", "sal", "infantil", "bebe", "kids", "adulto", "filhote", "senior", "castrado", "castrados",
              "gato", "gatos", "cachorro", "cachorros", "cao", "caes", "generico", "referencia"}


def is_kind(w):
    """A palavra costuma abrir o nome do produto (é um tipo: "pão", "limpador", "álcool")? Pelo vocabulário aprendido."""
    v = vocabulary.vocab()
    if not v["nomes"] or len(v["nomes"]) < 200:
        return False
    df, first = vocabulary.stats_vocab()
    return first.get(w, 0) >= 5 and first[w] >= 0.5 * df.get(w, 1)


def before_of(w):
    """{palavra: vezes} das palavras logo antes de w nos nomes vistos (o índice é refeito quando o vocabulário muda)."""
    v = vocabulary.vocab()
    st = vocabulary.stats_vocab()
    if v.get("antes_de") is not st:
        idx = {}
        for n in v["nomes"]:
            ws = n.split()
            for a, b in zip(ws, ws[1:]):
                d = idx.setdefault(b, {})
                d[a] = d.get(a, 0) + 1
        v.update(antes_idx=idx, antes_de=st)
    return v["antes_idx"].get(w) or {}


def _family(f, hdr, rest):
    """"<f> <cab>" é o item com a palavra da família na frente ("Pão Bisnaguinha", "Limpador Desengordurante"), não outro produto ("Lenço
    desinfetante"): a seção da loja fala do item (resto: as palavras da marca e da seção), ou o item costuma vir assim nos nomes vistos
    (metade ou mais das vezes, e 3 ou mais)."""
    if rest and word_matches(hdr, rest):
        return True
    n = before_of(hdr).get(f, 0)
    return n >= 3 and 2 * n >= vocabulary.stats_vocab()[0].get(hdr, 0)


def head_matches(hdr, pp, items_of_kind=None, rest=(), monday=False):
    """O tipo do item está entre as 3 primeiras palavras do nome do produto (a marca pode vir antes: "JIMO Secante"), sem outro tipo antes
    dele: "Pão … Leite" não é leite. Outro tipo antes só vale quando é a palavra da família (_family) ou, com segunda, sempre (a busca
    direta confere entre as lojas); com segunda=None, nunca."""
    ws = [w for w in pp if len(w) >= 2 and not any(ch.isdigit() for ch in w) and w not in stores_direct.EMPTY_SEARCHES]

    def logo_after(w):
        i = pp.index(w) + 1
        return monday is not None and i < len(pp) and (pp[i] == hdr or pp[i].rstrip("s") == hdr.rstrip("s")) and (monday or _family(w, hdr, rest))
    if not is_kind(hdr):  # o item começa pela marca ou por outra coisa ("Churu atum"): basta estar no começo do nome
        if (ws and is_kind(ws[0]) and not word_matches(hdr, [ws[0]]) and hdr not in vocabulary.vocab()["marcas"] and ws[0] not in (items_of_kind or ())
                and not logo_after(ws[0])):
            return False  # o produto é de outro tipo, que o item nem cita
        return any(word_matches(hdr, [w]) for w in ws[:4])
    for w in ws[:3]:
        if word_matches(hdr, [w]):
            return True
        if is_kind(w):
            return logo_after(w)
    return False

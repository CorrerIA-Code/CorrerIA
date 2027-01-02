"""A busca mais solta, quando a loja não tem o item igual."""
import os
import re

from ai import meaning
from data import files as data_files
from helpers import text_economia as text
from matching import another_product, item_name, match, same_item, vocabulary
import settings
from stores import direct as stores_direct

# A busca solta. Quem escreve o tipo de outro jeito que a loja ("sabão em pó para lava-louças" contra "Detergente em Pó para Lava-Louças")
# não acha nada: a loja devolve o produto certo, mas a primeira palavra não bate.
#
# O item que não acha nada pelo nome inteiro é procurado de novo, cada vez mais solto (relaxed_terms): sem o tamanho e a embalagem; a
# marca e o tipo; só o tipo. O casamento solto (home_loose) pede a marca (quando o item tem) e as palavras do termo menos a primeira (de 3
# palavras para cima; com menos, todas), com até 2 letras de diferença ("louça" e "louças", não "lavagem"); "lava-roupas em pó" não é
# "lava-louças em pó". Nunca deixa de fora uma restrição ("sem lactose").
#
# O achado assim é «parecido» (PARECIDOS, por loja; não ensina o código de barras nem a seção), e a tela diz. Só no Buscar item (até
# MAX_FOCUSED itens): na busca de tudo seriam centenas de pedidos a mais, e o Comparar procura o mesmo produto, não um parecido.
SIMILAR = os.path.join(settings.DATA, "parecidos.json")
BULK_SECTIONS = ("limpeza", "higiene", "pet", "bebida", "mercearia")


def _largest_items(key, name, reg, cand):
    """O item de limpeza, higiene, pet, bebidas ou mercearia que só achou embalagens pequenas busca também a
    grande ("<item> 5 L"), para o Comparar tamanhos ter o galão e o fardo."""
    size_list = [c["tam"] for c in cand if c.get("tam") and c["tam"][1] in ("L", "kg")]
    if not size_list or not any(s in (c.get("secao") or "") for c in cand for s in BULK_SECTIONS):
        return []
    unit = max({t[1] for t in size_list}, key=[t[1] for t in size_list].count)
    larger = max(t[0] for t in size_list if t[1] == unit)
    if larger >= 5:
        return []
    search_term = " ".join(stores_direct.UNIT_NAME.sub(" ", str(name)).split()) + (" 5 L" if unit == "L" else " 5 kg")
    res = stores_direct.search_vtex(key, search_term, reg, 12)
    return [c for c, ok in zip(res, match.home_list(name, [c["busca_em"] for c in res], names=[c["nome"] for c in res]))
            if ok and c.get("tam") and c["tam"][1] == unit and c["tam"][0] > larger]
PACKAGING = re.compile(r"\b(?:\d+\s*em\s*\d+|potes?|refil|pacotes?|caixas?|embalage(?:m|ns)|sach[eê]s?|frascos?|latas?|garrafas?|pack|econ[oô]mica|unidades?|unid|und)\b", re.I)


# A busca solta pode tirar a marca, as variantes ("3 em 1", "com secante") e o tamanho, nunca o tipo do produto: o nome até a forma
# ("Lava-louças em pó", "Detergente em gel") ou, sem forma, a primeira palavra inteira ("Amaciante"). «Lava-louças em pó» não pode virar um
# limpador cremoso
KIND_SHAPE = re.compile(r"\b(?:em\s+p[oó]|em\s+gel|em\s+c[aá]psulas?|em\s+barras?|em\s+tabletes?|em\s+pastilhas?|em\s+creme|em\s+spray|"
                        r"l[ií]quid[oa]s?|cremos[oa]s?)\b", re.I)


def core_kind(item):
    """O tipo do produto do item, que a busca solta mantém ("" sem nome)."""
    base = " ".join(PACKAGING.sub(" ", stores_direct.UNIT_NAME.sub(" ", str(item or ""))).split())
    m = KIND_SHAPE.search(base)
    if m and 1 <= len(vocabulary.search_words(base[:m.start()])) <= 3:
        return base[:m.end()].strip()
    ws = base.split()
    # "<tipo> de <x>" fica inteiro: o «Extrato de tomate» não vira "Extrato", que acharia o «Extrato de Própolis»
    if len(ws) >= 3 and text.norm(ws[1]) in match.LINK_WORDS and vocabulary.search_words(ws[2]) and text.norm(ws[2]) not in vocabulary.vocab()["marcas"]:
        return " ".join(ws[:3])
    return ws[0] if ws else ""


def kind_words(item):
    """As palavras do tipo que a busca solta exige: as do core_kind; com "para <uso>" logo depois da forma ("Sabão em pó
    para lava louças"), a forma e o uso, sem o nome da frente, que a loja escreve de outro jeito ("Detergente em Pó para
    Lava-Louças")."""
    base = " ".join(PACKAGING.sub(" ", stores_direct.UNIT_NAME.sub(" ", str(item or ""))).split())
    m = KIND_SHAPE.search(base)
    rest = base[m.end():].split() if m else []
    if rest and text.norm(rest[0]) == "para" and len(rest) > 1:
        usage, brands = [rest[1]], vocabulary.vocab()["marcas"]
        if "-" not in rest[1] and len(rest) > 2 and text.norm(rest[2]) not in brands and not any(ch.isdigit() for ch in rest[2]):
            usage.append(rest[2])
        return vocabulary.search_words(m.group(0)) + vocabulary.search_words(" ".join(usage))
    return vocabulary.search_words(core_kind(item))


def relaxed_terms(item):
    """[(termo, marcas)]: as buscas cada vez mais soltas de um item que não achou nada pelo nome inteiro (sem repetir)."""
    base = " ".join(PACKAGING.sub(" ", stores_direct.UNIT_NAME.sub(" ", str(item or ""))).split()).strip(" ,;-")
    ws, brands_v = base.split(), vocabulary.vocab()["marcas"]
    mi = [i for i, w in enumerate(ws) if text.norm(w) in brands_v and not item_name.is_kind(text.norm(w))]
    if len(mi) > 1 and mi[0] == 0:  # a primeira palavra é o tipo ("Sabão … Brilhex"), mesmo que alguma loja tenha a marca "Sabão"
        mi = mi[1:]
    brands = [text.norm(ws[i]) for i in mi]
    out = []

    def put(search_term, ms):
        search_term = " ".join(search_term.split()).strip(" ,;-")
        if vocabulary.search_words(search_term) and text.norm(search_term) != text.norm(item) and text.norm(search_term) not in [text.norm(x) for x, _ in out]:
            out.append((search_term, ms))
    put(base, brands)
    kind = re.split(r"\s+(?:com|sabor|aroma|fragr[aâ]ncia)\s+", " ".join(ws[:mi[0]] if mi else ws), flags=re.I)[0]
    if mi:
        put(kind + " " + " ".join(ws[i] for i in mi), brands)
    put(kind, [])
    put(core_kind(item), [])  # Por fim só o tipo, sem a marca que o vocabulário não conhece e sem as variantes
    if qualifier(item):  # E a primeira palavra do "<tipo> de <x>", com o home_loose conferindo o x
        put(core_kind(item).split()[0], [])
    return out


def _near_match(w, pp):
    """word_matches, mas a parecida só com até 2 letras de diferença ("lava" e "lavar", não "lavagem")."""
    if w in item_name.EQUIVALENTS:
        return any(x in item_name.EQUIVALENTS[w] for x in pp)
    return any(x == w or (len(w) >= 4 and len(x) >= 4 and (x.startswith(w) or w.startswith(x)) and abs(len(x) - len(w)) <= 2) for x in pp)


def qualifier(item):
    """(tipo, x) do item "<tipo> de <x>" ("Extrato de tomate" → ("extrato", "tomate")), ou None."""
    ws = text.norm(core_kind(item)).split()
    return (ws[0], ws[2]) if len(ws) == 3 and ws[1] in match.LINK_WORDS else None


def _other_of(pp, ql):
    """O produto é "<tipo> de <outro tipo>" ("Extrato de Própolis" no «Extrato de tomate», "Pão de Açúcar" no «Pão de queijo»)."""
    t, q = ql
    return any(item_name.word_matches(t, [pp[i]]) and pp[i + 1] in match.LINK_WORDS and not item_name.word_matches(q, [pp[i + 2]]) and item_name.is_kind(pp[i + 2])
               for i in range(len(pp) - 2))


def _other_specific(it_ws, pp):
    """Na busca solta, o item diz qual é, e o produto, sem nenhuma dessas palavras, diz outra logo depois do tipo ("Fralda de pano", "Escova
    dental"): é outro produto, nem parecido. Só quando os nomes vistos conhecem as duas formas (3 vezes ou mais); a loja que escreve o
    item de outro jeito («Tábua de corte» na «Tábua de carne») ainda acha."""
    esp = [w for w in it_ws[1:] if w not in stores_direct.EMPTY_SEARCHES and not any(ch.isdigit() for ch in w)]
    if not it_ws or not esp or any(_near_match(w, pp) for w in esp):
        return False
    i = next((k for k, w in enumerate(pp) if item_name.word_matches(it_ws[0], [w])), None)
    if i is None:
        return False
    k = i + 1
    while k < len(pp) and pp[k] in stores_direct.EMPTY_SEARCHES:
        k += 1
    if k >= len(pp):
        return False
    y = pp[k]
    if ((len(y) < 3 and y != "po") or any(ch.isdigit() for ch in y) or y in vocabulary.vocab()["marcas"] or y in match.GENERICS or item_name.word_matches(y, it_ws)
            or any(y[:4] == w[:4] for w in esp)):  # a mesma raiz: «Escova dental» é a «Escova de dentes»
        return False
    my_one = " ".join(it_ws[:3] if len(it_ws) >= 3 and it_ws[1] in match.LINK_WORDS else it_ws[:2])
    return _seen(my_one) >= 3 and _seen(" ".join(pp[i:k + 1])) >= 3


def _seen(sentence):
    """Em quantos nomes vistos a frase aparece (palavras inteiras; guardado até o vocabulário mudar)."""
    v = vocabulary.vocab()
    st = vocabulary.stats_vocab()
    if v.get("vistos_de") is not st:
        v.update(vistos_idx={}, vistos_de=st)
    c = v["vistos_idx"]
    if sentence not in c:
        f = " " + sentence + " "
        c[sentence] = sum(1 for n in v["nomes"] if f in " " + n + " ")
    return c[sentence]


def _other_subtype(it_ws, pp):
    """Na busca solta do item "<tipo> <variedade>" ("Macarrão espaguete"), o produto "<tipo> <outra variedade>" que os nomes vistos conhecem
    bem ("Macarrão instantâneo", 5 vezes ou mais) é outro produto. Só quando a variedade do item também é conhecida assim (não "Leite LV"
    nem "Queijo mussarela", escritos de outro jeito)."""
    brands = vocabulary.vocab()["marcas"]
    for i, w in enumerate(pp[:-1]):
        if item_name.word_matches(it_ws[0], [w]):
            x = pp[i + 1]
            return (len(x) >= 3 and not any(ch.isdigit() for ch in x) and x not in stores_direct.EMPTY_SEARCHES and x not in match.LINK_WORDS and x not in brands
                    and not item_name.word_matches(x, it_ws) and item_name.before_of(x).get(w, 0) >= 5)
    return False


def _other_variety(it_ws, pp):
    """A variedade do produto logo depois do tipo ("instantâneo") quase nunca vem com a do item ("espaguete") nos nomes
    vistos (menos de 1 em 5): "Leite UHT Integral" ainda é o «Leite integral»; "Macarrão Instantâneo Espaguete" não é o
    «Macarrão espaguete»."""
    i = next((k for k, w in enumerate(pp) if item_name.word_matches(it_ws[0], [w])), None)
    if i is None or i + 1 >= len(pp):
        return False
    pair, v = pp[i] + " " + pp[i + 1], it_ws[1]
    with_ = [n for n in vocabulary.vocab()["nomes"] if " " + pair + " " in " " + n + " "]
    return bool(with_) and sum(1 for n in with_ if item_name.word_matches(v, n.split())) < 0.2 * len(with_)


def home_loose(search_term, texts, brands=(), item="", names=None):
    """O casamento da busca solta: as marcas, as restrições do item e as palavras do termo (de 3 para cima, menos o tipo).
    No item "<tipo> de <x>", o x pode faltar, mas o produto não pode ser "<tipo> de <outro tipo>"."""
    pi = vocabulary.search_words(search_term)
    ql = qualifier(item)
    required = [w for w in vocabulary.search_words(item) if w in item_name.RESTRICTIONS] + [w for w in kind_words(item) if not ql or w != ql[1]]
    it_ws = text.norm(item).split()
    sub = (len(it_ws) >= 2 and it_ws[1] not in match.LINK_WORDS and it_ws[1] not in stores_direct.EMPTY_SEARCHES and not any(ch.isdigit() for ch in it_ws[1])
           and item_name.before_of(it_ws[1]).get(it_ws[0], 0) >= 5)
    out, toks = [], []
    texts, names = another_product.as_items(item or search_term, texts, names)
    for t in texts:
        pp = text.norm(vocabulary.DOSE.sub(r"\1\2", str(t))).split()
        toks.append(pp)
        if (not pi or same_item.lacks_code(item or search_term, t) or not all(_near_match(w, pp) for w in list(brands) + required) or (ql and _other_of(pp, ql)) or (sub and _other_subtype(it_ws, pp))
                or _other_specific(it_ws, pp)):
            out.append(False)
            continue
        out.append(all(_near_match(w, pp) for w in (pi[1:] if len(pi) >= 3 else pi)))
    return match._without_others(item or search_term, vocabulary.search_words(item or search_term) or pi, toks, out, names) if pi else out


def relax_vtex(key, item, reg):
    """Os produtos da primeira busca mais solta que acha alguma coisa ([] se nenhuma)."""
    for search_term, brands in relaxed_terms(item):
        res = stores_direct.search_vtex(key, search_term, reg, 24)
        cand = [c for c, ok in zip(res, home_loose(search_term, [c["busca_em"] for c in res], brands, item, [c["nome"] for c in res])) if ok]
        if cand:
            settings.log(f"busca direta {key} '{item}': nada pelo nome; parecido por '{search_term}'")
            return cand
    return []


def store_similar(marked_items):
    """{item: {loja: True (achado pela busca solta) | False (pelo nome)}} em /data/parecidos.json ({norm(item): [lojas]})."""
    if not marked_items:
        return
    p = data_files.read_json(SIMILAR, {}) or {}
    for item, stores in marked_items.items():
        current = set(p.get(text.norm(item)) or [])
        for store, loose in stores.items():
            (current.add if loose else current.discard)(store)
        if current:
            p[text.norm(item)] = sorted(current)
        else:
            p.pop(text.norm(item), None)
    data_files.write_json(SIMILAR, p)


def _home_search(name, res, vet=None, rivals=(), monday=False):
    """Os produtos de uma busca que são o item: as letras (home_list) e, com Comparar pelo sentido ligado (vet: _meaning_of), o sentido
    quando tem certeza (_by_meaning)."""
    matches = match.home_list(name, [c["busca_em"] for c in res], names=[c["nome"] for c in res], monday=monday)
    if vet and res:
        matches = meaning._by_meaning(name, [c["nome"] for c in res], matches, vet, rivals)
    return [c for c, ok in zip(res, matches) if ok]

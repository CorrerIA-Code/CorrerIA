"""O produto da loja é o item da lista?."""
import re

from helpers import text_economia as text
from matching import another_product, item_name, loose, same_item, vocabulary
from stores import direct as stores_direct


def home_list(item, texts, translate=True, names=None, monday=False):
    """O combina para os produtos de uma busca de uma vez. Palavra do item que nenhum produto do mesmo tipo usa ("perfumado" entre os
    "álcool …") é escrita de outro jeito pela loja: vale uma palavra que anda junto com ela nos produtos vistos ("eucalipto", "lavanda").
    Palavra que a loja usa ("integral" entre os "leite …") tem de estar no nome."""
    alts = vocabulary.alternatives(item)
    if len(alts) > 1:  # "coxinha da asa ou asinha": casa com qualquer um dos lados
        res = [home_list(a, texts, translate, names, monday) for a in alts]
        out = [True if True in v else "parecido" if "parecido" in v else False for v in zip(*res)]
        return [o is True for o in out] if True in out else out
    pi = vocabulary.search_words(item)
    if not pi:
        return [False] * len(texts)
    texts, names = another_product.as_items(item, texts, names)
    toks = [text.norm(vocabulary.DOSE.sub(r"\1\2", str(t))).split() for t in texts]
    leftovers = [()] * len(toks)
    if names is not None and len(names) == len(toks):  # o que vem depois do nome: a marca e a seção da loja
        for j, n in enumerate(names):
            nt = text.norm(vocabulary.DOSE.sub(r"\1\2", str(n))).split()
            leftovers[j] = toks[j][len(nt):] if toks[j][:len(nt)] == nt else ()
    hdr = [item_name.head_matches(pi[0], pp, set(pi), r, monday) for pp, r in zip(toks, leftovers)]
    brands = vocabulary.vocab()["marcas"]
    translates = {w for w in pi[1:] if w not in brands and not any(c and item_name.word_matches(w, pp) for c, pp in zip(hdr, toks))} if translate else set()
    it_neg = _negated(text.norm(item).split())
    it_ws = text.norm(item).split()
    sub = (len(it_ws) >= 2 and it_ws[1] not in LINK_WORDS and it_ws[1] not in stores_direct.EMPTY_SEARCHES and not any(ch.isdigit() for ch in it_ws[1])
           and item_name.before_of(it_ws[1]).get(it_ws[0], 0) >= 5)
    out = []
    for c, pp, t in zip(hdr, toks, texts):
        # A outra variedade logo depois do tipo, que quase nunca vem com a do item (_other_variety), é outro produto, mesmo com a palavra
        # do item depois: «Macarrão Instantâneo Espaguete» não é «Macarrão espaguete»
        if not c or same_item.lacks_code(item, t) or _only_denied(pi, pp, it_neg) or (sub and len(it_ws[1]) >= 4 and loose._other_subtype(it_ws, pp) and loose._other_variety(it_ws, pp)):
            out.append(False)
            continue
        u, ok, still_missing = set(pp) - set(pi), 1, []  # a palavra associada tem de ser outra, não uma do próprio item
        for w in pi[1:]:
            if item_name.word_matches(w, pp) or (w in translates and item_name.linked(w) & u):
                ok += 1
            else:
                still_missing.append(w)
        # com 4 palavras ou mais, pode faltar 1 em 4, mas nunca a que vem logo depois do tipo ("carne moída", "papel higiênico")
        full = ok == len(pi) if len(pi) <= 3 else (ok >= 0.75 * len(pi) and pi[1] not in still_missing)
        # parecido: só falta uma palavra, que nenhum produto do mesmo tipo usa nesta loja ("de cozinha" no álcool) e que
        # não é restrição ("sem lactose", "zero açúcar"). Vale só se nenhum produto casar inteiro.
        similar = (not full and len(pi) >= 3 and len(still_missing) == 1 and still_missing[0] in translates and still_missing[0] not in item_name.RESTRICTIONS)
        out.append(True if full else "parecido" if similar else False)
    out = _without_others(item, pi, toks, out, names if names is not None else texts)
    if any(o is True for o in out):
        out = [o is True for o in out]
    return out


NEGATE = ("sem", "zero")


def kind_in_front(item, c):
    """O produto (da busca direta) tem o tipo do item na frente do nome, e não só depois de outro tipo ("Pão Bisnaguinha")."""
    name = str(c.get("nome") or "")
    (whole,), (name,) = another_product.as_items(item, [str(c.get("busca_em") or name)], [name])
    pp, nt = (text.norm(vocabulary.DOSE.sub(r"\1\2", t)).split() for t in (whole, name))
    rest = pp[len(nt):] if pp[:len(nt)] == nt else ()
    return any(item_name.head_matches(pi[0], pp, set(pi), rest, None) for pi in (vocabulary.search_words(a) for a in vocabulary.alternatives(item)) if pi)


def _negated(pp):
    """As palavras logo depois de "sem" ou "zero" ("sem açúcar", "zero lactose")."""
    return {pp[k + 1] for k in range(len(pp) - 1) if pp[k] in NEGATE}


def _only_denied(pi, pp, it_neg):
    """uma palavra do item que o produto só tem depois de "sem" ou
     "zero" diz que ele não tem isso; vale se o item também a nega ("Leite sem lactose" e "Leite Zero Lactose")."""
    neg = _negated(pp)
    if not neg:
        return False
    free_list = [x for k, x in enumerate(pp) if not (k and pp[k - 1] in NEGATE)]
    return any(w not in it_neg and item_name.word_matches(w, list(neg)) and not item_name.word_matches(w, free_list) for w in pi)


# O nome do item dentro do nome de outro produto não é o item. COMPOSTOS: para os itens comuns, os produtos que levam o nome dele e são
# outra coisa; só casam quando a pessoa escreve isso ("Leite condensado"). Para os outros, a regra geral: "<item> de <x>" e "<x> de <item>"
# ficam de fora quando a maioria dos achados é o item sozinho ("Leite de cabra" entre os "Leite integral"); quando a maioria é assim ("Óleo
# de soja", "Peito de frango"), é o jeito de vender o item, e fica.
COMPOUNDS = {
    "leite": ("leite condensado", "leite fermentado", "leite de coco", "leite de colonia", "leite de rosas", "leite de aveia",
              "leite de soja", "leite de amendoas", "leite de castanha", "leite de arroz", "leite de magnesia", "doce de leite",
              "creme de leite", "leite hidratante", "leite de limpeza"),
    "arroz": ("farinha de arroz", "leite de arroz", "biscoito de arroz", "bolacha de arroz", "macarrao de arroz", "creme de arroz"),
    "coco": ("agua de coco", "leite de coco", "oleo de coco", "sabao de coco", "doce de coco"),
    "agua": ("agua de coco", "agua sanitaria", "agua oxigenada", "agua de colonia", "agua micelar", "agua tonica", "agua de rosas"),
    "pao": ("pao de queijo", "pao de alho", "pao de mel"),
    "queijo": ("pao de queijo",),
    "manteiga": ("manteiga de cacau", "manteiga de amendoim", "manteiga de karite"),
    "milho": ("farinha de milho", "flocos de milho", "oleo de milho", "amido de milho", "creme de milho"),
}
# cosmético e perfumaria (no nome ou na seção da loja): fora do item que não é disso ("Leite" não é o "Leite Hidratante
# Corporal"); o item de higiene ou beleza (PESSOAL: "Sabonete", "Papel higiênico", "Creme dental") não passa por aqui
COSMETICS = {"perfumaria", "perfume", "perfumes", "colonia", "colonias", "cosmetico", "cosmeticos", "dermocosmeticos", "maquiagem",
              "hidratante", "hidratantes", "corporal", "facial", "desodorante", "desodorantes", "shampoo", "condicionador", "esmalte", "beleza"}
PERSONAL = COSMETICS | {"sabonete", "sabonetes", "creme", "cremes", "pasta", "escova", "fio", "absorvente", "absorventes", "fralda", "fraldas",
                        "cotonete", "cotonetes", "algodao", "barbeador", "barbear", "lamina", "laminas", "higienico", "higienica", "higiene",
                        "lenco", "lencos", "protetor", "repelente", "talco", "locao", "oleo", "gel",
                        "batom", "batons", "rimel", "delineador", "blush", "corretivo", "demaquilante", "gloss", "tintura", "coloracao"}
LINK_WORDS = {"de", "do", "da", "dos", "das"}
LINKS_BEFORE = LINK_WORDS | {"para", "com", "sem", "sabor", "em"}
# O corte, a porção e a embalagem antes de "de <item>": ainda é o item («Filé de peito de frango», «Pacote de arroz»)
PORTION = {"file", "files", "peito", "peitos", "coxa", "coxas", "sobrecoxa", "sobrecoxas", "asa", "asas", "lombo", "posta", "postas", "pedaco",
          "pedacos", "fatia", "fatias", "cubos", "tiras", "bife", "bifes", "lata", "latas", "pacote", "pacotes", "caixa", "caixas", "garrafa",
          "garrafas", "sache", "saches", "kit", "kits", "combo", "pote", "potes", "refil", "bandeja", "saco", "sacos", "fardo", "pack", "duzia",
          "bisnaga", "rolo", "rolos", "frasco", "frascos", "galao", "cartela", "embalagem", "unidade", "unidades", "tablete", "barra", "barras"}
# O "para <uso>" que faz do tipo outro produto («Shampoo para cães», «Perfume para carro», «Talco para pés»), quando não é o jeito comum de vender o
# tipo («Coleira para cães», «Ração para gatos»: _kind_shapes)
FOR_ANOTHER = {"cao", "caes", "cachorro", "cachorros", "gato", "gatos", "pet", "pets", "passaro", "passaros", "peixe", "peixes", "aves",
              "filhote", "filhotes", "carro", "carros", "moto", "motos", "veiculo", "veiculos", "pe", "pes", "calcado", "calcados", "tenis",
              "cilios", "seios", "planta", "plantas", "jardim", "piscina", "piscinas", "ralo", "ralos", "estofado", "estofados", "madeira",
              "moveis", "sala", "tosse", "narguile", "croche", "lava", "beber", "adulto", "adultos", "limpeza", "barba"}
# A forma logo depois do tipo, que não muda o produto («Café em pó», «Café em grãos», «Sabão líquido»)
WORD_FORMS = {"po", "graos", "gel", "capsula", "capsulas", "barra", "barras", "tablete", "tabletes", "pastilha", "pastilhas", "creme",
                  "spray", "liquido", "liquida", "liquidos", "liquidas", "cremoso", "cremosa"}
# A palavra que qualquer produto leva depois do tipo e não diz que é outro («Molho Tradicional», «Café Extra»)
GENERICS = {"tradicional", "classico", "classica", "original", "premium", "especial", "extra", "natural", "caseiro", "caseira", "novo",
             "nova", "leve", "pague", "economica", "economico", "promocao", "oferta", "gratis"}


def _compound(itn, hdr, pp):
    """(da lista, geral): a forma composta em que o tipo do item aparece no produto ("leite de colonia", "doce de leite"),
    ou ("", "") se é o item sozinho ou se a pessoa escreveu essa forma. itn: o item normalizado, entre espaços."""
    i = next((j for j, w in enumerate(pp) if item_name.word_matches(hdr, [w])), None)
    if i is None:
        return "", ""
    near = " " + " ".join(pp[max(0, i - 2):i + 3]) + " "
    for f in COMPOUNDS.get(hdr, ()):
        if " " + f + " " in near and " " + f + " " not in itn:
            return f, ""
    nothing_val = lambda w: w in stores_direct.EMPTY_SEARCHES or any(ch.isdigit() for ch in w)  # noqa: E731
    # "<item> de <x>" ainda é o item; só "<x> de <item>" ("doce de leite", "sabonete de arroz") é outro tipo de produto. E "<x>
    # para|com|sem|sabor|em <item>" («Forma para bolo», «Leite com chocolate», «Cerveja sem álcool», «Álcool em gel»); o corte e a embalagem
    # («Peito de frango», «Lata de atum») ainda são o item
    if (i >= 2 and pp[i - 1] in LINKS_BEFORE and not nothing_val(pp[i - 2]) and pp[i - 2] not in PORTION and pp[i - 2] not in WORD_FORMS
            and pp[i - 2] not in vocabulary.vocab()["marcas"]):
        f = pp[i - 2] + " de " + pp[i]
    else:
        return "", ""
    its = itn.split()  # escrito: a pessoa pôs o x antes do tipo, como no produto
    k = next((k for k, w in enumerate(its) if item_name.word_matches(pp[i], [w])), 0)
    written_text = any(item_name.word_matches(pp[i - 2], [w]) for w in its[:k])
    # o tipo é a forma («pó lava louças» no «Detergente em Pó Lava-Louças»): o resto do item, depois dela no produto
    rest = [w for w in its[k + 1:] if w not in stores_direct.EMPTY_SEARCHES]
    shape = pp[i] in WORD_FORMS and rest and all(item_name.word_matches(w, pp[i + 1:]) for w in rest)
    return "", "" if written_text or shape else f


def _something_else(itn, pi, pp, raw=""):
    """O produto leva a palavra do item, mas é outra coisa: a palavra derivada («Cafeteira» no «Café»), o composto com hífen que o item não
    cita («Alho-poró» no «Alho»), "<tipo> para <uso>" («Shampoo para cães») e, no item de uma palavra, "<tipo> de|em <x>" («Abacaxi em
    calda», «Sal de banho»), quando os nomes vistos mostram que esse é o jeito menos comum de vender o tipo (_kind_shapes)."""
    its, hdr = itn.split(), pi[0]
    i = next((k for k, w in enumerate(pp) if item_name.word_matches(hdr, [w])), None)
    if i is None:
        return False
    w = pp[i]
    if w != hdr and hdr not in item_name.EQUIVALENTS:
        if w.startswith(hdr) and len(w) - len(hdr) > 1 and w[len(hdr):] not in ("es", "as", "os", "is", "dor", "dora", "dores", "doras"):
            return True
        if hdr.endswith("ao") and w == hdr[:-1]:
            return True
    brands = vocabulary.vocab()["marcas"]
    for comp in re.findall(r"\w+(?:-\w+)+", str(raw or "")):
        parts = text.norm(comp.replace("-", " ")).split()
        if " ".join(parts) in brands or any(p in brands for p in parts):  # a marca com hífen («Coca-Cola» no «Coca»)
            continue
        if any(item_name.word_matches(hdr, [p]) for p in parts) and not all(p in LINK_WORDS or item_name.word_matches(p, its) for p in parts):
            return True
    return _qualified(its, pi, pp, i) == "sai"


def _qualified(its, pi, pp, i):
    """O produto é o tipo com um uso ou um "de|em <x>" que o item não diz: "sai" quando os nomes vistos mostram que
    é o jeito menos comum de vender o tipo; "empate" quando não é nem o dobro do tipo sozinho (a busca direta tira quando
    outra loja tem o tipo sem isso); "" quando não é, ou é o jeito comum («Farinha de trigo»)."""
    brands = vocabulary.vocab()["marcas"]
    account = lambda x: len(x) >= 3 and not any(ch.isdigit() for ch in x) and x not in stores_direct.EMPTY_SEARCHES and x not in brands  # noqa: E731
    n, plan_data, shapes = _kind_shapes(pp[i])
    if n < 10:
        return ""
    for k in range(i + 1, len(pp) - 1):
        if pp[k] == "para":
            x = next((y for y in pp[k + 1:k + 3] if y not in stores_direct.EMPTY_SEARCHES), "")
            c = shapes.get(("para", x), 0)
            if x in FOR_ANOTHER and not item_name.word_matches(x, its) and c >= 3:  # a forma que os nomes vistos conhecem
                return "sai" if c <= plan_data and c < 0.5 * n else "empate" if c < 2 * plan_data else ""
    if len(pi) == 1:
        k = i + 1
        if k + 1 < len(pp) and pp[k] == "em" and pp[k + 1] in WORD_FORMS:
            k += 2
        elif k < len(pp) and pp[k] in WORD_FORMS:
            k += 1
        if k + 1 < len(pp) and pp[k] in LINK_WORDS | {"em"}:
            x = pp[k + 1]
            c = shapes.get(("de", x), 0)
            if account(x) and x not in WORD_FORMS and not item_name.word_matches(x, its) and c >= 3:
                return "sai" if c < plan_data and c < 0.4 * n else "empate" if c < 2 * plan_data else ""
    return ""


SIMPLE_FOUND = {}  # Norm(item) -> a busca direta achou o tipo sem "de|em <x>" nem uso (a Shopee, logo depois, confere)


def over_qualified(item, c):
    """O produto da busca direta é o tipo do item com um "de|em <x>" ou um uso que os nomes vistos não decidem
    («Abacaxi em calda» com tantos nomes quanto o «Abacaxi Pérola»)."""
    pi = vocabulary.search_words(item)
    pp = text.norm(vocabulary.DOSE.sub(r"\1\2", another_product.as_item(item, c.get("nome")))).split()
    i = next((k for k, w in enumerate(pp) if pi and item_name.word_matches(pi[0], [w])), None)
    return i is not None and _qualified(text.norm(item).split(), pi, pp, i) == "empate"


def _kind_shapes(w):
    """(quantos nomes vistos começam por w, quantos desses têm w sem "de|em <x>" logo depois, {("para"|"de", x): quantos})."""
    v = vocabulary.vocab()
    st = vocabulary.stats_vocab()
    if v.get("formas_de") is not st:
        idx = {}
        for name in v["nomes"]:
            ws = name.split()
            if not ws:
                continue
            d = idx.setdefault(ws[0], [0, 0, {}])
            d[0] += 1
            k = 1
            if k + 1 < len(ws) and ws[k] == "em" and ws[k + 1] in WORD_FORMS:
                k += 2
            elif k < len(ws) and ws[k] in WORD_FORMS:
                k += 1
            src = k + 1 < len(ws) and ws[k] in LINK_WORDS | {"em"}
            if src:
                d[2][("de", ws[k + 1])] = d[2].get(("de", ws[k + 1]), 0) + 1
            stops_at = {ws[m + 1] for m in range(1, len(ws) - 1) if ws[m] == "para"}
            for x in stops_at:
                d[2][("para", x)] = d[2].get(("para", x), 0) + 1
            if not src and not stops_at:
                d[1] += 1
        v.update(formas_idx=idx, formas_de=st)
    n, plan_data, shapes = v["formas_idx"].get(w) or (0, 0, {})
    return n, plan_data, shapes


def _without_others(item, pi, toks, out, names=None):
    """Tira do casamento o que leva o nome do item mas é outra coisa (COMPOSTOS e a regra geral) e o cosmético no item
    que não é de higiene nem beleza. nomes: só os nomes dos produtos (os textos podem trazer a marca e a seção da loja)."""
    itn = " " + " ".join(text.norm(item).split()) + " "
    personal = bool(PERSONAL & set(itn.split()))
    # o cosmético pelo nome do produto, não pela seção: a seção «Higiene e Beleza» tem "beleza" e tirava o enxaguante, o batom e as hastes
    # do item deles
    ntoks = [text.norm(vocabulary.DOSE.sub(r"\1\2", str(n))).split() for n in names] if names is not None and len(names) == len(toks) else toks
    raw_items = list(names) if names is not None and len(names) == len(toks) else [""] * len(toks)
    for j, (o, pp) in enumerate(zip(out, toks)):
        if not o:
            continue
        if not personal and COSMETICS & set(ntoks[j]):
            out[j] = False
            continue
        of_list, general = _compound(itn, pi[0], pp)
        # O "<x> de <item>" sai sempre, não só quando a maioria dos achados é o item sozinho: o «Bolo de cenoura» pode ser o único achado da
        # loja para «Cenoura»
        if of_list or general or _something_else(itn, pi, ntoks[j], raw_items[j]) or another_product.is_another(item, raw_items[j]):
            out[j] = False
    return out


def core_term(item):
    """Tipo + marca do item, para buscar de novo quando o item inteiro não acha nada ("álcool perfumado" → "alcool"),
    ou None se já for só isso."""
    pi = vocabulary.search_words(item)
    if len(pi) < 2:
        return None
    brands = vocabulary.vocab()["marcas"]
    # O tipo inteiro ("Lava-louças em pó", não só "lava"): o site que não acha nada com "3 em 1 com secante 1 kg" acha pelo tipo e a marca, e o
    # casamento com o item inteiro decide
    kind_txt = loose.core_kind(item)
    kind = vocabulary.search_words(kind_txt) or pi[:1]
    extra = [w for w in pi if w in brands and w not in kind]
    if len(kind) + len(extra) >= len(pi):
        return None
    originals = [w for w in re.split(r"[\s,;/]+", str(item)) if w]  # com acento, como a pessoa escreveu ("álcool")
    return " ".join([kind_txt] + [next((o for o in originals if text.norm(o) == w), w) for w in extra])

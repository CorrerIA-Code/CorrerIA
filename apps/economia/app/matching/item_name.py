"""O nome do item sem a marca e o tamanho, e o que cada palavra diz."""
import re

from helpers import text
from matching import match, suggestions, vocabulary
from stores import direct as stores_direct

# O que não é o item ("Pacote", "IQF", "Preço por quilo"): sai do nome que vai para a lista
RUIDO_ITEM = {"iqf", "preco", "quilo", "kg", "kilo", "granel", "aprox", "aproximadamente", "peso", "variavel"}


def nome_do_item(nome):
    """O item sem a marca, o tamanho e a embalagem, para pôr na lista e ainda comparar as lojas (Similares › Pôr na
    lista): "Frango a Passarinho Congelado IQF Pratinho Pacote 1kg" → "Frango a passarinho congelado"."""
    ws = [w for w in re.findall(r"[^\W_]+", re.sub(stores_direct.UNIDADE_NOME, " ", str(nome or ""))) if not w.isdigit()]
    ns, marcas = [text.norm(w) for w in ws], vocabulary.vocab()["marcas"]
    corte = next((j for j in range(1, len(ws)) if suggestions._marca_em(ns, j, marcas)), len(ws))
    fica = []
    for w, n in zip(ws[:corte], ns[:corte]):
        if n == "preco":  # "Preço por quilo" e o que vem depois
            break
        if n not in suggestions.EMBALAGEM_SUG and n not in RUIDO_ITEM:
            fica.append(w)
    while fica and text.norm(fica[-1]) in suggestions.LIGA_SUG:
        fica.pop()
    t = " ".join(fica).lower()
    return (t[:1].upper() + t[1:]) if t else text.texto(nome, 80)


def associadas(w):
    """Palavras que, nos nomes de produto vistos, aparecem bem mais junto de w do que no resto (variantes, não tipos nem marcas)."""
    v = vocabulary.vocab()
    if w in v["assoc"]:
        return v["assoc"][w]
    nomes, out = v["nomes"], set()
    if len(nomes) >= 200:
        df, primeira = vocabulary.stats_vocab()
        raiz, k, com = (w[:-1] if len(w) >= 5 else w), 0, {}
        for n in nomes:
            u = set(n.split())
            if w in u or (len(w) >= 5 and any(x.startswith(raiz) and len(x) <= len(w) + 1 for x in u)):
                k += 1
                for t in u:
                    com[t] = com.get(t, 0) + 1
        total = len(nomes)
        if k >= 3:
            for t, c in com.items():
                if (c < 3 or t.startswith(raiz) or t in stores_direct.VAZIAS_BUSCA or t in v["marcas"] or len(t) < 4
                        or primeira.get(t, 0) > 0.3 * df[t] or df[t] > 0.05 * total):
                    continue  # tipo de produto (limpador, papel), marca ou palavra comum demais
                if (c / k) / (df[t] / total) >= 4:
                    out.add(t)
    v["assoc"][w] = out
    return out


# vocabulário inicial do varejo (o aprendido soma a ele): "perfumado" é o nome da fragrância
FRAGRANCIAS = {"perfumado", "perfumada", "perfumados", "perfumadas", "aromatizado", "aromatizada", "fragrancia", "lavanda", "eucalipto",
               "eucaliptus", "floral", "flores", "citrus", "citrico", "citrica", "campestre", "talco", "pinho", "laranja", "limao", "alecrim",
               "menta", "hortela", "baunilha", "jasmim", "rosas", "lirio", "violeta", "frutas", "tropical", "coco", "algodao", "brisa",
               "marine", "primavera", "cereja", "bouquet", "citronela", "capim", "maca", "morango", "erva", "carinho", "aconchego"}
EQUIVALENTES = {w: FRAGRANCIAS for w in ("perfumado", "perfumada", "perfumados", "perfumadas", "aromatizado", "aromatizada",
                                         "cheiroso", "cheirosa")}


def palavra_bate(w, pp):
    if w in EQUIVALENTES:
        return any(x in EQUIVALENTES[w] for x in pp)
    return any(x == w or (len(w) >= 4 and (x.startswith(w) or (len(x) >= 4 and w.startswith(x)))) for x in pp)


def combina(item, produto):
    """O produto do site é o item da lista? O tipo (primeira palavra) precisa estar no nome ou nas categorias
    ("JIMO Secante..." está em Limpeza › Lava-Louças); das outras palavras, todas (até 3) ou 3 de cada 4."""
    return match.casa_lista(item, [produto], traduzir=False)[0]


# palavras que mudam o que a pessoa pode comer ou usar: nunca ficam de fora num casamento "parecido"
RESTRICOES = {"lactose", "gluten", "acucar", "diet", "light", "zero", "integral", "desnatado", "semidesnatado", "vegano", "vegana",
              "organico", "organica", "sodio", "sal", "infantil", "bebe", "kids", "adulto", "filhote", "senior", "castrado", "castrados",
              "gato", "gatos", "cachorro", "cachorros", "cao", "caes", "generico", "referencia"}


def eh_tipo(w):
    """A palavra costuma abrir o nome do produto (é um tipo: "pão", "limpador", "álcool")? Pelo vocabulário aprendido."""
    v = vocabulary.vocab()
    if not v["nomes"] or len(v["nomes"]) < 200:
        return False
    df, primeira = vocabulary.stats_vocab()
    return primeira.get(w, 0) >= 5 and primeira[w] >= 0.5 * df.get(w, 1)


def antes_de(w):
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


def _familia(f, cab, resto):
    """"<f> <cab>" é o item com a palavra da família na frente ("Pão Bisnaguinha", "Limpador Desengordurante"), não
    outro produto ("Lenço desinfetante"): a seção da loja fala do item (resto: as palavras da marca e da seção), ou o item
    costuma vir assim nos nomes vistos (metade ou mais das vezes, e 3 ou mais)."""
    if resto and palavra_bate(cab, resto):
        return True
    n = antes_de(cab).get(f, 0)
    return n >= 3 and 2 * n >= vocabulary.stats_vocab()[0].get(cab, 0)


def cabeca_bate(cab, pp, itens_do_tipo=None, resto=(), segunda=False):
    """O tipo do item está entre as 3 primeiras palavras do nome do produto (a marca pode vir antes: "JIMO Secante"),
    sem outro tipo antes dele: "Limpador … Lavanda e Álcool" não é álcool e "Pão … Leite" não é leite; a não ser logo depois
    dele, quando é a palavra da família (_familia) ou, com segunda, sempre (a busca direta confere entre as lojas); com
    segunda=None, nunca."""
    ws = [w for w in pp if len(w) >= 2 and not any(ch.isdigit() for ch in w) and w not in stores_direct.VAZIAS_BUSCA]

    def logo_depois(w):
        i = pp.index(w) + 1
        return segunda is not None and i < len(pp) and (pp[i] == cab or pp[i].rstrip("s") == cab.rstrip("s")) and (segunda or _familia(w, cab, resto))
    if not eh_tipo(cab):  # o item começa pela marca ou por outra coisa ("Churu atum"): basta estar no começo do nome
        if (ws and eh_tipo(ws[0]) and not palavra_bate(cab, [ws[0]]) and cab not in vocabulary.vocab()["marcas"] and ws[0] not in (itens_do_tipo or ())
                and not logo_depois(ws[0])):
            return False  # o produto é de outro tipo, que o item nem cita
        return any(palavra_bate(cab, [w]) for w in ws[:4])
    for w in ws[:3]:
        if palavra_bate(cab, [w]):
            return True
        if eh_tipo(w):
            return logo_depois(w)
    return False

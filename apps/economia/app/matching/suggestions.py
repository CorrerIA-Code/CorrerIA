"""As sugestões ao digitar um item."""
import os
import re

from helpers import text
from matching import vocabulary
from stores import direct as stores_direct

# Sugestões ao digitar o nome de um item: os nomes genéricos (sem marca e sem tamanho) que abrem os nomes de produto vistos
# nas lojas. "arroz" → arroz branco, arroz integral, arroz parboilizado…, do mais comum para o menos comum. Uma palavra de
# ligação ("sabão em", "arroz tipo") não fecha o nome; a marca e a embalagem cortam.
LIGA_SUG = {"de", "da", "do", "das", "dos", "em", "com", "para", "pra", "sem", "e", "a", "o", "ao", "na", "no", "tipo"}
EMBALAGEM_SUG = {"pacote", "pct", "pc", "un", "und", "unid", "unidade", "unidades", "cx", "caixa", "lata", "garrafa", "pet", "sache",
                 "embalagem", "frasco", "pote", "bandeja", "fardo", "kit", "leve", "pague", "gratis", "promocao", "oferta", "cada",
                 "pack", "display", "economica", "economico", "tamanho", "familia"}
CURTAS_SUG = {"po": "pó", "cha": "chá", "pao": "pão", "mao": "mão", "pe": "pé", "pes": "pés"}  # as formas só guardam palavras de 4 letras ou mais


def _por_primeira():
    """Os nomes do vocabulário pela primeira palavra (refeito quando o vocabulário muda)."""
    v = vocabulary.vocab()
    vocabulary.stats_vocab()
    if v.get("prim_de") is not v["stats"]:
        idx = {}
        for n in v["nomes"]:
            idx.setdefault(n.split(" ", 1)[0], []).append(n)
        v.update(prim_idx=idx, prim_de=v["stats"])
    return v["prim_idx"]


def _por_palavra():
    """Os nomes do vocabulário por cada palavra do meio (de 4 letras ou mais), com a posição dela."""
    v = vocabulary.vocab()
    vocabulary.stats_vocab()
    if v.get("pal_de") is not v["stats"]:
        idx = {}
        for n in v["nomes"]:
            ws = n.split()
            for j in range(1, len(ws)):
                if len(ws[j]) >= 4:
                    idx.setdefault(ws[j], []).append((n, j))
        v.update(pal_idx=idx, pal_de=v["stats"])
    return v["pal_idx"]


def _no_meio(parcial, marcas):
    """A palavra digitada no meio do nome ("vanish" acha "Tira Manchas Vanish Oxi Action"): a sugestão vai do
    começo do nome até ela ("Tira manchas Vanish"); os nomes que começam pela marca ficam de fora."""
    conta, idx = {}, _por_palavra()
    for w in [w for w in idx if w.startswith(parcial)]:
        for n, j in idx[w]:
            ws = n.split()
            if _marca_em(ws, 0, marcas) or any(_marca_em(ws, i, marcas) for i in range(1, j)):
                continue
            t = " ".join(ws[:j + 1])
            conta[t] = conta.get(t, 0) + 1
    return conta


def _marca_em(ws, j, marcas):
    return ws[j] in marcas or " ".join(ws[j:j + 2]) in marcas or " ".join(ws[j:j + 3]) in marcas


# A lista pronta dos itens comuns (e das marcas mais vendidas com o produto delas), para sugerir o que as lojas ainda não mostraram; OFERTAS_ITENS
# troca o arquivo (vazio: sem a lista; testes)
ITENS_ARQ = os.environ.get("OFERTAS_ITENS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "itens_comuns.txt"))
_itens = {"arq": None, "lista": []}


def itens_comuns():
    """[(nome sem acento, nome como aparece, é de marca)] da lista pronta, na ordem do arquivo (do mais comum ao menos)."""
    if _itens["arq"] != ITENS_ARQ:
        lista, marca = [], False
        try:
            with open(ITENS_ARQ, encoding="utf-8") as f:
                for ln in f:
                    ln = ln.strip()
                    if ln.startswith("#"):
                        marca = ln.startswith("# Marcas")
                    elif ln and text.norm(ln):
                        lista.append((text.norm(ln), ln, marca))
        except OSError:
            pass
        _itens.update(arq=ITENS_ARQ, lista=lista)
    return _itens["lista"]


def _palavras_em_ordem(ws, qs):
    """Cada palavra digitada é o começo de uma palavra do nome, na mesma ordem ("arr int" está em "arroz integral")."""
    j = 0
    for q in qs:
        while j < len(ws) and not ws[j].startswith(q):
            j += 1
        if j >= len(ws):
            return False
        j += 1
    return True


def da_lista_pronta(qs):
    """Os itens da lista pronta para o que foi digitado: (os que começam por ele, os que têm as palavras no meio), os de
    marca depois dos outros."""
    qn, comeca, meio = " ".join(qs), [], []
    for n, nome, marca in itens_comuns():
        if n == qn:
            continue
        if n.startswith(qn):
            comeca.append((marca, nome))
        elif _palavras_em_ordem(n.split(), qs):
            meio.append((marca, nome))
    por_marca = lambda l: [x[1] for x in sorted(l, key=lambda x: x[0])]  # noqa: E731 (a ordem do arquivo fica)
    return por_marca(comeca), por_marca(meio)


# "sem" e "zero" querem dizer o mesmo nos nomes ("Leite Zero Lactose" é leite sem lactose)
IGUAIS_SUG = {"sem": "zero", "zero": "sem"}


def _igual_sug(w, q):
    return w == q or IGUAIS_SUG.get(q) == w


def _com_saltos(qs, idx, marcas):
    """Os nomes que têm as palavras digitadas na mesma ordem, com outras no meio ("leite sem lac" acha "Leite UHT Integral
    Zero Lactose"): a sugestão é o que foi digitado com a última palavra completa ("Leite sem lactose")."""
    conta, parcial = {}, qs[-1]
    for n in idx.get(qs[0]) or []:
        ws, j = n.split(), 1
        for w in qs[1:-1]:
            while j < len(ws) and not _igual_sug(ws[j], w):
                j += 1
            j += 1
        while j < len(ws) and not ws[j].startswith(parcial):
            j += 1
        if j >= len(ws) or ws[j] == parcial or _marca_em(ws, j, marcas):
            continue
        t = " ".join([*qs[:-1], ws[j]])
        conta[t] = conta.get(t, 0) + 1
    return conta


def sugestoes_nomes(q, limite=8):
    """Os nomes genéricos que começam pelo que foi digitado, com acento e a primeira letra maiúscula, do mais visto para o
    menos visto: a palavra que está sendo digitada completa ("sab" → Sabonete, Sabão) e o nome ganha uma palavra
    ("sabão" → Sabão em pó, Sabão líquido)."""
    qs = [w for w in text.norm(re.sub(stores_direct.UNIDADE_NOME, " ", str(q or ""))).split() if not w.isdigit()][:4]
    if not qs or len("".join(qs)) < 2:
        return []
    v = vocabulary.vocab()
    idx, marcas, k, parcial = _por_primeira(), v["marcas"], len(qs), qs[-1]
    primeiras = [f for f in idx if f.startswith(parcial)] if k == 1 else ([qs[0]] if qs[0] in idx else [])
    conta = {}
    for f in primeiras:
        for n in idx[f]:
            ws = n.split()
            if len(ws) < k or any(ws[i] != qs[i] for i in range(k - 1)) or not ws[k - 1].startswith(parcial):
                continue
            if ws[k - 1] != parcial and _marca_em(ws, k - 1, marcas):
                continue  # a palavra completa vira uma marca ("ti" → Tio João): marca a pessoa escreve inteira
            if ws[k - 1] != parcial:  # completa a palavra que está sendo digitada
                t = " ".join(ws[:k])
                conta[t] = conta.get(t, 0) + 1
            ext, j = [], k
            while j < len(ws) and j < k + 3:  # e ganha uma palavra (com as de ligação no meio: "sabão em pó")
                w = ws[j]
                if len(w) < 2 or w in EMBALAGEM_SUG or _marca_em(ws, j, marcas):
                    break
                ext.append(w)
                j += 1
                if w not in LIGA_SUG:
                    break
            if ext and ext[-1] not in LIGA_SUG:
                t = " ".join(ws[:k] + ext)
                conta[t] = conta.get(t, 0) + 1
    formas = v.get("formas") or {}
    escrever = lambda t: (lambda s: s[:1].upper() + s[1:])(" ".join(w.capitalize() if w in marcas else formas.get(w) or CURTAS_SUG.get(w) or w for w in t.split()))  # noqa: E731
    vistos = lambda ordem: [escrever(t) for t, c in ordem if c >= 2]  # noqa: E731 (visto uma vez só: pode ser um nome estranho de uma loja)
    comeca = vistos(sorted(conta.items(), key=lambda x: (-x[1], x[0])))
    if k >= 2:  # depois, os que têm outras palavras no meio
        meio = vistos(x for x in sorted(_com_saltos(qs, idx, marcas).items(), key=lambda x: (-x[1], x[0])) if x[0] not in conta)
    elif len(parcial) >= 4:  # uma palavra só: também no meio do nome (a marca, "leite" de Doce de leite)
        meio = vistos(x for x in sorted(_no_meio(parcial, marcas).items(), key=lambda x: (-x[1], x[0])) if x[0] not in conta)
    else:
        meio = []
    # Os vistos nas lojas, depois os da lista pronta (os do começo antes dos do meio)
    pronta_c, pronta_m = da_lista_pronta(qs)
    if k == 1 and len(parcial) < 3:
        pronta_m = []  # duas letras no meio do nome acham qualquer coisa
    out, ja = [], set()
    for x in comeca + pronta_c + meio + pronta_m:
        if text.norm(x) not in ja:
            ja.add(text.norm(x))
            out.append(x)
    return out[:limite]

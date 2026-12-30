"""As sugestões ao digitar um item."""
import contextlib
import os
import re

from helpers import text_economia as text
from matching import vocabulary
from stores import direct as stores_direct

# Sugestões ao digitar o nome de um item: os nomes genéricos (sem marca e sem tamanho) que abrem os nomes de produto vistos nas lojas, do
# mais comum para o menos ("arroz" → arroz branco, arroz integral…). Uma palavra de ligação ("sabão em", "arroz tipo") não fecha o nome; a
# marca e a embalagem cortam.
LINKS_SUG = {"de", "da", "do", "das", "dos", "em", "com", "para", "pra", "sem", "e", "a", "o", "ao", "na", "no", "tipo"}
PACKAGING_SUG = {"pacote", "pct", "pc", "un", "und", "unid", "unidade", "unidades", "cx", "caixa", "lata", "garrafa", "pet", "sache",
                 "embalagem", "frasco", "pote", "bandeja", "fardo", "kit", "leve", "pague", "gratis", "promocao", "oferta", "cada",
                 "pack", "display", "economica", "economico", "tamanho", "familia"}
SHORT_SUGGESTIONS = {"po": "pó", "cha": "chá", "pao": "pão", "mao": "mão", "pe": "pé", "pes": "pés"}  # as formas só guardam palavras de 4 letras ou mais


def _by_first():
    """Os nomes do vocabulário pela primeira palavra (refeito quando o vocabulário muda)."""
    v = vocabulary.vocab()
    vocabulary.stats_vocab()
    if v.get("prim_de") is not v["stats"]:
        idx = {}
        for n in v["nomes"]:
            idx.setdefault(n.split(" ", 1)[0], []).append(n)
        v.update(prim_idx=idx, prim_de=v["stats"])
    return v["prim_idx"]


def _by_word():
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


def _in_middle(partial, brands):
    """A palavra digitada no meio do nome ("vanish" acha "Tira Manchas Vanish Oxi Action"): a sugestão vai do
    começo do nome até ela ("Tira manchas Vanish"); os nomes que começam pela marca ficam de fora."""
    account, idx = {}, _by_word()
    for w in [w for w in idx if w.startswith(partial)]:
        for n, j in idx[w]:
            ws = n.split()
            if _brand_in(ws, 0, brands) or any(_brand_in(ws, i, brands) for i in range(1, j)):
                continue
            t = " ".join(ws[:j + 1])
            account[t] = account.get(t, 0) + 1
    return account


def _brand_in(ws, j, brands):
    return ws[j] in brands or " ".join(ws[j:j + 2]) in brands or " ".join(ws[j:j + 3]) in brands


# A lista pronta dos itens comuns (e das marcas mais vendidas com o produto delas), para sugerir o que as lojas ainda não mostraram; OFERTAS_ITENS
# troca o arquivo (vazio: sem a lista; testes)
ITEMS_FILE = os.environ.get("OFERTAS_ITENS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "common_items.txt"))
_items = {"arq": None, "lista": []}


def common_items():
    """[(nome sem acento, nome como aparece, é de marca)] da lista pronta, na ordem do arquivo (do mais comum ao menos)."""
    if _items["arq"] != ITEMS_FILE:
        item_list, brand = [], False
        with contextlib.suppress(OSError):
            with open(ITEMS_FILE, encoding="utf-8") as f:
                for ln in f:
                    ln = ln.strip()
                    if ln.startswith("#"):
                        brand = ln.startswith("# Marcas")
                    elif ln and text.norm(ln):
                        item_list.append((text.norm(ln), ln, brand))
        _items.update(arq=ITEMS_FILE, lista=item_list)
    return _items["lista"]


def _words_in_order(ws, qs):
    """Cada palavra digitada é o começo de uma palavra do nome, na mesma ordem ("arr int" está em "arroz integral")."""
    j = 0
    for q in qs:
        while j < len(ws) and not ws[j].startswith(q):
            j += 1
        if j >= len(ws):
            return False
        j += 1
    return True


def from_ready_list(qs):
    """Os itens da lista pronta para o que foi digitado: (os que começam por ele, os que têm as palavras no meio), os de
    marca depois dos outros."""
    qn, starts, middle = " ".join(qs), [], []
    for n, name, brand in common_items():
        if n == qn:
            continue
        if n.startswith(qn):
            starts.append((brand, name))
        elif _words_in_order(n.split(), qs):
            middle.append((brand, name))
    by_brand = lambda l: [x[1] for x in sorted(l, key=lambda x: x[0])]  # noqa: E731 (a ordem do arquivo fica)
    return by_brand(starts), by_brand(middle)


# "sem" e "zero" querem dizer o mesmo nos nomes ("Leite Zero Lactose" é leite sem lactose)
EQUAL_SUG = {"sem": "zero", "zero": "sem"}


def _same_sug(w, q):
    return w == q or EQUAL_SUG.get(q) == w


def _with_skips(qs, idx, brands):
    """Os nomes que têm as palavras digitadas na mesma ordem, com outras no meio ("leite sem lac" acha "Leite UHT Integral
    Zero Lactose"): a sugestão é o que foi digitado com a última palavra completa ("Leite sem lactose")."""
    account, partial = {}, qs[-1]
    for n in idx.get(qs[0]) or []:
        ws, j = n.split(), 1
        for w in qs[1:-1]:
            while j < len(ws) and not _same_sug(ws[j], w):
                j += 1
            j += 1
        while j < len(ws) and not ws[j].startswith(partial):
            j += 1
        if j >= len(ws) or ws[j] == partial or _brand_in(ws, j, brands):
            continue
        t = " ".join([*qs[:-1], ws[j]])
        account[t] = account.get(t, 0) + 1
    return account


def name_suggestions(q, limit=8):
    """Os nomes genéricos que começam pelo que foi digitado, com acento e a primeira letra maiúscula, do mais visto para o
    menos visto: a palavra que está sendo digitada completa ("sab" → Sabonete, Sabão) e o nome ganha uma palavra
    ("sabão" → Sabão em pó, Sabão líquido)."""
    qs = [w for w in text.norm(re.sub(stores_direct.UNIT_NAME, " ", str(q or ""))).split() if not w.isdigit()][:4]
    if not qs or len("".join(qs)) < 2:
        return []
    v = vocabulary.vocab()
    idx, brands, k, partial = _by_first(), v["marcas"], len(qs), qs[-1]
    first = [f for f in idx if f.startswith(partial)] if k == 1 else ([qs[0]] if qs[0] in idx else [])
    account = {}
    for f in first:
        for n in idx[f]:
            ws = n.split()
            if len(ws) < k or any(ws[i] != qs[i] for i in range(k - 1)) or not ws[k - 1].startswith(partial):
                continue
            if ws[k - 1] != partial and _brand_in(ws, k - 1, brands):
                continue  # a palavra completa vira uma marca ("ti" → Tio João): marca a pessoa escreve inteira
            if ws[k - 1] != partial:  # completa a palavra que está sendo digitada
                t = " ".join(ws[:k])
                account[t] = account.get(t, 0) + 1
            ext, j = [], k
            while j < len(ws) and j < k + 3:  # e ganha uma palavra (com as de ligação no meio: "sabão em pó")
                w = ws[j]
                if len(w) < 2 or w in PACKAGING_SUG or _brand_in(ws, j, brands):
                    break
                ext.append(w)
                j += 1
                if w not in LINKS_SUG:
                    break
            if ext and ext[-1] not in LINKS_SUG:
                t = " ".join(ws[:k] + ext)
                account[t] = account.get(t, 0) + 1
    shapes = v.get("formas") or {}
    write_out = lambda t: (lambda s: s[:1].upper() + s[1:])(" ".join(w.capitalize() if w in brands else shapes.get(w) or SHORT_SUGGESTIONS.get(w) or w for w in t.split()))  # noqa: E731
    seen_items = lambda order: [write_out(t) for t, c in order if c >= 2]  # noqa: E731 (visto uma vez só: pode ser um nome estranho de uma loja)
    starts = seen_items(sorted(account.items(), key=lambda x: (-x[1], x[0])))
    if k >= 2:  # depois, os que têm outras palavras no meio
        middle = seen_items(x for x in sorted(_with_skips(qs, idx, brands).items(), key=lambda x: (-x[1], x[0])) if x[0] not in account)
    elif len(partial) >= 4:  # uma palavra só: também no meio do nome (a marca, "leite" de Doce de leite)
        middle = seen_items(x for x in sorted(_in_middle(partial, brands).items(), key=lambda x: (-x[1], x[0])) if x[0] not in account)
    else:
        middle = []
    # Os vistos nas lojas, depois os da lista pronta (os do começo antes dos do meio)
    ready_c, ready_m = from_ready_list(qs)
    if k == 1 and len(partial) < 3:
        ready_m = []  # duas letras no meio do nome acham qualquer coisa
    out, already = [], set()
    for x in starts + ready_c + middle + ready_m:
        if text.norm(x) not in already:
            already.add(text.norm(x))
            out.append(x)
    return out[:limit]

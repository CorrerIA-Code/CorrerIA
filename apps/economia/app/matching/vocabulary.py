"""As palavras que as lojas usam, e a correção do que a pessoa escreveu."""
import os
import re
import threading

from data import files as data_files
from helpers import dates, money, text_economia as text
from integrations import mercado_livre
import settings
from stores import direct as stores_direct

DOSE = re.compile(r"(\d+)\s*(mg|mcg|ui)\b", re.I)  # "500 mg" e "500mg" são a mesma dose (e 500 mg não é 1000 mg)


def search_words(t):
    return [w for w in text.norm(re.sub(stores_direct.UNIT_NAME, " ", DOSE.sub(r"\1\2", str(t)))).split() if w not in stores_direct.EMPTY_SEARCHES and not w.isdigit()]


def alternatives(item):
    """"Coxinha da asa ou asinha": cada lado é um item e vale o que achar (o mais em conta ganha na comparação)."""
    parts = [x.strip(" ,;") for x in re.split(r"\s+ou\s+", str(item or ""), flags=re.I)]
    parts = [x for x in parts if search_words(x)]
    return parts if len(parts) > 1 else [str(item or "")]


# O casamento do item com o produto, pelo padrão de nome do varejo: tipo + marca + variante + tamanho ("Álcool Araras Bactericida Eucalipto
# 1L"). O tipo (a primeira palavra) e a marca do item precisam estar no nome; cada outra palavra vale se estiver no nome ou nas categorias,
# ou se o nome tiver uma palavra que, nos produtos que as lojas já mostraram, anda junto com ela ("perfumado" anda com "lavanda",
# "eucalipto"…). O vocabulário é aprendido sozinho; o produto achado com certeza guarda o EAN, que acha o mesmo produto em outra loja mesmo
# com outro nome.
VOCAB = os.path.join(settings.DATA, "vocabulario.json")
MATCHED = os.path.join(settings.DATA, "casados.json")
MAX_VOCAB_NAMES = 80000
_vocab = {"nomes": None}
_vocab_lock = threading.Lock()


def vocab():
    if _vocab["nomes"] is None:
        d = data_files.read_json(VOCAB, {}) or {}
        _vocab.update(nomes=list(dict.fromkeys(d.get("nomes") or [])), marcas=set(d.get("marcas") or []), mudou=False, assoc={}, stats=None,
                      formas=dict(d.get("formas") or {}) if isinstance(d.get("formas"), dict) else {})
        _vocab["set"] = set(_vocab["nomes"])
    return _vocab


def learn_names(names, brands=()):
    """Guarda nomes de produto que as lojas mostraram (sem o tamanho) e as marcas."""
    v = vocab()
    with _vocab_lock:
        new_ones = False
        for n in names:
            for w in re.findall(r"[^\W\d_]{4,}", str(n or "").lower()):  # "álcool": a correção mostra com acento
                k = text.norm(w)
                if k != w and v["formas"].get(k) != w and len(v["formas"]) < 30000:
                    v["formas"][k] = w
                    v["mudou"] = True
            t = " ".join(w for w in text.norm(re.sub(stores_direct.UNIT_NAME, " ", str(n or ""))).split() if not w.isdigit())
            if len(t.split()) >= 2 and t not in v["set"]:
                v["set"].add(t)
                v["nomes"].append(t)
                v["mudou"] = new_ones = True
        for m in brands:  # "omo" e também as de mais palavras ("tio joao"), que as sugestões ao digitar deixam de fora
            m = " ".join(text.norm(m).split())
            if len(m) >= 2 and len(m.split()) <= 3 and m not in v["marcas"]:
                v["marcas"].add(m)
                v["mudou"] = True
        if len(v["nomes"]) > MAX_VOCAB_NAMES:
            cutoff = len(v["nomes"]) - MAX_VOCAB_NAMES
            for x in v["nomes"][:cutoff]:
                v["set"].discard(x)
            v["nomes"] = v["nomes"][cutoff:]
        if new_ones:  # as contas e as associações de antes não têm os nomes novos (o KeyError do associadas)
            v.update(stats=None, assoc={})


def write_vocab():
    v = vocab()
    with _vocab_lock:
        if v["mudou"]:
            data_files.write_json(VOCAB, {"nomes": v["nomes"], "marcas": sorted(v["marcas"]), "formas": v.get("formas") or {}, "em": dates.now()})
            v.update(mudou=False, assoc={}, stats=None)  # as associações são refeitas com o vocabulário novo
    mercado_livre.write_ml()


def stats_vocab():
    """Em quantos nomes cada palavra aparece (df) e quantas vezes abre o nome (primeira)."""
    v = vocab()
    if v["stats"] is None:
        df, first = {}, {}
        for n in v["nomes"]:
            ws = n.split()
            first[ws[0]] = first.get(ws[0], 0) + 1
            for t in set(ws):
                df[t] = df.get(t, 0) + 1
        v["stats"] = (df, first)
    return v["stats"]


def _erasers1(w):
    return {w[:i] + w[i + 1:] for i in range(len(w))}


def _distance(a, b, limit=2):
    """Damerau-Levenshtein (troca de vizinhas conta 1), parando quando passa do limite."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    ant2, ant = None, list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cur[j] = min(ant[j] + 1, cur[j - 1] + 1, ant[j - 1] + (a[i - 1] != b[j - 1]))
            if ant2 is not None and i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                cur[j] = min(cur[j], ant2[j - 2] + 1)
        if min(cur) > limit:
            return limit + 1
        ant2, ant = ant, cur
    return ant[-1]


def fix_word(w):
    """A palavra do vocabulário que a pessoa quis escrever ("lompeza" → "limpeza"), ou None. Só para palavra de 4 letras
    ou mais que nenhum produto visto usa. Pelo jeito do SymSpell: as palavras que, tirando uma letra, ficam iguais."""
    v = vocab()
    if len(v["nomes"]) < 150 or len(w) < 4 or not w.isalpha() or w in v["marcas"]:
        return None
    df, _ = stats_vocab()
    if df.get(w):
        return None
    if v.get("corr_de") is not v["stats"]:  # índice refeito quando o vocabulário muda
        idx = {}
        for x, n in df.items():
            if n >= 2 and len(x) >= 3 and x.isalpha():
                for d in _erasers1(x) | {x}:
                    idx.setdefault(d, set()).add(x)
        v.update(corr_idx=idx, corr_de=v["stats"])
    idx = v["corr_idx"]
    cands = set()
    for d in _erasers1(w) | {w}:
        cands |= idx.get(d, set())
    limit = 1 if len(w) <= 5 else 2
    best = None
    for x in cands:
        dist = _distance(w, x, limit)
        if dist <= limit and (best is None or (dist, -df[x]) < (best[0], -df[best[1]])):
            best = (dist, x)
    return best[1] if best else None


def fix_text(t):
    """O item com as palavras corrigidas, escrito como a pessoa escreveu (maiúscula, acento das lojas), ou None."""
    v = vocab()
    changed = False

    def swap(m):
        nonlocal changed
        orig = m.group(0)
        k = text.norm(orig)
        if k in stores_direct.EMPTY_SEARCHES or k in money.UNITS:
            return orig
        c = fix_word(k)
        if not c:
            return orig
        changed = True
        new_item = v.get("formas", {}).get(c) or c
        return new_item[:1].upper() + new_item[1:] if orig[:1].isupper() else new_item
    out = re.sub(r"[^\W\d_]+", swap, str(t or ""))
    return out if changed and text.norm(out) != text.norm(t) else None


def suggestions_for(names):
    """{item: item corrigido} dos itens sem preço que parecem digitados errado."""
    out = {}
    for n in names[:40]:
        try:
            c = fix_text(n)
        except Exception:  # noqa: BLE001
            c = None
        if c:
            out[n] = c
    return out

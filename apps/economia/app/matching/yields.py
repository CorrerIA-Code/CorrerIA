"""Quanto rende, pelo que o nome do produto diz: lavagens, doses, xícaras ou, no que se conta em rolos, metros. Na dúvida, nada."""
import re
from functools import lru_cache

from matching import size

WORDS = {"lavagem": r"lavage(?:m|ns)|lavadas?", "dose": r"doses?", "xícara": r"x[ií]caras?"}
YIELD_SAID = re.compile(r"(?<![\d.,])(\d{1,4})\s*(?:" + "|".join(f"(?P<k{i}>{w})" for i, w in enumerate(WORDS.values())) + r")\b", re.I)
CROCKERY = re.compile(r"\b(?:jogo|conjunto|aparelho|porcelana|vidro|pires|cer[aâ]mica)\b|^\s*(?:x[ií]cara|copo|dosador)", re.I)


@lru_cache(maxsize=8192)
def read_yield(name):
    """(quantos, «lavagem») de «Amaciante Concentrado 500 ml 20 lavagens»; None sem isso no nome. Num pacote com vários, o nome precisa dizer «cada» para se
    saber que o número não é o do pacote inteiro."""
    name = " ".join(str(name or "").split())
    got, said = size.read(name), {(m.lastgroup, int(m[1])) for m in YIELD_SAID.finditer(name)}
    if len(said) == 1 and not CROCKERY.search(name):
        kind, count = next(iter(said))
        packs = got.count if got.count > 1 and got.each and got.each[1] in ("L", "kg") else 1
        if count < 2 or packs > 1 and not size.EACH.search(name):
            return None
        return count * packs, list(WORDS)[int(kind[1:])]
    return (got.total[0], "metro") if not said and got.total and got.total[1] == "m" and got.count > 1 else None


def yield_of(value):
    """Quanto rende o produto de um preço, de um outro tamanho ou de um similar."""
    if not isinstance(value, dict):
        return None
    return tuple(value["rende"]) if value.get("rende") else read_yield(value.get("nome") or value.get("obs") or value.get("embalagem"))


def _with_yield(value, base=""):
    found = yield_of(value)
    return dict(value, rende=list(found)) if found and not (found[1] == "metro" and base == "m") else value


def mark_yields(of):
    """As ofertas com o `rende` ([20, "lavagem"]) em cada preço, outro tamanho e similar que o diz. É uma cópia: o documento guardado não muda."""
    if not isinstance(of, dict) or not isinstance(of.get("lista"), list):
        return of

    def marked(entry):
        if not isinstance(entry, dict):
            return entry
        base = (entry.get("base") or {}).get("unidade") or ""
        return dict(entry, **({"precos": {r: _with_yield(v, base) for r, v in entry["precos"].items()}} if isinstance(entry.get("precos"), dict) else {}),
                    **{k: [_with_yield(t, base) for t in entry[k]] for k in ("tamanhos", "similares") if isinstance(entry.get(k), list)})
    return dict(of, lista=[marked(e) for e in of["lista"]])

"""Em que corredor do mercado fica um item, e a ordem deles em cada loja. A mesma conta do web/helpers/aisles.js, com a mesma tabela (o
tests/test_aisles.py compara as duas)."""
import json
from pathlib import Path

from helpers import text_economia as text
from matching import same_item, store_parts

_TABLE = json.loads(Path(__file__).with_name("aisles.json").read_text(encoding="utf-8"))
AISLE_NAMES = {a["id"]: a["nome"] for a in _TABLE["corredores"]}
_WORDS = {same_item.singular(w): a["id"] for a in _TABLE["corredores"] for w in a["palavras"].split()}
_PHRASES = {" ".join(map(same_item.singular, phrase.split())): where for phrase, where in _TABLE["frases"].items()}
OTHERS = "outros"  # no fim, o que a tabela não conhece
IDS = (*AISLE_NAMES, OTHERS)


def aisle_of(name):
    """O corredor do item; «outros» quando a tabela não conhece."""
    part = store_parts.part_of(name)
    if part:
        return _TABLE["partes"][part]
    padded = f" {' '.join(map(same_item.singular, text.norm(name).split()))} "
    said = next((where for phrase, where in _PHRASES.items() if f" {phrase} " in padded), "")
    return said or next((_WORDS[w] for w in same_item.words(name or "") if w in _WORDS), OTHERS)


def order(cfg, network=""):
    """A ordem dos corredores nesta loja: a dela, a que a casa pôs para todas ou a de sempre. O corredor novo vai antes dos Outros."""
    stores = cfg.get("lojas") if isinstance(cfg.get("lojas"), dict) else {}
    kept = stores.get("corredores") if isinstance(stores.get("corredores"), dict) else {}
    said = [a for a in kept.get(network) or kept.get("") or [] if a in AISLE_NAMES]
    return list(dict.fromkeys([*said, *AISLE_NAMES, OTHERS]))


def in_order(items, name_of, cfg, network=""):
    """Os itens na ordem de quem anda pela loja; no mesmo corredor, a ordem em que vieram."""
    places = order(cfg, network)
    return sorted(items, key=lambda x: places.index(aisle_of(name_of(x))))

"""Quanto dura a ração: quanto come cada cachorro da casa, pelo porte ou pelos gramas que a pessoa disse. Vale até a casa ter o ritmo das compras. A irmã da
tela é o web/helpers/dog-food.js: mudou uma, mude a outra (o tests/test_dog_food.py compara as duas)."""
import re
from datetime import datetime, timedelta

from helpers import money, text_economia as text
from shared.live_tables import bundled

DOG_TABLE = "dog-food"
DOG_GRAMS = (10, 3000)
DOG_FOOD = re.compile(r"rac(?:ao|oes)\b", re.A)
NOT_DRY_DOG = re.compile(r"\b(?:gatos?|felin\w*|umidas?|saches?|lata|passaros?|peixes?|aves|coelhos?|hamster|cavalos?|galinhas?|filhotes?)\b", re.A)
BAG = re.compile(r"(\d+(?:[.,]\d+)?) ?(kg|quilos?|g|gramas?)\b", re.A | re.I)
DOGS = {}


def check_dog_food(data):
    sizes = data.get("portes") if isinstance(data, dict) else None
    if not isinstance(sizes, list) or not 2 <= len(sizes) <= 8 or not all(isinstance(data.get(k), (int, float)) and not isinstance(data[k], bool) for k in ("kcal", "densidade")):
        raise ValueError("a ração: os números")
    if not 50 <= data["kcal"] <= 250 or not 2 <= data["densidade"] <= 6:
        raise ValueError("a ração: as kcal")
    last = 0
    for s in sizes:
        if not isinstance(s, dict) or not re.fullmatch(r"[a-z]{2,20}", str(s.get("id"))) or not isinstance(s.get("nome"), str) or not (type(s.get("de")) is int and type(s.get("ate")) is int and last <= s["de"] < s["ate"] <= 120):
            raise ValueError("a ração: um porte")
        last = s["ate"]


def use_dog_food(data):
    DOGS.clear()
    DOGS.update(data)


use_dog_food(bundled(DOG_TABLE))


def size_grams(size):
    """Os gramas de ração por dia de um porte: as kcal do peso do meio dele."""
    row = next((s for s in DOGS["portes"] if s["id"] == size), None)
    return money.half_up(DOGS["kcal"] * ((row["de"] + row["ate"]) / 2) ** 0.75 / DOGS["densidade"]) if row else None


def dogs_of(cfg):
    """Os cachorros da casa de que se sabe o porte ou os gramas: [{"porte"} ou {"gramas"}], no máximo quantos há."""
    profile = cfg.get("perfil") if isinstance(cfg.get("perfil"), dict) else {}
    count = (profile.get("pets") or {}).get("cachorro") if isinstance(profile.get("pets"), dict) else 0
    return [d for d in profile.get("caes") or [] if isinstance(d, dict)][:count if isinstance(count, int) else 0], count or 0


def grams_a_day(cfg):
    """Quantos gramas comem por dia todos juntos; None enquanto falta saber de um."""
    dogs, count = dogs_of(cfg)
    each = [d["gramas"] if isinstance(d.get("gramas"), int) and DOG_GRAMS[0] <= d["gramas"] <= DOG_GRAMS[1] else size_grams(d.get("porte")) for d in dogs]
    return sum(each) if count and len(each) == count and all(each) else None


def is_dog_food(name):
    said = text.norm(name)
    return bool(DOG_FOOD.match(said)) and not NOT_DRY_DOG.search(said)


def bag_days(cfg, name, times=1):
    """Quantos dias dura o saco que o nome do item diz; None sem saber o tamanho ou quanto comem."""
    found, grams = BAG.search(str(name or "")) if is_dog_food(name) else None, grams_a_day(cfg)
    if not found or not grams:
        return None
    kilos = float(found[1].replace(",", ".")) * (1 if found[2].lower()[0] in "kq" else 0.001)
    return max(1, money.half_up(kilos * 1000 * times / grams))


def first_bag_end(cfg, item, last, times):
    """Quando acaba o primeiro saco: o dia da única compra mais o que ele dura; None sem saber."""
    days = bag_days(cfg, item.get("produto"), times)
    return (datetime.strptime(last, "%Y-%m-%d") + timedelta(days=days)).strftime("%Y-%m-%d") if days else None

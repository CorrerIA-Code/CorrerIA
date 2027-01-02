"""O que estraga antes de acabar: quantos dias dura cada tipo, da tabela food-storage ou o que a casa disse por cima. Quem usa na conta do tamanho é a tela
(o web/helpers/keeping.js, a irmã daqui: mudou uma, mude a outra; o tests/test_keeping.py compara as duas)."""
import re

from helpers import dates, text_economia as text
from services.season import compiled_words
from shared.live_tables import bundled

KEEPING_TABLE = "food-storage"
MOST_DAYS = 365
KEEPING = {}


def check_keeping(data):
    rows = data.get("tipos") if isinstance(data, dict) else None
    if not isinstance(rows, list) or not 1 <= len(rows) <= 60:
        raise ValueError("o que estraga: os tipos")
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or not re.fullmatch(r"[a-z]{2,20}", str(row.get("id"))) or row["id"] in ids or not isinstance(row.get("nome"), str) or not 2 <= len(row["nome"]) <= 40:
            raise ValueError("o que estraga: um tipo")
        if row.get("dias") is not None and not (type(row["dias"]) is int and 1 <= row["dias"] <= MOST_DAYS):
            raise ValueError(f"o que estraga: os dias de {row['id']}")
        ids.add(row["id"])
        compiled_words(row.get("palavras"))
    compiled_words(data.get("outro"))
    compiled_words(data.get("nunca"))


def use_keeping(data):
    KEEPING.clear()
    KEEPING.update(data, regras=[(row["id"], compiled_words(row["palavras"])) for row in data["tipos"]], outra=compiled_words(data["outro"]))


use_keeping(bundled(KEEPING_TABLE))


def kind_of(name):
    """O id do tipo do item; "" no que não estraga ou que a tabela não conhece."""
    said = text.norm(name)
    if any(KEEPING["outra"].match(said, at.start()) for at in re.finditer(r"\b[a-z]", said)):
        return ""
    return next((key for key, rule in KEEPING["regras"] if rule.match(said)), "")


def own_days(cfg):
    """{tipo: dias} que a casa mudou."""
    kept = (cfg.get("cotidiano") or {}).get("dura") if isinstance(cfg.get("cotidiano"), dict) else None
    return {k: v for k, v in kept.items() if type(v) is int and 1 <= v <= MOST_DAYS} if isinstance(kept, dict) else {}


def keeps_for(cfg, item):
    """Quantos dias um item dura antes de estragar; None no que não estraga, no que vai para o congelador e no que a tabela não conhece."""
    if isinstance(item, dict) and item.get("congela") is True:
        return None
    key = kind_of(item.get("produto") if isinstance(item, dict) else item)
    return own_days(cfg).get(key) or next((row.get("dias") for row in KEEPING["tipos"] if row["id"] == key), None)


def kinds_now(cfg):
    """[{id, nome, dias}] com o que a casa mudou por cima."""
    own = own_days(cfg)
    return [{"id": row["id"], "nome": row["nome"], "dias": own.get(row["id"]) or row.get("dias")} for row in KEEPING["tipos"]]


def note_spoiled(item, size, count):
    """«Estragou»: na próxima, a sugestão é de um pacote menor do que este. size: a medida de um, (quantidade, unidade), ou None."""
    item["estragou"] = {"em": dates.today_br(), **({"q": round(size[0] * count, 4), "un": size[1]} if size else {})}


def keeping_fields(item, cfg):
    """O que a ferramenta da lista diz: quanto dura e se já estragou."""
    days, spoiled = keeps_for(cfg, item), item.get("estragou") if isinstance(item, dict) else None
    return [*([f"dura uns {days} dias em casa"] if days else []), *(["estragou da última vez: vale um pacote menor"] if spoiled else [])]

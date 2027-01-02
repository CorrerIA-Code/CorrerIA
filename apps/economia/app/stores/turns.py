"""A vez de cada loja: quantos itens uma busca procura nas páginas dela, para não pesar no site, e o que fica para a busca seguinte."""
import os

from data import files as data_files
from helpers import dates, text_economia as text
from search import silent_stores
import settings
from shared import safe_files

# {jeito de procurar: {endereço da loja: {nome do item: quando foi procurado nela}}}; "" é a loja toda. O que não coube numa busca vai na frente na seguinte
TURNS = os.path.join(settings.DATA, "vezes.json")


def longest_waiting(rows, last):
    """Na ordem de quem espera há mais tempo; quem nunca teve a vez vai na frente, na ordem em que veio. last(row): quando foi a última vez."""
    return sorted(rows, key=lambda row: last(row) or "")


def next_ones(way, names, most):
    """Os que vão agora numa pergunta em que só cabem most, na ordem da lista: quem espera há mais tempo. Depois de perguntar, o took_turn."""
    asked = ((data_files.read_json(TURNS, {}) or {}).get(way) or {}).get("") or {}
    now = set(longest_waiting(names, lambda n: asked.get(text.norm(n)))[:most])
    return [n for n in names if n in now]


def took_turn(way, names, in_list):
    """Os que já foram voltam para o fim da fila; sai dela o que não está mais na lista (in_list)."""
    with safe_files.lock(TURNS):
        turns, wanted = data_files.read_json(TURNS, {}) or {}, {text.norm(n) for n in in_list}
        asked = {**((turns.get(way) or {}).get("") or {}), **dict.fromkeys(map(text.norm, names), dates.now())}
        data_files.write_json(TURNS, {**turns, way: {"": {k: v for k, v in asked.items() if k in wanted}}})


class Round:
    """As lojas de um jeito de procurar (as páginas de produto, a busca do site) numa busca: até per_store itens em cada loja e, somando todas, até total."""

    def __init__(self, way, per_store, total):
        self.way, self.per_store, self.left = way, per_store, total
        self.turns = (data_files.read_json(TURNS, {}) or {}).get(way) or {}
        self.asked = {}

    def stores(self, rows):
        """rows: [(endereço, dados)]. A que espera há mais tempo primeiro."""
        return longest_waiting(rows, lambda row: (self.turns.get(row[0]) or {}).get(""))

    def items(self, origin, store, names):
        """Os itens desta loja agora, na ordem da lista. Os outros ficam para a próxima busca, com o preço de antes."""
        asked = self.turns.get(origin) or {}
        now = set(longest_waiting(names, lambda n: asked.get(text.norm(n)))[:max(0, min(self.per_store, self.left))])
        if not now:
            silent_stores.leave_for_next(store)
            return []
        self.left -= len(now)
        self.done(origin, [])  # também a que não responder: ela não fica na frente das outras na próxima
        for n in names:
            if n not in now:
                silent_stores.leave_for_next(store, n)
        return [n for n in names if n in now]

    def done(self, origin, names):
        """Os itens que a loja respondeu (ou que ela não tem): voltam para o fim da fila."""
        self.asked.setdefault(origin, []).extend(names)

    def save(self, keep, names):
        """Guarda a vez. Sai a loja que não está mais em keep e o item que não está mais na lista (names)."""
        if not self.asked:
            return
        at, wanted = dates.now(), {text.norm(n) for n in names} | {""}
        with safe_files.lock(TURNS):
            turns = data_files.read_json(TURNS, {}) or {}
            mine = {o: rows for o, rows in (turns.get(self.way) or {}).items() if o in keep}
            for origin, asked in self.asked.items():
                mine[origin] = {**(mine.get(origin) or {}), "": at, **{text.norm(n): at for n in asked}}
            data_files.write_json(TURNS, {**turns, self.way: {o: {k: v for k, v in rows.items() if k in wanted} for o, rows in mine.items()}})


def notice():
    """[a frase do que ficou para a próxima busca], ou nada."""
    whole = {store for item, store in silent_stores.LATER if not item}
    items = {item for item, store in silent_stores.LATER if item}
    if not whole and not items:
        return []
    stores = {store for item, store in silent_stores.LATER if item}
    count = lambda n, one, many: f"{n} {one if n == 1 else many}"  # noqa: E731
    parts = [f"{count(len(items), 'item', 'itens')} em {count(len(stores), 'loja', 'lojas')}"] if items else []
    if whole:
        parts.append(count(len(whole), "loja inteira", "lojas inteiras"))
    return [f"Não coube tudo nesta busca: {' e '.join(parts)} {'ficou' if parts == ['1 loja inteira'] else 'ficaram'} para a próxima. Os preços de antes continuam."]

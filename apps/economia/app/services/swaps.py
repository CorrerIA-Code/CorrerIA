"""Onde dá para economizar: as trocas por um similar que deixam a lista mais barata, com as regras do Similares (a mesma seção da loja, a mesma medida, mais
barato por quilo ou litro). Só troca o que a pessoa marcar: a troca é a escolha do similar, que se desfaz."""
import time

from data import config
from helpers import money, text_economia as text
from matching import item_name, store_parts, yields
from services import allergy_rules, cheapest, food_rules, shopping_account, tastes
import state

LEAST, FITS = 0.5, (0.8, 1.3)  # a partir de quantos reais vale dizer; quanto o pacote do similar pode ter a menos ou a mais do que se vai comprar
MOST_REFUSED, ASKED_FOR = 30, 3600


def ask_similars(names):
    """O pedido da tela: a próxima busca destes itens traz os similares também, sem ligar o Similares de cada um."""
    now = time.time()
    state.SIMILARS_ASKED.update({text.norm(n): now for n in names})
    for stale in [k for k, at in state.SIMILARS_ASKED.items() if now - at > ASKED_FOR]:
        del state.SIMILARS_ASKED[stale]


def refused_swaps(item):
    found = item.get("trocas_nao") if isinstance(item, dict) else None
    return [n for n in found or [] if isinstance(n, str)]


def refuse_swap(item, name):
    item["trocas_nao"] = [*(n for n in refused_swaps(item) if text.norm(n) != text.norm(name)), name][-MOST_REFUSED:]


def _restricted(name):
    return {w for w in text.norm(name).split() if w in item_name.RESTRICTIONS}


def _serves(item, name, people):
    """O similar serve para a casa: não perde o «sem lactose» do item, nem traz o que alguém não pode comer."""
    def harm(said):
        notice = allergy_rules.notifies(said, None, people) if people else None
        return bool(notice) and notice["tipo"] in ("tem", "tracos")
    return _restricted(item) <= _restricted(name) and (not harm(name) or harm(item))


def _swap_of(book, item, taken, people):
    """A melhor troca de um item: a que mais baixa o que se paga por ele agora; None sem uma."""
    name, now = taken["produto"], taken["rows"][0]
    base, refused = book.base(name), {text.norm(n) for n in refused_swaps(item)}
    if not base:
        return None
    need, rendered, best = base[0] * taken["n"], yields.yield_of((book.entry(name).get("precos") or {}).get(now["rede"])), None
    for s in book.similar_of(name):
        network, said, size = s.get("rede"), str(s.get("nome") or ""), money.qty_ok(s.get("quantidade"))
        if network not in book.info or not book.is_tracking(network) or s.get("site_novo") or s.get("unidade") != base[1] or not size or text.norm(said) in refused:
            continue
        if not FITS[0] * need <= size <= FITS[1] * need or store_parts.not_bought(book.cfg, network, name) or not _serves(name, said, people):
            continue
        price = book.price_here(name, network, {"preco": s.get("preco")}, own=False, tiered=False, there=said)
        each = yields.yield_of(s)
        if not price or price["total"] / size >= now["total"] / need * 0.98:
            continue
        if each and rendered and each[1] == rendered[1] and price["total"] / each[0] >= now["total"] / (rendered[0] * taken["n"]):
            continue  # mais barato por litro e mais caro por lavagem
        less = round(now["total"] - price["total"], 2)
        if less >= LEAST and (not best or less > best["menos"]):
            best = {"item": name, "por": said, "rede": network, "loja": book.info[network]["nome"], "preco": price["total"], "quantidade": size, "menos": less, "agora": now["total"]}
    return best


def _is_gone(book, name, loved):
    """O que nunca se troca: o que a casa ama, o remédio e, na farmácia, o que não dá para saber que não é um."""
    part = store_parts.part_of(name)
    return part == "remedio" or not part and book.department(name) == "farmacias" or bool(tastes.loved_of(name, loved))


def best_swaps(cfg, of):
    """{"trocas": [{item, por, rede, loja, preco, quantidade, menos, agora}], "faltam": [os itens de que ninguém procurou similares]}, da que mais economiza à
    que menos. Ficam de fora o que a casa ama, os remédios e o que já tem uma escolha."""
    book, people = cheapest.Prices(cfg, of), food_rules.people(cfg)
    loved, items = tastes.home_tastes(cfg).get("amados") or [], {text.norm(config.name_of_item(i)): i for i in cfg.get("lista") or []}
    found, missing = [], []
    for taken in shopping_account.takes(book, True):
        name = taken["produto"]
        if taken["escolha"] or not taken["rows"] or _is_gone(book, name, loved):
            continue
        if not book.similar_of(name):
            missing.append(name)
            continue
        swap = _swap_of(book, items.get(text.norm(name)), taken, people)
        found += [swap] if swap else []
    return {"trocas": sorted(found, key=lambda s: (-s["menos"], s["item"])), "faltam": missing}


def swap_choice(swap):
    """A escolha que a troca grava no item, como o Escolher esse de um similar."""
    return {"rede": swap["rede"], "q": swap["quantidade"], "obs": swap["por"], "sim": True}


def swap_txt(s):
    return f'{s["item"]} por {s["por"]}, no {s["loja"]}: {money.br_price(s["preco"])}, {money.br_price(s["menos"])} a menos'

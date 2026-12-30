"""A ordem e os escondidos dos cartões de uma tela, como a casa deixou: a mesma conta do card-order.js, para o PDF e as ferramentas saírem iguais à tela."""


def chart_cards(ids, all_items):
    """Os ids guardados que existem, sem repetir (um desconhecido sai)."""
    return list(dict.fromkeys(x for x in ids if isinstance(x, str) and x in all_items)) if isinstance(ids, list) else []


def charts_order(saved, all_items):
    """A ordem guardada primeiro; um cartão que ela não tem (um novo) vai para o fim."""
    stays = chart_cards(saved, all_items)
    return stays + [x for x in all_items if x not in stays]


def visible_cards(settings, all_items, screen="graficos"):
    """Os cartões de uma tela na ordem da casa (<screen>_ordem), sem os escondidos (<screen>_ocultos); um novo entra ligado."""
    settings = settings if isinstance(settings, dict) else {}
    hidden = set(chart_cards(settings.get(f"{screen}_ocultos"), all_items))
    return [x for x in charts_order(settings.get(f"{screen}_ordem"), all_items) if x not in hidden]


def order_to_store(ids, all_items):
    """O que se guarda: só os que existem. A ordem de sempre fica vazia: assim um cartão novo vai para o lugar dele, não para o fim."""
    order = chart_cards(ids, all_items)
    return [] if charts_order(order, all_items) == list(all_items) else order


def in_saved_order(ids, saved):
    """Os cartões na ordem guardada; um que ela não tem entra no lugar de sempre, não no fim."""
    position = {x: i for i, x in enumerate(saved or ())}
    out = sorted((x for x in ids if x in position), key=position.get)
    for i, x in enumerate(ids):
        if x not in position:
            out.insert(min(i, len(out)), x)
    return out

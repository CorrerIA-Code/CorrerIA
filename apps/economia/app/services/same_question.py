"""«Já há Leite integral 1 L. É o mesmo?»: o item novo que se parece com um que já está na lista. Nunca junta sozinho: a pessoa responde É o mesmo ou São
dois. A tela faz igual no web/screens/same-question.js.

Quem põe o item e está ali para responder (a janela Novo item, a foto, a IA) pergunta antes. O que entra sem ninguém para responder (a lista do Home Assistant,
outro módulo) entra como outro item e leva o campo `parecido_com`, o nome do que já estava, até a pessoa responder."""
from data import config
from helpers import text_economia as text
from matching import same_item
from services import item_record, restock, shopping_list


def already_there(cfg, name):
    """O item da lista que pode ser este nome, ou None. O de nome igual não é pergunta: já é ele."""
    key = text.norm(name)
    like = same_item.resembling(name, [n for n in shopping_list.list_names(cfg) if text.norm(n) != key])
    return next((i for i in cfg.get("lista") or [] if config.name_of_item(i) == like), None) if like else None


def mark(cfg, item):
    like = already_there(cfg, config.name_of_item(item))
    if like is not None:
        item["parecido_com"] = config.name_of_item(like)
    return item


def waiting(cfg, item):
    """O nome do item da lista com que este ainda espera a resposta; "" sem pergunta. O que saiu da lista leva a pergunta junto."""
    asked = text.norm(item.get("parecido_com") or "") if isinstance(item, dict) else ""
    return next((n for n in shopping_list.list_names(cfg) if asked and text.norm(n) == asked), "")


def same(cfg, item, kept):
    """É o mesmo: o item novo sai, e o que já estava fica com as listas e as compras dele, e volta a faltar."""
    lists = list(item.get("listas") or []) if isinstance(item, dict) else []
    kept["compras"] = sorted({*(kept.get("compras") or []), *(item.get("compras") or [])})
    item_record.merge_taken(kept, item)
    cfg["lista"] = [i for i in cfg["lista"] if i is not item]
    return back_to_list(cfg, kept, lists)


def back_to_list(cfg, kept, lists):
    if lists:
        kept["listas"] = list(dict.fromkeys([*(kept.get("listas") or []), *lists]))
    for ready in cfg.get("listas") or []:
        if isinstance(ready, dict) and ready.get("id") in lists:
            shopping_list._missing_again(ready, text.norm(config.name_of_item(kept)))
    return kept


def is_to_buy(cfg, item, target):
    """O item já está na lista dita, ou na lista toda sem ela, esperando a compra."""
    return text.norm(config.name_of_item(item)) in restock._names_in_list(cfg, target)

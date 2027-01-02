"""A Reposição e o item da lista que ela é: o A cada que segue o ritmo da casa e o que entra na lista sozinho no dia."""
from datetime import datetime

from data import config
from helpers import dates, text_economia as text
from integrations import purchases
from services import days_away, item_record, restock
import settings
import state

MIN_PURCHASES = 3
LAST_PURCHASES = 6


def item_of(cfg, entry):
    """O item da lista ou do histórico que é esta reposição: o ligado a ela, o de nome igual ou, sem eles, o parecido com mais compras. None sem nenhum."""
    known = [x for x in [*(cfg.get("lista") or []), *(cfg.get("historico") or [])] if isinstance(x, dict) and config.name_of_item(x)]
    linked, own = text.norm(entry.get("item")), text.norm(entry["nome"])
    for key in (linked, own):
        found = next((x for x in known if key and text.norm(config.name_of_item(x)) == key), None)
        if found:
            return found
    similar = [x for x in known if purchases._restock_from_name(cfg, [entry], config.name_of_item(x))]
    return max(similar, key=lambda x: len(x.get("compras") or []), default=None)


def measured(item):
    """De quantos em quantos dias o item acaba de verdade: o valor do meio dos últimos intervalos, cada um dividido pelo que a compra levou. None com menos
    de MIN_PURCHASES compras. Uma compra fora do comum não puxa a conta."""
    days = sorted({c for c in (item or {}).get("compras") or [] if dates.data_ok(c)})[-LAST_PURCHASES:]
    if len(days) < MIN_PURCHASES:
        return None
    at = [datetime.strptime(d, "%Y-%m-%d") for d in days]
    each = sorted((at[k] - at[k - 1]).days / item_record.taken(item, days[k - 1]) for k in range(1, len(at)))
    middle = len(each) // 2
    value = each[middle] if len(each) % 2 else (each[middle - 1] + each[middle]) / 2
    return min(365, max(1, item_record.half_up(value)))


def settle(cfg, entry):
    """Com o No ritmo da casa marcado, o A cada vira o tempo de verdade. Devolve se mudou."""
    days = measured(item_of(cfg, entry)) if entry.get("ritmo") is True else None
    if not days or (entry["cada"], entry["unidade"], entry.get("medido")) == (days, "dia", True):
        return False
    entry.update(cada=days, unidade="dia", medido=True)
    return True


def enters_alone(cfg, entry):
    return entry.get("entra") is True or restock.restock_enabled(cfg, "entra")


def put_due(cfg, today=None):
    """Põe na lista o que venceu e a casa marcou para entrar sozinho, uma vez por vencimento: quem tira da lista não o vê voltar no minuto seguinte. O comprado
    de uma lista pronta volta a faltar. Devolve os nomes."""
    today, entered = today or dates.today_br(), []
    if days_away.away_now(cfg, today):
        return entered
    for entry in restock.restock_items(cfg):
        due = restock.restock_next(entry)
        if due > today or entry.get("entrou") == due or not enters_alone(cfg, entry):
            continue
        entry["entrou"] = due
        item = next((i for i in cfg.get("lista") or [] if isinstance(i, dict) and item_of(cfg, entry) is i), None)
        if item is None:
            target = config.default_list(cfg) if restock.enabled_lists(cfg) else None
            item = item_record.new_item(cfg, entry["nome"], origem="auto", **({"listas": [target["id"]]} if target else {}))
        elif text.norm(config.name_of_item(item)) in restock.left_to_buy(cfg):
            continue
        for ready in cfg.get("listas") or []:
            if isinstance(ready, dict) and text.norm(config.name_of_item(item)) in restock._bought_from(ready):
                ready["comprados"] = [x for x in ready["comprados"] if text.norm(x) != text.norm(config.name_of_item(item))]
        item["origem"] = "auto"
        entered.append(config.name_of_item(item))
    return entered


def due_on_the_spot():
    """A volta do relógio do módulo."""
    with state.cfg_lock:
        cfg = config.load_config()
        before = [r.get("entrou") for r in restock.restock_items(cfg)]
        entered = put_due(cfg)
        if entered or before != [r.get("entrou") for r in restock.restock_items(cfg)]:
            config.write_config(cfg, by="a Reposição")
    if entered:
        settings.log(f"Reposição: {len(entered)} na lista")

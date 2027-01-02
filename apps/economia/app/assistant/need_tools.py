"""A ferramenta do Preciso hoje."""
from assistant import common, schema
from data import config
from services import need_today, shopping_list
from shared.text_sizes import NAME

KIND_NAMES = {"farmacias": "farmácia", "mercados": "mercado", "petshops": "pet shop"}


def _tool_need_today(a, cfg, of):
    """O que é para agora: a loja mais perto que tem, e não a mais barata."""
    product = common._arg_text(a, "produto")[:NAME]
    try:
        product = config.name_of_item(cfg["lista"][shopping_list._index_in_list(cfg, product)])
    except (common.AmbiguousError, schema.ToolError, KeyError):
        pass  # fora da lista, ou mais de um com esse nome: vale o nome como veio
    found = need_today.stores(cfg, of, product, a.get("categoria") if a.get("categoria") in KIND_NAMES else "")
    if not found:
        return f"Nenhuma loja da rua que a casa acompanha tem {product} nem vende esse tipo de coisa. Veja as lojas em economia_lojas."
    lines = [f"{product}, para hoje, da loja mais perto para a mais longe (as fechadas agora, no fim):", *need_today.rows_txt(found)]
    if len(found) > need_today.NEAR:
        lines.append(f"E mais {len(found) - need_today.NEAR}, na tela.")
    unsure = all(not s["horario"] for s in found)
    return "\n".join([*lines, "Ninguém sabe o horário destas lojas: diga para ligar antes." if unsure else "Diga para ligar antes de sair: o estoque e o horário podem ter mudado."])

"""As ferramentas das contas de casa: qual da prateleira sai mais em conta e as trocas que deixam a lista mais barata."""
from assistant import common, schema
from data import config
from helpers import money
from services import shelf_price, shopping_list, swaps


def _tool_which_cheaper(a, cfg, of):
    """O Qual sai mais em conta? da tela, com os números que a pessoa disse."""
    asked = [o for o in a.get("opcoes") or [] if isinstance(o, dict)]
    if not 2 <= len(asked) <= shelf_price.MOST:
        raise schema.ToolError("opcoes: dois ou três produtos, cada um com o preco e o tamanho.")
    options = []
    for o in asked:
        size, price = shelf_price.read_shelf_size(o.get("tamanho")), money.number(o.get("preco"))
        if not size or not price:
            raise schema.ToolError("Cada opção leva o preco, em reais, e o tamanho com a medida, como «800 g», «1,2 kg» ou «12 un».")
        options.append({"preco": price, "tamanho": size, **{k: o[k] for k in ("leve", "pague", "segunda_com") if isinstance(o.get(k), (int, float)) and not isinstance(o[k], bool)}})
    found = shelf_price.compare_shelf(options)
    if not found:
        raise schema.ToolError("Peso, volume e unidades não se comparam entre si: mande todos na mesma medida.")
    return shelf_price.shelf_txt(found)


def _tool_swaps(a, cfg, of):
    """O Onde dá para economizar da tela."""
    found = swaps.best_swaps(cfg, of)
    rows = [f"- {swaps.swap_txt(s)}." for s in found["trocas"]]
    if rows:
        total = sum(s["menos"] for s in found["trocas"])
        rows = [f"Trocas por um similar da mesma seção da loja, a que mais economiza primeiro; todas juntas, até {money.br_price(total)} a menos:", *rows, "Marca é gosto: troque só as que a pessoa aceitar, com economia_trocar."]
    else:
        rows = ["Nenhuma troca por um similar deixa a lista mais barata agora."]
    if found["faltam"]:
        rows.append(f"Ninguém procurou similares de: {', '.join(found['faltam'][:20])}. Na tela, o botão Onde dá para economizar, no Roteiro, procura.")
    return "\n".join(rows)


def _tool_swap(a, cfg, of):
    """Troca um item pelo similar que a pessoa aceitou ou, com recusar, tira a troca das próximas."""
    i = shopping_list._index_in_list(cfg, common._arg_text(a, "produto"))
    item = cfg["lista"][i]
    if not isinstance(item, dict):
        item = cfg["lista"][i] = {"produto": config.name_of_item(item), "compras": []}
    name, swap = item["produto"], next((s for s in swaps.best_swaps(cfg, of)["trocas"] if s["item"] == config.name_of_item(item)), None)
    if not swap:
        raise schema.ToolError(f"Não há troca para {name} agora. Veja as que há em economia_trocas.")
    if a.get("recusar") is True:
        swaps.refuse_swap(item, swap["por"])
        return f'{swap["por"]} não volta a ser oferecido no lugar de {name}.', common._redoes("trocar", {"produto": name, "recusar": True}, name)
    item["escolha"] = swaps.swap_choice(swap)
    return f"Trocado: {swaps.swap_txt(swap)}. Para voltar, economia_escolher_loja com automatico true.", common._redoes("trocar", {"produto": name}, name)

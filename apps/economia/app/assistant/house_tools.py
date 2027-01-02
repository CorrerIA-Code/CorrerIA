"""As ferramentas das contas de casa: qual da prateleira sai mais em conta."""
from assistant import schema
from helpers import money
from services import shelf_price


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

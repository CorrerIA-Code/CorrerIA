"""As ferramentas das contas de casa: qual da prateleira sai mais em conta, as trocas que deixam a lista mais barata, a fruta da época, o que estraga e a ração."""
from assistant import common, schema
from data import config
from helpers import dates, money, text_economia as text
from matching import size
from services import dog_food, generics, item_record, keeping, season, shelf_price, shopping_list, swaps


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


def _tool_in_season(a, cfg, of):
    """O que está na época no estado da casa, neste mês ou no pedido."""
    uf, month = generics.home_state_code(cfg), a.get("mes") or int(dates.today_br()[5:7])
    if isinstance(month, bool) or not isinstance(month, int) or not 1 <= month <= 12:
        raise schema.ToolError("mes: de 1 a 12.")
    names = season.in_season(uf, f"{month:02d}") if uf else []
    if not names:
        return "Falta o CEP da casa: a época muda de um estado para outro." if not uf else f"O EconomIA não tem a época das frutas e verduras de {uf}."
    return f"Na época em {uf}, no mês {month}: {', '.join(names)}. Não diz quanto custa em cada loja."


def care_fields(a, cfg, of, item):
    """(os campos, o que dizer) do estragou e do congela do mudar_item, como os botões da tela."""
    fields, said, name = {}, [], config.name_of_item(item)
    if a.get("estragou") is not None:
        if a["estragou"] is True:
            base, bought = size.name_size(name), sorted(d for d in item.get("compras") or [] if dates.data_ok(d))
            found = (next((i for i in of.get("lista") or [] if isinstance(i, dict) and text.norm(i.get("produto")) == text.norm(name)), None) or {}).get("base") or {}
            keeping.note_spoiled(item, money.measurement(found.get("quantidade"), found.get("unidade")) or base, item_record.taken(item, bought[-1]) if bought else 1)
            fields["estragou"] = item["estragou"]
            said.append("estragou: na próxima, a sugestão é de um pacote menor")
        else:
            fields["estragou"] = None
            said.append("sem a marca de que estragou")
    if a.get("congela") is not None:
        fields["congela"] = True if a["congela"] is True else None
        said.append("vai para o congelador: vale o estoque da casa" if fields["congela"] else "não vai para o congelador")
    return fields, said


def change_keep_days(value, cfg):
    """O Quanto dura o que estraga: {tipo ou nome: dias}; 0 volta ao da tabela."""
    rows, own = {text.norm(k): row["id"] for row in keeping.KEEPING["tipos"] for k in (row["id"], row["nome"])}, keeping.own_days(cfg)
    said = []
    for name, days in value.items() if isinstance(value, dict) else []:
        key = rows.get(text.norm(name))
        if not key or type(days) is not int or not 0 <= days <= keeping.MOST_DAYS:
            raise schema.ToolError(f"quanto_dura: os dias, de 1 a {keeping.MOST_DAYS} (0 volta ao de início), de um destes: {', '.join(row['nome'] for row in keeping.KEEPING['tipos'])}.")
        own.pop(key, None)
        if days:
            own[key] = days
        said.append(f"{name}: {days} dias" if days else f"{name}: o de início")
    if not said:
        raise schema.ToolError("quanto_dura: {tipo: dias}.")
    cfg["cotidiano"] = {**(cfg.get("cotidiano") if isinstance(cfg.get("cotidiano"), dict) else {}), "dura": own}
    return "quanto dura: " + ", ".join(said)


def change_dogs(value, cfg):
    """O porte ou os gramas por dia de cada cachorro, na ordem."""
    sizes, dogs = {text.norm(k): s["id"] for s in dog_food.DOGS["portes"] for k in (s["id"], s["nome"])}, []
    for said in value if isinstance(value, list) else [value]:
        if text.norm(said) in sizes:
            dogs.append({"porte": sizes[text.norm(said)]})
        elif str(said).strip().isdigit() and dog_food.DOG_GRAMS[0] <= int(said) <= dog_food.DOG_GRAMS[1]:
            dogs.append({"gramas": int(said)})
        else:
            raise schema.ToolError(f"racao_dos_cachorros: para cada cachorro, o porte ({', '.join(s['nome'].lower() for s in dog_food.DOGS['portes'])}) ou os gramas de ração por dia.")
    profile = cfg["perfil"] = dict(cfg.get("perfil") if isinstance(cfg.get("perfil"), dict) else {})
    pets = profile["pets"] = dict(profile.get("pets") if isinstance(profile.get("pets"), dict) else {})
    pets["cachorro"] = max(len(dogs), pets.get("cachorro") or 0)
    profile["caes"] = dogs
    grams = dog_food.grams_a_day(cfg)
    return "ração: " + (f"uns {grams} g por dia" if grams else "falta dizer o porte de algum cachorro")

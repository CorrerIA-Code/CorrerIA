"""Ferramentas: a Minha lista e a compra."""
import re
import secrets

from integrations import cmed
from assistant import common
from data import config, export
from helpers import dates, money, text_economia as text
from integrations import inventory, purchases
from services import allergy, at_home, cheapest, generics, list_sync, offers, popular_pharmacy, price_history, restock, shopping_list, spending, tastes
from stores import site_age
from assistant import schema
from shared.text_sizes import NAME

LISTS_OFF = "As listas prontas estão desligadas no EconomIA (Mais › Configurações › Opções › Listas prontas)."


def _tool_list(a, cfg, of):
    items, generated = export.list_data(cfg, of)
    raws = {text.norm(config.name_of_item(i)): i for i in cfg.get("lista") or [] if config.name_of_item(i)}
    book, free_of_charge = cheapest.Prices(cfg, of), popular_pharmacy.home_free_stuff(cfg)
    home = at_home.at_home([i["produto"] for i in items], cfg)["itens"]
    allerg = allergy.allergies(allergy._allerg_items(cfg.get("lista") or []), cfg)["itens"]
    pace = price_history.home_write_offs(cfg)
    medicines = generics.generics(allergy._allerg_items(cfg.get("lista") or []), cfg, of)["itens"]
    missing = restock.left_to_buy(cfg)
    if not items:
        return "A lista de compras está vazia."
    searched = dates.day_of(generated)
    rows = [f"Lista de compras ({len(items)} itens)." + (f" Preços da última busca, de {dates.br_date(searched)}." if searched else "")]
    # Com as listas prontas ligadas, em qual lista está cada item (sempre há uma lista padrão)
    ready = {x["id"]: str(x["nome"]) for x in cfg.get("listas") or [] if isinstance(x, dict) and x.get("id") and x.get("nome")} \
        if (cfg.get("opcoes") or {}).get("listas") is True else None
    if ready is not None:
        pad = config.default_list(cfg)
        names_p = [f"{n} (padrão)" if pad and lid == pad["id"] else n for lid, n in ready.items()]
        rows.append("Listas prontas: " + (", ".join(names_p) + "." if names_p else "nenhuma. Crie uma com economia_nova_lista."))
    for i in items:
        parts = []
        if ready is not None:
            uncooked = raws.get(text.norm(i["produto"]))
            at = [ready[x] for x in (uncooked.get("listas") or []) if x in ready] if isinstance(uncooked, dict) else []
            parts.append("em " + " e ".join(at) if at else "sem lista")
        if i["mais_barato"]:
            # Os outros sem o mais barato e sem os à parte, e o tamanho de sempre com o preço por quilo, litro ou unidade. O primeiro preço é sempre o de
            # uma unidade: o CorrerIA de antes lê esta linha (o quadro, a planilha) e não sabe de quantas é; o total vai numa parte à parte
            mb, size, n = i["mais_barato"], book.base(i["produto"]), i["quantidade"]
            each_one = money.unit_price(mb, n)
            other_items = ", ".join(f'{p["loja"]} {money.br_price(money.unit_price(p, n))}{money.similar_txt(p)}{dates.watched_txt(p, " ")}'
                                    for p in [p for p in i["precos"] if p is not mb and not p.get("a_parte")][:2])
            parts.append(f'mais barato no {mb["loja"]}, {money.br_price(each_one)}{dates.watched_txt(mb)}' + (f" ({other_items})" if other_items else "")
                          + (f", {offers.size_txt(size)}" if size else "") + (f" ({offers.by_measure_txt(each_one, size)})" if offers.by_measure_txt(each_one, size) else ""))
            if n > 1:
                parts.append(f"esse é o preço de cada uma, e as {n} unidades dão {money.br_price(mb['total'])}")
            if mb.get("parecido"):
                parts.append("é um parecido: nenhuma loja tem o produto certo")
        elif not site_age.new_sites_txt(i):
            parts.append(tastes.no_price_txt(i))
        if site_age.new_sites_txt(i):
            parts.append(site_age.new_sites_txt(i))
        if free_of_charge.get(text.norm(i["produto"])):
            parts.append(popular_pharmacy.free_txt(free_of_charge[text.norm(i["produto"])]))
        b = pace.get(text.norm(i["produto"]))
        if b and (b["agora"] or b["esperar"]):
            parts.append("o preço está na baixa" if b["agora"] else "dá para esperar a próxima baixa")
        if medicines.get(i["produto"]):
            parts.append(cmed.sentence(medicines[i["produto"]], money.br_price))
        if home.get(i["produto"]):
            parts.append(at_home.at_home_txt(home[i["produto"]]))
        if allerg.get(i["produto"]):
            parts.append(allerg[i["produto"]]["txt"].rstrip("."))
        if i["compras"]:
            n = len(i["compras"])
            parts.append(("comprado 1 vez" if n == 1 else f"comprado {n} vezes") + f', a última em {dates.br_date(i["compras"][-1])}'
                          + (f', a cada {i["compra_a_cada_dias"]} dias' if i["compra_a_cada_dias"] else ""))
        if text.norm(i["produto"]) not in missing:
            parts.append("já comprado")
        rows.append(f'- {i["quantidade"]} × {i["produto"]}: ' if i["quantidade"] > 1 else f'- {i["produto"]}: ')
        rows[-1] += "; ".join(parts) + common._due_date(raws.get(text.norm(i["produto"])))
    return "\n".join(rows)


def _tool_put(a, cfg, of):
    prod = common._arg_text(a, "produto")
    k = text.norm(prod)
    item_list = cfg.setdefault("lista", [])
    target = shopping_list._ready_list(a, cfg)
    already = next((i for i in item_list if text.norm(config.name_of_item(i)) == k), None)
    if already is not None:
        # O comprado nesta rodada volta a faltar, como no Pôr na lista da tela (put_in_sel)
        if target and isinstance(already, dict) and (target["id"] not in (already.get("listas") or []) or k in restock._bought_from(target)):
            already["listas"] = [x for x in already.get("listas") or [] if x != target["id"]] + [target["id"]]
            shopping_list._missing_again(target, k)
            return f'Pus {already["produto"]} na lista {target["nome"]}.', {"tipo": "lista", "produto": already["produto"], "lista": target["id"]}
        return f"{config.name_of_item(already)} já está na lista" + (f' {target["nome"]}' if target else "") + ".", None
    hist = cfg.get("historico") or []
    h = next((x for x in hist if isinstance(x, dict) and text.norm(x.get("produto")) == k), None)
    item = {"produto": h["produto"] if h else prod, "compras": sorted(c for c in (h.get("compras") or []) if dates.data_ok(c)) if h else []}
    if h and h.get("ean"):
        item["ean"] = h["ean"]
    if h and h.get("foto"):
        item["foto"] = h["foto"]
    if h and h.get("similares") is True:
        item["similares"] = True
    if h and h.get("setor"):
        item["setor"] = h["setor"]
    if target:
        item["listas"] = [target["id"]]
    cfg["historico"] = [x for x in hist if x is not h]
    item_list.append(item)
    n = len(item["compras"])
    return (f'Pus {item["produto"]} na lista' + (f' {target["nome"]}' if target else "") + (f", de volta do histórico com {n} compra(s)" if h and n else "")
            + ". O preço vem na próxima busca do EconomIA." + at_home._home_notice(item["produto"], cfg) + allergy._allergy_notice(item, cfg)), {"tipo": "novo", "produto": item["produto"], "item": item}


def _tool_remove(a, cfg, of):
    i = shopping_list._index_in_list(cfg, common._arg_text(a, "produto"))
    item = cfg["lista"].pop(i)
    if not isinstance(item, dict):
        item = {"produto": config.name_of_item(item), "compras": []}
    today = dates.today_br()
    shopping_list.goes_to_history(cfg, item, today)
    return f'Tirei {item["produto"]} da lista. Ficou no histórico, com as compras.', {"tipo": "saiu", "produto": item["produto"], "data": today}


def _tool_i_bought(a, cfg, of, cons=None, notify=None):
    """cons: os consumíveis do InventarIA, lidos antes; avisar: a lista onde vai o aviso ao InventarIA, mandado depois. O usar_ferramenta
    passa os dois, para não falar com o InventarIA (até 6 s) segurando a cfg_lock; sem eles, tudo é feito aqui. outros: a compra de
    vários itens (o Comprar agora da tela) e o total dela."""
    if a.get("desfazer") is True:
        return _tool_undo_purchase(a, cfg, cons, notify)
    other_items = [" ".join(x.split()) for x in a["outros"] if isinstance(x, str) and x.strip()] if isinstance(a.get("outros"), list) else []
    total = a.get("total_pago")
    if not other_items:
        if total is not None:
            raise schema.ToolError("total_pago é da compra de vários itens (outros). De um item só, preco_pago (o total dele) ou preco_cada (o de uma unidade).")
        return _bought_one(a, cfg, cons, notify)
    for k in ("preco_pago", "preco_cada", "quantidade", "dura_dias"):
        if a.get(k) is not None:
            raise schema.ToolError(f"{k} é de um item só. Com outros, o total_pago.")
    if total is not None:
        total = spending._paid_amount(total)
        if not total:
            raise schema.ToolError("total_pago: quanto custou a compra, um número maior que zero.")
    data = spending._purchase_date(a)
    # os itens achados antes de anotar qualquer um: um nome que não está na lista não deixa a compra pela metade
    names = list(dict.fromkeys(config.name_of_item(cfg["lista"][shopping_list._index_in_list(cfg, n)]) for n in [common._arg_text(a, "produto"), *other_items]))
    texts, changes_list = [], []
    for n in names:
        t, mud = _bought_one({"produto": n, "data": data}, cfg, cons, notify)
        texts.append(t)
        if mud:
            changes_list.append(mud)
    if total:
        store = " ".join(str(a.get("loja") or "").split())[:NAME]
        spending.expense_record(data, store, total, "compra")
        texts.append(f"Total da compra: {money.br_price(total)}" + (f" ({store})" if store else "") + ".")
    return "\n".join(texts), changes_list or None


# O que o desfazer do comprei devolve: {nome (norm): {dia, rep, desde, con, dura_ate}}, como o de_la do _bought_there. Só na memória: a tela do
# CorrerIA desfaz segundos depois; sem ele (o app reabriu no meio), só a compra sai
BOUGHT_BEFORE = {}


def _tool_undo_purchase(a, cfg, cons, notify):
    """A compra de hoje marcada por engano: o item volta a faltar, e a Reposição e o consumível do InventarIA, a contar de antes, como o
    Desfazer da tela."""
    if any(a.get(k) is not None for k in ("data", "dura_dias", "preco_pago", "preco_cada", "quantidade", "loja", "outros", "total_pago")):
        raise schema.ToolError("desfazer vai só com o produto, e vale para a compra de hoje.")
    name, today = config.name_of_item(cfg["lista"][shopping_list._index_in_list(cfg, common._arg_text(a, "produto"))]), dates.today_br()
    _, rep, con = list_sync._reopened_there(cfg, {"de_la": BOUGHT_BEFORE}, text.norm(name), today)
    if not shopping_list.reopen_item(cfg, name, today) and not rep:
        return f"{name} não tem compra de hoje.", None
    if con and notify is not None:
        notify.append(("desfazer", *con))
    elif con:
        inventory.inventaria_desfazer(*con)
    return f"Desfeita a compra de {name}: volta a faltar.", {"tipo": "reabriu", "produto": name, "data": today, **({"repor": dict(rep)} if rep else {})}


def _inv_learned(rs):
    """O fim da frase da compra: o InventarIA já sabe ou a compra vai depois."""
    return next((f" {r['aviso']}" for r in rs if r.get("aviso")), " O InventarIA já sabe." if any(r.get("ok") for r in rs) else "")


def _bought_one(a, cfg, cons, notify):
    i = shopping_list._index_in_list(cfg, common._arg_text(a, "produto"))
    today, data = dates.today_br(), spending._purchase_date(a)
    total, price, n = spending._bought_price(a, cfg["lista"][i])
    store = " ".join(str(a.get("loja") or "").split())[:NAME]
    each = purchases._days_in_each(a.get("dura_dias")) if a.get("dura_dias") is not None else None
    if a.get("dura_dias") is not None and not each:  # antes de anotar o preço: a compra recusada não deixa nada
        raise schema.ToolError("dura_dias vale de 1 a 3650.")
    if total:  # o preço vale também para uma compra já anotada (a nota chegou depois). O gasto antes, como no store_paid
        spending.expense_record(data, store, total, "item", config.name_of_item(cfg["lista"][i]))
        spending.note_paid(config.name_of_item(cfg["lista"][i]), data, price, store)
    item_list = cfg["lista"]
    if not isinstance(item_list[i], dict):
        item_list[i] = {"produto": config.name_of_item(item_list[i]), "compras": []}
    item = item_list[i]
    purchase_list = item.setdefault("compras", [])
    did_pay = ""
    if total:
        weight = bool(n) and n != int(n)
        did_pay = f" Pago: {money.br_price(total)}"
        if price != total:  # as contas à vista: quem disse o preço de um e ele entrou como o total vê e corrige
            did_pay += (f" por {spending._qty_txt(n)}{' kg' if weight else ''}" if n else "") + f", {money.br_price(price)} {'o quilo' if weight else 'cada'}"
        did_pay += (f" ({store})" if store else "") + "."
    did_mark = data == today and shopping_list.mark_bought(cfg, item["produto"])
    if data in purchase_list:
        return (f'A compra de {item["produto"]} em {dates.br_date(data)} já estava anotada.' + did_pay,
                {"tipo": "compra", "produto": item["produto"], "data": data} if did_mark else None)
    purchase_list.append(data)
    purchase_list.sort()
    back = {"dia": today}  # O que o desfazer devolve
    # Como o Comprei hoje da tela: a Reposição do item (o igual ou o parecido) recomeça da compra, com a duração dita (dura_dias), e o consumível do
    # InventarIA volta a contar de hoje
    extra = ""
    reps = restock.restock_items(cfg)
    con = None
    if restock.restock_enabled(cfg, "inventario") and data == today:
        if cons is None:
            cons = inventory.consumiveis_inventaria()["itens"]
        con = (purchases.consumable_of(item["produto"], cons) or {}).get("nome")
    r = purchases._restock_from_name(cfg, reps, item["produto"])
    if not r and each and len(reps) < 200:
        r = {"id": "r" + secrets.token_hex(4), "nome": con or item["produto"], "cada": 1, "unidade": "dia", "desde": data}
        if con:
            r["origem"] = "inventario"
        reps = [*reps, r]
    if r:
        r["id"] = r.get("id") or "r" + secrets.token_hex(4)
        back.update(rep=r["id"], desde=r["desde"])
        r["desde"] = data
        if each:
            r["cada"], r["unidade"] = each[0], restock.RESTOCK_ARG[each[1]]
        cfg["reposicao"] = reps
        extra = f" Na Reposição, {r['nome']} volta em {dates.br_date(restock.restock_next(r))}."
    if con:
        back.update(con=con, dura_ate=next((c.get("dura_ate") or "" for c in cons if c["nome"] == con), ""))
        days = int(a["dura_dias"]) if each else None
        if notify is not None:
            notify.append((con, days))
        else:
            extra += _inv_learned([inventory.inventaria_comprado(con, days)])
    mud = {"tipo": "compra", "produto": item["produto"], "data": data}
    if r:
        mud["repor"] = dict(r)
    if data == today:
        BOUGHT_BEFORE[text.norm(item["produto"])] = back
    return (f'Anotei a compra de {item["produto"]} em {dates.br_date(data)}' + common._due_date(item) + "." + did_pay + extra), mud


def _tool_put_running_low(a, cfg, of, cons=None):
    """O Pôr todos na lista dos cartões Para repor e Acabando no InventarIA, de uma vez: o que está para repor (restock_in_now) e ainda não
    está na lista e os consumíveis que acabaram ou acabam em até 7 dias, na lista dita ou na padrão (o _tool_put de cada um). `cons`: os
    consumíveis lidos fora da cfg_lock; o diário guarda os nomes (`_nomes`, `_repor`), para refazer sem ler o InventarIA de novo."""
    src = text.norm(str(a.get("de") or "tudo"))
    if src not in ("tudo", "reposicao", "inventario"):
        raise schema.ToolError("de vale tudo, reposicao ou inventario.")
    target, today = shopping_list._ready_list(a, cfg), dates.today_br()
    if isinstance(a.get("_nomes"), list):  # refeito pelo diário, na configuração de uma página com a revisão anterior
        names, restock_item = [str(x) for x in a["_nomes"]], {str(x) for x in a.get("_repor") or []}
    else:
        na = restock._names_in_list(cfg, target)
        occasion = sorted((r for r in restock.restock_items(cfg) if restock.restock_in_now(r, today)), key=lambda r: (restock.restock_next(r), text.norm(r["nome"])))
        rep = [r for r in occasion if text.norm(r["nome"]) not in na] if src != "inventario" else []
        skips = na | (restock._turn_names(occasion) if src == "tudo" else set())
        inv = [c for c in restock.running_out_consumables(cfg, cons) if text.norm(c["nome"]) not in skips] if src != "reposicao" else []
        names, restock_item = [], {r["id"] for r in rep if r.get("id")}
        for n in [r["nome"] for r in rep] + [c["nome"] for c in inv]:
            if text.norm(n) not in {text.norm(x) for x in names}:
                names.append(n)
    if not names:
        where = {"reposicao": "para repor", "inventario": "acabando no InventarIA"}.get(src, "para repor nem acabando no InventarIA")
        return f"Nada {where} fora da lista" + (f' {target["nome"]}' if target else "") + ".", None
    for n in names:
        _tool_put(dict({"produto": n}, **({"lista": target["nome"]} if target else {})), cfg, of)
    for r in restock.restock_items(cfg):
        if r.get("id") in restock_item:
            r["desde"] = today
    args = dict({"de": src, "_nomes": names, "_repor": sorted(restock_item)}, **({"lista": target["nome"]} if target else {}))
    return (f'Pus {len(names)} {"item" if len(names) == 1 else "itens"} na lista' + (f' {target["nome"]}' if target else "") + ": " + ", ".join(names)
            + ". O preço vem na próxima busca do EconomIA."), common._redoes("por_acabando", args, f"{len(names)} itens")


def _tool_change(a, cfg, of):
    i = shopping_list._index_in_list(cfg, common._arg_text(a, "produto"))
    item = cfg["lista"][i]
    if not isinstance(item, dict):
        item = cfg["lista"][i] = {"produto": config.name_of_item(item), "compras": []}
    fields, mud = {}, []
    if a.get("quantidade") is not None:
        q = a["quantidade"]
        if isinstance(q, bool) or not isinstance(q, int) or not 1 <= q <= 99:
            raise schema.ToolError("quantidade: de 1 a 99.")
        fields["qtd"] = q
        mud.append(f"{q} {'unidade' if q == 1 else 'unidades'}")
    if a.get("setor") is not None:
        if text.norm(a["setor"]) in ("automatico", "auto"):  # O Automático da tela
            fields["setor"] = None
            mud.append("onde comprar automático")
        else:
            s = common.DEPARTMENT_OF.get(text.norm(a["setor"]))
            if not s:
                raise schema.ToolError("setor: mercado, farmacia, petshop ou automatico.")
            fields["setor"] = s
            mud.append(f"comprar no {common.SECTOR_NAME[s]}" if s != "farmacias" else "comprar na farmácia")
    if a.get("lista"):  # O Mover para a lista do Selecionar
        if not restock.enabled_lists(cfg):
            raise schema.ToolError(LISTS_OFF)
        target = shopping_list._ready_list(a, cfg)
        fields["listas"] = [target["id"]]
        mud.append(f'na lista {target["nome"]}')
    if not fields:
        raise schema.ToolError("Diga o que muda: quantidade, setor ou lista.")
    common._apply_fields(item, fields)
    return f'{item["produto"]}: {", ".join(mud)}.', {"tipo": "campos", "produto": item["produto"], "campos": fields}


def _tool_new_list(a, cfg, of):
    if not restock.enabled_lists(cfg):
        raise schema.ToolError(LISTS_OFF)
    name = " ".join(str(a.get("nome") or "").split())[:NAME]
    if not name:
        raise schema.ToolError("Falta o nome da lista.")
    all_lists = cfg.setdefault("listas", [])
    if any(isinstance(x, dict) and text.norm(x.get("nome")) == text.norm(name) for x in all_lists):
        raise schema.ToolError(f"Já tem uma lista {name}.")
    new_one = {"id": (re.sub(r"\s+", "-", text.norm(name))[:24] or "lista") + "-" + secrets.token_hex(2), "nome": name}
    if not all_lists or a.get("padrao") is True:
        for x in all_lists:
            if isinstance(x, dict):
                x.pop("padrao", None)
        new_one["padrao"] = True
    all_lists.append(new_one)
    config.normalize_default_lists(cfg)
    return f"Lista pronta criada: {name}" + (" (padrão)" if new_one.get("padrao") else "") + ". Para pôr itens nela, economia_por_na_lista com lista.", {"tipo": "nova_lista", "produto": name, "lista_pronta": new_one}


def _tool_choose(a, cfg, of):
    i = shopping_list._index_in_list(cfg, common._arg_text(a, "produto"))
    item = cfg["lista"][i]
    if not isinstance(item, dict):
        item = cfg["lista"][i] = {"produto": config.name_of_item(item), "compras": []}
    if a.get("automatico") is True:
        if not item.get("escolha"):
            return f"{config.name_of_item(item)} já estava no mais barato.", None
        item.pop("escolha", None)
        return f"{config.name_of_item(item)}: volta ao mais barato.", common._redoes("escolher_loja", {"produto": config.name_of_item(item), "automatico": True}, config.name_of_item(item))
    if not a.get("loja") and not a.get("_rede"):
        raise schema.ToolError("Diga a loja, ou automatico true.")
    network, name = (a["_rede"], a["_rede"]) if a.get("_rede") else common._network_by_name(cfg, of, a.get("loja"))
    item["escolha"] = {"rede": network, "q": None, "obs": ""}
    return f"Escolhido: {name} para {config.name_of_item(item)}.", common._redoes("escolher_loja", {"produto": config.name_of_item(item), "_rede": network}, config.name_of_item(item))


def _tool_edit_list(a, cfg, of):
    if not restock.enabled_lists(cfg):
        raise schema.ToolError(LISTS_OFF)
    all_lists = [x for x in cfg.get("listas") or [] if isinstance(x, dict) and x.get("id")]
    target = shopping_list.find_ready_list(all_lists, a.get("lista"))
    if not target:
        raise schema.ToolError("Lista não encontrada. As listas prontas: " + (", ".join(x.get("nome") or "" for x in all_lists) or "nenhuma") + ".")
    args = {"lista": target["id"]}
    if a.get("apagar") is True:
        cfg["listas"] = [x for x in cfg.get("listas") or [] if not (isinstance(x, dict) and x.get("id") == target["id"])]
        for it in cfg.get("lista") or []:
            if isinstance(it, dict) and target["id"] in (it.get("listas") or []):
                it["listas"] = [x for x in it["listas"] if x != target["id"]]
                if not it["listas"]:
                    it.pop("listas")
        label_text = cfg.get("roteiro") if isinstance(cfg.get("roteiro"), dict) else {}
        if isinstance(label_text.get("listas"), list):
            label_text["listas"] = [x for x in label_text["listas"] if x != target["id"]]
        return f"Lista {target.get('nome')} apagada (os itens continuam na lista de compras).", common._redoes("editar_lista", dict(args, apagar=True), target.get("nome") or "lista")
    mud = []
    if a.get("novo_nome") is not None:
        name = " ".join(str(a["novo_nome"]).split())[:NAME]
        if not name:
            raise schema.ToolError("O nome novo ficou vazio.")
        if any(x is not target and text.norm(x.get("nome")) == text.norm(name) for x in all_lists):
            raise schema.ToolError(f"Já tem uma lista {name}.")
        target["nome"] = name
        args["novo_nome"] = name
        mud.append(f"agora se chama {name}")
    if a.get("recomecar") is True:
        target["comprados"] = []
        args["recomecar"] = True
        mud.append("pronta para a próxima compra")
    if not mud:
        raise schema.ToolError("Diga o que muda: novo_nome, recomecar ou apagar.")
    return f"Lista {target.get('nome')}: " + ", ".join(mud) + ".", common._redoes("editar_lista", args, target.get("nome") or "lista")

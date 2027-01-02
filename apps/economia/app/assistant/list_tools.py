"""Ferramentas: a Minha lista e a compra."""
import re
import secrets

from integrations import cmed
from assistant import common, house_tools, own_price_tools, restock_tools
from data import config, export
from helpers import dates, money, text_economia as text
from matching import aisles
from integrations import inventory, purchases
from services import forgotten, allergy, at_home, cheapest, generics, item_fields, item_record, item_wait, keeping, offer_on_list, offers, popular_pharmacy, price_history, purchase_record, restock, running_out, same_question, season, shopping_account, shopping_list, spending, tastes, price_tiers, usual_store
from stores import site_age
from assistant import schema
from shared.text_sizes import NAME

LISTS_OFF = "Não há listas prontas. Crie uma com economia_nova_lista, ou no EconomIA em Agora › Nova lista."
FIRST_LIST = ("compras", "Compras")  # a que recebe o que já estava na lista da casa


def _aisle_store(a, cfg, of):
    """A loja de quem pediu a lista por corredor; sem nenhuma, a ordem de todas."""
    if not str(a.get("loja") or "").strip():
        return ""
    info, _ = export.followed_networks(cfg, of)
    found = common.stores_named(info, info, a["loja"])
    if len(found) != 1:
        raise schema.ToolError(common.which_store(info, found) if found else f'Não achei a loja "{a["loja"]}". Veja os nomes em economia_lojas.')
    return found[0]


def _tool_list(a, cfg, of):
    items, generated = export.list_data(cfg, of)
    raws = {text.norm(config.name_of_item(i)): i for i in cfg.get("lista") or [] if config.name_of_item(i)}
    book, free_of_charge = cheapest.Prices(cfg, of), popular_pharmacy.home_free_stuff(cfg)
    choices = shopping_account.choices_txt(book)
    home = at_home.at_home([i["produto"] for i in items], cfg)["itens"]
    allerg = allergy.allergies(allergy._allerg_items(cfg.get("lista") or []), cfg)["itens"]
    pace = price_history.home_write_offs(cfg)
    medicines = generics.generics(allergy._allerg_items(cfg.get("lista") or []), cfg, of)["itens"]
    searched = dates.day_of(generated)
    rows = ["A lista de compras está vazia."] if not items else [f"Lista de compras ({len(items)} itens)." + (f" Preços da última busca, de {dates.br_date(searched)}." if searched else "")]
    # Com as listas prontas ligadas, em qual lista está cada item (sempre há uma lista padrão)
    ready = {x["id"]: str(x["nome"]) for x in cfg.get("listas") or [] if isinstance(x, dict) and x.get("id") and x.get("nome")} \
        if (cfg.get("opcoes") or {}).get("listas") is True else None
    if ready is not None:
        pad = config.default_list(cfg)
        names_p = [f"{n} (padrão)" if pad and lid == pad["id"] else n for lid, n in ready.items()]
        rows.append("Listas prontas: " + (", ".join(names_p) + "." if names_p else "nenhuma. Crie uma com economia_nova_lista."))
    if not items:
        return "\n".join(rows)
    uf = generics.home_state_code(cfg) if any(season.produce_of(i["produto"]) for i in items) else ""
    by_aisle, aisle = a.get("por_corredor") is True, ""
    if by_aisle:
        items = aisles.in_order(items, lambda i: i["produto"], cfg, _aisle_store(a, cfg, of))
    for i in items:
        parts = []
        if by_aisle and aisles.aisle_of(i["produto"]) != aisle:
            aisle = aisles.aisle_of(i["produto"])
            rows.append(f"{aisles.AISLE_NAMES.get(aisle, 'Outros')}:")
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
            if offers.store_measure(book.entry(i["produto"]).get("base")):
                parts.append(f'a loja vende de outro jeito: o preço é {offers.store_measure(book.entry(i["produto"]).get("base"))}')
            if n > 1:
                parts.append(f"esse é o preço de cada uma, e as {n} unidades dão {money.br_price(mb['total'])}")
            if mb.get("meu"):
                parts.append(f"já {own_price_tools.own_txt(mb)}")
            if mb.get("mais"):
                parts.append(price_tiers.hint_txt(mb["mais"]))
            if mb.get("parecido"):
                parts.append("é um parecido: nenhuma loja tem o produto certo")
        elif not site_age.new_sites_txt(i):
            parts.append(tastes.no_price_txt(i))
            usual = usual_store.usual_of(book.days.get(text.norm(i["produto"])))
            parts += [usual_store.usual_txt(usual).rstrip(".")] if usual else []
        parts += [f'{p["loja"]} {money.br_price(money.unit_price(p, i["quantidade"]))} fora da conta: a casa não compra {p["parte"]} ali' for p in i["precos"] if p.get("parte")][:2]
        if choices.get(text.norm(i["produto"])):
            parts.append(choices[text.norm(i["produto"])])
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
        if same_question.waiting(cfg, raws.get(text.norm(i["produto"]))):
            parts.append(f"pode ser o mesmo que {same_question.waiting(cfg, raws[text.norm(i['produto'])])}: pergunte, e responda com economia_por_na_lista")
        loved = i.get("amado")
        if loved:
            parts.append(f"vocês amam {loved['nome']}" + (f" ({loved['porque']})" if loved.get("porque") else "") + (f", {money.br_price(loved['preco'])} no {loved['loja']}" if loved.get("loja") else ""))
        raw = raws.get(text.norm(i["produto"]))
        parts += [s for s in (season.season_txt(i["produto"], uf),) if s] + keeping.keeping_fields(raw if isinstance(raw, dict) else {"produto": i["produto"]}, cfg)
        parts += item_fields.tell_fields(i, raw if isinstance(raw, dict) else {})
        rows.append(f'- {i["quantidade"]} × {i["produto"]}: ' if i["quantidade"] > 1 else f'- {i["produto"]}: ')
        rows[-1] += "; ".join(parts) + common._due_date(raws.get(text.norm(i["produto"])))
    missing = forgotten.usual_and_missing(cfg)
    return "\n".join([*rows, *([f"Costumam levar e não está na lista: {', '.join(missing)}."] if missing else [])])


def _tool_put_asking(a, cfg, of):
    """O Pôr na lista da IA: com um parecido na lista, nada entra até a pessoa dizer se é o mesmo (e_o_mesmo) ou se são dois (sao_dois)."""
    if str(a.get("oferta_da_loja") or "").strip():
        return _put_offer(a, cfg, of)
    prod = common._arg_text(a, "produto")
    item = next((i for i in cfg.get("lista") or [] if text.norm(config.name_of_item(i)) == text.norm(prod)), None)
    if str(a.get("e_o_mesmo") or "").strip():
        return _put_as_the_same(a, cfg, of, prod, item)
    if a.get("sao_dois") is True:
        if isinstance(item, dict) and item.pop("parecido_com", None):
            return f"{item['produto']} continua na lista como outro item.", {"tipo": "campos", "produto": item["produto"], "campos": {"parecido_com": None}}
        return _tool_put(a, cfg, of, asked=True)
    like = same_question.already_there(cfg, prod) if item is None else None
    if like is not None:
        name = config.name_of_item(like)
        return (f'Nada entrou: já há {name} na lista. Pergunte se {prod} é o mesmo. Se for, chame de novo com e_o_mesmo "{name}"; se são dois, ou se a pessoa '
                "já tinha dito que quer os dois, com sao_dois true."), None
    return _tool_put(a, cfg, of)


def _put_offer(a, cfg, of):
    """A oferta vai para a lista com o preço e a loja dela."""
    offer = offer_on_list.offer_named(cfg, of, common._arg_text(a, "produto"), common._arg_text(a, "oferta_da_loja"))
    if offer is None:
        raise schema.ToolError("Não achei essa oferta nessa loja. Veja as de agora em economia_ofertas.")
    said, done = _tool_put_asking({**{k: v for k, v in a.items() if k != "oferta_da_loja"}, "produto": offer["produto"]}, cfg, of)
    item = next((i for i in cfg.get("lista") or [] if isinstance(i, dict) and text.norm(i.get("produto")) == text.norm(offer["produto"])), None)
    if item is None:  # há um parecido, e a pergunta vem antes
        return said, done
    fields = offer_on_list.offer_item_fields(item, offer)
    item.update(fields)
    done = done if done and done["tipo"] == "novo" else {"tipo": "campos", "produto": item["produto"], "campos": {**((done or {}).get("campos") or {}), **fields}}
    return said.replace(" O preço vem na próxima busca do EconomIA.", "") + f" Com o preço da oferta: {money.br_price(offer_on_list.offer_cost(offer))}.", done


def _put_as_the_same(a, cfg, of, prod, item):
    kept = cfg["lista"][shopping_list._index_in_list(cfg, common._arg_text(a, "e_o_mesmo"))]
    name = config.name_of_item(kept)
    if item is None or item is kept:
        return _tool_put(dict(a, produto=name), cfg, of)
    if not isinstance(kept, dict):
        kept = cfg["lista"][cfg["lista"].index(kept)] = {"produto": name, "compras": []}
    same_question.same(cfg, item, kept)
    return f"{prod} é {name}: ficou um item só.", {"tipo": "saiu", "produto": prod, "data": dates.today_br()}


def _tool_put(a, cfg, of, asked=False):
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
            if item_wait.why_waits(cfg, already):
                item_wait.wants_now(already)
            return f'Pus {already["produto"]} na lista {target["nome"]}.', {"tipo": "lista", "produto": already["produto"], "lista": target["id"]}
        more, said = item_fields.from_tool(a, schema.ToolError)
        if isinstance(already, dict) and (item_wait.why_waits(cfg, already) or more):  # o que já estava em casa, ou esperando, é para comprar agora
            item_wait.wants_now(already)
            common._apply_fields(already, more)
            back = {"falta": already.get("falta"), "pedido": None, "calma": None, "a_partir": None, **more}
            return f'{already["produto"]} é para comprar{": " + ", ".join(said) if said else ""}.', {"tipo": "campos", "produto": already["produto"], "campos": back}
        return f"{config.name_of_item(already)} já está na lista" + (f' {target["nome"]}' if target else "") + ".", None
    more, said = item_fields.from_tool(a, schema.ToolError)
    item = item_fields.note_posted(item_record.new_item(cfg, prod, **({"listas": [target["id"]]} if target else {})), a.get("quem_pediu") or "", "Conversa")
    common._apply_fields(item, more)
    if not asked:
        same_question.mark(cfg, item)
    n = len(item["compras"])
    return (f'Pus {item["produto"]} na lista' + (f' {target["nome"]}' if target else "") + (", " + ", ".join(said) if said else "") + (f", de volta do histórico com {n} compra(s)" if n else "")
            + ". O preço vem na próxima busca do EconomIA." + at_home._home_notice(item["produto"], cfg) + allergy._allergy_notice(item, cfg)), {"tipo": "novo", "produto": item["produto"], "item": item}


def _tool_remove(a, cfg, of):
    i = shopping_list._index_in_list(cfg, common._arg_text(a, "produto"))
    item = cfg["lista"].pop(i)
    if not isinstance(item, dict):
        item = {"produto": config.name_of_item(item), "compras": []}
    today = dates.today_br()
    item_record.goes_to_history(cfg, item, today)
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
        return (_bought_outside if a.get("fora_da_lista") is True else _bought_one)(a, cfg, cons, notify)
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


def _tool_undo_purchase(a, cfg, cons, notify):
    """A compra de hoje marcada por engano: o item volta a faltar, o preço dito junto sai do gasto, e a Reposição e o consumível do InventarIA voltam a
    contar de antes, como o Desfazer da tela."""
    if any(a.get(k) is not None for k in ("data", "dura_dias", "preco_pago", "preco_cada", "quantidade", "loja", "outros", "total_pago")):
        raise schema.ToolError("desfazer vai só com o produto, e vale para a compra de hoje.")
    name, today = config.name_of_item(cfg["lista"][shopping_list._index_in_list(cfg, common._arg_text(a, "produto"))]), dates.today_br()
    done, undone = purchase_record.forget(name), False
    if done:
        undone = purchase_record.undo(cfg, done, purchase_record.done_today())
        purchase_record.undo_paid(done)
    if not shopping_list.reopen_item(cfg, name, today) and not undone:
        return f"{name} não tem compra de hoje.", None
    if done and done.get("con"):
        if notify is not None:
            notify.append(("desfazer", done["con"], done["dura_ate"]))
        else:
            inventory.inventaria_desfazer(done["con"], done["dura_ate"])
    return f"Desfeita a compra de {name}: volta a faltar." + (" O preço saiu do gasto." if done and done.get("pagos") else ""), {"tipo": "reabriu", "produto": name}


def _inv_learned(rs):
    """O fim da frase da compra: o InventarIA já sabe ou a compra vai depois."""
    return next((f" {r['aviso']}" for r in rs if r.get("aviso")), " O InventarIA já sabe." if any(r.get("ok") for r in rs) else "")


def _bought_outside(a, cfg, cons, notify):
    """O que veio sem estar na lista: a compra fica no histórico, com o preço, sem o item passar pela lista."""
    name = common._arg_text(a, "produto")
    if any(text.norm(config.name_of_item(i)) == text.norm(name) for i in cfg.get("lista") or []):
        return _bought_one(a, cfg, cons, notify)
    item_record.new_item(cfg, name)
    said, info = _bought_one({**a, "produto": name}, cfg, cons, notify)
    item_record.goes_to_history(cfg, cfg["lista"].pop(), dates.today_br())
    return said + " Não estava na lista: ficou no histórico.", info


def _bought_one(a, cfg, cons, notify):
    i = shopping_list._index_in_list(cfg, common._arg_text(a, "produto"))
    today, data = dates.today_br(), spending._purchase_date(a)
    total, price, n = spending._bought_price(a, cfg["lista"][i])
    store = " ".join(str(a.get("loja") or "").split())[:NAME]
    each = purchases._days_in_each(a.get("dura_dias")) if a.get("dura_dias") is not None else None
    if a.get("dura_dias") is not None and not each:  # antes de anotar o preço: a compra recusada não deixa nada
        raise schema.ToolError("dura_dias vale de 1 a 3650.")
    weight = bool(n) and n != int(n)
    if cons is None:
        cons = inventory.consumiveis_inventaria()["itens"] if restock.restock_enabled(cfg, "inventario") and data == today else []
    done = purchase_record.buy(cfg, i, data, count=1 if weight else n, every=(each[0], restock.RESTOCK_ARG[each[1]]) if each else None, cons=cons)
    item, did_pay = cfg["lista"][i], ""
    if total:  # o preço vale também para uma compra já anotada: a nota chegou depois
        done["pagos"] = [spending.pay_item(done["produto"], data, store, total, price, n or round(total / price, 3))]
        did_pay = _paid_txt(total, price, n, weight, store) + (" O EconomIA já lança este gasto no GerencIA: não lance de novo." if restock.restock_enabled(cfg, "gasto") else "")
    if data == today:
        purchase_record.remember(done)
    changed = done["nova"] or done["listas"] or done.get("rep")
    mud = {"tipo": "compra", "produto": item["produto"], "data": data} if changed else None
    if not done["nova"]:
        return f'A compra de {item["produto"]} em {dates.br_date(data)} já estava anotada.' + did_pay, mud
    r = next((r for r in cfg.get("reposicao") or [] if done.get("rep") and r.get("id") == done["rep"]), None)
    extra = f" Na Reposição, {r['nome']} volta em {dates.br_date(restock.restock_next(r))}." if r else ""
    if done.get("con"):
        days = int(a["dura_dias"]) if each else None
        if notify is not None:
            notify.append((done["con"], days))
        else:
            extra += _inv_learned([inventory.inventaria_comprado(done["con"], days)])
    return f'Anotei a compra de {item["produto"]} em {dates.br_date(data)}' + common._due_date(item) + "." + did_pay + extra, mud


def _paid_txt(total, price, n, weight, store):
    """As contas à vista: quem disse o preço de um e ele entrou como o total vê e corrige."""
    txt = f" Pago: {money.br_price(total)}"
    if price != total:
        txt += (f" por {spending._qty_txt(n)}{' kg' if weight else ''}" if n else "") + f", {money.br_price(price)} {'o quilo' if weight else 'cada'}"
    return txt + (f" ({store})" if store else "") + "."


def _tool_put_running_low(a, cfg, of, cons=None):
    """O Pôr todos na lista do cartão Para repor: tudo o que está acabando (running_out) e não está na lista dita, ou na padrão. A contagem da Reposição só
    recomeça na compra. `cons`: os consumíveis do InventarIA, lidos fora da cfg_lock."""
    src = text.norm(str(a.get("de") or "tudo"))
    if src not in ("tudo", "reposicao", "inventario"):
        raise schema.ToolError("de vale tudo, reposicao ou inventario.")
    target = shopping_list._ready_list(a, cfg)
    on_list, source = restock._names_in_list(cfg, target), {"reposicao": ("reposicao",), "inventario": ("inventario",)}.get(src, ("reposicao", "inventario", "ritmo"))
    names = [x["nome"] for x in running_out.running_out(cfg, cons) if x["de"] in source and text.norm(x["nome"]) not in on_list]
    if not names:
        where = {"reposicao": "para repor", "inventario": "acabando no InventarIA"}.get(src, "para repor nem acabando no InventarIA")
        return f"Nada {where} fora da lista" + (f' {target["nome"]}' if target else "") + ".", None
    for n in names:
        _tool_put(dict({"produto": n}, **({"lista": target["nome"]} if target else {})), cfg, of)
    return (f'Pus {len(names)} {"item" if len(names) == 1 else "itens"} na lista' + (f' {target["nome"]}' if target else "") + ": " + ", ".join(names)
            + ". O preço vem na próxima busca do EconomIA."), {"tipo": "novo", "produto": f"{len(names)} itens"}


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
                raise schema.ToolError("setor: mercado, farmacia, petshop, feira ou automatico.")
            fields["setor"] = s
            mud.append(f"comprar no {common.SECTOR_NAME[s]}" if s not in ("farmacias", "feira") else f"comprar na {common.SECTOR_NAME[s]}")
    if a.get("lista"):  # O Mover para a lista do Selecionar
        if not restock.enabled_lists(cfg):
            raise schema.ToolError(LISTS_OFF)
        target = shopping_list._ready_list(a, cfg)
        fields["listas"] = [target["id"]]
        mud.append(f'na lista {target["nome"]}')
    extra, said = item_fields.from_tool(a, schema.ToolError)
    own, own_said = own_price_tools.price_fields(a, cfg, of, item)
    care, care_said = house_tools.care_fields(a, cfg, of, item)
    fields.update(extra | own | care)
    mud += said + own_said + care_said
    if a.get("acabou") is True and item_wait.why_waits(cfg, item):
        item_wait.wants_now(item)
        fields.update({"falta": item.get("falta"), "pedido": None, "calma": None, "a_partir": None})
        mud.append("é para comprar agora")
    if a.get("novo_nome") is None and a.get("volta_a_cada") is None and not fields and not mud:
        raise schema.ToolError("Diga o que muda: quantidade, quanto, recado, setor, lista, novo_nome, volta_a_cada, a_partir, sem_pressa ou acabou. Do preço: nao_e, volta_a_contar, faixa, na_prateleira ou nao_tinha.")
    common._apply_fields(item, fields)
    stale = item["produto"]
    if a.get("novo_nome") is not None:
        name = common._arg_text(a, "novo_nome", n=NAME)
        if any(text.norm(config.name_of_item(i)) == text.norm(name) for i in cfg["lista"] if i is not item):
            raise schema.ToolError(f'"{name}" já está na lista. Para ficar com um só, tire o outro.')
        shopping_list.rename_item(cfg, stale, name)
        spending.paid_follows(stale, name)
        mud.append(f"agora é {name}, com as mesmas compras")
    if a.get("volta_a_cada") is not None:
        mud.append(_come_back_every(a, cfg, item["produto"]))
    return f'{stale}: {", ".join(mud)}.', {"tipo": "campos", "produto": item["produto"], "campos": fields}


def _come_back_every(a, cfg, name):
    """A linha Volta a cada do item: a Reposição dele. 0 tira."""
    items = restock.restock_items(cfg)
    entry = purchases._restock_from_name(cfg, items, name)
    if a["volta_a_cada"] == 0 and not isinstance(a["volta_a_cada"], bool):
        cfg["reposicao"] = [r for r in items if r is not entry]
        return "não volta mais sozinho" if entry else "já não voltava"
    every = restock_tools.read_every(a["volta_a_cada"], a.get("unidade"))
    if not entry:
        if len(items) >= purchase_record.MAX_RESTOCK:
            raise schema.ToolError("A Reposição chegou a 200 itens.")
        entry = {"id": "r" + secrets.token_hex(4), "nome": name, "item": name, "desde": dates.today_br(), "ritmo": False}
        items.append(entry)
    entry.update(cada=every[0], unidade=every[1], ritmo=False)
    entry.pop("medido", None)
    cfg["reposicao"] = items
    return f"volta {restock._restock_every(entry)}, a próxima em {dates.br_date(restock.restock_next(entry))}"


def _tool_new_list(a, cfg, of):
    name = " ".join(str(a.get("nome") or "").split())[:NAME]
    if not name:
        raise schema.ToolError("Falta o nome da lista.")
    all_lists = cfg.setdefault("listas", [])
    if any(isinstance(x, dict) and text.norm(x.get("nome")) == text.norm(name) for x in all_lists):
        raise schema.ToolError(f"Já tem uma lista {name}.")
    new_one = {"id": (re.sub(r"\s+", "-", text.norm(name))[:24] or "lista") + "-" + secrets.token_hex(2), "nome": name}
    if not all_lists and cfg.get("lista"):  # o que já está na lista da casa fica numa lista dele, e não na nova
        all_lists.append({"id": FIRST_LIST[0], "nome": FIRST_LIST[1], "comprados": []})
        config.normalize_default_lists(cfg)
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
    network, name = (a["_rede"], a["_rede"]) if a.get("_rede") else common._network_by_name(cfg, of, a.get("loja"), kind=a.get("categoria"))
    item["escolha"] = {"rede": network, "q": None, "obs": ""}
    return f"Escolhido: {common.spoken_store(cfg, of, network, name)} para {config.name_of_item(item)}.", common._redoes("escolher_loja", {"produto": config.name_of_item(item), "_rede": network}, config.name_of_item(item))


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
        config.normalize_default_lists(cfg)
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
        for item in cfg.get("lista") or []:
            if isinstance(item, dict) and target["id"] in (item.get("listas") or []) and item_wait.why_waits(cfg, item) == item_wait.HOME:
                item_wait.wants_now(item)
        args["recomecar"] = True
        mud.append("pronta para a próxima compra")
    if not mud:
        raise schema.ToolError("Diga o que muda: novo_nome, recomecar ou apagar.")
    return f"Lista {target.get('nome')}: " + ", ".join(mud) + ".", common._redoes("editar_lista", args, target.get("nome") or "lista")

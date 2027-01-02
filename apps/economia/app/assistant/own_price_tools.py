"""As ferramentas do que só esta casa sabe do preço: o produto que não é o item, o desconto de um produto só, a faixa da quantidade, o cupom usado e o que a casa não compra numa loja."""
from assistant import common, schema
from data import config
from helpers import dates, money, text_economia as text
from matching import store_parts
from services import cheapest, not_this, own_discount, paid_here, price_tiers, shopping_list
from shared.text_sizes import NAME

MAX_PARTS = 20


def own_txt(row):
    """O que é só da casa num preço: «com o seu cupom»; "" sem nada."""
    return f'com o seu {row["meu"]}' if row.get("meu") else ""


def _pct_txt(deal):
    return f'{deal["pct"]:g}'.replace(".", ",") + "%" if deal.get("pct") else money.br_price(deal["valor"])


def price_fields(a, cfg, of, item):
    """(os campos, o que dizer) do que o mudar_item muda no preço."""
    fields, said, name = {}, [], config.name_of_item(item)
    if a.get("nao_e"):
        network, store = common._network_by_name(cfg, of, a["nao_e"])
        found = cheapest.Prices(cfg, of).entry(name)
        if network not in (found.get("precos") or {}):
            raise schema.ToolError(f"{name} não tem preço no {store}: não há produto para tirar.")
        gone = not_this.refuse(item, network, found["precos"][network], (found.get("links") or {}).get(network))
        fields["recusados"] = item["recusados"]
        said.append(f"{gone or 'o produto'} do {store} não é este: fora da conta, e vale o próximo")
    if a.get("volta_a_contar"):
        k, info = text.norm(a["volta_a_contar"]), cheapest.Prices(cfg, of).info
        kept = not_this.refused_of(item)
        back = [r for r in kept if k and (k in text.norm(r.get("nome") or "") or k == text.norm((info.get(r["rede"]) or {}).get("nome") or ""))]
        if not back:
            raise schema.ToolError("Nenhum produto tirado com esse nome." + (" Os tirados: " + "; ".join(r.get("nome") or "sem nome" for r in kept) + "." if kept else ""))
        fields["recusados"] = [r for r in kept if r not in back] or None
        said.append("; ".join(r.get("nome") or "o produto" for r in back) + ": de volta na conta")
    if a.get("na_prateleira") is not None:
        fields["prateleira"], txt = _shelf(a["na_prateleira"] if isinstance(a["na_prateleira"], dict) else {}, cfg, of, item)
        said.append(txt)
    if a.get("nao_tinha"):
        network, store = common._network_by_name(cfg, of, a["nao_tinha"])
        fields["faltou"] = item["faltou"] = {**(item.get("faltou") or {}), network: dates.today_br()}
        left = next((r for r in cheapest.Prices(cfg, of).ranked(name) if not r.get("a_parte")), None)
        said.append(f"não tinha no {store} hoje; " + (f'passa para o {left["loja"]}, {money.br_price(left["preco"])}' if left else "nenhuma outra loja tem o preço"))
    if a.get("faixa") is not None:
        fields["faixas"], txt = _tier(a["faixa"] if isinstance(a["faixa"], dict) else {}, cfg, of, item)
        said.append(txt)
    return fields, said


def _shelf(t, cfg, of, item):
    network, store = common._network_by_name(cfg, of, t.get("loja"))
    kept = {k: v for k, v in (item.get("prateleira") or {}).items() if k != network}
    if t.get("preco") == 0:
        return kept or None, f"no {store}, vale de novo o preço da busca"
    price = money.number(t.get("preco"))
    if not price:
        raise schema.ToolError("na_prateleira: a loja e o preco, em reais, de cada um (0 tira).")
    return {**kept, network: {"preco": price, "em": dates.today_br()}}, f"no {store}, {money.br_price(price)} na prateleira, por {paid_here.COUNTS_DAYS} dias"


def _tier(t, cfg, of, item):
    network, store = common._network_by_name(cfg, of, t.get("loja"))
    n, price = t.get("unidades"), money.number(t.get("preco"))
    if isinstance(n, bool) or not isinstance(n, int) or not 2 <= n <= price_tiers.MAX_UNITS:
        raise schema.ToolError("faixa: unidades, de 2 a 99, é a partir de quantas o preço muda.")
    kept = [x for x in item.get("faixas") or [] if isinstance(x, dict) and not (x.get("rede") == network and x.get("n") == n)]
    if t.get("preco") == 0:
        return kept or None, f"sem o preço a partir de {n} no {store}"
    if not price:
        raise schema.ToolError("faixa: preco, em reais, é quanto sai cada uma (0 tira).")
    return [*kept, {"rede": network, "n": n, "preco": price, "em": dates.today_br()}], f"no {store}, a partir de {n}, {money.br_price(price)} cada, por {price_tiers.KEPT_DAYS} dias"


def discount_of_item(a, cfg, of):
    """O Tenho desconto neste: o desconto de um item da lista, numa loja ou em todas."""
    i = shopping_list._index_in_list(cfg, common._arg_text(a, "produto"))
    item = cfg["lista"][i]
    if not isinstance(item, dict):
        item = cfg["lista"][i] = {"produto": config.name_of_item(item), "compras": []}
    name = item["produto"]
    if a.get("tirar") is True:
        had = item.pop("desconto", None)
        return (f"{name}: sem desconto.", common._redoes("desconto_loja", {"produto": name, "tirar": True}, name)) if had else (f"{name} não tinha desconto.", None)
    network, store = common._network_by_name(cfg, of, a["loja"], kind=a.get("categoria")) if a.get("loja") else (None, "")
    deal = own_discount.item_discount({"desconto": {k: a[k] for k in ("pct", "valor") if isinstance(a.get(k), (int, float)) and not isinstance(a[k], bool)}}, None)
    if not deal:
        raise schema.ToolError("Diga quanto: pct, o desconto em %, ou valor, os reais a menos em cada unidade.")
    how = text.clipped_text(a.get("como"), NAME) or ""
    item["desconto"] = {**deal, **({"rede": network} if network else {}), **({"como": how} if how else {})}
    return f"{name}: {_pct_txt(deal)} de desconto {f'no {store}' if store else 'em todas as lojas'}" + (f" ({how})" if how else "") + ". Vale no mais barato e no Roteiro; o certo se vê no caixa.", \
        common._redoes("desconto_loja", {"produto": name, **deal, **({"loja": a["loja"]} if network else {}), **({"como": how} if how else {})}, name)


def not_bought_here(a, cfg, network, label):
    """O Aqui eu não compro de uma loja: a lista inteira, que toma o lugar da de antes; vazia, tudo vale nela."""
    said = []
    for s in a["nao_compro"] if isinstance(a["nao_compro"], list) else [a["nao_compro"]]:
        clean = " ".join(str(s or "").split())[:NAME]
        part = next((k for k, v in store_parts.PART_NAMES.items() if text.norm(clean) in (k, text.norm(v))), clean)
        if text.norm(clean) and part not in said:
            said.append(part)
    stores = cfg.setdefault("lojas", {})
    kept = stores["nao_compro"] = dict(stores.get("nao_compro") or {})
    kept.pop(network, None)
    if said:
        kept[network] = said[:MAX_PARTS]
    return (f"{label}: a casa não compra {', '.join(store_parts.PART_NAMES.get(s, s) for s in said)} ali; esses itens passam para a próxima loja." if said else f"{label}: tudo vale ali."), \
        common._redoes("mudar_loja", {"loja": a["loja"], **({"categoria": a["categoria"]} if a.get("categoria") else {}), "nao_compro": said}, label)


def account_txt(coupon):
    """O que o cupom guardado faz na conta dos preços."""
    said = own_discount.read_coupon(coupon)
    if not said:
        return "O que está escrito não vira uma conta: ele fica como lembrete na parada do Roteiro."
    if said["minimo"]:
        return f"Entra na conta quando a compra na loja passa de {money.br_price(said['minimo'])}."
    return "Entra na conta do mais barato" + (": " + ", ".join(said["produtos"]) + "." if said["produtos"] else ", na compra toda.")


def coupon_txt(coupon, others):
    """Os cupons de uma parada do Roteiro: o da compra toda, se ela alcança, e os que só dá para lembrar."""
    rows = []
    if coupon:
        said = f'«{coupon["cupom"]["beneficio"]}»' + (f' (código {coupon["cupom"]["codigo"]})' if coupon["cupom"].get("codigo") else "")
        rows.append(f"Faltam {money.br_price(coupon['falta'])} para usar o cupom {said}." if coupon["falta"] else f"Já com o cupom {said}: {money.br_price(coupon['vale'])} a menos.")
    rows += [f'Há um cupom guardado para lembrar: «{c["beneficio"]}»' + (f' (código {c["codigo"]})' if c.get("codigo") else "") + "." for c in others or []]
    return "".join(" " + r for r in rows)

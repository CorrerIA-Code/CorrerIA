"""O que está à venda e o que foi vendido."""

import json
from ai import conversation
from data import store
from helpers import dates
from helpers import text_inventaria as text
from integrations import gerencia
from services import enabled
from services import sale
import settings
from assistant import values_inventaria as values
from assistant import definitions_inventaria as definitions
from assistant import overview
from assistant import items as assistant_items


# -- Vendas (o que a tela Mais › Vendas faz)
def _sales(a=None) -> str:
    """a: {procurar?: palavras do nome do vendido, a_partir_de?}. O que está à venda vem inteiro; os vendidos, uma parte de cada vez, os últimos primeiro."""
    words = text.fold(str((a or {}).get("procurar") or "")).split()
    _, items = enabled.visible_data(consumables=False)
    rates = overview._rates()
    sale_item = sorted((i for i in items if i.get("sale")), key=lambda i: str(i["sale"].get("at") or ""), reverse=True)
    sold_items = sorted(store.STORE.sold(), key=lambda i: (i.get("soldAt") or "", i.get("soldTs") or ""), reverse=True)
    found = [i for i in sold_items if all(w in text.fold(i.get("name") or "") for w in words)]
    show, more = values.page(a or {}, found, definitions.LIST_DEFAULT)
    out = {"a_venda": [values._row(i, None, rates) for i in sale_item], "total_a_venda": len(sale_item),
           "soma_pedida": round(sum(values._num((i["sale"] or {}).get("price")) for i in sale_item), 2),
           "vendidos": [{"id": i["id"], "nome": i.get("name") or "", "valor_da_venda": values._num(i.get("soldValue")), "vendido_em": i.get("soldAt"),
                         "valor_gravado": values._num(i.get("value")), "comodo": i.get("soldRoom") or "",
                         "recebimento_no_gerencia": bool(i.get("soldReceived"))} for i in show],
           **({"vendidos_achados": len(found)} if words else {}), "total_vendidos": len(sold_items), **more, "soma_vendida": round(sum(values._num(i.get("soldValue")) for i in sold_items), 2),
           "gerencia_recebe": gerencia.gerencia_receives() is not None}
    return json.dumps(out, ensure_ascii=False)


def _put_on_sale(a, who) -> str:
    ids = a.get("ids")
    if not isinstance(ids, list) or not ids:
        raise values.ToolError("Falta: ids (os itens).")
    its = list({i["id"]: i for i in (values._find_item(x) for x in ids)}.values())
    cons = [i for i in its if values._is_cons(i)]
    if cons:
        raise values.ToolError(f"{cons[0].get('name')} é um consumível: não vai à venda.")
    remove = a.get("tirar") is True
    if not remove and len(its) > 1 and a.get("preco") is not None:
        raise values.ToolError("O preço vale para um item só: mande um id de cada vez, ou o percentual.")
    pct = a.get("percentual")
    if pct is not None and a.get("preco") is not None:
        raise values.ToolError("Mande o preco ou o percentual, não os dois.")
    if remove:
        outside = [i for i in its if not i.get("sale")]
        if outside:
            raise values.ToolError(f"{outside[0].get('name')} não está à venda.")
        store.STORE.update_items([{"id": i["id"], "sale": False} for i in its], who)
        return "Fora da venda: " + ", ".join(i.get("name") or "" for i in its) + "."
    sale_item = {}
    if a.get("preco") is not None:
        sale_item["price"] = a["preco"]
    if a.get("observacao"):
        sale_item["note"] = a["observacao"]
    if pct is not None:
        # O preço de cada um pelo valor dele
        if not -99 <= float(pct) <= 500:
            raise values.ToolError("percentual: de -99 a 500 (-20 é 20% abaixo do valor).")
        rates = overview._rates()
        todo = []
        for i in its:
            v = values._v(i, rates)
            todo.append({"id": i["id"], "sale": {**sale_item, **({"price": round(v * (1 + float(pct) / 100), 2)} if v > 0 else {})}})
        new_ones = store.STORE.update_items(todo, who)
        rows = [f"{n.get('name')}: " + (f"R$ {values._num((n.get('sale') or {}).get('price')):.2f}".replace(".", ",") if (n.get("sale") or {}).get("price") else "sem preço (sem valor)") for n in new_ones]
        return f"À venda ({'+' if float(pct) > 0 else ''}{values._num(pct):g}% sobre o valor): " + "; ".join(rows) + "."
    if len(its) == 1:
        # Sem o preço, o que ainda não está à venda vai pelo valor dele (o de hoje, com o Valor de hoje ligado), como a janela da tela sugere; o que
        # já está fica com o preço dele
        v = values._v(its[0], overview._rates()) if "price" not in sale_item and not its[0].get("sale") else 0
        if v > 0:
            sale_item["price"] = v
        new_item = store.STORE.update_item(its[0]["id"], {"sale": sale_item or True}, who)
        price = (new_item.get("sale") or {}).get("price")
        return f"À venda: {values._sentence(new_item)}" + (f", pedindo R$ {values._num(price):.2f}".replace(".", ",") if price else "") + "."
    store.STORE.update_items([{"id": i["id"], "sale": sale_item or True} for i in its], who)
    return f"{len(its)} itens à venda: " + ", ".join(i.get("name") or "" for i in its) + "."


def _mark_sold(a, who) -> str:
    with store.STORE.lock:
        it = values._find_item(a.get("id"))
    if a.get("valor") is None:
        raise values.ToolError("Falta: valor (por quanto foi vendido).")
    r = gerencia.sell(it["id"], a.get("valor"), a.get("data"), who, receive=a.get("receber_no_gerencia") is True)
    v = r["sold"]
    txt = f"Vendido: {v.get('name')} por " + f"R$ {values._num(v.get('soldValue')):.2f}".replace(".", ",") + f", em {dates.br_day(v.get('soldAt'))}. Saiu do inventário (id nos vendidos: {v['id']})."
    if r["recebido"]:
        txt += " O recebimento foi lançado no GerencIA."
    elif r["erro_gerencia"]:
        txt += " O recebimento não foi para o GerencIA: " + r["erro_gerencia"]
    elif gerencia.gerencia_receives() is not None and v.get("soldValue"):
        txt += " O recebimento não foi lançado no GerencIA (dá para lançar na tela Vendas)."
    return txt


def _sold(a) -> dict:
    target = str(a.get("id") or "").strip()
    vend = store.STORE.sold_item(target) or next((i for i in store.STORE.sold() if text.fold(i.get("name") or "") == text.fold(target)), None)
    if not vend:
        raise values.ToolError("Esse item não está nos vendidos. A ferramenta vendas mostra os ids.")
    return vend


def _receive_sale(a) -> str:
    """O Lançar no GerencIA dos Vendidos (o r_sold_receive): o recebimento pelo valor e o dia da venda."""
    vend = _sold(a)
    if vend.get("soldReceived"):
        raise values.ToolError(f"O recebimento de {vend.get('name')} já foi lançado no GerencIA.")
    if not gerencia.gerencia_receives():
        raise values.ToolError(settings.GERENCIA_NOT_SHARED)
    gerencia.receive_sold(vend["id"])  # a mesma reserva da tela, uma vez só
    return f"Recebimento lançado no GerencIA: {vend.get('name')} ({conversation._money(vend.get('soldValue') or 0)})."


def _delete_sold(a, who) -> str:
    vend = _sold(a)
    store.STORE.delete_sold(vend["id"])
    return f"Tirado dos Vendidos: {vend.get('name')}." + (" O recebimento lançado no GerencIA continua lá." if vend.get("soldReceived") else "") + f" {assistant_items._gives_back(vend['id'])}"


BACKUP = ("zone", "name", "details", "brand", "model", "cat", "qty", "value", "photos", "photoSrc", "flag", "dur", "usedIn", "warranty", "fipe", "fipeYear", "pilha", "pecas", "source")


def _undo_sale(a, who) -> str:
    target = str(a.get("id") or "").strip()
    vend = store.STORE.sold_item(target) or next((i for i in store.STORE.sold() if text.fold(i.get("name") or "") == text.fold(target)), None)
    if not vend:
        raise values.ToolError("Esse item não está nos vendidos. A ferramenta vendas mostra os ids.")
    r = sale.unsell(vend["id"])
    n = r["voltaram"]
    return (f"De volta ao inventário: {values._sentence(r['item'])}." + (" O recebimento lançado no GerencIA continua lá." if vend.get("soldReceived") else "")
            + (f" Nos outros módulos, {'voltou 1 coisa que tinha parado' if n == 1 else f'voltaram {n} coisas que tinham parado'}." if n else "")
            + (f" Não voltou: {r['erro_voltar'].rstrip('.')}." if r["erro_voltar"] else ""))

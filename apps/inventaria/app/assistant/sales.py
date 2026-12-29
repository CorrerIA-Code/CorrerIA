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
def _vendas() -> str:
    _, items = enabled.visible_data(consumiveis=False)
    taxas = overview._taxas()
    venda = sorted((i for i in items if i.get("sale")), key=lambda i: str(i["sale"].get("at") or ""), reverse=True)
    vendidos = sorted(store.STORE.sold(), key=lambda i: (i.get("soldAt") or "", i.get("soldTs") or ""), reverse=True)
    out = {"a_venda": [values._linha(i, None, taxas) for i in venda[:definitions.MAX_LISTA]], "total_a_venda": len(venda),
           "soma_pedida": round(sum(values._num((i["sale"] or {}).get("price")) for i in venda), 2),
           "vendidos": [{"id": i["id"], "nome": i.get("name") or "", "valor_da_venda": values._num(i.get("soldValue")), "vendido_em": i.get("soldAt"),
                         "valor_gravado": values._num(i.get("value")), "comodo": i.get("soldRoom") or "",
                         "recebimento_no_gerencia": bool(i.get("soldReceived"))} for i in vendidos[:20]],
           "total_vendidos": len(vendidos), "soma_vendida": round(sum(values._num(i.get("soldValue")) for i in vendidos), 2),
           "gerencia_recebe": gerencia.gerencia_recebe() is not None}
    return json.dumps(out, ensure_ascii=False)


def _por_a_venda(a, quem) -> str:
    ids = a.get("ids")
    if not isinstance(ids, list) or not ids:
        raise values.ErroFerramenta("Falta: ids (os itens).")
    its = list({i["id"]: i for i in (values._achar_item(x) for x in ids)}.values())
    cons = [i for i in its if values._eh_cons(i)]
    if cons:
        raise values.ErroFerramenta(f"{cons[0].get('name')} é um consumível: não vai à venda.")
    tirar = a.get("tirar") is True
    if not tirar and len(its) > 1 and a.get("preco") is not None:
        raise values.ErroFerramenta("O preço vale para um item só: mande um id de cada vez, ou o percentual.")
    pct = a.get("percentual")
    if pct is not None and a.get("preco") is not None:
        raise values.ErroFerramenta("Mande o preco ou o percentual, não os dois.")
    if tirar:
        fora = [i for i in its if not i.get("sale")]
        if fora:
            raise values.ErroFerramenta(f"{fora[0].get('name')} não está à venda.")
        store.STORE.update_items([{"id": i["id"], "sale": False} for i in its], quem)
        return "Fora da venda: " + ", ".join(i.get("name") or "" for i in its) + "."
    venda = {}
    if a.get("preco") is not None:
        venda["price"] = a["preco"]
    if a.get("observacao"):
        venda["note"] = a["observacao"]
    if pct is not None:
        # O preço de cada um pelo valor dele
        if not -99 <= float(pct) <= 500:
            raise values.ErroFerramenta("percentual: de -99 a 500 (-20 é 20% abaixo do valor).")
        taxas = overview._taxas()
        todo = []
        for i in its:
            v = values._v(i, taxas)
            todo.append({"id": i["id"], "sale": {**venda, **({"price": round(v * (1 + float(pct) / 100), 2)} if v > 0 else {})}})
        novos = store.STORE.update_items(todo, quem)
        linhas = [f"{n.get('name')}: " + (f"R$ {values._num((n.get('sale') or {}).get('price')):.2f}".replace(".", ",") if (n.get("sale") or {}).get("price") else "sem preço (sem valor)") for n in novos]
        return f"À venda ({'+' if float(pct) > 0 else ''}{values._num(pct):g}% sobre o valor): " + "; ".join(linhas) + "."
    if len(its) == 1:
        # Sem o preço, o que ainda não está à venda vai pelo valor dele (o de hoje, com o Valor de hoje ligado), como a janela da tela sugere; o que
        # já está fica com o preço dele
        v = values._v(its[0], overview._taxas()) if "price" not in venda and not its[0].get("sale") else 0
        if v > 0:
            venda["price"] = v
        novo = store.STORE.update_item(its[0]["id"], {"sale": venda or True}, quem)
        preco = (novo.get("sale") or {}).get("price")
        return f"À venda: {values._frase(novo)}" + (f", pedindo R$ {values._num(preco):.2f}".replace(".", ",") if preco else "") + "."
    store.STORE.update_items([{"id": i["id"], "sale": venda or True} for i in its], quem)
    return f"{len(its)} itens à venda: " + ", ".join(i.get("name") or "" for i in its) + "."


def _marcar_vendido(a, quem) -> str:
    with store.STORE.lock:
        it = values._achar_item(a.get("id"))
    if a.get("valor") is None:
        raise values.ErroFerramenta("Falta: valor (por quanto foi vendido).")
    r = gerencia.vender(it["id"], a.get("valor"), a.get("data"), quem, receber=a.get("receber_no_gerencia") is True)
    v = r["sold"]
    txt = f"Vendido: {v.get('name')} por " + f"R$ {values._num(v.get('soldValue')):.2f}".replace(".", ",") + f", em {dates.dia_br(v.get('soldAt'))}. Saiu do inventário (id nos vendidos: {v['id']})."
    if r["recebido"]:
        txt += " O recebimento foi lançado no GerencIA."
    elif r["erro_gerencia"]:
        txt += " O recebimento não foi para o GerencIA: " + r["erro_gerencia"]
    elif gerencia.gerencia_recebe() is not None and v.get("soldValue"):
        txt += " O recebimento não foi lançado no GerencIA (dá para lançar na tela Vendas)."
    return txt


def _vendido(a) -> dict:
    alvo = str(a.get("id") or "").strip()
    vend = store.STORE.sold_item(alvo) or next((i for i in store.STORE.sold() if text.fold(i.get("name") or "") == text.fold(alvo)), None)
    if not vend:
        raise values.ErroFerramenta("Esse item não está nos vendidos. A ferramenta vendas mostra os ids.")
    return vend


def _receber_venda(a) -> str:
    """O Lançar no GerencIA dos Vendidos (o r_sold_receber): o recebimento pelo valor e o dia da venda."""
    vend = _vendido(a)
    if vend.get("soldReceived"):
        raise values.ErroFerramenta(f"O recebimento de {vend.get('name')} já foi lançado no GerencIA.")
    if not gerencia.gerencia_recebe():
        raise values.ErroFerramenta(settings.GERENCIA_NAO_COMPARTILHA)
    gerencia.receber_vendido(vend["id"])  # a mesma reserva da tela, uma vez só
    return f"Recebimento lançado no GerencIA: {vend.get('name')} ({conversation._money(vend.get('soldValue') or 0)})."


def _apagar_vendido(a, quem) -> str:
    vend = _vendido(a)
    store.STORE.delete_sold(vend["id"])
    return f"Tirado dos Vendidos: {vend.get('name')}." + (" O recebimento lançado no GerencIA continua lá." if vend.get("soldReceived") else "") + f" {assistant_items._devolve(vend['id'])}"


COPIA = ("zone", "name", "details", "cat", "qty", "value", "photos", "photoSrc", "flag", "dur", "usedIn", "warranty", "fipe", "fipeYear", "pilha", "pecas", "source")


def _desfazer_venda(a, quem) -> str:
    alvo = str(a.get("id") or "").strip()
    vend = store.STORE.sold_item(alvo) or next((i for i in store.STORE.sold() if text.fold(i.get("name") or "") == text.fold(alvo)), None)
    if not vend:
        raise values.ErroFerramenta("Esse item não está nos vendidos. A ferramenta vendas mostra os ids.")
    r = sale.desvender(vend["id"])
    n = r["voltaram"]
    return (f"De volta ao inventário: {values._frase(r['item'])}." + (" O recebimento lançado no GerencIA continua lá." if vend.get("soldReceived") else "")
            + (f" Nos outros módulos, {'voltou 1 coisa que tinha parado' if n == 1 else f'voltaram {n} coisas que tinham parado'}." if n else "")
            + (f" Não voltou: {r['erro_voltar'].rstrip('.')}." if r["erro_voltar"] else ""))

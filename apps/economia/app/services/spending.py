"""O que se pagou e os gastos."""
import os
import re
import secrets
import threading

from data import files as data_files
from helpers import dates, money, text_economia as text
from services import item_record
from services.number_options import history_since
import settings
from assistant import schema
from shared import safe_files
from shared.text_sizes import NAME

# O preço pago de cada compra, quando a pessoa diz ou a nota traz: {produto sem acento: [[AAAA-MM-DD, preço de um, loja, quantos]...]}; quantos só
# quando é mais de um. Fica no servidor, fora da configuração que a página regrava, e vai no backup.
PAID_ALL = os.path.join(settings.DATA, "pagos.json")


def note_paid(product, data, price, store="", count=1):
    with safe_files.lock(PAID_ALL):  # ler, mudar e gravar de uma vez só
        return _note_paid(product, data, price, store, count)


def paid_count(row):
    """De quantas unidades é um preço pago; 1 no que foi guardado antes de a quantidade existir."""
    return row[3] if len(row) > 3 and isinstance(row[3], (int, float)) and not isinstance(row[3], bool) and row[3] > 0 else 1


def _note_paid(product, data, price, store, count):
    """Devolve (o que entrou, o que ele trocou), para o Desfazer. Troca o preço do mesmo dia na mesma loja, e o que não dizia a loja: o de outra loja é
    outra compra."""
    h = data_files.read_json(PAID_ALL, {}) or {}
    h = h if isinstance(h, dict) else {}
    k = text.norm(product)
    ls = [x for x in (h.get(k) if isinstance(h.get(k), list) else []) if isinstance(x, list) and len(x) >= 2]
    new_item = [data, round(float(price), 2), str(store or "")[:60]] + ([round(float(count), 3)] if count and count != 1 else [])
    they_leave = [x for x in ls if x[0] == data and text.norm(x[2] if len(x) > 2 else "") in ("", text.norm(store))]
    h[k] = sorted([x for x in ls if x not in they_leave] + [new_item])
    data_files.write_json(PAID_ALL, h)
    return new_item, they_leave


# O registro de gastos, para o Gasto por mês e por loja: {versao, dias: {AAAA-MM-DD: [{loja, total, fonte, produto?, produtos?}]}, lojas?, pedidos?}, pelo
# prazo que a casa escolheu. A fonte «nota» é o total de uma nota lida; «item», um preço pago (o comprei); «compra», o total de uma compra de vários itens (o
# Comprar agora). lojas: {a razão social da nota: a loja como a casa a chama}. pedidos: {o carimbo da tela: o id}, para o que chega duas vezes.
# No mesmo dia e loja, a nota vale pelo todo (graficos.gasto). Sem o registro, ele começa dos preços pagos. Nunca segura o pedido.
# quem leva o gasto a outro módulo (o house_expenses.py): gid(fonte) dá o número da compra lá; wrote(), depois de cada gravação do registro
FOLLOWERS = {"gid": lambda _source: "", "wrote": lambda: None}
EXPENSES = os.path.join(settings.DATA, "gastos.json")


def _initial_expenses(today):
    cutoff = history_since(today)
    days, paid_items = {}, data_files.read_json(PAID_ALL, {}) or {}
    for k, ls in paid_items.items() if isinstance(paid_items, dict) else []:
        for x in ls if isinstance(ls, list) else []:
            if isinstance(x, list) and len(x) >= 2 and dates.data_ok(x[0]) and x[0] >= cutoff and money.number(x[1]):
                days.setdefault(x[0], []).append({"loja": str(x[2] if len(x) > 2 else "")[:NAME], "total": round(float(x[1]) * paid_count(x), 2), "fonte": "item", "produto": k})
    return {"versao": 1, "dias": days}


def expenses_read(today=None):
    g = data_files.read_json(EXPENSES, None)
    return g if isinstance(g, dict) and isinstance(g.get("dias"), dict) else _initial_expenses(today or dates.today_br())


def expense_record(data, store, total, source, product="", products=None):
    try:
        _expense_record(data, store, total, source, product, products)
    except Exception as e:  # noqa: BLE001
        settings.log(f"gastos: {type(e).__name__}: {e}")


def _same_purchase(receipt, other):
    """A nota e o que a pessoa disse no mesmo dia são a mesma compra: o mesmo total, os mesmos itens ou, de um item só, um da nota pelo mesmo preço, ou sem a
    loja dita."""
    lines = receipt.get("produtos") or {}
    if other.get("fonte") == "compra":
        names = list(other.get("produtos") or {})
        return other.get("total") == receipt["total"] or len(names) > 1 and all(n in lines for n in names)
    name = text.norm(other.get("produto"))
    return name in lines and (not other.get("loja") or other.get("total") == lines[name])


def _meets_receipt(g, es, new_item):
    """A compra dita duas vezes, na nota e pela pessoa, conta uma só, e a razão social da nota fica sabida. Devolve o que sai por ela."""
    names = g.get("lojas") or {}
    if new_item["fonte"] == "nota":
        new_item["loja"] = names.get(text.norm(new_item["loja"]), new_item["loja"])
        same = [e for e in es if e.get("fonte") != "nota" and _same_purchase(new_item, e)]
        called = next((e["loja"] for e in same if e.get("loja") and text.norm(e["loja"]) != text.norm(new_item["loja"])), "")
        if called:
            g["lojas"] = {**names, text.norm(new_item["loja"]): called}
            new_item["loja"] = called
        return [e for e in same if not e.get("loja")]
    receipt = next((e for e in es if e.get("fonte") == "nota" and _same_purchase(e, new_item)), None)
    if receipt and new_item["loja"] and text.norm(receipt.get("loja")) != text.norm(new_item["loja"]):
        g["lojas"] = {**names, text.norm(receipt.get("loja")): new_item["loja"]}
    elif receipt:
        new_item["loja"] = receipt.get("loja") or ""
    return []


def _expense_record(data, store, total, source, product="", products=None):
    """Devolve (o que entrou, os que saíram por ele), para o Desfazer; (None, []) quando nada entrou."""
    if not dates.data_ok(str(data)) or not money.number(total) or total <= 0:
        return None, []
    today = dates.today_br()
    with safe_files.lock(EXPENSES):
        g = expenses_read(today)
        store = " ".join(str(store or "").split())[:NAME]
        es, they_leave = [e for e in g["dias"].get(data) or [] if isinstance(e, dict)], []
        before = [e for e in es if source == "item" and e.get("fonte") == "item" and text.norm(e.get("produto")) == text.norm(product)]
        if not store and len(before) == 1:  # o preço dito de novo, sem a loja, é a correção daquela compra
            store = str(before[0].get("loja") or "")
        new_item = {"loja": store, "total": round(float(total), 2), "fonte": source, **({"produto": str(product)[:NAME]} if product else {}),
                    **({"produtos": products} if products else {})}
        gid = FOLLOWERS["gid"](source)
        if gid:
            new_item["gid"] = gid
        they_leave = _meets_receipt(g, es, new_item)
        store = new_item["loja"]
        if source == "nota" and any(e.get("fonte") == "nota" and text.norm(e.get("loja")) == text.norm(store) and e.get("total") == round(total, 2) for e in es):
            return None, []  # a mesma nota lida de novo
        if source == "item":  # o mesmo item no mesmo dia e loja: vale o último preço (como no pagos.json)
            they_leave += [e for e in before if text.norm(e.get("loja")) == text.norm(store)]
        g["dias"][data] = [e for e in es if e not in they_leave] + [new_item]
        _expenses_write(g, today)
    return new_item, they_leave


def _expenses_write(g, today):
    cutoff = history_since(today)
    data_files.write_json(EXPENSES, {**g, "versao": 1, "dias": {d: g["dias"][d] for d in sorted(g["dias"]) if d >= cutoff}}, mode=0o600)
    FOLLOWERS["wrote"]()


# O «Quanto pagou?» do Comprei hoje e do Comprar agora (POST /api/pago). De um item, o preço de cada um e o gasto, vezes a quantidade; de
# uma compra de vários, o total dela (a fonte «compra») e, quando ele é o da lista, o preço de cada item. O Desfazer do aviso desfaz a
# compra e o preço: o que entrou e o que havia antes ficam aqui, as últimas 30 vezes, até o app reiniciar.
PAID_DONE_LIST = {}
MAX_STAMPS = 100
_paid_lock = threading.Lock()


def _paid_amount(v):
    n = None if isinstance(v, bool) or "-" in str(v) else money.number(v)  # O «-3,00» do desconto de uma nota não é 3,00
    return n if n and n < 1000000 else None


def store_paid(d, source="compra"):
    """O preço pago de uma compra já anotada: {data, loja, itens: [{produto, preco?, qtd?}], total?} → {ok, id}. fonte: a do total
    no registro de gastos («nota», o total de uma nota fiscal). k: o carimbo da tela; o que já chegou e ficou sem resposta não entra outra vez."""
    stamp = d.get("k") if isinstance(d.get("k"), str) and re.fullmatch(r"[a-z0-9]{8,40}", d["k"]) else ""
    already = (expenses_read().get("pedidos") or {}).get(stamp) if stamp else None
    if already:
        return {"ok": True, "id": already}
    today = dates.today_br()
    data = min(str(d.get("data") or today), today)  # o relógio do aparelho um pouco na frente, à meia-noite: vale o dia daqui
    store = " ".join(str(d.get("loja") or "").split())[:NAME]
    items = []
    for x in d["itens"] if isinstance(d.get("itens"), list) else []:
        name = " ".join(str(x.get("produto") or "").split())[:NAME] if isinstance(x, dict) else ""
        if text.norm(name):
            items.append((name, _paid_amount(x.get("preco")), _paid_quantity(x.get("qtd")) or 1))
    total = _paid_amount(d.get("total"))
    if not dates.data_ok(data) or not items or not (total or len(items) == 1 and items[0][1]):
        raise settings.SearchError("Escreva quanto pagou, em reais.")
    # o gasto antes dos preços: sem o arquivo, ele começa dos preços pagos, e a compra contaria duas vezes
    if total:
        expense, they_leave = _expense_record(data, store, total, source, products={text.norm(name): round((v or 0) * n, 2) for name, v, n in items})
    else:
        expense, they_leave = _expense_record(data, store, round(items[0][1] * items[0][2], 2), "item", items[0][0])
    store = expense["loja"] if expense else store
    done = {"data": data, "gasto": expense, "saem": they_leave, "pagos": [(text.norm(name), *note_paid(name, data, v, store, n)) for name, v, n in items if v]}
    k = secrets.token_hex(8)
    if stamp:
        _note_stamp(stamp, k)
    with _paid_lock:
        PAID_DONE_LIST[k] = done
        for stale in list(PAID_DONE_LIST)[:-30]:
            del PAID_DONE_LIST[stale]
    return {"ok": True, "id": k}


def _note_stamp(stamp, k):
    with safe_files.lock(EXPENSES):
        today = dates.today_br()
        g = expenses_read(today)
        g["pedidos"] = dict([*(g.get("pedidos") or {}).items(), (stamp, k)][-MAX_STAMPS:])
        _expenses_write(g, today)


def paid_undo(k):
    """Tira o preço guardado pelo store_paid e põe de volta o que ele trocou. O que entrou depois fica."""
    with _paid_lock:
        f = PAID_DONE_LIST.pop(str(k), None)
    if not f:
        raise settings.SearchError("Este preço não dá mais para desfazer.")
    take_back(f)
    return {"ok": True}


def pay_item(name, day, store, total, each, count=1):
    """O preço de um item dito junto com a compra: entra no gasto e nos preços pagos. Devolve o que o take_back desfaz."""
    try:
        expense, they_leave = _expense_record(day, store, total, "item", name)  # o gasto antes, como no store_paid
    except Exception as e:  # noqa: BLE001
        settings.log(f"gastos: {type(e).__name__}: {e}")
        expense, they_leave = None, []
    return {"data": day, "gasto": expense, "saem": they_leave, "pagos": [(text.norm(name), *note_paid(name, day, each, expense["loja"] if expense else store, count))]}


def take_back(f):
    """Tira do gasto e dos preços pagos o que uma compra gravou, e põe de volta o que ela trocou. O que entrou depois fica."""
    with safe_files.lock(EXPENSES):
        today = dates.today_br()
        g = expenses_read(today)
        es = [e for e in g["dias"].get(f["data"]) or [] if isinstance(e, dict)]
        if f["gasto"] in es:
            es.remove(f["gasto"])
            g["dias"][f["data"]] = es + f["saem"]
            if not g["dias"][f["data"]]:
                del g["dias"][f["data"]]
            _expenses_write(g, today)
    with safe_files.lock(PAID_ALL):
        h = data_files.read_json(PAID_ALL, {}) or {}
        for item, new_item, before in reversed(f["pagos"]):  # do último para o primeiro: o mesmo item duas vezes volta certo
            ls = h.get(item) if isinstance(h, dict) and isinstance(h.get(item), list) else []
            if new_item in ls:
                h[item] = sorted([x for x in ls if x != new_item] + before)
                if not h[item]:
                    del h[item]
        data_files.write_json(PAID_ALL, h)


def paid_follows(old, new):
    """O item mudou de nome: o que se pagou por ele continua à vista. O nome de antes guarda o dele, para o Desfazer."""
    with safe_files.lock(PAID_ALL):
        h = data_files.read_json(PAID_ALL, {}) or {}
        was, now = text.norm(old), text.norm(new)
        if not isinstance(h, dict) or was == now or not h.get(was):
            return
        h[now] = sorted([*(h.get(now) or []), *(x for x in h[was] if x not in (h.get(now) or []))])
        data_files.write_json(PAID_ALL, h)


def paid_for(product):
    h = data_files.read_json(PAID_ALL, {}) or {}
    ls = h.get(text.norm(product)) if isinstance(h, dict) else None
    return [x for x in ls if isinstance(x, list) and len(x) >= 2 and dates.data_ok(x[0]) and money.number(x[1])] if isinstance(ls, list) else []


def _purchase_date(a):
    data = str(a.get("data") or dates.today_br())
    if not dates.data_ok(data) or data > dates.today_br():
        raise schema.ToolError("data vale AAAA-MM-DD, até hoje.")
    return data


def _paid_quantity(v):
    """Quantas unidades vieram ou, no que é vendido por peso, quantos quilos (0,532): até 999, com 3 casas. None quando
    não é uma quantidade."""
    try:
        n = None if isinstance(v, bool) else round(float(str(v).strip().replace(",", ".")), 3)
    except ValueError:
        return None
    return n if n and 0 < n <= 999 else None


def _qty_txt(n):
    return f"{n:g}".replace(".", ",")


def _bought_price(a, item):
    """(o total do item, o preço de uma unidade, quantas), do que o comprei recebeu; sem preço, os dois None. O
     preco_pago é o total (o valor da linha da nota), e o preco_cada, o de uma: com um só dos dois, o outro sai da quantidade
     (a dita ou a do item na lista)."""
    n = None
    if a.get("quantidade") is not None:
        n = _paid_quantity(a["quantidade"])
        if not n:
            raise schema.ToolError("quantidade: quantas unidades vieram, um número maior que zero, até 999.")
    total, each = a.get("preco_pago"), a.get("preco_cada")
    if total is not None:  # pode vir como se escreve («12,50»)
        total = _paid_amount(total)
        if not total:
            raise schema.ToolError("preco_pago: quanto custou, um número maior que zero.")
    if each is not None:
        each = _paid_amount(each)
        if not each:
            raise schema.ToolError("preco_cada: o preço de uma unidade, um número maior que zero.")
    if total and each:
        return total, each, n
    n = n or item_record.usual_take(item)[0]
    return total or (max(0.01, round(each * n, 2)) if each else None), each or (max(0.01, round(total / n, 2)) if total else None), n

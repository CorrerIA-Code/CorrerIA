"""A compra separada por categoria. O InventarIA manda a nota do mercado já dividida (Mercado, Pets, Casa) e cada parte
vira um lançamento, todos com a mesma `compra`. No banco ela é uma linha só: quem junta as partes para comparar é o merge_purchase
do calc.py (o merge_purchase da tela)."""

import math
from datetime import date

from services import calc
from integrations import shared_data
from shared.text_sizes import NAME

MAX_PARTS = 1000  # só contra um pedido malfeito


def distribute(cents_br, n):
    """As n parcelas de cada parte, em centavos. A soma de cada mês é a parcela da compra (os centavos que sobram dela ficam na
    última, como no Lançar), e a soma de cada parte não muda."""
    base, rest = [c // n for c in cents_br], [c % n for c in cents_br]
    missing, months = sum(cents_br) // n - sum(base), []
    for _ in range(n - 1):
        month = base[:]
        for i in sorted(range(len(base)), key=lambda i: -rest[i])[:missing]:
            month[i] += 1
            rest[i] -= 1
        months.append(month)
    return [*months, [b + r for b, r in zip(base, rest)]]


def _cents(v, missing):
    try:
        c = float(v)
        if isinstance(v, bool) or not math.isfinite(c) or not 0 < c < 1e9:
            raise ValueError
    except (TypeError, ValueError, OverflowError):
        raise ValueError(missing) from None
    return round(c * 100)


def _read_parts(d, body):
    """[(categoria, centavos)], uma por categoria, na ordem em que vieram."""
    item_list = body.get("partes")
    if not isinstance(item_list, list) or not 1 <= len(item_list) <= MAX_PARTS or not all(isinstance(p, dict) for p in item_list):
        raise ValueError("Faltam as partes da compra.")
    cats = {c.get("id") for c in d.get("categorias", []) if c.get("tipo", "despesa") == "despesa" and c.get("id") != "c-investimentos"}
    total = {}
    for p in item_list:
        cat = str(p.get("categoria") or "")
        if cat and cat not in cats:
            raise ValueError("Uma das categorias não existe mais no GerencIA. Escolha outra.")
        total[cat] = total.get(cat, 0) + _cents(p.get("valor"), "Uma das partes está sem valor.")
    if "valor" in body and _cents(body["valor"], "Coloque o valor.") != sum(total.values()):
        raise ValueError("A soma das partes não dá o valor da compra.")
    return list(total.items())


def src(d, purchase):
    """Os lançamentos de uma compra, com todas as parcelas."""
    return [l for l in d.get("lancamentos", []) if purchase and l.get("compra") == purchase]


def _response(d, purchase, already):
    """O que ficou lançado, por categoria, na ordem dos lançamentos."""
    total = {}
    for l in src(d, purchase):
        total[l.get("categoria") or ""] = total.get(l.get("categoria") or "", 0) + calc.num(l.get("valor"))
    return {"id": "compra:" + purchase, "ja": already, "partes": [{"categoria": k, "valor": round(v, 2)} for k, v in total.items()]}


def new_one(d, body, today=None):
    """Lança a compra: todas as partes, ou nenhuma. O número da compra vem de quem manda: o mesmo pedido de novo (a resposta que se
    perdeu) não lança outra vez."""
    today = today or date.today()
    purchase = str(body.get("compra") or "")
    if not calc.PURCHASE_RE.fullmatch(purchase):
        raise ValueError("Falta o número da compra.")
    if src(d, purchase):
        return _response(d, purchase, True)
    desc = " ".join(str(body.get("descricao") or "").split())[:NAME]
    if not desc:
        raise ValueError("Coloque o nome da compra.")
    day = calc.parse_data(body.get("data"))
    if not day:
        raise ValueError("Data da compra inválida.")
    parts, accounts = _read_parts(d, body), calc.accounts_map(d)
    account, card = str(body.get("conta") or ""), body.get("cartao") is True
    if account and account not in accounts:
        raise ValueError("A conta não existe mais no GerencIA. Escolha outra.")
    if card and not (accounts.get(account) or {}).get("cartao"):
        raise ValueError("Essa conta não tem cartão de crédito." if account else "Diga a conta do cartão de crédito.")
    n = body.get("parcelas") or 1
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 600:
        raise ValueError("As parcelas vão de 2 a 600.")
    base = {"tipo": "despesa", "descricao": desc, "conta": account, "cartao": card, "obs": " ".join(str(body.get("obs") or "").split())[:500], "compra": purchase}
    groups, new_ones = ["g-" + shared_data.uid() for _ in parts], []
    for k, month in enumerate(distribute([c for _, c in parts], n)):
        data = calc._month_date(day.year, day.month + k, day.day).isoformat()
        for (cat, _), cents, group in zip(parts, month, groups):
            if cents:  # uma parte de poucos centavos em muitas vezes: o mês sem nada dela não entra
                new_ones.append(dict(base, id=shared_data.uid(), categoria=cat, valor=cents / 100, data=data, pago=False,
                                  **({"parcela": f"{k + 1}/{n}", "grupo": group} if n > 1 else {})))
    for l in new_ones:
        dc = calc.cash_date(l, accounts, d)
        l["pago"] = l["data"] == day.isoformat() and bool(dc and dc <= today)
    d["lancamentos"].extend(new_ones)
    return _response(d, purchase, False)


def remove(d, purchase):
    """O Desfazer de quem lançou: tira a compra inteira. Devolve quantos lançamentos saíram."""
    outside = {id(l) for l in src(d, purchase)}
    d["lancamentos"] = [l for l in d["lancamentos"] if id(l) not in outside]
    return len(outside)

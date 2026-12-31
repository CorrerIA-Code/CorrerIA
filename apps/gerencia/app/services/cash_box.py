"""O caixa: o gasto e o limite do mês, a previsão e o fim do mês."""
import math
from datetime import date

from services.accounts import accounts_map, cash_date, paid_day, reversal, without_negative
from services.month_dates import _month_date, _ym_plus
from services.number_text import _r2, num, parse_data
from services.recurring import close_cfg, comp_ym, date_instances, discounts_of, end_comp, month_instances, period_instances, period_start


def _counts_as_expense(l):
    # Sem os descontos na fonte (o INSS e o imposto do salário): já saem no month_end, e não são gasto do dia a dia
    return not (l.get("tipo") == "receita" or l.get("ajuste") or l.get("aporte") or l.get("vinculo") or l.get("pulado") or l.get("desconto"))


def _expense(l):
    """O que o lançamento soma nos gastos da previsão: o estorno da compra devolvida desconta."""
    if reversal(l) and not l.get("pulado"):
        return -num(l.get("valor"))
    return num(l.get("valor")) if _counts_as_expense(l) else 0.0


def counts_in_month(l, ym, until_day=31):
    """O gasto entra no mês contra mês (comparar_meses, O que mais subiu): uma despesa com a data da compra no mês ym, até o
    dia until_day, sem os ajustes de saldo, os aportes, o que sai com um recebimento (vinculo) e os pulados. O counts_in_month da tela."""
    dt = str(l.get("data") or "")[:10]
    if dt[:7] != ym or not dt[8:10].isdigit() or int(dt[8:10]) > until_day:
        return False
    return not (l.get("tipo") == "receita" or l.get("ajuste") or l.get("aporte") or l.get("vinculo") or l.get("pulado"))


def expenses_categories(data, ym, until_day=31):
    """{id da categoria ("" sem): total} dos gastos do mês até um dia (o counts_in_month). O expenses_categories da tela."""
    out = {}
    for l in date_instances(data, ym):
        if counts_in_month(l, ym, until_day):
            k = l.get("categoria") or ""
            out[k] = out.get(k, 0.0) + num(l.get("valor"))
    return out


LIMIT_WARNS = 90  # com quantos % do Limite por mês o Agora avisa, na categoria que não escolheu


def cat_limit(c):
    """O Limite por mês de uma categoria de gasto, em reais (0: sem). O cat_limit da tela."""
    v = c.get("limite")
    ok = c.get("tipo", "despesa") != "receita" and isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v <= 1e10
    return _r2(v) if ok else 0


def expenses_comp(data, ym):
    """{id da categoria ("" sem): total} dos gastos do mês do caixa `ym`, pela data da compra: o Gastos por categoria do Caixa ›
    Categorias (o period_entries e o by_category da tela), com os fixos que faltam lançar e sem os ajustes de saldo."""
    cfg, out = close_cfg(data), {}
    for l in period_instances(data, period_start(data, ym, cfg), end_comp(data, ym, cfg)):
        if l.get("tipo") == "despesa" and not l.get("ajuste"):
            k = l.get("categoria") or ""
            out[k] = out.get(k, 0.0) + num(l.get("valor"))
    return out


def limit_warns(c):
    """Com quantos % do limite a categoria avisa: o Avisar com dela, de 1 a 100. O limitWarns da tela."""
    v = c.get("limite_avisa")
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 1 <= v <= 100 else LIMIT_WARNS


def month_limits(data, today=None):
    """As categorias com limite, da que está mais perto dele (ou mais acima) para a mais longe: [{"id", "nome",
    "gasto", "limite", "perto"}], com o gasto do mês do caixa de hoje; perto: chegou ao % que a categoria avisa. O month_limits da tela."""
    cats = [c for c in data.get("categorias") or [] if isinstance(c, dict) and cat_limit(c)]
    if not cats:
        return []
    g = expenses_comp(data, comp_ym(data, today or date.today()))
    out = [{"id": c.get("id"), "nome": str(c.get("nome") or ""), "gasto": _r2(g.get(c.get("id"), 0.0)), "limite": cat_limit(c)} for c in cats]
    for c, x in zip(cats, out):
        x["perto"] = x["gasto"] >= x["limite"] * limit_warns(c) / 100
    return sorted(out, key=lambda x: (-x["gasto"] / x["limite"], x["nome"]))


def limit_as(x):
    """«passou do limite», «chegou ao limite» ou «perto do limite», de um item do month_limits. O limit_notices da tela."""
    return ("passou do" if x["gasto"] > x["limite"] else "chegou ao" if x["gasto"] == x["limite"] else "perto do") + " limite"


def until_same_day(data, today=None):
    """Os gastos do mês até hoje contra os do mês passado até o mesmo dia: {"dia", "mes", "antes", "atual", "anterior", "dif"}; dif em reais
    inteiros, como a frase mostra. None sem gasto no mês passado até esse dia. Igual ao until_same_day da tela."""
    today = today or date.today()
    month, before = today.isoformat()[:7], _month_date(today.year, today.month - 1, 1).isoformat()[:7]
    previous = _r2(sum(expenses_categories(data, before, today.day).values()))
    if previous <= 0:
        return None
    current = _r2(sum(expenses_categories(data, month, today.day).values()))
    return {"dia": today.day, "mes": month, "antes": before, "atual": current, "anterior": previous,
            "dif": int(math.copysign(math.floor(abs(current - previous) + 0.5), current - previous))}


def month_forecast(data, today=None):
    """Quanto a casa deve gastar no mês do caixa: o que já saiu, o que já está marcado até o fim (fixos, parcelas e contas lançadas) e o dia
    a dia que ainda deve vir (a média por dia dos gastos soltos dos últimos 3 meses com gasto, vezes os dias que faltam). Sem os ajustes,
    os aportes, os descontos na fonte, o pagamento de fatura e os pulados."""
    today = today or date.today()
    cfg = close_cfg(data)
    ym = comp_ym(data, today, cfg)
    ini, end = period_start(data, ym, cfg), end_comp(data, ym, cfg)
    month_days = (end - ini).days + 1
    until, marked = 0.0, 0.0
    for l in period_instances(data, ini, end):
        v = _expense(l)
        if v and parse_data(l.get("data")) <= today:
            until += v
        else:
            marked += v
    totals_list, by_day = [], []
    for k in (1, 2, 3):
        y = _ym_plus(ym, -k)
        i, f = period_start(data, y, cfg), end_comp(data, y, cfg)
        tot = loose = 0.0
        for l in period_instances(data, i, f):
            v = _expense(l)
            tot += v
            if not l.get("recorrencia") and not l.get("grupo"):
                loose += v
        if tot > 0:
            totals_list.append(tot)
            by_day.append(max(0.0, loose) / ((f - i).days + 1))
    everyday = (sum(by_day) / len(by_day)) * max(0, (end - today).days) if by_day else 0.0
    return {"mes": ym, "inicio": ini.isoformat(), "fim": end.isoformat(), "dia": (today - ini).days + 1, "dias_mes": month_days,
            "ate_hoje": _r2(until), "marcado": _r2(marked), "dia_a_dia": _r2(everyday),
            "por_dia": _r2(sum(by_day) / len(by_day)) if by_day else 0.0, "previsto": _r2(until + marked + everyday),
            "meses_base": len(totals_list), "media": _r2(sum(totals_list) / len(totals_list)) if totals_list else 0.0}


def month_end(data, today=None):
    """O que sobra (positivo) ou falta no fim do mês do caixa: o que entra menos o que sai (o já feito, o que falta e os descontos na
    fonte), menos o dia a dia que ainda deve vir (o do previsao_mes). Igual ao month_end da tela."""
    today = today or date.today()
    cfg = close_cfg(data)
    ym = comp_ym(data, today, cfg)
    ini, end = period_start(data, ym, cfg), end_comp(data, ym, cfg)
    card_list = accounts_map(data)
    r = {"entrou": 0.0, "a_receber": 0.0, "saiu": 0.0, "a_pagar": 0.0}
    for l in _watched_items(data, ini, end):
        if l.get("ajuste"):
            continue
        dc = cash_date(l, card_list, data)
        if not dc or not ini <= dc <= end:
            continue
        v, paid = num(l.get("valor")), bool(l.get("pago"))
        if reversal(l):
            r["saiu" if paid else "a_pagar"] -= v
        elif l.get("tipo") == "receita":
            r["entrou" if paid else "a_receber"] += v
        else:  # os descontos na fonte já vêm do month_instances, como saídas
            r["saiu" if paid else "a_pagar"] += v
    r["entrou"], r["saiu"] = without_negative(r["entrou"], r["saiu"])
    r["a_receber"], r["a_pagar"] = without_negative(r["a_receber"], r["a_pagar"])
    day = month_forecast(data, today)["dia_a_dia"]
    enters, leaves = r["entrou"] + r["a_receber"], r["saiu"] + r["a_pagar"]
    out = {k: _r2(x) for k, x in r.items()}
    out.update(mes=ym, inicio=ini.isoformat(), fim=end.isoformat(), dia=(today - ini).days + 1, dias_mes=(end - ini).days + 1,
               entra=_r2(enters), sai=_r2(leaves), dia_a_dia=day, resultado=_r2(enters - leaves - day))
    return out


def _watched_items(data, ini, end):
    """As ocorrências que podem cair no caixa entre ini e fim: as dos meses de ini até fim e as dos dois meses antes (o
    cartão empurra a saída para frente)."""
    out, ym, until = [], _ym_plus(ini.isoformat()[:7], -2), _ym_plus(end.isoformat()[:7], 1)  # E o mês depois (o fds)
    while ym <= until:
        out += month_instances(data, ym)
        ym = _ym_plus(ym, 1)
    return out


def box(data, today=None):
    """Saldo em caixa (os pagos até hoje, pelo paid_day; os ajustes só entram aqui) e o movimento do mês do caixa. O atrasado é o dos avisos
    da tela: as contas não pagas que venceram, por mais velhas que sejam (o total do overdue.py)."""
    from services import overdue  # ele usa este arquivo
    today = today or date.today()
    hi = today.isoformat()
    cfg = close_cfg(data)
    ym = comp_ym(data, today, cfg)
    ini, end = period_start(data, ym, cfg), end_comp(data, ym, cfg)
    card_list = accounts_map(data)
    r = {"saldo": 0.0, "entrou_mes": 0.0, "saiu_mes": 0.0, "a_receber_mes": 0.0, "a_pagar_mes": 0.0, "atrasado": overdue.total(data, today)}
    for l in data.get("lancamentos", []):
        if l.get("pulado"):
            continue
        dc = cash_date(l, card_list, data)
        if l.get("pago") and dc and paid_day(l, dc).isoformat() <= hi:
            r["saldo"] += num(l.get("valor")) * (1 if l.get("tipo") == "receita" else -1)
            r["saldo"] -= sum(d["valor"] for d in discounts_of(l))
    # movimento do mês: competências deste mês e dos dois anteriores (o cartão empurra a saída para frente)
    for l in _watched_items(data, ini, end):
        if l.get("ajuste"):
            continue
        dc = cash_date(l, card_list, data)
        if not dc:
            continue
        v = num(l.get("valor")) * (-1 if reversal(l) else 1)
        rec = l.get("tipo") == "receita" and not reversal(l)
        paid = bool(l.get("pago"))
        if not ini <= dc <= end:
            continue
        if rec:
            r["entrou_mes" if paid else "a_receber_mes"] += v
        else:
            r["saiu_mes" if paid else "a_pagar_mes"] += v
    r["entrou_mes"], r["saiu_mes"] = without_negative(r["entrou_mes"], r["saiu_mes"])
    r["a_receber_mes"], r["a_pagar_mes"] = without_negative(r["a_receber_mes"], r["a_pagar_mes"])
    out = {k: round(x, 2) for k, x in r.items()}
    out.update(mes=ym, inicio=ini.isoformat(), fim=end.isoformat())
    return out

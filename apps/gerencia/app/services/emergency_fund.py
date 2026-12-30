"""Quantos meses a casa vive com o que dá para sacar na hora: os investimentos da pessoa com liquidez diária, sem ações, ouro e bens, que
podem valer menos no dia de vender. O gasto de um mês é o do meio dos últimos 6 meses fechados (um mês com uma compra grande não puxa a
conta), sem os aportes, mais a parte por mês do que vence de vez em quando (o IPVA, o seguro). A meta, em meses, fica em
ajustes.reserva_meta. As mesmas contas do home_reserve da tela."""
import math
from datetime import date

from services import calc
from services import yearly_bills

OUT_MARK = ("acoes", "fii", "ouro", "bens")
MONTHS, META, GOAL_UNTIL = 6, 6, 60


def clean_settings(aj):
    m = aj.get("reserva_meta")
    aj["reserva_meta"] = int(m) if isinstance(m, (int, float)) and not isinstance(m, bool) and not math.isnan(m) and 1 <= m <= GOAL_UNTIL else META


def investments(d):
    """Os investimentos que contam na reserva."""
    return [i for i in d.get("investimentos") or [] if i.get("titular") != "terceiros" and i.get("liquidez") == "diaria"
            and i.get("tipo") not in OUT_MARK and i.get("indexador") != "deprecia"]


def month_expense(d, today):
    """(quanto a casa gasta num mês de costume, quantos meses entraram na conta)"""
    cfg, recs, totals_list = calc.close_cfg(d), {r.get("id"): r for r in d.get("recorrencias") or []}, []
    current = calc.comp_ym(d, today, cfg)
    for k in range(1, MONTHS + 1):
        ym, tot = calc._ym_plus(current, -k), 0.0
        for l in calc.period_instances(d, calc.period_start(d, ym, cfg), calc.end_comp(d, ym, cfg)):
            r = recs.get(l.get("recorrencia")) or {}
            if not r.get("aporte") and calc.months_recurring(r) == 1:
                tot += calc._expense(l)
        if tot > 0:
            totals_list.append(tot)
    totals_list.sort()
    n = len(totals_list)
    middle = (totals_list[(n - 1) // 2] + totals_list[n // 2]) / 2 if n else 0.0
    return round(middle + sum(x["valor"] / x["meses"] for x in yearly_bills._now_and_then(d, today, "despesa")), 2), n


def summary(d, today=None):
    """None sem gasto nem investimento seu. meses: inteiros, para baixo; falta: em reais inteiros, até a meta."""
    today = today or date.today()
    expense, n = month_expense(d, today)
    if not n or not any(i.get("titular") != "terceiros" for i in d.get("investimentos") or []):
        return None
    ind, fix_up = d.get("indices") or {}, calc.fix_values(d)
    items = sorted(((i.get("nome") or "Investimento", round(calc.today_value(i, ind, fix_up, today), 2)) for i in investments(d)), key=lambda x: (-x[1], x[0]))
    has, meta = round(sum(v for _, v in items), 2), (d.get("ajustes") or {}).get("reserva_meta") or META
    return {"tem": has, "gasto": expense, "meses": math.floor(round(has / expense, 4)), "meta": meta, "falta": max(0, math.ceil(round(meta * expense - has, 2))), "itens": items}


def covers(n):
    return "menos de 1 mês" if n < 1 else "1 mês" if n == 1 else f"{n} meses"


def text(d, today=None):
    """Para a IA (a ferramenta reserva)."""
    r = summary(d, today)
    if not r:
        return {"aviso": "Falta cadastrar os investimentos ou os gastos de um mês inteiro."}
    return {"cobre": covers(r["meses"]), "da_para_sacar": r["tem"], "gasto_por_mes": r["gasto"], "meta_em_meses": r["meta"], "falta_para_a_meta": r["falta"],
            "investimentos_que_contam": [{"nome": n, "valor": v} for n, v in r["itens"]],
            "como_conta": "Só os investimentos da casa com liquidez diária, sem ações, ouro e bens. O gasto é o de um mês de costume, sem os aportes."}

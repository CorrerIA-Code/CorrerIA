"""O financiamento da casa, do carro ou o empréstimo. `financiamentos` nos dados: [{"id", "nome", "tipo": casa | carro | emprestimo | outro,
"valor", "juros" (em %), "juros_em": mes | ano (a taxa efetiva), "vezes", "primeira" (o dia da primeira parcela), "sac": as parcelas vão
diminuindo, "banco"?: {"valor", "faltam", "data"} (o que o banco disse que falta: dali para a frente a conta parte dele), "extras":
[{"id", "data", "valor", "corta": parcelas | valor}]}].

As parcelas iguais são a tabela Price, e as que diminuem, a SAC. Cada parcela com vencimento antes de hoje conta como paga. As mesmas
contas do fin_installments, do fin_summary e do simulate_finance da tela, centavo a centavo."""
import math
import re
from datetime import date

from services import calc
from services import investment_tax
from shared.text_sizes import NAME

TIMES_MAX, INTEREST_MAX = 600, 100
KINDS = ("casa", "carro", "emprestimo", "outro")


def _c(x):  # o arredondar do JavaScript: o meio centavo sobe
    return math.floor(x * 100 + 0.5) / 100


def _day(x):
    d = calc.parse_data(x)
    return d.isoformat()[:10] if d else ""


def clear(item_list):
    out = []
    for f in item_list:
        name = re.sub(r"\s+", " ", str(f.get("nome") or "")).strip()[:NAME]
        value, interest_charges, times = _c(calc.num(f.get("valor"))), calc.num(f.get("juros")), int(calc.num(f.get("vezes")))
        if not (f.get("id") and name and value > 0 and 0 <= interest_charges <= INTEREST_MAX and 1 <= times <= TIMES_MAX and _day(f.get("primeira"))):
            continue
        x = {"id": str(f["id"]), "nome": name, "tipo": f["tipo"] if f.get("tipo") in KINDS else "outro", "valor": value, "juros": interest_charges,
             "juros_em": "mes" if f.get("juros_em") == "mes" else "ano", "vezes": times, "primeira": _day(f["primeira"]), "sac": f.get("sac") is True,
             "extras": [{"id": str(e.get("id") or f"fx-{k}"), "data": _day(e.get("data")), "valor": _c(calc.num(e.get("valor"))),
                         "corta": "valor" if e.get("corta") == "valor" else "parcelas"}
                        for k, e in enumerate(f["extras"] if isinstance(f.get("extras"), list) else [])
                        if isinstance(e, dict) and _day(e.get("data")) and calc.num(e.get("valor")) > 0]}
        b = f.get("banco") if isinstance(f.get("banco"), dict) else {}
        if _day(b.get("data")) and calc.num(b.get("valor")) > 0 and 1 <= int(calc.num(b.get("faltam"))) <= TIMES_MAX:
            x["banco"] = {"valor": _c(calc.num(b["valor"])), "faltam": int(calc.num(b["faltam"])), "data": _day(b["data"])}
        out.append(x)
    return out


def is_enabled(d):
    return (d.get("ajustes") or {}).get("financia") is True


def month_rate(f):
    j = f["juros"] / 100
    return j if f["juros_em"] == "mes" else (1 + j) ** (1 / 12) - 1


def _loan_payment(balance, i, n):
    return _c(balance * i / (1 - (1 + i) ** -n)) if i > 0 else _c(balance / n)


def installments(f, extra=None):
    """(quantas venceram antes da conta do banco, [{"data", "valor", "juros", "saldo"}]): o saldo é o de antes da parcela."""
    i, b, start = month_rate(f), f.get("banco"), date.fromisoformat(f["primeira"])
    due = lambda k: calc.add_months(start, k).isoformat()  # noqa: E731
    k, balance, n, sac = 0, f["valor"], f["vezes"], f["sac"]
    if b:
        balance, n = b["valor"], b["faltam"]
        while k < TIMES_MAX and due(k) <= b["data"]:
            k += 1
    before = k
    # a simulada é sempre depois da conta do banco, também quando ela é de hoje
    queue = sorted([e for e in f["extras"] if not b or e["data"] > b["data"]] + ([extra] if extra else []), key=lambda e: e["data"])
    recurring = balance / n if sac else _loan_payment(balance, i, n)  # na SAC, a parte que abate a dívida
    out = []
    while balance > 0 and n > 0:
        day = due(k)
        k += 1
        while queue and queue[0]["data"] < day:
            e = queue.pop(0)
            balance = max(0.0, _c(balance - e["valor"]))
            if balance and e["corta"] == "valor":
                recurring = balance / n if sac else _loan_payment(balance, i, n)
            elif balance:
                remains = balance / recurring if sac or i <= 0 else -math.log(max(1e-12, 1 - balance * i / recurring)) / math.log(1 + i)
                n = min(n, max(1, math.ceil(remains - 1e-3)))
        if balance <= 0:
            break
        interest_charges = _c(balance * i)
        v = _c(recurring) + interest_charges if sac else recurring
        if n == 1 or v >= balance + interest_charges:
            v = balance + interest_charges
        v = _c(v)
        out.append({"data": day, "valor": v, "juros": interest_charges, "saldo": balance})
        balance, n = _c(balance + interest_charges - v), n - 1
    return before, out


def summary(f, today=None, extra=None):
    """O que falta hoje: "falta" (para quitar), "faltam" e "pagas" (parcelas), "soma" (o que ainda se paga, com os juros), "juros",
    "proxima" {"data", "valor"} e "fim"; "resta" são as parcelas."""
    h = (today or date.today()).isoformat()[:10]
    before, ps = installments(f, extra)
    remains = [p for p in ps if p["data"] >= h]
    return {"falta": remains[0]["saldo"] if remains else 0.0, "faltam": len(remains), "pagas": before + len(ps) - len(remains),
            "soma": _c(sum(p["valor"] for p in remains)), "juros": _c(sum(p["juros"] for p in remains)),
            "proxima": {"data": remains[0]["data"], "valor": remains[0]["valor"]} if remains else None, "fim": remains[-1]["data"] if remains else "", "resta": remains}


def simulate(d, f, value, cuts="parcelas", today=None):
    """Antecipar valor hoje: "menos" (as parcelas cortadas), "economia" (os juros que não se paga), "renderia" (o mesmo dinheiro
    investido e tirado para pagar o que a antecipação pouparia de cada parcela, já sem o IR), "melhor": antecipar | investir | tanto_faz,
    "quita", "de" e "para" (a próxima parcela). None sem nada a pagar."""
    today = today or date.today()
    without = summary(f, today)
    value = min(_c(value), without["falta"])
    if value <= 0:
        return None
    with_ = summary(f, today, {"id": "", "data": today.isoformat()[:10], "valor": value, "corta": cuts})
    rs = calc.income_reserve(d, today)
    saves_money = pv = 0.0
    for k, p in enumerate(without["resta"]):
        diff = p["valor"] - (with_["resta"][k]["valor"] if k < with_["faltam"] else 0)
        days = (date.fromisoformat(p["data"]) - today).days
        saves_money += diff
        pv += diff / (1 + ((1 + rs["r"]) ** (days / 365) - 1) * (1 - investment_tax.tax_rate(rs["tax"], days)))
    economia, would_render = max(0.0, _c(saves_money - value)), max(0.0, _c(value * saves_money / pv - value)) if pv > 0 else 0.0
    diff = economia - would_render
    return {"valor": value, "menos": without["faltam"] - with_["faltam"], "economia": economia, "renderia": would_render, "quita": not with_["resta"],
            "melhor": "tanto_faz" if abs(diff) < max(1, max(economia, would_render) * 0.03) else "antecipar" if diff > 0 else "investir",
            "de": without["proxima"]["valor"], "para": with_["proxima"]["valor"] if with_["resta"] else 0.0}


def missing_total(d, today=None):
    """Quanto a casa deve hoje, para o patrimônio descontar (0 com a opção desligada)."""
    return _c(sum(summary(f, today)["falta"] for f in d.get("financiamentos") or [])) if is_enabled(d) else 0.0

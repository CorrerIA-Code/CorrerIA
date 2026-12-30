"""O que passou pelo caixa num ano, para a página do CorrerIA. Os valores só vão quando ela pede (`dinheiro`): lá, a chave deles começa
desligada. O formato é o mesmo nos 8 apps: {app, ano, desde, ate, feito: {n, um, muitos}, pessoas: {nome: n}, meses: {"2026-07": n},
mais: [frase] [, dinheiro: [frase]]}."""
from datetime import date

from services import calc
from services import charts_gerencia as charts

MONTHS = charts.LONG_MONTHS


def of_home(d, year, money=False, today=None):
    today = today or date.today()
    end = 12 if year < today.year else today.month if year == today.year else 0
    months, cats, leftover, n, start = {}, {}, {}, 0, ""
    entered = has_left = 0.0
    for k in range(1, end + 1):
        ym = f"{year}-{k:02d}"
        until = today.day if ym == today.isoformat()[:7] else 31
        ls = [l for l in calc.date_instances(d, ym)
              if calc.counts_in_month(dict(l, tipo="despesa") if l.get("tipo") == "receita" else l, ym, until)]
        if not ls:
            continue
        months[ym] = len(ls)
        n += len(ls)
        start = start or min(str(l["data"])[:10] for l in ls)
        t = charts.expenses_indices(d, ym, until)
        entered, has_left = entered + t["receita_total"], has_left + t["gasto_total"]
        leftover[ym] = (t["receita_total"], t["gasto_total"])
        for c, v in calc.expenses_categories(d, ym, until).items():
            cats[c] = cats.get(c, 0.0) + v
    # o mês de hoje ainda não acabou: o Sobrou só conta os fechados em que entrou dinheiro
    closed = [v for ym, v in leftover.items() if ym < today.isoformat()[:7] and v[0] > 0]
    more = []
    if len(closed) > 1:
        good_items = sum(1 for e, s in closed if e > s)
        more.append(f"Sobrou dinheiro em {good_items} de {len(closed)} meses.")
    names = {c["id"]: c["nome"] for c in d.get("categorias") or [] if c.get("nome")}
    with_ = [c for c in cats if c in names and cats[c] > 0]
    if len(with_) > 1:
        more.append(f"A categoria com mais gastos foi {names[min(with_, key=lambda c: (-cats[c], names[c]))]}.")
    out = {"app": "gerencia", "ano": year, "desde": start or min(today.isoformat(), f"{year}-12-31"),
           "ate": today.isoformat() if today.year == year else f"{year}-12-31",
           "feito": {"n": n, "um": "lançamento no caixa", "muitos": "lançamentos no caixa"}, "pessoas": {}, "meses": months, "mais": more}
    if money:
        out["dinheiro"] = [f"Entraram {charts._brl(entered)} e saíram {charts._brl(has_left)}."] if entered or has_left else []
        if len(leftover) > 1 and has_left:
            ym = max(leftover, key=lambda m: (leftover[m][1], m))
            out["dinheiro"].append(f"O mês com mais gastos foi {MONTHS[int(ym[5:7]) - 1]}: {charts._brl(leftover[ym][1])}.")
    return out

"""Quanto vale cada investimento: a taxa por ano, o valor de hoje e o do futuro, os totais e o patrimônio.

Taxas são guardadas em porcentagem (13.65 = 13,65% a.a.) e convertidas aqui.
"""
from datetime import date, datetime

from services import investment_tax, savings_rule
from services.month_dates import business_days
from services.number_text import fmt_pct, num, parse_data

INDEXERS = {
    "cdi_pct": "% do CDI",
    "cdi_mais": "CDI +",
    "pre": "Prefixado",
    "ipca_mais": "IPCA +",
    "selic_mais": "Selic +",
    "poupanca": "Poupança",
    "estimado": "Estimado",
    "parado": "Sem rendimento",
    "deprecia": "Perde valor",
}

KINDS = {
    "cdb": "CDB",
    "lci": "LCI/LCA",
    "tesouro": "Tesouro",
    "poupanca": "Poupança",
    "caixinha": "Caixinha",
    "fundo": "Fundo",
    "acoes": "Ações",
    "fii": "Fundo imobiliário",
    "ouro": "Ouro",
    "dinheiro": "Dinheiro",
    "bens": "Bens",
    "previdencia": "Previdência",
    "outro": "Outro",
}

# Indexadores de renda variável/sem rendimento não são corrigidos automaticamente.
NO_FIX = {"estimado", "parado"}


def annual_rate(inv, ind):
    """Taxa anual efetiva estimada (decimal) com os índices de hoje."""
    t = num(inv.get("taxa")) / 100
    cdi = num(ind.get("cdi")) / 100
    selic = num(ind.get("selic")) / 100
    ipca = num(ind.get("ipca")) / 100
    tr = num(ind.get("tr")) / 100
    k = inv.get("indexador")
    if k == "cdi_pct":
        return cdi * t
    if k == "cdi_mais":
        return (1 + cdi) * (1 + t) - 1
    if k == "pre":
        return t
    if k == "ipca_mais":
        return (1 + ipca) * (1 + t) - 1
    if k == "selic_mais":
        return (1 + selic) * (1 + t) - 1
    if k == "poupanca":
        return savings_rule.yearly_rate(ind, selic, tr)
    if k == "estimado":
        return t
    if k == "deprecia":  # bens: perdem a taxa da categoria por ano (a taxa vem da tabela de Configurações › Opções)
        return -t
    return 0.0


def fix_values(data):
    """Mais › Configurações › Opções › Corrigir valores pelo rendimento. Só False desliga, como na tela: com None, a IA e a tela dariam
    valores diferentes."""
    return ((data or {}).get("ajustes") or {}).get("corrigir", True) is not False


def today_value(inv, ind, fix_up=True, today=None):
    today = today or date.today()
    v = num(inv.get("valor"))
    if not fix_up or inv.get("indexador") in NO_FIX:
        return v
    d0 = parse_data(inv.get("data_valor")) or today
    du = business_days(d0, today)
    parts = inv.get("partes") if inv.get("indexador") == "deprecia" else None
    if parts:  # bem separado por categoria: cada parte perde a taxa da sua categoria
        return sum(num(p.get("valor")) * (1 - num(p.get("taxa")) / 100) ** (du / 252) for p in parts if isinstance(p, dict))
    return v * (1 + annual_rate(inv, ind)) ** (du / 252)


def parts_today(inv, ind, fix_up=True, today=None):
    """As partes de um bem, com o valor de hoje de cada uma: [{"categoria", "valor", "taxa"}] (parts_today na tela).
    Um bem sem partes é uma só: a categoria dele (ou "outros"), com o valor de hoje."""
    today = today or date.today()
    parts = inv.get("partes") if inv.get("indexador") == "deprecia" and isinstance(inv.get("partes"), list) else None
    if parts:
        a = business_days(parse_data(inv.get("data_valor")) or today, today) / 252 if fix_up else 0
        return [{"categoria": p.get("categoria") or "outros", "valor": num(p.get("valor")) * (1 - num(p.get("taxa")) / 100) ** a,
                 "taxa": num(p.get("taxa"))} for p in parts if isinstance(p, dict)]
    return [{"categoria": inv.get("categoria_bem") or "outros", "valor": today_value(inv, ind, fix_up, today), "taxa": -annual_rate(inv, ind) * 100}]


def set_value(inv, new_item, data, ind, fix_up=True, today=None):
    """O novo valor de hoje de um investimento; um bem separado por categoria divide o valor novo na proporção de hoje. O
    set_value da tela."""
    new_item = round(new_item, 2)
    parts = inv.get("partes") if inv.get("tipo") == "bens" and isinstance(inv.get("partes"), list) else None
    ps = parts_today(inv, ind, fix_up, today) if parts else []
    if parts and len(ps) == len(parts):
        tot, rest, out = sum(p["valor"] for p in ps), new_item, []
        for k, p in enumerate(parts):
            v = rest if k == len(ps) - 1 else (round(ps[k]["valor"] * new_item / tot, 2) if tot > 0 else 0)
            rest = round(rest - v, 2)
            out.append(dict(p, valor=v))
        inv["partes"] = out
    if not inv.get("criado_em") and not inv.get("aplicado_em"):  # Sem o dia do cadastro, o do valor é o que diz de quando é a aplicação
        inv["aplicado_em"] = investment_tax.applied_on(inv, today)
    inv.update(valor=new_item, data_valor=data.isoformat(), atualizado_em=datetime.now().isoformat(timespec="seconds"))


def value_at(inv, ind, years, fix_up=True, today=None):
    """O valor daqui a `anos` anos, com a taxa de hoje, sem aportes e antes do IR, como na projeção do app (projetar no
    app.js): o que vence é reaplicado na mesma taxa. Um bem separado por categoria muda parte por parte."""
    parts = inv.get("partes") if inv.get("indexador") == "deprecia" else None
    if parts and isinstance(parts, list):
        today = today or date.today()
        a = business_days(parse_data(inv.get("data_valor")) or today, today) / 252 if fix_up else 0
        return sum(num(p.get("valor")) * (1 - num(p.get("taxa")) / 100) ** (a + years) for p in parts if isinstance(p, dict))
    return today_value(inv, ind, fix_up, today) * (1 + annual_rate(inv, ind)) ** years


def income_reserve(data, today=None):
    """Onde o dinheiro de um plano anual renderia (reserve_income na tela): o seu investimento de liquidez diária que
    mais rende depois do IR; sem ele, a média dos seus investimentos; sem nada, 100% do CDI. {"r", "tax": as faixas do imposto}."""
    ind = data.get("indices") or {}
    fix_up = (data.get("ajustes") or {}).get("corrigir", True) is not False
    mine_list = [i for i in data.get("investimentos") or [] if i.get("titular") != "terceiros"
            and i.get("indexador") not in NO_FIX and annual_rate(i, ind) > 0]
    net = lambda i: annual_rate(i, ind) * (1 - investment_tax.tax_rate(investment_tax.tax_bands(i, today), 200))  # noqa: E731
    as_cdb = investment_tax.tax_bands({}, today)
    liq = [i for i in mine_list if i.get("liquidez") == "diaria"]
    if liq:
        best = liq[0]
        for i in liq[1:]:
            if net(i) > net(best):
                best = i
        return {"r": annual_rate(best, ind), "tax": investment_tax.tax_bands(best, today)}
    if mine_list:
        vs = [(today_value(i, ind, fix_up, today), annual_rate(i, ind)) for i in mine_list]
        tot = sum(v for v, _ in vs)
        return {"r": sum(v * r for v, r in vs) / tot if tot > 0 else 0.0, "tax": as_cdb}
    return {"r": num(ind.get("cdi")) / 100, "tax": as_cdb}


def actual_economia(monthly, yearly, reserve):
    """Quanto o plano anual economiza de verdade (actual_economia na tela): o que precisaria estar investido hoje para
    pagar as 12 mensalidades (rendendo na reserva, com o IR) menos o preço do anual."""
    rm = (1 + reserve["r"]) ** (1 / 12) - 1
    pv = sum(monthly / (1 + ((1 + rm) ** k - 1) * (1 - investment_tax.tax_rate(reserve["tax"], k * 30.44))) for k in range(12))
    return {"real": pv - yearly, "rende": 12 * monthly - pv, "desconto": 12 * monthly - yearly}


def yields_month(v, r):
    """Quanto rende por mês; bens que perdem valor não entram (0)."""
    return max(0.0, v * ((1 + r) ** (1 / 12) - 1))


def rate_label(inv):
    t = num(inv.get("taxa"))
    k = inv.get("indexador")
    if k == "cdi_pct":
        return f"{fmt_pct(t)}% do CDI"
    if k == "cdi_mais":
        return f"CDI + {fmt_pct(t)}% a.a."
    if k == "pre":
        return f"{fmt_pct(t)}% a.a. pré"
    if k == "ipca_mais":
        return f"IPCA + {fmt_pct(t)}% a.a."
    if k == "selic_mais":
        return "Selic" if t == 0 else f"Selic + {fmt_pct(t)}% a.a."
    if k == "poupanca":
        return "Poupança"
    if k == "estimado":
        return f"≈ {fmt_pct(t)}% a.a. estimado"
    if k == "deprecia":  # bens: a taxa da categoria (negativa: valoriza)
        return f"perde {fmt_pct(t)}% a.a." if t > 0 else f"valoriza {fmt_pct(-t)}% a.a." if t < 0 else "mantém o valor"
    return "Sem rendimento"


def owner(inv):
    if inv.get("titular") == "terceiros":
        return (inv.get("terceiro") or "").strip() or "Terceiros"
    return "Meu"


def totals_list(data, today=None):
    ind = data.get("indices", {})
    fix_up = fix_values(data)
    total = my_one = trd = month = 0.0
    people_list = {}
    for inv in data.get("investimentos", []):
        v = today_value(inv, ind, fix_up, today)
        r = annual_rate(inv, ind)
        total += v
        month += yields_month(v, r)
        if inv.get("titular") == "terceiros":
            trd += v
            p = owner(inv)
            people_list[p] = people_list.get(p, 0) + v
        else:
            my_one += v
    return {
        "total": round(total, 2),
        "meu": round(my_one, 2),
        "terceiros": round(trd, 2),
        "rende_mes": round(month, 2),
        "pessoas": {k: round(v, 2) for k, v in people_list.items()},
        "quantidade": len(data.get("investimentos", [])),
    }


def wealth(data, today=None, home_assets=0.0):
    """O patrimônio como o placar do Agora mostra: só o seu, os investimentos (sem os do tipo Bens) mais os bens (os do InventarIA, já com o
    valor de hoje, em home_assets, e os seus do tipo Bens), menos o que falta dos financiamentos. O rende por mês é só dos investimentos; o
    dinheiro de outras pessoas fica fora."""
    from services import financing  # aqui dentro: o financing.py usa o calc

    should = financing.missing_total(data, today)
    ind = data.get("indices", {})
    fix_up = fix_values(data)
    invested = month = my_assets = trd = 0.0
    for inv in data.get("investimentos", []):
        v = today_value(inv, ind, fix_up, today)
        if inv.get("titular") == "terceiros":
            trd += v
        elif inv.get("tipo") == "bens":
            my_assets += v
        else:
            invested += v
            month += yields_month(v, annual_rate(inv, ind))
    assets_t = my_assets + max(0.0, float(home_assets or 0))
    return {"patrimonio": round(invested + assets_t - should, 2), "investido": round(invested, 2), "bens": round(assets_t, 2), "falta_pagar": should,
            "bens_da_casa": round(max(0.0, float(home_assets or 0)), 2), "de_outras_pessoas": round(trd, 2), "rende_mes": round(month, 2)}

"""Cálculos do GerencIA (espelho dos cálculos de www/app.js).

Taxas são guardadas em porcentagem (13.65 = 13,65% a.a.) e convertidas aqui.
"""
import calendar
import math
import re
import unicodedata
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from services import holidays, investment_tax, savings_rule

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


def parse_data(s):
    if not s:
        return None
    try:
        return datetime.strptime(str(s)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def business_days(d0, d1):
    """Dias úteis depois de d0 até d1, inclusive: de segunda a sexta, sem os feriados nacionais (os mesmos do feriado; o business_days da tela faz a
    mesma conta)."""
    if d0 is None or d1 is None or d1 <= d0:
        return 0
    total = (d1 - d0).days
    week_list, rest = divmod(total, 7)
    n = week_list * 5
    wd = d0.weekday()
    for i in range(1, rest + 1):
        if (wd + i) % 7 < 5:
            n += 1
    for a in range(d0.year, d1.year + 1):
        for s in year_holidays(a):
            f = parse_data(s)
            if f and d0 < f <= d1 and f.weekday() < 5:
                n -= 1
    return n


def num(v, default_value=0.0):
    """Um número; o que não é (e NaN ou infinito, que vêm de um texto como «inf»): o padrão."""
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return default_value
    return x if math.isfinite(x) else default_value


def num_br(v, default_value=0.0):
    """Número vindo da IA ou de texto, entendendo o jeito brasileiro: "15.000" = 15000, "15.000,50" = 15000.5,
    "R$ 1.234,56" = 1234.56, "13,65" = 13.65; e também "1,234.56" e "6.50"."""
    if isinstance(v, bool):
        return default_value
    if isinstance(v, (int, float)):
        return num(v, default_value)
    t = re.sub(r"[^\d,.\-]", "", str(v or "").replace("−", "-"))
    if not re.search(r"\d", t):
        return default_value
    neg = t.startswith("-")
    t = t.replace("-", "")
    if "," in t and "." in t:
        dec = "," if t.rfind(",") > t.rfind(".") else "."
        t = t.replace("." if dec == "," else ",", "").replace(dec, ".")
    elif "," in t:
        parts = t.split(",")
        t = t.replace(",", ".") if len(parts) == 2 and len(parts[1]) != 3 else t.replace(",", "") if len(parts) > 2 or len(parts[1]) == 3 else t
    elif "." in t:
        parts = t.split(".")
        # "15.000" e "1.234.567": separador de milhar (três dígitos depois de cada ponto)
        if len(parts) > 2 or (len(parts[1]) == 3 and len(parts[0]) <= 3):
            t = t.replace(".", "")
    try:
        x = float(t)
    except ValueError:
        return default_value
    if not math.isfinite(x):  # 400 dígitos viram infinito
        return default_value
    return -x if neg else x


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


# ---------------------------------------------------------------- oportunidades de investimento (Mais › Invest)

# a família de cada indexador, para comparar com o que a pessoa quer e com os investimentos dela:
# pos = em % do CDI, pre = em % ao ano, ipca = em IPCA + %
GROUP_IDX = {"cdi_pct": "pos", "cdi_mais": "pos", "selic_mais": "pos", "poupanca": "pos", "pre": "pre", "ipca_mais": "ipca"}
# Avisar quando passar de (Mais › Invest › Oportunidades): o ajuste de cada família
GROUP_TARGET = {"pos": "op_cdi", "pre": "op_pre", "ipca": "op_ipca"}


def equivalent(x, ind, today=None):
    """O rendimento de x (uma oportunidade ou um investimento: produto ou tipo, indexador, taxa, vencimento) como o de um CDB: {"grupo", "valor"};
    pos: % do CDI, pre: % ao ano, ipca: IPCA + %. Com outro imposto (LCI, LCA, poupança): a taxa que um CDB precisaria ter para render o mesmo
    depois do IR do prazo até o vencimento (sem vencimento, o do prazo mais longo). Fora das famílias (ações, bens…), None. Igual ao equivalente da tela."""
    group = GROUP_IDX.get(x.get("indexador"))
    if not group:
        return None
    today = today or date.today()
    raw = annual_rate(x, ind)
    due_d, tax = parse_data(x.get("vencimento")), investment_tax.tax_bands(x, today)
    if tax:
        days = (due_d - today).days if due_d else 9999
        raw = raw * (1 - investment_tax.tax_rate(tax, days)) / (1 - investment_tax.tax_rate(investment_tax.tax_bands({}, today), days))
    cdi, ipca = num(ind.get("cdi")) / 100, num(ind.get("ipca")) / 100
    if group == "pos":
        value = raw / cdi * 100 if cdi > 0 else 0.0
    elif group == "pre":
        value = raw * 100
    else:
        value = ((1 + raw) / (1 + ipca) - 1) * 100
    return {"grupo": group, "valor": round(value, 2)}


def target_of(group, settings):
    """O que a pessoa quer para a família (Avisar quando passar de); None: não escolheu."""
    v = (settings or {}).get(GROUP_TARGET.get(group, ""))
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def passes_target(x, settings, ind, today=None, investments=None):
    """A oportunidade vale o aviso (passes_target na tela)? "alvo": chega ao alvo da família; sem alvo, "meus": rende mais
    que o melhor dos seus investimentos da mesma família; "": não. Um alvo escolhido vale sobre os seus investimentos."""
    eq = equivalent(x, ind, today)
    if not eq:
        return ""
    target = target_of(eq["grupo"], settings)
    if target is not None:
        return "alvo" if eq["valor"] >= target - 1e-9 else ""
    m = compare_mine(x, investments, ind, today)
    return "meus" if m and eq["valor"] > m["melhor"]["valor"] + 1e-9 else ""


def group_yearly(group, v, ind):
    """A taxa anual (decimal) de um valor na unidade da família: pos, % do CDI; pre, % ao ano; ipca, IPCA + %."""
    cdi, ipca = num(ind.get("cdi")) / 100, num(ind.get("ipca")) / 100
    return v / 100 * cdi if group == "pos" else v / 100 if group == "pre" else (1 + ipca) * (1 + v / 100) - 1


def yields_in_a_year(group, v, value, ind, today=None):
    """Quanto valor rende em 1 ano, já sem o IR (o de um CDB de 1 ano), a v na unidade da família
    (yield_one_year na tela). Com o equivalente em CDB, vale também para LCI e LCA (que pagam menos)."""
    return round(num(value) * group_yearly(group, v, ind) * (1 - investment_tax.tax_rate(investment_tax.tax_bands({}, today), 365)), 2)


def compare_mine(x, investments, ind, today=None):
    """A oportunidade perto dos seus investimentos da mesma família (os seus, não os de terceiros; compare_mine no
    opportunities.js): {"n": quantos da família, "abaixo": quantos rendem menos que ela, "melhor": {"nome", "valor"}} ou None."""
    eq = equivalent(x, ind, today)
    if not eq:
        return None
    mine_list = []
    for i in investments or []:
        if i.get("titular") == "terceiros" or num(i.get("valor")) <= 0:
            continue
        e = equivalent(i, ind, today)
        if e and e["grupo"] == eq["grupo"]:
            mine_list.append((e["valor"], i.get("nome") or ""))
    if not mine_list:
        return None
    best = max(mine_list, key=lambda m: m[0])
    return {"n": len(mine_list), "abaixo": sum(1 for v, _ in mine_list if v < eq["valor"] - 1e-9), "melhor": {"nome": best[1], "valor": best[0]}}


# ---------------------------------------------------------------- cor do app (Mais › Configurações › Aparência)

# As cores do app, as mesmas da tela (APP_COLORS) e dos outros apps: o nome, a cor cheia (os fundos) e a da letra (os textos e
# os ícones, no tema claro e no PDF); o azul é o padrão do GerencIA.
APP_COLORS = [
    ("Vermelho", "#FF5A4F", "#C42A1F"), ("Coral", "#FF8A65", "#B23909"), ("Laranja", "#FFA23E", "#A34A07"), ("Ouro", "#F2C14E", "#8A6100"),
    ("Verde", "#8BD45F", "#3F7A17"), ("Menta", "#4ED3A6", "#0E7A57"), ("Turquesa", "#3CCBDA", "#0B7285"), ("Azul", "#62B5FF", "#0B67A8"),
    ("Índigo", "#8F9BFF", "#3D4BC2"), ("Lilás", "#B99BFF", "#6D3FD6"), ("Rosa", "#FF77A9", "#BE185D"), ("Grafite", "#B5B9C2", "#4E5560"),
]
DEFAULT_COLOR = "#62B5FF"
# o azul de antes da paleta única da família vira o de agora
OLD_COLORS = {"#56AEFF": "#62B5FF"}


def _neutralize(h):
    c = [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    return max(c) - min(c) < 40


# A Cor do dia passa por elas em ordem, uma por dia, sem as neutras (Grafite).
DAY_COLORS = [c for c in APP_COLORS if not _neutralize(c[1])]


def day_number(today):
    """Dias desde 01/01/1970 (na tela: Math.floor(Date.UTC(ano, mês, dia) / 86400000), com a data local)."""
    return (today - date(1970, 1, 1)).days


def color_of_day(today=None):
    return DAY_COLORS[day_number(today or date.today()) % len(DAY_COLORS)][1]


def app_color(settings, today=None):
    """A cor que vale: a do dia (ligada por padrão; só um False desliga) ou a escolhida, sem nada além de #rrggbb."""
    settings = settings or {}
    if settings.get("cor_dia") is not False:
        return color_of_day(today)
    c = re.sub(r"[^#0-9A-Fa-f]", "", str(settings.get("cor") or ""))[:7]
    return OLD_COLORS.get(c.upper(), c) if re.fullmatch(r"#[0-9A-Fa-f]{6}", c) else DEFAULT_COLOR


def letter_color(color):
    """A cor da letra de uma cor do app; uma fora da paleta usa a da mais próxima. Igual ao color_letter da tela."""
    def rgb(h):
        return [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    c = rgb(color)
    return min(APP_COLORS, key=lambda x: sum((a - b) ** 2 for a, b in zip(rgb(x[1]), c)))[2]


def colors(settings):
    """As duas cores que valem, para os relatórios."""
    c = app_color(settings)
    return {"cor": c, "cor_letra": letter_color(c)}


def fmt_num(x, homes=2):
    """«1.234,50». A metade sobe, como na tela (44,5 vira 45; o formato do Python ia para o par, 44)."""
    try:
        x = Decimal(str(x)).quantize(Decimal(1).scaleb(-homes), ROUND_HALF_UP)
    except InvalidOperation:  # sem número (nan, inf) ou grande demais
        pass
    s = f"{x:,.{homes}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_pct(x):
    s = fmt_num(x, 2)
    if "," in s:
        s = s.rstrip("0").rstrip(",")
    return s


def fmt_brl(x, homes=2):
    """«R$ 1.234,50». O negativo com o sinal na frente, «−R$ 5,00», e o que arredonda para zero sem ele, como o brl da tela."""
    t = fmt_num(x, homes)
    return ("−" if t.startswith("-") and t.strip("-0,.") else "") + "R$ " + t.lstrip("-")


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


# ---------------------------------------------------------------- caixa (recebimentos e despesas)

DEFAULT_CATEGORIES = [
    ("c-moradia", "Moradia", "despesa", "#62B5FF"),
    ("c-mercado", "Mercado", "despesa", "#4ED3A6"),
    ("c-restaurantes", "Restaurantes", "despesa", "#FFA23E"),
    ("c-transporte", "Transporte", "despesa", "#B99BFF"),
    ("c-contas", "Contas da casa", "despesa", "#F2C14E"),
    ("c-saude", "Saúde", "despesa", "#FF77A9"),
    ("c-educacao", "Educação", "despesa", "#FF8A65"),
    ("c-lazer", "Lazer", "despesa", "#3CCBDA"),
    ("c-assinaturas", "Assinaturas", "despesa", "#FF5A4F"),
    ("c-compras", "Compras", "despesa", "#B5B9C2"),
    ("c-pets", "Pets", "despesa", "#8BD45F"),
    ("c-impostos", "Impostos e taxas", "despesa", "#FFA23E"),
    ("c-outros-gastos", "Outros gastos", "despesa", "#B5B9C2"),
    ("c-investimentos", "Investimentos", "despesa", "#8F9BFF"),
    ("c-salario", "Salário", "receita", "#4ED3A6"),
    ("c-freelance", "Freelance", "receita", "#62B5FF"),
    ("c-rendimentos", "Rendimentos", "receita", "#B99BFF"),
    ("c-vendas", "Vendas", "receita", "#FFA23E"),
    ("c-reembolso", "Reembolso", "receita", "#F2C14E"),
    ("c-outros-receb", "Outros recebimentos", "receita", "#B5B9C2"),
]


def default_categories():
    return [{"id": i, "nome": n, "tipo": t, "cor": c} for i, n, t, c in DEFAULT_CATEGORIES]


# A categoria Salário sempre existe, com esse nome; só a cor muda
SALARY = "c-salario"


def recurring_salary(cats):
    """Põe o Salário de volta (antes do primeiro recebimento) ou o nome e o tipo dele; mexe na lista e a devolve."""
    salt = next((c for c in cats if isinstance(c, dict) and c.get("id") == SALARY), None)
    if salt is None:
        default_value = next(c for c in default_categories() if c["id"] == SALARY)
        k = next((n for n, c in enumerate(cats) if isinstance(c, dict) and c.get("tipo") == "receita"), len(cats))
        cats.insert(k, default_value)
    else:
        salt.update(nome="Salário", tipo="receita")
    return cats


def _month_date(a, m, day):
    """Data do dia `dia` no mês (a, m), com m podendo passar de 12; dia limitado ao fim do mês."""
    a += (m - 1) // 12
    m = (m - 1) % 12 + 1
    last = (date(a + (m == 12), m % 12 + 1, 1) - date(a, m, 1)).days
    return date(a, m, max(1, min(int(day or 1), last)))


# Os feriados nacionais. A lista vem da BrasilAPI (o brasilapi.py guarda por ano e põe em FERIADOS); o ano que não veio é calculado, com as datas da
# tabela (services/holidays.py). O app nunca depende da internet para isso.
HOLIDAYS = {}  # {ano: {AAAA-MM-DD: nome}}: os da BrasilAPI


def year_holidays(a):
    return HOLIDAYS.get(a) or holidays.calculated(a)


def holiday(d):
    """O nome do feriado nacional no dia (date ou AAAA-MM-DD); "" se não é feriado."""
    s = d.isoformat() if isinstance(d, date) else str(d or "")[:10]
    return year_holidays(int(s[:4])).get(s, "") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s) else ""


def business_day(d):
    return d.weekday() < 5 and not holiday(d)


# O fixo guarda o fds, «seg» ou «sex»; sem ele, o dia fica onde cai. O feriado também: «seg» é o dia útil seguinte e «sex», o dia útil anterior. A
# mesma conta do recurring_date da tela.
FDS = ("seg", "sex")
FDS_TXT = {"seg": "no fim de semana ou feriado, no dia útil seguinte", "sex": "no fim de semana ou feriado, no dia útil anterior"}


def adjust_weekend(d, fds):
    """O dia num sábado, domingo ou feriado vai para o dia útil seguinte («seg») ou para o anterior («sex»)."""
    if fds not in FDS:
        return d
    step = timedelta(days=1 if fds == "seg" else -1)
    while not business_day(d):
        d += step
    return d


def _so_fds(d, fds):
    """A regra de antes (só o sábado e o domingo), para achar os meses lançados por ela."""
    wd = d.weekday()
    if wd < 5 or fds not in FDS:
        return d
    return d + timedelta(days=7 - wd) if fds == "seg" else d - timedelta(days=wd - 4)


def realign_holidays(data, since):
    """Os meses já lançados de um fixo que caem num feriado passam para o dia útil: a partir de `desde` (AAAA-MM), só os não pagos nem
    pulados que ainda estão no dia da regra que só via o fim de semana. Quantos mudaram."""
    recurrings = {r.get("id"): r for r in data.get("recorrencias", []) if isinstance(r, dict) and weekend_of(r)}
    n = 0
    for l in data.get("lancamentos", []) if recurrings else []:
        r, ym = recurrings.get(l.get("recorrencia")), str(l.get("competencia") or "")
        if not r or not re.fullmatch(r"\d{4}-\d{2}", ym) or ym < since or l.get("pago") or l.get("pulado"):
            continue
        stale, new_item = _so_fds(_month_date(int(ym[:4]), int(ym[5:7]), r.get("dia")), r["fds"]).isoformat(), recurring_date_ym(r, ym).isoformat()
        if new_item != stale and str(l.get("data") or "")[:10] == stale:
            l["data"] = new_item
            n += 1
    return n


def recurring_date(r, a, m):
    """O dia em que o fixo `r` cai no mês (a, m): o dia dele, no fim do mês se o mês é mais curto, e o fim de semana."""
    return adjust_weekend(_month_date(a, m, r.get("dia")), r.get("fds"))


def recurring_date_ym(r, ym):
    return recurring_date(r, int(ym[:4]), int(ym[5:7]))


def weekend_of(r):
    return r.get("fds") if r.get("fds") in FDS else ""


def realign(data, before, r, since):
    """Depois de mudar o dia ou o fim de semana de um fixo: os meses já lançados, a partir de `desde` (AAAA-MM), ainda não pagos nem pulados
    e no dia que a regra anterior dava, passam para o dia da regra nova. Quantos mudaram. Igual ao realign_recurring da tela."""
    n = 0
    for l in data.get("lancamentos", []):
        ym = str(l.get("competencia") or "")
        if (l.get("recorrencia") != r.get("id") or not re.fullmatch(r"\d{4}-\d{2}", ym) or ym < since or l.get("pago")
                or l.get("pulado") or str(l.get("data") or "")[:10] != recurring_date_ym(before, ym).isoformat()):
            continue
        new_item = recurring_date_ym(r, ym).isoformat()
        if new_item != l.get("data"):
            l["data"] = new_item
            n += 1
    return n


class Accounts(dict):
    """O accounts_map, com a primeira parcela de cada compra parcelada no cartão ({grupo: (a data, o número, o dia da compra)}),
    para o data_caixa. O first_installments da tela."""
    installments = {}


def _installment_num(l):
    m = re.match(r"(\d+)/\d+$", str(l.get("parcela") or ""))
    return int(m[1]) if m else None


def _first_installments(data):
    out = {}
    for l in data.get("lancamentos", []):
        g = l.get("grupo") if l.get("cartao") else None
        k, d = (_installment_num(l), parse_data(l.get("data"))) if g else (None, None)
        if k and d:
            was = out.get(g)
            # o dia da compra é o maior do grupo: a parcela de fevereiro de uma compra do dia 30 fica no 28
            day = max(d.day, was[2]) if was else d.day
            out[g] = (d, k, day) if not was or k < was[1] else (was[0], was[1], day)
    return out


def accounts_map(data):
    """Contas de cada banco, por id. Cada conta é de uma pessoa e pode ter cartão de crédito."""
    accounts = Accounts()
    accounts.installments = _first_installments(data)
    for b in data.get("bancos", []):
        for c in b.get("contas") or []:
            if isinstance(c, dict) and c.get("id"):
                accounts[c["id"]] = dict(c, banco=b.get("id"), banco_nome=b.get("nome", ""))
    return accounts


def invest_account(inv, banks, user_id=""):
    """A conta de um investimento: a escolhida; sem escolha, num banco com várias pessoas, a do terceiro dono dele, senão a de quem usa o
    app (ou a primeira). Igual ao invest_account da tela."""
    b = next((x for x in banks or [] if isinstance(x, dict) and x.get("id") == inv.get("banco")), None)
    cs = [c for c in (b or {}).get("contas") or [] if isinstance(c, dict) and c.get("id")]
    if inv.get("conta") and any(c["id"] == inv["conta"] for c in cs):
        return inv["conta"]
    if len(cs) <= 1:
        return cs[0]["id"] if cs else ""
    who = _strip_accent(inv.get("terceiro") if inv.get("titular") == "terceiros" else (user_id or "").split(" ")[0])
    return next((c for c in cs if who and _strip_accent(c.get("pessoa")) == who), cs[0])["id"]


def bank_and_person(inv, banks, user_id=""):
    """(o banco, de quem é a conta) de um investimento; a pessoa só quando o banco tem conta de mais de uma ("" senão)."""
    b = next((x for x in banks or [] if isinstance(x, dict) and x.get("id") == inv.get("banco")), None)
    if not b:
        return "", ""
    cs = [c for c in b.get("contas") or [] if isinstance(c, dict) and c.get("id")]
    k = next((c for c in cs if c["id"] == invest_account(inv, banks, user_id)), None) if len(cs) > 1 else None
    return b.get("nome", ""), (k or {}).get("pessoa") or ""


def invest_bank(inv, banks, user_id=""):
    """O banco de um investimento no card: com a pessoa da conta quando o banco tem mais de uma (Banco Azul · Ana).
    Igual ao invest_bank da tela."""
    b, p = bank_and_person(inv, banks, user_id)
    return b + (f" · {p}" if p else "")


def account_name(c):
    if not c:
        return ""
    return c.get("banco_nome", "") + (f" · {c['pessoa']}" if c.get("pessoa") else "")


def link_date(l, data):
    """Despesa ligada a um recebimento fixo (plano de saúde descontado do salário): o dia em que o recebimento
    daquele mês entra (o lançado, se já foi lançado; senão o dia do fixo). Igual ao link_date da tela."""
    r = next((x for x in data.get("recorrencias", []) if x.get("id") == l.get("vinculo")), None)
    ym = str(l.get("competencia") or l.get("data") or "")[:7]
    if not r or not re.fullmatch(r"\d{4}-\d{2}", ym):
        return None
    m = next((x for x in data.get("lancamentos", []) if x.get("recorrencia") == r.get("id") and x.get("competencia") == ym), None)
    if m and not m.get("pulado"):
        return parse_data(m.get("data"))
    return recurring_date_ym(r, ym) if active_in(r, ym) else None


def _closing_due(c):
    return int(num(c.get("fechamento")) or 1), int(num(c.get("vencimento")) or 10)


def _due_date(c, d, passed):
    """O vencimento da fatura de uma compra do dia `d`: a que fecha no mês dela ou, se o fechamento já passou, a seguinte."""
    close_day, due_d = _closing_due(c)
    return _month_date(d.year, d.month + (1 if passed else 0) + (1 if due_d <= close_day else 0), due_d)


def _did_close(c, d):
    # Num mês mais curto que o dia do fechamento (fecha 31, compra em 30/11), o último dia do mês é o do fechamento
    return d.day >= min(_closing_due(c)[0], calendar.monthrange(d.year, d.month)[1])


def statement_of(c, d, l=None, first=None):
    """O vencimento da fatura que pega a compra do dia `d` no cartão da conta `c`: do dia do fechamento em diante, a seguinte. As parcelas
    caem uma em cada fatura, e quem diz se é a do mês ou a seguinte é a primeira: o dia 30 vira 28 em fevereiro, e o fechamento do dia 31
    vira 30 em novembro. A parcela que mudou de dia à mão segue a data dela. Igual ao statement_of da tela."""
    k = _installment_num(l) if first else None
    if k:
        d0, k0, day = first
        if _month_date(d0.year, d0.month + k - k0, day) == d:
            return _due_date(c, d, _did_close(c, d0) if d0.day == day else day >= _closing_due(c)[0])
    return _due_date(c, d, _did_close(c, d))


def day_in_statement(c, dc, today):
    """O último dia, até hoje, que cai na fatura do cartão `c` que vence em `dc` (o day_in_statement da tela)."""
    for src in (min(dc, today), dc):
        for n in range(75):
            if statement_of(c, src - timedelta(days=n)) == dc:
                return src - timedelta(days=n)
    return dc


def cash_date(l, accounts, data=None):
    """Dia em que o dinheiro sai ou entra: no cartão, o vencimento da fatura que pega a compra (na paga, o da fatura em que foi
    paga); uma despesa ligada a um recebimento fixo, o dia em que ele entra (precisa dos dados em `data`)."""
    if data is not None and l.get("vinculo") and l.get("tipo") != "receita":
        dv = link_date(l, data)
        if dv:
            return dv
    d = parse_data(l.get("data"))
    if not l.get("cartao"):
        return d
    pays = parse_data(l.get("fatura")) if l.get("pago") else None
    if pays:
        return pays
    c = accounts.get(l.get("conta"))
    if not d or not c or not c.get("cartao"):
        return d
    return statement_of(c, d, l, getattr(accounts, "installments", {}).get(l.get("grupo")))


def paid_day(l, dc):
    """O dia em que um lançamento pago mexeu no saldo: o do caixa (`dc`) ou, pago antes do vencimento, o em que foi
    pago (pago_em). O mês, as categorias e a fatura seguem a data do caixa. O paid_day da tela."""
    p = parse_data(l.get("pago_em"))
    return min(dc, p) if dc and p else dc


def reversal(l):
    """Um recebimento no cartão: a compra devolvida, que desconta da fatura e não entra na conta. No que entrou e saiu do mês, é uma saída a menos. O
    is_reversal da tela."""
    return l.get("tipo") == "receita" and bool(l.get("cartao"))


def without_negative(ent, leaves):
    """(entrou, saiu): a saída que o estorno deixou negativa (ele maior que as compras) conta como entrada."""
    return (ent - leaves, 0.0) if leaves < 0 else (ent, leaves)


# Mudar o Fecha dia do cartão não mexe no que já foi pago: a compra paga guarda o vencimento da fatura em que ficou (fatura), e o que é pago
# antes de vencer guarda o dia (pago_em), para sair do saldo já. O salvar compara com o que estava gravado: só o que passou a pago, ou o
# pago que mudou de data, de conta ou de cartão, ganha a fatura de agora. Se ele chega com outra fatura que não a gravada, é o Desfazer, e
# vale ela.
def _paid_key(l):
    return str(l.get("data") or "")[:10], l.get("conta") or "", bool(l.get("cartao"))


def paid_for(data):
    """{id: (a data, a conta e o cartão; a fatura)} do que está pago."""
    return {l["id"]: (_paid_key(l), l.get("fatura") or "") for l in data.get("lancamentos", [])
            if l.get("pago") and isinstance(l.get("id"), str)}


def old_statements(data):
    """As compras pagas antes não diziam a fatura: ganham a da conta de então (sem olhar o fim do mês nem as
     parcelas), e nenhuma muda de mês."""
    accounts = accounts_map(data)
    for l in data.get("lancamentos", []):
        if l.get("pago") and l.get("cartao") and not l.get("fatura") and not l.get("pulado"):
            c, d = accounts.get(l.get("conta")), parse_data(l.get("data"))
            if d and c and c.get("cartao"):
                l["fatura"] = _due_date(c, d, d.day >= _closing_due(c)[0]).isoformat()


def stamp_paid(data, before, today=None):
    """Ao gravar: a fatura e o pago_em do que mudou desde `antes` (o paid_for do que estava gravado). O stamp_paid da tela."""
    today, accounts = today or date.today(), accounts_map(data)
    for l in data.get("lancamentos", []):
        if not l.get("pago") or l.get("pulado"):
            l.pop("fatura", None)
            l.pop("pago_em", None)
            continue
        was = before.get(l.get("id")) if isinstance(l.get("id"), str) else None
        if was and was[0] == _paid_key(l):
            if was[1] and not l.get("fatura"):  # a página aberta antes da atualização grava sem ela
                l["fatura"] = was[1]
            continue
        if not l.get("fatura") or (was and l["fatura"] == was[1]):
            l.pop("fatura", None)
            if l.get("cartao") and (accounts.get(l.get("conta")) or {}).get("cartao") and parse_data(l.get("data")):
                l["fatura"] = cash_date(l, accounts, data).isoformat()
        dc = cash_date(l, accounts, data)
        if dc and dc > today and not l.get("pago_em"):
            l["pago_em"] = today.isoformat()


def _r2(v):
    """Arredonda como o app (Math.round)."""
    return math.floor(v * 100 + 0.5) / 100 if v >= 0 else -math.floor(-v * 100 + 0.5) / 100


def discounts_of(l):
    """Descontos na fonte de um recebimento (impostos, plano...): saídas no mesmo dia, ligadas ao bruto."""
    if l.get("tipo") != "receita" or l.get("desconto") or not isinstance(l.get("descontos"), list):
        return []
    parts = {p.get("id"): num(p.get("valor")) for p in (l.get("partes") or []) if isinstance(p, dict)}
    out = []
    for x in l["descontos"]:
        if not isinstance(x, dict):
            continue
        if x.get("modo") == "pct":
            base = parts.get(x.get("base"), num(l.get("valor"))) if x.get("base") else num(l.get("valor"))
            v = _r2(base * num(x.get("valor")) / 100)
        else:
            v = _r2(num(x.get("valor")))
        if v > 0:
            out.append({"tipo": "despesa", "descricao": x.get("descricao") or "Desconto", "valor": v,
                        "categoria": x.get("categoria", ""), "conta": l.get("conta", ""), "cartao": False,
                        "data": l.get("data"), "pago": bool(l.get("pago")), "pago_em": l.get("pago_em"), "desconto": True,
                        "pai": l.get("descricao", "")})
    return out


# O Outro do Repetir é o fixo de tantos em tantos meses, guardado com freq "meses" e o cada (24 = a cada 2 anos). O todo mês não tem freq, e
# o todo ano é "anual". O mesmo formato vale no /api/integracao/nova (o CronologIA).
REPEATS = ("nao", "mensal", "anual", "meses")
OTHER_UNTIL = {"dias": 365, "meses": 120}  # a faixa do número do Outro: de 1 a tanto


def other_number(unit, n):
    """O número do Outro (un: dias ou meses), inteiro e na faixa; fora dela, um ValueError que diz qual é."""
    n = 0 if isinstance(n, (bool, str)) else num(n)
    if not 1 <= n <= OTHER_UNTIL[unit] or n != int(n):
        raise ValueError(f"De 1 a {OTHER_UNTIL[unit]} {unit}.")
    return int(n)


def every_months(n):
    """todo mês, todo ano, a cada 3 meses, a cada 2 anos. O every_txt da tela."""
    if n in (1, 12):
        return "todo ano" if n == 12 else "todo mês"
    return f"a cada {n // 12} anos" if n % 12 == 0 else f"a cada {n} meses"


def by_time(t):
    """Depois de um valor, «por mês» no lugar de «todo mês»: 6 usos por ano, 6 usos a cada 6 meses. O by_duration da tela."""
    return re.sub("^todo ", "por ", t)


def months_recurring(r):
    """De quantos em quantos meses o fixo acontece: 1 (todo mês), 12 (todo ano) ou o cada do Outro. O recurring_months da tela."""
    if r.get("freq") == "anual":
        return 12
    try:
        return other_number("meses", r.get("cada")) if r.get("freq") == "meses" else 1
    except ValueError:
        return 1


def repetition(repeats, each=None):
    """O que o fixo guarda do Repetir: {} (mensal), {"freq": "anual"} ou {"freq": "meses", "cada": N}. De 1 em 1 e de 12 em 12
    meses são o todo mês e o todo ano de sempre; fora da faixa, um ValueError que diz qual é."""
    n = other_number("meses", each) if repeats == "meses" else 12 if repeats == "anual" else 1
    return {} if n == 1 else {"freq": "anual"} if n == 12 else {"freq": "meses", "cada": n}


def recurring_when(r):
    """Quando o fixo acontece: todo dia 10; todo ano, dia 10/03; a cada 3 meses, dia 10; a cada 2 anos, dia 10/03."""
    n, day = months_recurring(r), r.get("dia")
    if n == 1:
        return f"todo dia {day}"
    return f"{every_months(n)}, dia {day}" + (f"/{str(r.get('inicio') or '')[5:7]}" if n % 12 == 0 else "")


def active_in(r, ym):
    """A recorrência acontece na competência `ym`? Todo mês; no mês do início, todo ano; ou de tantos em tantos meses,
    contados do início."""
    ini = str(r.get("inicio") or "9999-99")
    if ini > ym or (r.get("fim") and str(r["fim"]) < ym):
        return False
    n = months_recurring(r)
    if n == 1:
        return True
    try:
        return ((int(ym[:4]) - int(ini[:4])) * 12 + int(ym[5:7]) - int(ini[5:7])) % n == 0
    except ValueError:  # um início estragado não acontece em mês nenhum
        return False


def still_valid(r, ym):
    """O fixo ainda acontece depois do mês `ym`? Olha 12 meses à frente, ou uma volta inteira do de 2 anos. O still_valid da tela."""
    return any(active_in(r, _ym_plus(ym, k)) for k in range(1, max(12, months_recurring(r)) + 1))


def month_instances(data, ym):
    """Lançamentos reais mais as ocorrências das recorrências (gastos fixos) da competência `ym`."""
    brl = [l for l in data.get("lancamentos", []) if str(l.get("data") or "")[:7] == ym]
    done = {(l.get("recorrencia"), l.get("competencia")) for l in data.get("lancamentos", []) if l.get("recorrencia")}
    a, m = int(ym[:4]), int(ym[5:7])
    out = list(brl)
    for r in data.get("recorrencias", []):
        if not active_in(r, ym) or (r.get("id"), ym) in done:
            continue
        o = dict(r)
        o.update({"data": recurring_date(r, a, m).isoformat(), "pago": False, "recorrencia": r.get("id"), "competencia": ym})
        out.append(o)
    alive_items = [l for l in out if not l.get("pulado")]
    return alive_items + [d for l in alive_items for d in discounts_of(l)]


# O mês do caixa pode fechar num dia fixo ou no dia em que o salário entra; sem escolha, no último dia. Com o dia 10, «novembro» vai de
# 11/11 a 10/12: a fatura de 3/12 e o salário de 10/12 entram nele. O mês tem o nome de onde fica a maior parte dele: fechando até o dia 15,
# o mês em que começa; depois, o em que termina. As mesmas contas do end_comp e do comp_ym da tela.
CLOSE_MODES = ("ultimo", "dia", "salario")
DEFAULT_CLOSING_DAY = 10


def close_cfg(data):
    """(o modo, o dia, o fixo do salário) do mês do caixa; sem o fixo do salário, o último dia."""
    a = data.get("ajustes") or {}
    mode = a.get("mes_fecha") if a.get("mes_fecha") in CLOSE_MODES else "ultimo"
    if mode == "dia":
        d = a.get("mes_dia")
        return ("dia", int(d) if isinstance(d, int) and not isinstance(d, bool) and 1 <= d <= 28 else DEFAULT_CLOSING_DAY, None)
    if mode == "salario":
        r = next((x for x in data.get("recorrencias", []) if isinstance(x, dict) and x.get("id") == a.get("mes_fixo")
                  and x.get("tipo") == "receita"), None)
        if r:
            return ("salario", max(1, min(31, int(num(r.get("dia"), 1)))), r)
    return ("ultimo", 31, None)


def _ym_from(ym):
    return int(ym[:4]), int(ym[5:7])


def end_comp(data, ym, cfg=None):
    """O último dia do mês `ym` do caixa (com o dia em que fecha)."""
    mode, day, r = cfg or close_cfg(data)
    a, m = _ym_from(ym)
    if mode == "ultimo":
        return _month_date(a, m, 31)
    k = _ym_plus(ym, 1) if day <= 15 else ym
    if mode == "salario":
        x = next((l for l in data.get("lancamentos", []) if l.get("recorrencia") == r.get("id") and l.get("competencia") == k
                  and not l.get("pulado")), None)
        dt = parse_data(x.get("data")) if x else None
        if dt:
            return dt
        return recurring_date_ym(r, k)  # O salário no fim de semana vai para a segunda (ou a sexta)
    return _month_date(*_ym_from(k), day)


def period_start(data, ym, cfg=None):
    """O primeiro dia do mês `ym` do caixa: o dia seguinte ao fim do anterior."""
    return end_comp(data, _ym_plus(ym, -1), cfg) + timedelta(days=1)


def comp_ym(data, dt, cfg=None):
    """O mês do caixa (AAAA-MM) de uma data."""
    cfg = cfg or close_cfg(data)
    ym = dt.isoformat()[:7]
    if cfg[0] == "ultimo":
        return ym
    for k in (_ym_plus(ym, -1), ym):
        if dt <= end_comp(data, k, cfg):
            return k
    return _ym_plus(ym, 1)


def period_instances(data, ini, end):
    """As ocorrências (month_instances) com a data (a da compra ou do fixo) entre ini e fim, os dois inclusive."""
    # O mês antes e o depois também, porque o fim de semana pode levar um fixo para o mês vizinho (o dia 31 num sábado, na segunda depois); os
    # lançamentos de cada mês só aparecem no mês deles, então nada se repete
    out, ym, until = [], _ym_plus(ini.isoformat()[:7], -1), _ym_plus(end.isoformat()[:7], 1)
    while ym <= until:
        for l in month_instances(data, ym):
            dt = parse_data(l.get("data"))
            if dt and ini <= dt <= end:
                out.append(l)
        ym = _ym_plus(ym, 1)
    return out


def date_instances(data, ym):
    """As ocorrências com a data dentro do mês `ym` (AAAA-MM), também o fixo que o dia útil trouxe do mês vizinho. O month_instances
    vai pela competência. O instances_of_date da tela."""
    a, m = _ym_from(ym)
    return period_instances(data, date(a, m, 1), _month_date(a, m, 31))


# O que o app aprende com o uso, sem a IA.
_MONTH_DESC_RE = re.compile(r"\b(?:de |do |da )?(?:janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)\b")
LEARN_LAST, LEARN_MIN, LEARN_PART = 12, 3, 0.8


def description_key(text):
    """A descrição sem o que muda de um mês para outro: os acentos, o mês, os números (a parcela 3/10, o ano) e a pontuação.
    A mesma conta do description_key da tela."""
    t = "".join(c for c in unicodedata.normalize("NFD", str(text or "")) if unicodedata.category(c) != "Mn").lower().strip()
    return " ".join(re.sub(r"[^a-z ]+", " ", _MONTH_DESC_RE.sub(" ", t)).split())


def _most_common(cats):
    account = {}
    for i, c in enumerate(cats):
        n, _ = account.get(c, (0, 0))
        account[c] = (n + 1, i)
    c = max(account, key=lambda k: account[k])  # a mais usada; no empate, a usada por último
    return c, account[c][0]


# A compra separada por categoria (a nota do mercado, do InventarIA): um lançamento para cada uma, todos com a mesma `compra`
PURCHASE_RE = re.compile(r"[A-Za-z0-9_-]{4,40}")
_PAYMENT = ("data", "conta", "cartao", "pago", "pago_em")


def parts_of_purchase(data, l):
    """Os lançamentos do mesmo pagamento: as partes da compra (na mesma parcela), com este. O purchase_parts da tela."""
    if not l.get("compra"):
        return [l]
    return [x for x in data.get("lancamentos", []) if x.get("compra") == l["compra"] and (x.get("parcela") or "") == (l.get("parcela") or "")]


def merge_purchase(ls):
    """Os lançamentos como o banco os vê: as partes de uma compra viram um só, com a soma, o nome e a categoria da maior, pago só com
    todas pagas e elas em `_partes`. O resto fica como está. O merge_purchase da tela."""
    groups, out = {}, []
    for l in ls:
        k = l.get("compra") and (l["compra"], l.get("parcela") or "")
        if not k:
            out.append([l])
        elif k in groups:
            groups[k].append(l)
        else:
            groups[k] = [l]
            out.append(groups[k])
    return [g[0] if len(g) == 1 else dict(max(g, key=lambda x: num(x.get("valor"))), valor=_r2(sum(num(x.get("valor")) for x in g)),
                                          pago=all(x.get("pago") for x in g), _partes=g) for g in out]


def match_purchase(data, l):
    """A compra é um pagamento só: o dia, a conta, o cartão e o pago de uma parte valem para as outras. O match_purchase da tela."""
    for x in parts_of_purchase(data, l):
        if x is l:
            continue
        if any((x.get(k) or "") != (l.get(k) or "") for k in ("data", "conta", "cartao")):
            x.pop("fatura", None)
        for k in _PAYMENT:
            if k in l:
                x[k] = l[k]
            else:
                x.pop(k, None)


def learned_category(data, kind, description):
    """A categoria que a casa costuma dar a um lançamento com esta descrição ("" sem costume): a mais usada nos 12 últimos com a mesma
    chave; sem nenhum, a dos que começam pela mesma palavra (4 letras ou mais), se pelo menos 3 e 80% deles concordam. Os Outros (o
    padrão de quem não escolheu) e os ajustes não ensinam nada. Igual ao learned_category da tela."""
    k = description_key(description)
    if not k:
        return ""
    default_value = "c-outros-receb" if kind == "receita" else "c-outros-gastos"
    cats = {c.get("id") for c in data.get("categorias", []) if c.get("tipo", "despesa") == kind}
    used_items = [(description_key(l.get("descricao")), l.get("categoria")) for l in merge_purchase(data.get("lancamentos", []))
              if l.get("tipo", "despesa") == kind and not l.get("ajuste") and l.get("categoria") in cats and l.get("categoria") != default_value]
    equal = [c for ch, c in used_items if ch == k][-LEARN_LAST:]
    if equal:
        return _most_common(equal)[0]
    p = k.split()[0]
    if len(p) < 4:
        return ""
    similars = [c for ch, c in used_items if ch.split()[:1] == [p]][-LEARN_LAST:]
    if len(similars) >= LEARN_MIN:
        c, n = _most_common(similars)
        if n / len(similars) >= LEARN_PART:
            return c
    return ""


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


NEAR_LIMIT = 0.9  # A partir de 90% do Limite por mês, o Agora avisa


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


def month_limits(data, today=None):
    """As categorias com limite, da que está mais perto dele (ou mais acima) para a mais longe: [{"id", "nome",
    "gasto", "limite", "perto"}], com o gasto do mês do caixa de hoje; perto: chegou a 90%. O month_limits da tela."""
    cats = [c for c in data.get("categorias") or [] if isinstance(c, dict) and cat_limit(c)]
    if not cats:
        return []
    g = expenses_comp(data, comp_ym(data, today or date.today()))
    out = [{"id": c.get("id"), "nome": str(c.get("nome") or ""), "gasto": _r2(g.get(c.get("id"), 0.0)), "limite": cat_limit(c)} for c in cats]
    for x in out:
        x["perto"] = x["gasto"] >= x["limite"] * NEAR_LIMIT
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
    da tela: as contas não pagas que venceram, dos dois meses do caixa antes deste para cá, sem as despesas vinculadas a um recebimento e
    os descontos na fonte, que saem junto com ele."""
    today = today or date.today()
    hi = today.isoformat()
    cfg = close_cfg(data)
    ym = comp_ym(data, today, cfg)
    ini, end = period_start(data, ym, cfg), end_comp(data, ym, cfg)
    start_overdue = period_start(data, _ym_plus(ym, -2), cfg)
    card_list = accounts_map(data)
    r = {"saldo": 0.0, "entrou_mes": 0.0, "saiu_mes": 0.0, "a_receber_mes": 0.0, "a_pagar_mes": 0.0, "atrasado": 0.0}
    for l in data.get("lancamentos", []):
        if l.get("pulado"):
            continue
        dc = cash_date(l, card_list, data)
        if l.get("pago") and dc and paid_day(l, dc).isoformat() <= hi:
            r["saldo"] += num(l.get("valor")) * (1 if l.get("tipo") == "receita" else -1)
            r["saldo"] -= sum(d["valor"] for d in discounts_of(l))
    # movimento do mês: competências deste mês e dos dois anteriores (o cartão empurra a saída para frente)
    for l in _watched_items(data, start_overdue, end):
        if l.get("ajuste"):
            continue
        dc = cash_date(l, card_list, data)
        if not dc:
            continue
        v = num(l.get("valor")) * (-1 if reversal(l) else 1)
        rec = l.get("tipo") == "receita" and not reversal(l)
        paid = bool(l.get("pago"))
        if not paid and not rec and not l.get("vinculo") and not l.get("desconto") and start_overdue <= dc < today:
            r["atrasado"] += v
        if not ini <= dc <= end:
            continue
        if rec:
            r["entrou_mes" if paid else "a_receber_mes"] += v
        else:
            r["saiu_mes" if paid else "a_pagar_mes"] += v
    r["entrou_mes"], r["saiu_mes"] = without_negative(r["entrou_mes"], r["saiu_mes"])
    r["a_receber_mes"], r["a_pagar_mes"] = without_negative(r["a_receber_mes"], r["a_pagar_mes"])
    r["atrasado"] = max(0.0, r["atrasado"])
    out = {k: round(x, 2) for k, x in r.items()}
    out.update(mes=ym, inicio=ini.isoformat(), fim=end.isoformat())
    return out


# ---------------------------------------------------------------- benefícios (Mais › Benefícios)

def add_months(d, n):
    """A mesma data n meses depois; o dia vai até o último do mês (31/01 + 1 mês = 28/02)."""
    m = d.month - 1 + n
    a, m = d.year + m // 12, m % 12 + 1
    return date(a, m, min(d.day, calendar.monthrange(a, m)[1]))


def renewal(renews, each=None):
    """O que o benefício guarda do Renova: {"renova": "mes" | "ano" | "nunca"} ou, no Outro, {"renova": "dias" | "meses", "cada": N}. De 1 em 1 e de
    12 em 12 meses são o mes e o ano; fora da faixa, um ValueError que diz qual é."""
    if renews not in OTHER_UNTIL:
        return {"renova": renews if renews in ("mes", "ano") else "nunca"}
    n = other_number(renews, each)
    return {"renova": {1: "mes", 12: "ano"}[n]} if renews == "meses" and n in (1, 12) else {"renova": renews, "cada": n}


def benefit_step(b):
    """De quanto em quanto tempo o benefício renova: ("meses", 1), ("dias", 15)… ou None, no que não renova."""
    r = b.get("renova")
    if r in ("mes", "ano"):
        return "meses", 1 if r == "mes" else 12
    try:
        return (r, other_number(r, b.get("cada"))) if r in OTHER_UNTIL else None
    except ValueError:
        return None


def renewal_txt(b):
    """todo mês, todo ano, a cada 6 meses, a cada 15 dias; vazio no que não renova. O renewal_txt da tela."""
    unit, n = benefit_step(b) or ("", 0)
    return every_months(n) if unit == "meses" else "todo dia" if n == 1 else f"a cada {n} dias" if n else ""


def benefit_cycle(b, today=None):
    """O período de agora de um benefício: começa em "desde" e renova todo mês, todo ano, de tantos em tantos dias ou meses, ou nunca.
    {"inicio", "fim" (a próxima renovação, ou None), "usado", "restante" (contagem e saldo; vantagem: None), "ate" (o último dia para
    usar o que sobrou: antes de renovar ou da validade), "vencido"}. Igual ao benefit_cycle da tela."""
    today = today or date.today()
    anchor = parse_data(b.get("desde")) or today
    unit, step = benefit_step(b) or ("", 0)
    if unit == "dias":
        start = anchor + timedelta(days=max(0, (today - anchor).days // step) * step)
        end = start + timedelta(days=step)
    elif step:
        k = 0
        while add_months(anchor, (k + 1) * step) <= today:
            k += 1
        start, end = add_months(anchor, k * step), add_months(anchor, (k + 1) * step)
    else:
        start, end = anchor, None
    used = 0.0
    for u in b.get("usos") or []:
        d = parse_data((u or {}).get("data")) if isinstance(u, dict) else None
        if d and d >= start and (end is None or d < end):
            used += num(u.get("qtd"))
    validity = parse_data(b.get("validade"))
    untils = [x for x in (end - timedelta(days=1) if end else None, validity) if x]
    until = min(untils) if untils else None
    account = b.get("tipo") in ("contagem", "saldo")
    return {"inicio": start.isoformat(), "fim": end.isoformat() if end else None, "usado": round(used, 2),
            "restante": round(max(0.0, num(b.get("total")) - used), 2) if account else None,
            "ate": until.isoformat() if until else None, "vencido": bool(validity and validity < today)}


def miles_of(b, today=None):
    """Milhas (miles_of na tela): o saldo de hoje (o do print ou digitado em "saldo_em", menos os resgates depois dele), o próximo lote que vence,
    o próximo nível ({nivel, pede, tem, falta, pct, ja, unidade}) e as trocas da tabela que já dão (da) e a primeira que ainda não dá (falta)."""
    today = today or date.today()
    since = parse_data(b.get("saldo_em"))
    redeemed = 0.0
    for u in b.get("usos") or []:
        d = parse_data(u.get("data")) if isinstance(u, dict) else None
        if d and (since is None or d >= since):
            redeemed += num(u.get("qtd"))
    balance = max(0, round(num(b.get("saldo")) - redeemed))
    batches = []
    for v in b.get("vencem") or []:
        d = parse_data(v.get("data")) if isinstance(v, dict) else None
        q = round(num(v.get("qtd"))) if isinstance(v, dict) else 0
        if d and q > 0 and d >= today:
            batches.append({"qtd": q, "data": d.isoformat()})
    batches.sort(key=lambda x: x["data"])
    p = b.get("proximo") if isinstance(b.get("proximo"), dict) else {}
    asks, has = round(num(p.get("pede"))), round(num(p.get("tem")))
    next_item = None
    if p.get("nivel") and asks > 0:
        next_item = {"nivel": str(p["nivel"]), "pede": asks, "tem": has, "falta": max(0, asks - has),
                   "pct": math.floor(min(100.0, max(0.0, has) / asks * 100) * 10 + 0.5) / 10, "ja": has >= asks,
                   "unidade": "trechos" if p.get("unidade") == "trechos" else "milhas"}
    swaps = sorted(({"nome": str(r["nome"]), "milhas": round(num(r.get("milhas"))), "trecho": str(r.get("trecho") or "")}
                     for r in b.get("resgates") or [] if isinstance(r, dict) and r.get("nome") and num(r.get("milhas")) > 0),
                    key=lambda r: r["milhas"])
    return {"saldo": balance, "vence": batches[0] if batches else None, "proximo": next_item,
            "da": [r for r in swaps if r["milhas"] <= balance], "falta": next((r for r in swaps if r["milhas"] > balance), None)}


def miles_goals(data, today=None):
    """O próximo nível de cada programa de milhas (miles_goals na tela) vira uma oportunidade nos Benefícios."""
    out = []
    for b in data.get("beneficios") or []:
        if isinstance(b, dict) and b.get("tipo") == "milhas" and b.get("id"):
            p = miles_of(b, today)["proximo"]
            if p:
                out.append({"id": "milhas:" + b["id"], "origem": str(b.get("origem") or ""), "tipo": "milhas", "valor": p["pede"],
                            "ganha": p["nivel"], "nivel": True, "milhas": b["id"]})
    return out


# A garantia que o cartão dá a mais (o benefício «Garantia estendida» de uma conta com cartão de crédito), para o InventarIA
WARRANTY_RE = re.compile(r"\b(?:estend|extend|extens|prolong|ampli|dobr)\w*\W+(?:\w+\W+){0,2}garantias?\b"
                         r"|\bgarantias?\W+(?:\w+\W+){0,2}(?:estend|extend|extens|prolong|ampli|dobr|adiciona|a mais\b)")
WARRANTY_MONTHS = 12  # o comum dos cartões: dobra a do fabricante, até 1 ano


def warranty_months(b):
    """Até quantos meses o benefício soma à garantia do fabricante (warranty_months na tela); 0 quando ele não é de garantia."""
    if not isinstance(b, dict) or b.get("tipo") == "milhas" or not WARRANTY_RE.search(_strip_accent(b.get("nome"))):
        return 0
    n = b.get("garantia_meses")
    return n if isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 120 else WARRANTY_MONTHS


def warranty_cards(data, today=None):
    """[{id (a conta), nome, nivel, meses}] dos cartões de crédito com um benefício de garantia que vale hoje, pela ordem do nome."""
    accounts, out = accounts_map(data), {}
    for b in data.get("beneficios") or []:
        months = warranty_months(b)
        cid = str(b.get("origem") or "")[6:] if months and str(b.get("origem") or "").startswith("conta:") else ""
        c = accounts.get(cid)
        if not c or not c.get("cartao") or b.get("cartoes") == ["debito"] or benefit_cycle(b, today)["vencido"]:
            continue
        before = out.get(cid)
        out[cid] = {"id": cid, "nome": account_name(c), "nivel": str(c.get("cartao_nivel") or ""), "meses": max(months, before["meses"] if before else 0)}
    return sorted(out.values(), key=lambda x: (_strip_accent(x["nome"]), x["id"]))


def _ym_plus(ym, n):
    a, m = int(ym[:4]), int(ym[5:7]) - 1 + n
    return f"{a + m // 12:04d}-{m % 12 + 1:02d}"


def invested_in_account(c, bank_id, data, today=None):
    """Quanto a pessoa da conta tem investido no banco: os investimentos ligados à conta e, dos sem conta, os de um terceiro com o nome
    dela, senão os seus. Igual ao invested_in_account da tela."""
    invs = data.get("investimentos") or []
    trd = {_strip_accent(i.get("terceiro")) for i in invs if i.get("titular") == "terceiros"}
    p = _strip_accent(c.get("pessoa"))
    third_party = bool(p) and p in trd
    bank = next((b for b in data.get("bancos") or [] if b.get("id") == bank_id), {}) or {}
    of_bank = {k.get("id") for k in bank.get("contas") or [] if isinstance(k, dict)}
    ind, fix_up = data.get("indices", {}), fix_values(data)
    total = 0.0
    for i in invs:
        if i.get("banco") != bank_id:
            continue
        if i.get("conta") and i["conta"] in of_bank:
            ok = i["conta"] == c.get("id")
        elif third_party:
            ok = i.get("titular") == "terceiros" and _strip_accent(i.get("terceiro")) == p
        else:
            ok = i.get("titular") != "terceiros"
        if ok:
            total += today_value(i, ind, fix_up, today)
    return total


def card_expense(data, account_id, today=None, months=3):
    """O gasto médio por mês no cartão de crédito da conta (gastoCartao na tela); sem o cartão, None."""
    c = accounts_map(data).get(account_id)
    if not c or not c.get("cartao"):
        return None
    return account_expense(data, account_id, ["credito"], today, months)


GOAL_CARDS = ("debito", "credito")


def account_cards(c):
    """Os cartões que a conta tem: o débito (sem o «debito: false») e o crédito (com o cartão)."""
    if not c:
        return []
    return [x for x in GOAL_CARDS if (bool(c.get("cartao")) if x == "credito" else c.get("debito") is not False)]


def card_list(m):
    """A lista dos cartões de uma oportunidade. A de gasto guardada sem a lista é o crédito; a lista vazia é o Nenhum. Igual ao card_list
    da tela."""
    q = m.get("cartoes")
    return q if isinstance(q, list) else ["credito"] if m.get("tipo") == "gasto" else []


def goal_cards(m, c):
    """Os cartões de uma oportunidade, só os que a conta tem (goal_cards na tela)."""
    q = card_list(m)
    has = account_cards(c)
    return [x for x in GOAL_CARDS if x in q and x in has]


def on_cards(q):
    """«no débito», «no crédito», «no débito e no crédito» ou, sem cartão, «na conta» (on_cards na tela)."""
    q = ["credito"] if q is None else q
    if not q:
        return "na conta"
    return "no débito e no crédito" if "debito" in q and "credito" in q else "no débito" if "debito" in q else "no crédito"


def card_names(q):
    """Os cartões de uma oportunidade de investido (card_names na tela)."""
    q = q or []
    return "" if not q else "cartões de débito e crédito" if len(q) > 1 else "cartão de débito" if q[0] == "debito" else "cartão de crédito"


def _not_in_debit(l):
    return bool(l.get("ajuste") or l.get("aporte") or l.get("recorrencia") or l.get("vinculo") or l.get("desconto")
                or l.get("pagamento_fatura") is True or _STATEMENT_PAY.search(_strip_accent(l.get("descricao"))))


def account_expense(data, account_id, card_list, today=None, months=3):
    """O gasto médio por mês nos cartões escolhidos da conta, nos `meses` meses do caixa antes deste. Crédito: as compras (pelo vencimento
    da fatura), sem o pagamento da própria fatura; um estorno desconta. Débito: as despesas da conta fora do cartão, sem os fixos, os
    aportes, os ajustes, os descontos e o pagamento da fatura. Só os meses com algum gasto entram na média; sem nenhum, None. Igual ao
    expense_in_account da tela."""
    today = today or date.today()
    accounts = accounts_map(data)
    cred, deb = "credito" in card_list, "debito" in card_list
    cfg = close_cfg(data)
    ym = comp_ym(data, today, cfg)
    ini, end = period_start(data, _ym_plus(ym, -months), cfg), end_comp(data, _ym_plus(ym, -1), cfg)
    by_month = {}
    for l in _watched_items(data, ini, end):  # a compra de um mês cai na fatura até dois meses depois
        if l.get("conta") != account_id:
            continue
        if l.get("cartao"):
            if not cred or is_statement_payment(l, True):
                continue
            signal = -1 if l.get("tipo") == "receita" else 1
        else:
            if not deb or l.get("tipo") == "receita" or _not_in_debit(l):
                continue
            signal = 1
        dc = cash_date(l, accounts, data)
        if dc and ini <= dc <= end:
            m = comp_ym(data, dc, cfg)
            by_month[m] = by_month.get(m, 0.0) + signal * num(l.get("valor"))
    return round(sum(by_month.values()) / len(by_month), 2) if by_month else None


def recurrence_monthly(r):
    """Quanto um fixo custa por mês (o anual dividido por 12; o de 3 em 3 meses, por 3)."""
    return num(r.get("valor")) / months_recurring(r)


def goals_account(data):
    """O próximo nível de cada conta (Editar banco: Próximo nível e Pede investido) vira uma oportunidade de investir."""
    out = []
    for b in data.get("bancos") or []:
        for c in b.get("contas") or []:
            if isinstance(c, dict) and c.get("id") and c.get("meta_nivel") and num(c.get("meta_valor")) > 0:
                out.append({"id": "nivel:" + c["id"], "origem": "conta:" + c["id"], "tipo": "investido", "valor": num(c["meta_valor"]),
                            "ganha": str(c["meta_nivel"]), "nivel": True})
    return out


def goal_date_range(date_range, each=None):
    """O que a oportunidade guarda do Período: {"periodo": "mes" | "ano"} ou, no Outro, {"periodo": "meses", "cada": N}."""
    r = repetition({"ano": "anual"}.get(date_range, date_range), each)
    return {"periodo": "meses", "cada": r["cada"]} if "cada" in r else {"periodo": "ano" if r else "mes"}


def months_goal(m):
    """De quantos meses é o valor de um gasto ou de um plano: 1 (por mês), 12 (por ano) ou o cada do Outro."""
    return months_recurring({"freq": {"ano": "anual"}.get(m.get("periodo"), m.get("periodo")), "cada": m.get("cada")})


def goal_progress(m, data, today=None):
    """Quanto falta para uma oportunidade. investido: o que a conta tem no banco; gasto: o gasto médio por mês no cartão (o valor por ano,
    ou a cada 3 meses, vira por mês); plano: quanto o plano custa a mais por mês que o fixo de agora. {"tem", "pede", "falta", "pct",
    "ja" (já dá), "sem" (sem como saber: "origem", "cartao", "faturas")}. Igual ao goal_progress da tela."""
    kind, o = m.get("tipo"), str(m.get("origem") or "")
    asks = num(m.get("valor"))
    if kind in ("gasto", "plano"):
        asks /= months_goal(m)
    out = {"tem": None, "pede": _r2(asks), "falta": _r2(asks), "pct": 0.0, "ja": False, "sem": ""}
    if kind in ("investido", "gasto"):
        account = accounts_map(data).get(o[6:]) if o.startswith("conta:") else None
        if not account:
            out["sem"] = "origem"
            return out
        if kind == "investido":
            has = invested_in_account(account, account.get("banco"), data, today)
        else:
            q, all_items = goal_cards(m, account), not card_list(m)
            if not all_items and not q:
                out["sem"] = "cartao"
                return out
            has = account_expense(data, account["id"], list(GOAL_CARDS) if all_items else q, today)
            if has is None:
                out["sem"] = "faturas"
                return out
        out.update(tem=_r2(has), falta=_r2(max(0.0, asks - has)), pct=math.floor(min(100.0, max(0.0, has) / asks * 100) * 10 + 0.5) / 10 if asks > 0 else 0.0, ja=has >= asks)
        return out
    if kind == "milhas":  # o próximo nível de um programa de milhas (miles_goals): as qualificáveis que a pessoa tem
        b = next((x for x in data.get("beneficios") or [] if isinstance(x, dict) and x.get("id") == m.get("milhas")), None)
        p = miles_of(b, today)["proximo"] if b else None
        if not p:
            out["sem"] = "origem"
            return out
        out.update(tem=p["tem"], pede=p["pede"], falta=p["falta"], pct=p["pct"], ja=p["ja"])
        return out
    if kind == "plano":
        r = next((x for x in data.get("recorrencias") or [] if x.get("id") == o[5:]), None) if o.startswith("fixo:") else None
        if not r:
            out["sem"] = "origem"
            return out
        has = recurrence_monthly(r)
        out.update(tem=_r2(has), falta=_r2(max(0.0, asks - has)), ja=asks <= has)
        return out
    out["sem"] = "origem"
    return out


def source_of_benefit(b, data, today=None):
    """De onde vem o benefício (benefit_source na tela): {"tipo": "fixo" | "conta" | "", "nome", "ativa"}. Um fixo
    que não acontece mais (still_valid), ou uma conta que saiu de Bancos, não está mais ativa."""
    today = today or date.today()
    o = str(b.get("origem") or "")
    if o.startswith("fixo:"):
        r = next((x for x in data.get("recorrencias") or [] if x.get("id") == o[5:]), None)
        if not r:
            return {"tipo": "fixo", "nome": "Fixo apagado", "ativa": False}
        return {"tipo": "fixo", "nome": r.get("descricao") or "Fixo", "ativa": still_valid(r, today.isoformat()[:7])}
    if o.startswith("conta:"):
        for bc in data.get("bancos") or []:
            for c in bc.get("contas") or []:
                if c.get("id") == o[6:]:
                    name = bc.get("nome") or "Banco"
                    name += f" · {c['pessoa']}" if c.get("pessoa") else ""
                    name += f" · {c['cartao_nivel']}" if c.get("cartao") and c.get("cartao_nivel") else f" · {c['nivel']}" if c.get("nivel") else ""
                    return {"tipo": "conta", "nome": name, "ativa": True}
        return {"tipo": "conta", "nome": "Conta apagada", "ativa": False}
    return {"tipo": "", "nome": "", "ativa": True}


# O crédito na fatura do cartão que é o pagamento dela mesma (Pagamento online, pagamento recebido, débito automático) não é recebimento: a
# conferência deixa desmarcado, no fim, e o total da fatura não conta. Igual à tela.
_STATEMENT_PAY = re.compile(r"^(pagamento|pagto|pgto)\b|debito automatico|pagamento (recebido|online|da fatura|de fatura|efetuado)")


def _strip_accent(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn").lower().strip()


def majority_card(entry):
    """A leitura é de uma fatura de cartão: mais da metade das linhas no cartão."""
    return sum(1 for x in entry if isinstance(x, dict) and x.get("cartao")) > len(entry) / 2


def is_statement_payment(x, card=False):
    """A IA marcou (pagamento_fatura) ou o nome diz, num recebimento no cartão (ou numa fatura de cartão)."""
    if x.get("pagamento_fatura") is True:
        return True
    return x.get("tipo") == "receita" and (bool(x.get("cartao")) or card) and bool(_STATEMENT_PAY.search(_strip_accent(x.get("descricao"))))


def without_statement_payments(entry):
    """As linhas lidas, sem o pagamento da própria fatura."""
    entry = [x for x in entry or [] if isinstance(x, dict)]
    m = majority_card(entry)
    return [x for x in entry if not is_statement_payment(x, m)]


# Os cartões dos Gráficos, na ordem de fábrica (o CARD_GRAPHS da tela). Os ajustes guardam a ordem da casa (graficos_ordem; vazia, esta) e
# os escondidos (graficos_ocultos), os mesmos em todo aparelho. subiu3: o O que mais subiu contra a média de 3 meses; uso_ia: o custo do mês
# pelo CorrerIA
CARD_GRAPHS = ("resumo", "renda", "subiu", "subiu3", "sobra", "horas", "cartoes", "fluxo", "saldo", "evolucao", "cotas", "uso_ia")
# Os cartões do Agora que mudam de ordem (o NOW_CARDS da tela; o placar, o Procurar e o Resumo ficam fixos no alto), guardados em agora_ordem e
# agora_ocultos, com as mesmas funções
NOW_CARDS = ("horas", "fim", "caixa", "dicas", "avisos")
# Os cartões de cada aba do Relatório (o REL_CARDS da tela), na ordem de sempre: os números (o resumo de cada aba), cada gráfico e cada lista. As
# três abas numa lista só, em relatorio_ordem e relatorio_ocultos, com as mesmas funções; o PDF sai igual à tela
REL_CARDS = {"patrimonio": ("p_resumo", "dinheiro", "bens", "terceiros", "bancos"),
               "graficos": ("g_resumo", "renda", "subiu", "subiu3", "sobra", "horas", "cartoes", "fluxo", "saldo", "evolucao", "imposto", "apontamento"),
               "ob": ("o_resumo", "beneficios", "milhas", "metas", "pos", "pre", "ipca", "promos", "dicas")}
REL_ALL = tuple(x for tab in REL_CARDS.values() for x in tab)


def chart_cards(item_list, all_items=CARD_GRAPHS):
    """Os ids guardados que existem, sem repetir (um desconhecido sai)."""
    return list(dict.fromkeys(x for x in item_list if isinstance(x, str) and x in all_items)) if isinstance(item_list, list) else []


def charts_order(saves, all_items=CARD_GRAPHS):
    """A ordem guardada primeiro; um cartão que ela não tem (um novo) vai para o fim (o charts_sort_order do card-order.js)."""
    stays = chart_cards(saves, all_items)
    return stays + [x for x in all_items if x not in stays]


def charts_to_show(settings, all_items=CARD_GRAPHS):
    """Os cartões dos Gráficos na ordem da casa, sem os escondidos (um novo entra ligado)."""
    aj = settings if isinstance(settings, dict) else {}
    hidden_items = set(chart_cards(aj.get("graficos_ocultos"), all_items))
    return [x for x in charts_order(aj.get("graficos_ordem"), all_items) if x not in hidden_items]


def report_to_show(settings, tab):
    """Os cartões de uma aba do Relatório na ordem da casa, sem os escondidos."""
    aj = settings if isinstance(settings, dict) else {}
    return charts_to_show({"graficos_ordem": aj.get("relatorio_ordem"), "graficos_ocultos": aj.get("relatorio_ocultos")}, REL_CARDS[tab])


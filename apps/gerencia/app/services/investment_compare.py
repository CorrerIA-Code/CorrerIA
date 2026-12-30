"""As contas das oportunidades de investimento (Mais › Invest): o equivalente no CDI, o que passa do alvo e a comparação com o que a pessoa já tem."""
from datetime import date

from services import investment_tax
from services.investment_value import annual_rate
from services.number_text import num, parse_data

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

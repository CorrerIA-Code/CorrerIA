"""Os gráficos que levam a uma ação (Renda comprometida, O que mais subiu, Quanto sobrou, Horas × previsão, Cartões…), cada um com o seu
sinal: ruim, bom ou neutro. As contas são as mesmas da tela (o charts_data, conferido nos testes) e servem aos Gráficos, ao Relatório
(a página e o PDF desenham daqui), à ferramenta indicadores do CorrerIA e aos avisos do agora e do resumo."""
import math
import re
from datetime import date, timedelta

from services import calc
from services import hourly_salary
from integrations import shared_data
from shared import pdf

INCOME_LIMIT = 70.0        # % da renda comprometida: passou, vermelho
RISES = 3                # subiu tantos meses seguidos: vermelho
SURPLUS_GOAL = (10.0, 20.0)  # a faixa boa do quanto sobra da renda
GOOD_STREAK = 3           # tantos meses seguidos sobrando: verde
CARD_LIMIT = 70.0       # % do limite usado: passou, vermelho
ROSE_MIN, ROSE_PCT = 20.0, 10.0  # a categoria que subiu: pelo menos R$ 20 e 10% a mais que no mês anterior
MONTHS = 12                 # Renda comprometida e Quanto sobrou
HOUR_MONTHS = 6
STATEMENT_MONTHS = 6
RANKING = 8                # O que mais subiu: as que mais mudaram
BALANCE_DAYS = 14            # o saldo previsto dos próximos dias (indicadores)
SHORT_MONTHS = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
LONG_MONTHS = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")
FIELDS = ("renda", "descontos", "aportes", "gastos", "fixos", "parcelas", "assinaturas")
# Os gastos por categoria que o CorrerIA compara com as compras do EconomIA («orçamento × realizado»). A categoria diz (o «No CorrerIA» da categoria,
# `indicador`); sem escolha, o nome dela; se o nome não diz, a descrição do gasto.
INDICATORS = ("mercado", "farmacia", "combustivel")
MONTH_NUMBERS = INDICATORS + ("gasto_total", "receita_total")  # Os números de cada mês do mensal, pela data
IND_NAME_LIST = {"mercado": "Mercado", "farmacia": "Farmácia", "combustivel": "Combustível"}
IND_DEFAULTS = {
    "mercado": re.compile(r"\b(?:supermercados?|mercados?|hortifruti|sacolao|atacadao|atacadista|padaria|acougue|quitanda)\b"),
    "farmacia": re.compile(r"\b(?:farmacias?|drogarias?|remedios?)\b"),
    "combustivel": re.compile(r"\b(?:combustivel|combustiveis|gasolina|etanol|diesel|posto|abastecimento)\b"),
}


def r1(v):
    """Uma casa, como o Math.round(v * 10) / 10 da tela."""
    return math.floor(v * 10 + 0.5) / 10


def month_name(ym, short=False):
    m = int(ym[5:7]) - 1
    return f"{SHORT_MONTHS[m]}/{ym[2:4]}" if short else f"{LONG_MONTHS[m]} de {ym[:4]}"


def _cat(d, cid):
    return next((c for c in d.get("categorias") or [] if isinstance(c, dict) and c.get("id") == cid), None)


def is_subscription(d, cid):
    """A categoria Assinaturas (a c-assinaturas ou uma com esse nome): o is_subscription da tela."""
    return cid == "c-assinaturas" or calc._strip_accent((_cat(d, cid) or {}).get("nome")) == "assinaturas"


def _color(c):
    return c if isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c) else ""


# ---------------------------------------------------------------- as contas

def _movs(d, months, cfg, accounts):
    """O que entrou e saiu em cada mês do caixa (pela data do caixa: no cartão, o vencimento da fatura), como o
    entries_between da tela: a renda, os descontos na fonte, os aportes e os gastos (fixos, parcelas e assinaturas)."""
    lim = {y: (calc.period_start(d, y, cfg), calc.end_comp(d, y, cfg)) for y in months}
    out = {y: dict.fromkeys(FIELDS, 0.0) for y in months}
    contributions = {r.get("id") for r in d.get("recorrencias") or [] if isinstance(r, dict) and r.get("aporte") and r.get("id")}
    y, end = calc._ym_plus(min(a for a, _ in lim.values()).isoformat()[:7], -2), calc._ym_plus(max(b for _, b in lim.values()).isoformat()[:7], 1)
    while y <= end:
        for l in calc.month_instances(d, y):
            if l.get("ajuste"):
                continue
            dc = calc.cash_date(l, accounts, d)
            k = next((m for m in months if dc and lim[m][0] <= dc <= lim[m][1]), None)
            if k is None:
                continue
            m, v = out[k], calc.num(l.get("valor"))
            if calc.reversal(l):  # Desconta da fatura
                m["gastos"] -= v
            elif l.get("tipo") == "receita":
                m["renda"] += v
            elif l.get("desconto"):
                m["descontos"] += v
            elif l.get("aporte") or (l.get("recorrencia") and l["recorrencia"] in contributions):
                m["aportes"] += v
            else:
                m["gastos"] += v
                if l.get("recorrencia"):
                    m["assinaturas" if is_subscription(d, l.get("categoria")) else "fixos"] += v
                elif l.get("grupo"):
                    m["parcelas"] += v
        y = calc._ym_plus(y, 1)
    for m in out.values():
        m["renda"], m["gastos"] = calc.without_negative(m["renda"], m["gastos"])
    return {y: {k: calc._r2(v) for k, v in m.items()} for y, m in out.items()}


def _with_movement(item_list, movs):
    """Do primeiro mês com algum movimento em diante (os meses antes do app não contam)."""
    k = next((i for i, x in enumerate(item_list) if any(movs[x["mes"]].values())), len(item_list))
    return item_list[k:]


def _income(movs, months):
    out = []
    for y in months:
        m = movs[y]
        base = calc._r2(m["renda"] - m["descontos"])
        comp = calc._r2(m["fixos"] + m["parcelas"] + m["assinaturas"])
        out.append({"mes": y, "renda": base, "fixos": m["fixos"], "parcelas": m["parcelas"], "assinaturas": m["assinaturas"],
                    "comprometido": comp, "pct": r1(comp / base * 100) if base > 0 else None})
    out = _with_movement(out, movs)
    pcts = [x["pct"] for x in out[-(RISES + 1):]]
    current = out[-1]["pct"] if out else None
    goes_up = len(pcts) == RISES + 1 and None not in pcts and all(pcts[i] < pcts[i + 1] for i in range(RISES))
    reason = "passou" if current is not None and current > INCOME_LIMIT else "subiu" if goes_up else ""
    return {"meses": out, "pct": current, "sinal": "ruim" if reason else "neutro", "motivo": reason}


def _leftover(movs, months):
    out = []
    for y in months:
        m = movs[y]
        base = calc._r2(m["renda"] - m["descontos"])
        was_left = calc._r2(base - m["gastos"])
        out.append({"mes": y, "renda": base, "gastos": m["gastos"], "aportes": m["aportes"], "sobrou": was_left,
                    "pct": r1(was_left / base * 100) if base > 0 else None})
    out = _with_movement(out, movs)
    followed = 0
    for x in reversed(out):
        if x["sobrou"] <= 0:
            break
        followed += 1
    last = out[-1] if out else None
    signal = "ruim" if last and last["sobrou"] < 0 else "bom" if followed >= GOOD_STREAK else "neutro"
    return {"meses": out, "pct": last["pct"] if last else None, "seguidos": followed, "sinal": signal}


def _rose(d, today):
    """O mês contra mês (o mesmo da ferramenta comparar_meses): os gastos por categoria deste mês até hoje contra os do mês
    anterior até o mesmo dia e contra a média dos 3 meses antes (cada um até o mesmo dia)."""
    ym, day = today.isoformat()[:7], today.day
    g = [calc.expenses_categories(d, calc._ym_plus(ym, -k), day) for k in range(4)]
    items = []
    for c in set().union(*g):
        cat = _cat(d, c)
        items.append({"cat": c, "nome": str((cat or {}).get("nome") or "") or "Sem categoria", "cor": _color((cat or {}).get("cor")),
                      "atual": calc._r2(g[0].get(c, 0.0)), "anterior": calc._r2(g[1].get(c, 0.0)),
                      "media": calc._r2((g[1].get(c, 0.0) + g[2].get(c, 0.0) + g[3].get(c, 0.0)) / 3)})
    items.sort(key=lambda x: (calc._strip_accent(x["nome"]), x["cat"]))
    is_uploading = [x for x in items if rose(x)]
    return {"mes": ym, "dia": day, "itens": items, "subindo": len(is_uploading),
            "sinal": "ruim" if is_uploading else "bom" if items else "neutro"}


def rose(x, field="anterior"):
    """A categoria subiu de verdade: pelo menos R$ 20 e 10% a mais que no mês anterior (campo media: que a média de 3 meses)."""
    base = x[field]
    diff = x["atual"] - base
    return diff >= ROSE_MIN and (base <= 0 or diff / base * 100 >= ROSE_PCT)


def _hours(d, today):
    """As horas de cada mês (o Salário por hora ligado) contra a estimativa; no mês de agora, a previsão."""
    e = hourly_salary.state(d, today)
    if not e["pronto"]:
        return None
    months = [{"mes": y, "horas": e["horas"] if y == e["mes"] else hourly_salary.of_month(d, y)}
             for y in (calc._ym_plus(e["mes"], -k) for k in range(HOUR_MONTHS - 1, -1, -1))]
    while len(months) > 1 and not months[0]["horas"]:
        months.pop(0)
    months[-1]["previsao"] = e["previsao"]
    diff = calc._r2(e["previsao"] - e["estimativa"]) if e["fonte"] == "media" else 0.0
    diff = diff if abs(diff) >= 0.5 else 0.0
    return {"meses": months, "estimativa": e["estimativa"], "valor": e["valor"], "previsao": e["previsao"], "fonte": e["fonte"],
            "para": e["para"], "dif_h": diff, "dif_valor": calc._r2(diff * e["valor"]),
            "sinal": "ruim" if diff < 0 else "bom" if diff > 0 else "neutro"}


def card_usage(d, cid):
    """O limite usado: as compras do cartão ainda não pagas (as parcelas que vêm também), a mesma conta do sensor da fatura."""
    s = 0.0
    for l in d.get("lancamentos") or []:
        if l.get("conta") == cid and l.get("cartao") and not l.get("pago") and not l.get("pulado") and not l.get("ajuste"):
            s += (-1 if l.get("tipo") == "receita" else 1) * calc.num(l.get("valor"))
    return max(0.0, calc._r2(s))


def _cards(d, today, accounts):
    """Cada cartão: o limite usado e as faturas de 6 meses (pelo mês do vencimento, a que vem por último ainda aberta)."""
    ym = today.isoformat()[:7]
    months = [calc._ym_plus(ym, k) for k in range(2 - STATEMENT_MONTHS, 2)]
    card_list = [(cid, c) for cid, c in accounts.items() if c.get("cartao")]
    tot = {cid: dict.fromkeys(months, 0.0) for cid, _ in card_list}
    y = calc._ym_plus(months[0], -2)
    while y <= months[-1]:
        for l in calc.month_instances(d, y):
            if l.get("conta") not in tot or not l.get("cartao") or l.get("ajuste"):
                continue
            dc = calc.cash_date(l, accounts, d)
            k = dc.isoformat()[:7] if dc else ""
            if k in tot[l["conta"]]:
                tot[l["conta"]][k] += (-1 if l.get("tipo") == "receita" else 1) * calc.num(l.get("valor"))
        y = calc._ym_plus(y, 1)
    out = []
    for cid, c in card_list:
        lim, used = calc._r2(calc.num(c.get("limite"))), card_usage(d, cid)
        fat = [{"mes": m, "total": calc._r2(tot[cid][m])} for m in months]
        if lim <= 0 and not any(f["total"] for f in fat):
            continue
        out.append({"id": cid, "nome": calc.account_name(c), "limite": max(0.0, lim), "usado": used,
                    "pct": r1(used / lim * 100) if lim > 0 else None, "faturas": fat})
    pcts = [x["pct"] for x in out if x["pct"] is not None]
    worst = max(pcts) if pcts else None
    return {"cartoes": out, "pior": worst, "sinal": "ruim" if worst is not None and worst > CARD_LIMIT else "neutro"}


def data(d, today=None):
    """Tudo o que os Gráficos mostram (os 5 novos): a mesma estrutura do charts_data da tela."""
    today = today or date.today()
    cfg, accounts = calc.close_cfg(d), calc.accounts_map(d)
    ym = calc.comp_ym(d, today, cfg)
    months = [calc._ym_plus(ym, -k) for k in range(MONTHS, -1, -1)]  # 12 fechados e o de agora
    movs = _movs(d, months, cfg, accounts)
    return {"mes": ym, "renda": _income(movs, months[1:]), "sobra": _leftover(movs, months[:-1]), "subiu": _rose(d, today),
            "horas": _hours(d, today), "cartoes": _cards(d, today, accounts)}


# ---------------------------------------------------------------- os textos

def _brl(v, homes=0):
    return calc.fmt_brl(v, homes)


def _pct(v):
    return f"{calc.fmt_pct(v)}%"


def income_text(r):
    m = r["meses"][-1] if r["meses"] else None
    if not m or m["pct"] is None:
        return ""
    base = f"{_brl(m['comprometido'])} de {_brl(m['renda'])} em fixos, parcelas e assinaturas"
    if r["motivo"] == "passou":
        return f"{base}: passou de {_pct(INCOME_LIMIT)} da renda"
    if r["motivo"] == "subiu":
        return f"{base}: subiu {RISES} meses seguidos"
    return base


def leftover_text(s):
    m = s["meses"][-1] if s["meses"] else None
    if not m:
        return ""
    month = LONG_MONTHS[int(m["mes"][5:7]) - 1]
    if m["sobrou"] < 0:
        return f"{month.capitalize()} fechou no vermelho: faltaram {_brl(-m['sobrou'])}"
    t = f"Em {month}, sobrou {_brl(m['sobrou'])}" + (f" ({_pct(m['pct'])} da renda)" if m["pct"] is not None else "")
    return t + (f"; {s['seguidos']} meses seguidos sobrando" if s["seguidos"] >= GOOD_STREAK else "")


def hours_text(h):
    if not h:
        return ""
    to = LONG_MONTHS[int(h["para"][5:7]) - 1]
    if h["dif_h"] < 0:
        return f"Previsão de {hourly_salary.fmt_h(h['previsao'])} h, {hourly_salary.fmt_h(-h['dif_h'])} h abaixo da estimativa: o salário de {to} vem {_brl(-h['dif_valor'])} menor"
    if h["dif_h"] > 0:
        return f"Previsão de {hourly_salary.fmt_h(h['previsao'])} h, {hourly_salary.fmt_h(h['dif_h'])} h acima da estimativa: o salário de {to} vem {_brl(h['dif_valor'])} maior"
    return f"Previsão de {hourly_salary.fmt_h(h['previsao'])} h; você estimou {hourly_salary.fmt_h(h['estimativa'])} h"


def _worst_card(c):
    return max((x for x in c["cartoes"] if x["pct"] is not None), key=lambda x: x["pct"], default=None)


def card_text(c):
    x = _worst_card(c)
    if not x:
        return ""
    return f"{x['nome']}: {_brl(x['usado'])} de {_brl(x['limite'])}" + (f", passou de {_pct(CARD_LIMIT)}" if x["pct"] > CARD_LIMIT else "")


def rose_text(s, field="anterior"):
    sub = sorted((x for x in s["itens"] if rose(x, field)), key=lambda x: -(x["atual"] - x[field]))
    return ", ".join(f"{x['nome']} +{_brl(x['atual'] - x[field])}" for x in sub[:3])


def signals(d, today=None, g=None):
    """Os sinais vermelhos da Renda comprometida, do Quanto sobrou e dos Cartões, para o agora (o Hoje do CorrerIA) e o
    resumo (as rondas e a Conversa): [{id, titulo, texto}]."""
    g = g or data(d, today)
    out = []
    r = g["renda"]
    if r["sinal"] == "ruim":
        out.append({"id": "renda", "titulo": f"Renda comprometida em {_pct(r['pct'])}", "texto": income_text(r)})
    s = g["sobra"]
    if s["sinal"] == "ruim":
        m = s["meses"][-1]
        out.append({"id": "sobra", "titulo": f"{LONG_MONTHS[int(m['mes'][5:7]) - 1].capitalize()} fechou no vermelho",
                    "texto": f"Saiu {_brl(m['gastos'])} e entrou {_brl(m['renda'])}: faltaram {_brl(-m['sobrou'])}"})
    for x in g["cartoes"]["cartoes"]:
        if x["pct"] is not None and x["pct"] > CARD_LIMIT:
            out.append({"id": "cartao", "titulo": f"Cartão {x['nome']} com {_pct(x['pct'])} do limite",
                        "texto": f"{_brl(x['usado'])} de {_brl(x['limite'])} usados"})
    return out


def signals_text(item_list):
    """As linhas do resumo (o gerencia_resumo das rondas e a Conversa)."""
    if not item_list:
        return ""
    return "\n".join(["Sinais dos gráficos (precisam de atenção):"] + [f"- {x['titulo']}: {x['texto']}" for x in item_list])


# ---------------------------------------------------------------- indicadores (CorrerIA)

def indicator_of(d, l):
    """mercado, farmacia, combustivel ou None: o «No CorrerIA» da categoria; sem escolha, o nome dela; senão, a descrição."""
    cat = _cat(d, l.get("categoria")) or {}
    esc = cat.get("indicador")
    if esc in INDICATORS:
        return esc
    if esc == "nenhum":
        return None
    # Na compra separada, a descrição é a loja («Mercado Lume») e a categoria já diz o que é a parte
    for source in (cat.get("nome"), "" if l.get("compra") and cat else l.get("descricao")):
        t = calc._strip_accent(source)
        for k in INDICATORS:
            if t and IND_DEFAULTS[k].search(t):
                return k
    return None


def expenses_indices(d, ym, until_day=31):
    """Os gastos do mês (os do mês contra mês) de mercado, farmácia e combustível; E o total dos gastos (os mesmos, de todas as categorias) e dos
    recebimentos do mês, pela data e até o mesmo dia (o «estou gastando mais?» e o Orçamento × realizado do CorrerIA)."""
    out = dict.fromkeys(MONTH_NUMBERS, 0.0)
    for l in calc.date_instances(d, ym):
        v = calc.num(l.get("valor"))
        if calc.counts_in_month(l, ym, until_day):
            out["gasto_total"] += v
            k = indicator_of(d, l)
            if k:
                out[k] += v
        elif l.get("tipo") == "receita" and not l.get("ajuste") and calc.counts_in_month(dict(l, tipo="despesa"), ym, until_day):
            if calc.reversal(l):  # A compra devolvida é um gasto a menos
                out["gasto_total"] -= v
            else:
                out["receita_total"] += v
    out["receita_total"], out["gasto_total"] = calc.without_negative(out["receita_total"], out["gasto_total"])
    return {k: calc._r2(v) for k, v in out.items()}


def expected_balance(d, today=None, days=BALANCE_DAYS):
    """O saldo em caixa de hoje e dos próximos dias, com o que entra e sai em cada um (pela data do caixa). O que venceu e não foi pago (dos dois
    meses do caixa antes deste para cá, os recebimentos também) conta hoje, como no saldo previsto do fim do mês (o expected_balance da tela)."""
    today = today or date.today()
    cfg = calc.close_cfg(d)
    accounts, end = calc.accounts_map(d), today + timedelta(days=days)
    ini = calc.period_start(d, calc._ym_plus(calc.comp_ym(d, today, cfg), -2), cfg)
    mov = {}
    for l in calc._watched_items(d, ini, end):
        dc = calc.cash_date(l, accounts, d)
        if l.get("pago"):
            dc = calc.paid_day(l, dc)  # O que foi pago antes de vencer já saiu do saldo
        if not dc or dc > end or (dc <= today if l.get("pago") else dc < ini):
            continue
        dc = max(dc, today)
        mov[dc] = mov.get(dc, 0.0) + (1 if l.get("tipo") == "receita" else -1) * calc.num(l.get("valor"))
    cx = calc.box(d, today)
    balance, out = cx["saldo"], []
    for k in range(days + 1):
        day = today + timedelta(days=k)
        balance += mov.get(day, 0.0)
        out.append({"dia": day.isoformat(), "saldo": calc._r2(balance)})
    return {"atrasado": cx["atrasado"], "dias": out}


def _dd_mm(day):
    return f"{day[8:10]}/{day[5:7]}"


def has_box(d):
    """O has_box da tela: algum lançamento ou fixo."""
    return bool(d.get("lancamentos") or d.get("recorrencias"))


def month_cash(d, today=None):
    """O sinal do Saldo em caixa, pelo saldo de cada dia, de hoje ao fim do mês do caixa (o que está lançado e os fixos; o que venceu e não
    foi pago conta hoje): o primeiro dia negativo é ruim, «O caixa fica negativo em 20/12»; senão, bom. fim: o saldo no último dia. Igual
    ao month_cash da tela."""
    today = today or date.today()
    cfg = calc.close_cfg(d)
    ym = calc.comp_ym(d, today, cfg)
    days = expected_balance(d, today, max(0, (calc.end_comp(d, ym, cfg) - today).days))["dias"]
    neg = next((x["dia"] for x in days if x["saldo"] < -0.004), None)
    return {"mes": ym, "fim": days[-1]["saldo"], "negativo_em": neg, "sinal": "ruim" if neg else "bom",
            "texto": f"O caixa fica negativo em {_dd_mm(neg)}" if neg else "O caixa fecha o mês positivo"}


def end_balances(d, months):
    """O saldo em caixa no fim de cada mês do caixa: {mes: saldo} (a coluna Saldo do Fluxo de caixa mensal)."""
    cfg = calc.close_cfg(d)
    return {m: calc._r2(calc.box(d, calc.end_comp(d, m, cfg))["saldo"]) for m in months}


DATA_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


def net_worth_change(d, field="meu"):
    """Quanto o patrimônio subiu ou caiu em 12 meses, pelo histórico (campo: meu, total ou terceiros): o último ponto contra o último de um
    ano antes; com menos de um ano, contra o primeiro (de outro mês). None sem base. Igual ao net_worth_change da tela."""
    pts = sorted((p["d"][:10], calc.num(p.get(field, p.get("total") if field == "meu" else 0))) for p in d.get("historico") or []
                 if isinstance(p, dict) and isinstance(p.get("d"), str) and DATA_RE.match(p["d"]))
    if len(pts) < 2:
        return None
    end_d, end_v = pts[-1]
    target = f"{int(end_d[:4]) - 1}{end_d[4:]}"
    base_d, base_v = next((p for p in reversed(pts) if p[0] <= target), pts[0])
    months = (int(end_d[:4]) - int(base_d[:4])) * 12 + int(end_d[5:7]) - int(base_d[5:7])
    if months < 1 or base_v <= 0:
        return None
    pct = r1((end_v - base_v) / base_v * 100)
    when = f"em {months} {'mês' if months == 1 else 'meses'}"
    if pct > 0:
        return {"pct": pct, "meses": months, "sinal": "bom", "texto": f"Subiu {_pct(pct)} {when}"}
    if pct < 0:
        return {"pct": pct, "meses": months, "sinal": "ruim", "texto": f"Caiu {_pct(-pct)} {when}"}
    return {"pct": pct, "meses": months, "sinal": "neutro", "texto": f"Ficou igual {when}"}


def bills_14_days(d, today, sp):
    """As contas a pagar até daqui a 14 dias (as do CronologIA: integracao.listar), as atrasadas também, o total e as próximas. Ruim com
    alguma atrasada ou se o caixa não cobre (o saldo_previsto sp fica negativo); senão, bom."""
    item_list = shared_data.list_items(d, today, today + timedelta(days=BALANCE_DAYS), today)["contas"]
    open_ones = [c for c in item_list if not c["pago"] and c["valor"] > 0]
    atr = [c for c in open_ones if c["atrasada"]]
    nxt = [c for c in open_ones if not c["atrasada"]]
    neg = next((x["dia"] for x in sp["dias"] if x["saldo"] < -0.004), None)
    parts = []
    if atr:
        parts.append(f"{len(atr)} {'atrasada' if len(atr) == 1 else 'atrasadas'} ({_brl(sum(c['valor'] for c in atr))})")
    if neg:
        parts.append(f"o caixa fica negativo em {_dd_mm(neg)}")
    if nxt:
        parts.append(", ".join(f"{_cut(c['descricao'], 22)} {_dd_mm(c['vencimento'])} {_brl(c['valor'])}" for c in nxt[:3])
                      + (f" e mais {len(nxt) - 3}" if len(nxt) > 3 else ""))
    return {"id": "contas_14_dias", "titulo": "Contas em 14 dias", "valor": calc._r2(sum(c["valor"] for c in open_ones)), "unidade": "R$",
            "sinal": "ruim" if atr or neg else "bom", "detalhe": _cut("; ".join(parts), 200) or "nenhuma conta vence nos próximos 14 dias"}


def subscriptions_month(d, ym):
    """As assinaturas do mês pela data da cobrança (os fixos da categoria Assinaturas, lançados ou não): [(nome,
    R$)], da maior para a menor."""
    out = {}
    for l in calc.date_instances(d, ym):
        if l.get("recorrencia") and is_subscription(d, l.get("categoria")) and calc.counts_in_month(l, ym):
            k = str(l.get("descricao") or "Assinatura")
            out[k] = out.get(k, 0.0) + calc.num(l.get("valor"))
    return sorted(((k, calc._r2(v)) for k, v in out.items()), key=lambda x: (-x[1], x[0]))


def _month_usage(usage, ym):
    m = (usage or {}).get("meses", {}).get(ym) or {}
    ps = [x.get("pct") for x in m.values() if isinstance(x, dict) and isinstance(x.get("pct"), (int, float))]
    return max(ps) if ps else None


def compact_charts(d, today, g, usage=None):
    """Os números de cada gráfico dos Gráficos, curtos (no máximo 24 pontos), para a Conversa do CorrerIA analisar."""
    r, s, sub, h, c = g["renda"], g["sobra"], g["subiu"], g["horas"], g["cartoes"]
    out = [
        {"id": "renda_comprometida", "titulo": "Renda comprometida", "sinal": r["sinal"],
         "pergunta": "Quanto da renda já vai embora em fixos, parcelas e assinaturas, e se isso está subindo",
         "serie": [{"mes": x["mes"], "pct": x["pct"], "fixos": round(x["fixos"]), "parcelas": round(x["parcelas"]),
                    "assinaturas": round(x["assinaturas"]), "renda": round(x["renda"])} for x in r["meses"]]},
        {"id": "o_que_mais_subiu", "titulo": "O que mais subiu", "sinal": sub["sinal"],
         "pergunta": f"Que categorias de gasto subiram neste mês (até o dia {sub['dia']}) contra o mês anterior e a média de 3 meses",
         "serie": [{"categoria": x["nome"], "atual": round(x["atual"]), "anterior": round(x["anterior"]), "media": round(x["media"])}
                   for x in sorted(sub["itens"], key=lambda x: -abs(x["atual"] - x["anterior"]))[:RANKING]]},
        {"id": "quanto_sobrou", "titulo": "Quanto sobrou", "sinal": s["sinal"],
         "pergunta": f"Quanto da renda sobrou em cada mês fechado (a meta é de {calc.fmt_pct(SURPLUS_GOAL[0])}% a {calc.fmt_pct(SURPLUS_GOAL[1])}%)",
         "serie": [{"mes": x["mes"], "pct": x["pct"], "sobrou": round(x["sobrou"])} for x in s["meses"]]},
    ]
    if h:
        out.append({"id": "horas", "titulo": "Horas × previsão", "sinal": h["sinal"],
                    "pergunta": f"As horas trabalhadas de cada mês contra a estimativa de {hourly_salary.fmt_h(h['estimativa'])} h; o salário é a hora vezes as horas",
                    "serie": [dict(x) for x in h["meses"]]})
    if c["cartoes"]:
        out.append({"id": "cartoes", "titulo": "Cartões", "sinal": c["sinal"],
                    "pergunta": "Quanto do limite de cada cartão está usado e as faturas dos últimos meses",
                    "serie": [{"cartao": x["nome"], "uso_pct": x["pct"], "usado": round(x["usado"]), "limite": round(x["limite"]),
                               "faturas": [round(f["total"]) for f in x["faturas"]]} for x in c["cartoes"][:6]]})
    out.append({"id": "fluxo", "titulo": "Fluxo de caixa mensal", "sinal": "neutro",
                "pergunta": "Quanto entrou (menos os descontos na fonte), saiu em gastos e foi para os investimentos em cada mês fechado",
                "serie": [{"mes": x["mes"], "entrou": round(x["renda"]), "saiu": round(x["gastos"]), "aportes": round(x["aportes"])} for x in s["meses"]]})
    if has_box(d):  # O Saldo em caixa com o sinal (o month_cash)
        cm = month_cash(d, today)
        end = {"mes": cm["mes"], "saldo": round(cm["fim"]), "previsto": True, **({"negativo_em": cm["negativo_em"]} if cm["negativo_em"] else {})}
        out.append({"id": "saldo_caixa", "titulo": "Saldo em caixa", "sinal": cm["sinal"],
                    "pergunta": "O saldo em caixa no fim de cada mês; o último, o previsto pelo lançado (negativo_em: quando fica negativo)",
                    "serie": [{"mes": m, "saldo": round(v)} for m, v in end_balances(d, [x["mes"] for x in s["meses"]]).items()] + [end]})
    hist = trend(d)
    if hist:
        v = net_worth_change(d)
        out.append({"id": "patrimonio", "titulo": "Evolução do patrimônio", "sinal": v["sinal"] if v else "neutro",
                    "pergunta": "O patrimônio (os investimentos seus) no fim de cada mês" + (f"; {v['texto'].lower()}" if v else ""),
                    "serie": hist[-MONTHS:]})
    if usage:
        pts = [{"mes": m, "pct": _month_usage(usage, m)} for m in sorted((usage.get("meses") or {}))[-MONTHS:]]
        if pts:
            out.append({"id": "uso_limite", "titulo": "Uso do limite (o pior cartão)", "sinal": c["sinal"],
                        "pergunta": "O uso do limite do cartão mais usado, mês a mês", "serie": pts})
    return out


def trend(d):
    """O patrimônio no último ponto de cada mês do histórico (os seus investimentos)."""
    by = {}
    for p in d.get("historico") or []:
        if isinstance(p, dict) and isinstance(p.get("d"), str) and len(p["d"]) >= 7:
            by[p["d"][:7]] = round(calc.num(p.get("meu", p.get("total"))))
    return [{"mes": m, "valor": v} for m, v in sorted(by.items())]


def indicators(d, today=None, usage=None, with_charts=False):
    """A ferramenta indicadores do CorrerIA: {app, em, itens, mensal, saldo_previsto[, graficos]}. As contas dos próximos 14 dias, as assinaturas do
    mês e, no mensal, o total dos gastos e dos recebimentos; sem as categorias (o CorrerIA não as lia)."""
    today = today or date.today()
    g = data(d, today)
    r, s, sub, c = g["renda"], g["sobra"], g["subiu"], g["cartoes"]
    items = []
    if r["pct"] is not None:
        items.append({"id": "renda_comprometida_pct", "titulo": "Renda comprometida", "valor": r["pct"], "unidade": "%",
                      "sinal": r["sinal"], "detalhe": income_text(r)})
    f = calc.month_end(d, today)
    if f["entra"] or f["sai"] or f["dia_a_dia"]:
        res = f["resultado"]
        items.append({"id": "saldo_previsto_mes", "titulo": "Fim do mês", "valor": res, "unidade": "R$",
                      "sinal": "ruim" if res < 0 else "bom",
                      "detalhe": f"{'vai faltar' if res < 0 else 'vai sobrar'} {_brl(abs(res))} em {LONG_MONTHS[int(f['mes'][5:7]) - 1]}"})
    if s["pct"] is not None:
        items.append({"id": "poupanca_pct", "titulo": "Quanto sobrou", "valor": s["pct"], "unidade": "%", "sinal": s["sinal"],
                      "detalhe": leftover_text(s)})
    if c["pior"] is not None:
        items.append({"id": "cartao_uso_pct", "titulo": "Uso do limite do cartão", "valor": c["pior"], "unidade": "%",
                      "sinal": c["sinal"], "detalhe": card_text(c)})
    if sub["itens"]:
        items.append({"id": "categorias_subindo", "titulo": "Categorias subindo", "valor": sub["subindo"], "unidade": "categorias",
                      "sinal": sub["sinal"], "detalhe": rose_text(sub) or "nenhuma subiu mais de R$ 20 e 10%"})
    sp = expected_balance(d, today)
    if has_box(d):
        items.append(bills_14_days(d, today, sp))
    ym_cal = today.isoformat()[:7]
    sig = subscriptions_month(d, ym_cal)
    if sig:
        items.append({"id": "assinaturas_mes", "titulo": "Assinaturas do mês", "valor": calc._r2(sum(v for _, v in sig)), "unidade": "R$",
                      "sinal": "neutro", "detalhe": ", ".join(f"{_cut(n, 22)} {_brl(v, 2)}" for n, v in sig[:4])
                      + (f" e mais {len(sig) - 4}" if len(sig) > 4 else "")})
    rm = {x["mes"]: x["pct"] for x in r["meses"]}
    sm = {x["mes"]: x["pct"] for x in s["meses"]}
    monthly = []
    for k in range(MONTHS - 1, -1, -1):
        m = calc._ym_plus(ym_cal, -k)
        x = {"mes": m}
        if m in rm and rm[m] is not None:
            x["renda_comprometida_pct"] = rm[m]
        if m in sm and sm[m] is not None:
            x["poupanca_pct"] = sm[m]
        x.update(expenses_indices(d, m, today.day if m == ym_cal else 31))
        u = _month_usage(usage, m)
        if u is not None:
            x["cartao_uso_pct"] = u
        if m == ym_cal:
            x["parcial"] = True
        monthly.append(x)
    while len(monthly) > 1 and set(monthly[0]) <= {"mes", *MONTH_NUMBERS} and not any(monthly[0][k] for k in MONTH_NUMBERS):
        monthly.pop(0)  # os meses antes do app
    out = {"app": "gerencia", "em": today.isoformat(), "itens": items, "mensal": monthly, "saldo_previsto": sp}
    if with_charts:
        out["graficos"] = compact_charts(d, today, g, usage)
    return out


# ---------------------------------------------------------------- o log do uso do limite (/data/cartoes_uso.json)

USAGE_MONTHS = 36


def record_usage(usage, g, today):
    """Guarda o uso do limite de cada cartão no mês de hoje (o último valor e o maior); True se mudou. Fica com 36 meses."""
    if not isinstance(usage.get("meses"), dict):
        usage["meses"] = {}
    months = usage["meses"]
    ym, changed = today.isoformat()[:7], False
    current = months.setdefault(ym, {})
    for x in g["cartoes"]["cartoes"]:
        if x["pct"] is None:
            continue
        before = current.get(x["id"]) if isinstance(current.get(x["id"]), dict) else {}
        new_item = {"pct": x["pct"], "pico": max(x["pct"], calc.num(before.get("pico"), x["pct"])), "usado": x["usado"], "limite": x["limite"]}
        if before != new_item:
            current[x["id"]] = new_item
            changed = True
    if not current:
        del months[ym]
    for stale in sorted(months)[:-USAGE_MONTHS]:
        del months[stale]
        changed = True
    return changed


def screen_usage(usage, account_ids=None):
    """O log para a tela: {mes: {conta: pct}}, só dos cartões que existem."""
    out = {}
    for m, v in sorted(((usage or {}).get("meses") or {}).items()):
        if isinstance(v, dict):
            x = {k: y.get("pct") for k, y in v.items() if isinstance(y, dict) and isinstance(y.get("pct"), (int, float))
                 and (account_ids is None or k in account_ids)}
            if x:
                out[m] = x
    return out


# ---------------------------------------------------------------- o desenho (o bars_g, o row_g e o diverging_g da tela)
# Cada gráfico vira uma lista de formas; a página do relatório as escreve em SVG, e o PDF, com o pdf.py. As cores pelo nome: a (a do app),
# ruim, bom, mut, linha, txt e as fixas das pilhas. Na página, o desenho tem a largura do cartão, com a letra sempre de 12 px; no PDF, 360 e
# a letra de 11. A margem da escala é a do número mais largo, e o mês e o número que não cabem são pulados.
W, FONT, PDF_FONT = 360, 12, 11
UNITS = ((1e9, " bi"), (1e6, " mi"), (1e3, " mil"))


def step(x):
    """O nice_step da tela: 1, 2, 2,5, 5 ou 10 vezes uma potência de 10."""
    if x <= 0:
        return 1
    p = 10 ** math.floor(math.log10(x))
    f = x / p
    return (1 if f <= 1 else 2 if f <= 2 else 2.5 if f <= 2.5 else 5 if f <= 5 else 10) * p


def _strip_zeros(v, homes):
    t = calc.fmt_num(v, homes)
    return t.rstrip("0").rstrip(",") if "," in t else t


def compact(v):
    """«845», «1,5 mil», «2,3 mi»: o compacto da tela."""
    a = abs(v)
    u, name = (1, "") if a < 999.5 else next((x for x in UNITS if a >= x[0] * 0.99995), UNITS[-1])
    t = _strip_zeros(a / u, 1 if name else 0)
    return ("−" if v < 0 and t != "0" else "") + t + name


def axis(v, st):
    """O número da escala, com as casas que o passo pede (de 2,5 em 2,5: «2,5», e não «2»), para ser o valor da linha."""
    a = abs(v)
    u, name = next((x for x in UNITS if a >= x[0] - 1e-6), (1, ""))
    homes = next((c for c in range(3) if abs(st / u * 10 ** c - round(st / u * 10 ** c)) < 1e-6), 3)
    return ("−" if v < -1e-9 else "") + _strip_zeros(a / u, homes) + name


def axis_pct(v, st):
    return axis(v, st) + "%"


def axis_h(v, st):
    return axis(v, st) + " h"


def _numbers(labels, values, axis):
    """O que o leitor de tela lê do desenho: cada mês com o número dele («nov, R$ 1.200; dez, R$ 900»)."""
    say = {axis_pct: lambda v: f"{calc.fmt_num(v, 0)}%", axis_h: lambda v: f"{hourly_salary.fmt_h(v)} h"}.get(axis, lambda v: calc.fmt_brl(v, 0))
    return "; ".join(f"{r}, {say(v)}" for r, v in zip(labels, values) if v is not None)


def _jump(texts, gap, letter):
    """De quantos em quantos os textos cabem lado a lado, cada um num vão (1: todos)."""
    return max(1, math.ceil((max((pdf.width(t, letter, True) for t in texts if t), default=0) + 4) / gap))


def _margin(brands, letter, ref=""):
    """A margem da escala: a do número mais largo (o da referência também), com o espaço até o gráfico."""
    return math.ceil(max([pdf.width(t, letter) for _, t in brands] + [pdf.width(ref, letter, True)])) + 8


def bars(labels, batteries, H=170, axis=axis, ref=None, top=None, emphasis=None, dash_line=(), W=W, letter=PDF_FONT):
    """Barras empilhadas por mês. pilhas: [[(valor, cor)],...] de baixo para cima; ref: (valor, texto, cor) numa linha tracejada, com o texto na
    escala; topo: o texto em cima de cada barra; destaque: o índice do mês de agora; tracejar: os índices previstos."""
    pr, pt, pb = 6, 16, 20
    n = max(1, len(labels))
    mx = max([sum(v for v, _ in p) for p in batteries] + [ref[0] if ref else 0, 1])
    st = step(mx / 3)
    top_edge = math.ceil(mx / st) * st
    y = lambda v: pt + (1 - v / top_edge) * (H - pt - pb)  # noqa: E731
    brands = [(k * st, axis(k * st, st)) for k in range(round(top_edge / st) + 1)]
    pl = _margin(brands, letter, ref[1] if ref else "")
    f = []
    for v, t in brands:
        f.append(("lin", pl, y(v), W - pr, y(v), "linha", 1, False))
        if not ref or abs(y(v) - y(ref[0])) >= letter:  # o número que encostaria no da referência sai
            f.append(("txt", pl - 6, y(v) + 4, t, letter, "mut", "direita", False))
    strip = (W - pl - pr) / n
    bw = min(22, strip * 0.62)
    sums = []
    for i, p in enumerate(batteries):
        x = pl + i * strip + (strip - bw) / 2
        acc = 0
        for val, color in p:
            if val <= 0:
                continue
            y0, y1 = y(acc + val), y(acc)  # a cor com ~ no fim: a parte prevista, mais clara
            f.append(("ret", x, y0, bw, max(0.5, y1 - y0), color.rstrip("~"), 0, 0.45 if i in dash_line or color.endswith("~") else 1))
            acc += val
        sums.append(acc)
    if ref:
        f.append(("lin", pl, y(ref[0]), W - pr, y(ref[0]), ref[2], 1.4, True))
        f.append(("txt", pl - 6, y(ref[0]) + 4, ref[1], letter, ref[2], "direita", True))
    end = n - 1 if emphasis is None else emphasis
    sm, st = _jump(labels, strip, letter), _jump(top or [], strip, letter)
    for i, r in enumerate(labels):
        xc = pl + (i + 0.5) * strip
        if top and top[i] and (i - end) % st == 0:  # com o fundo do cartão atrás, para a linha não cortar o número
            f.append(("txt", xc, y(sums[i]) - 4, top[i], letter, "txt", "centro", True, True))
        if (i - end) % sm == 0:
            f.append(("txt", xc, H - 6, r, letter, "txt" if i == emphasis else "mut", "centro", i == emphasis))
    return {"w": W, "h": H, "formas": f, "numbers": _numbers(labels, sums, axis)}


def diverging(items, field="anterior", W=W, letter=PDF_FONT):
    """O que mais subiu: uma linha por categoria, a barra para a direita quando subiu (vermelha, a que conta no sinal; cinza, a que subiu
    pouco) e para a esquerda, verde, quando caiu. itens: os do _rose, já na ordem."""
    lh, pt = 24, 4
    H = pt + lh * max(1, len(items)) + 4
    diffs = [i["atual"] - i[field] for i in items]
    so_much = [("+" if v > 0 else "−" if v < 0 else "") + calc.fmt_brl(abs(v), 0) for v in diffs]
    x0 = min(max(pdf.width(i["nome"], letter) for i in items), W * 0.4) + 12
    x1 = W - max(pdf.width(t, letter, True) for t in so_much) - 12
    middle = (x0 + x1) / 2
    mx = max([abs(v) for v in diffs] + [1])
    f = [("lin", middle, pt, middle, H - 4, "linha", 1, False)]
    for k, (i, diff) in enumerate(zip(items, diffs)):
        yc = pt + k * lh + lh / 2
        color = "bom" if diff < 0 else "ruim" if rose(i, field) else "mut"
        f.append(("txt", 0, yc + 4, pdf.cut(i["nome"], x0 - 8, letter), letter, "txt", "esquerda", False))
        w = (x1 - x0) / 2 * abs(diff) / mx
        if w >= 0.5:
            f.append(("ret", middle if diff > 0 else middle - w, yc - 6, w, 12, color, 3, 1))
        f.append(("txt", W, yc + 4, so_much[k], letter, color, "direita", True))
    return {"w": W, "h": H, "formas": f, "numbers": "; ".join(f"{i['nome']}, {t}" for i, t in zip(items, so_much))}


def row(labels, values, H=170, band=None, axis=axis_pct, colors=None, W=W, letter=PDF_FONT):
    """Uma linha por mês (None faz um buraco), com a faixa boa (faixa: (de, até)) e o zero; cores: a de cada ponto."""
    pr, pt, pb = 8, 12, 20
    n = max(1, len(labels))
    vs = [v for v in values if v is not None]
    lo = min([*vs, 0, band[0] if band else 0])
    hi = max([*vs, band[1] if band else 1, 1])
    st = step((hi - lo) / 3 or 1)
    lo, hi = math.floor(lo / st) * st, math.ceil(hi / st) * st
    y = lambda v: pt + (1 - (v - lo) / ((hi - lo) or 1)) * (H - pt - pb)  # noqa: E731
    brands = [(lo + k * st, axis(lo + k * st, st)) for k in range(round((hi - lo) / st) + 1)]
    pl = _margin(brands, letter)
    x = lambda i: pl + (i + 0.5) * (W - pl - pr) / n  # noqa: E731
    f = []
    if band:
        f.append(("ret", pl, y(band[1]), W - pl - pr, y(band[0]) - y(band[1]), "bom", 0, 0.14))
    for v, t in brands:
        f.append(("lin", pl, y(v), W - pr, y(v), "mut" if abs(v) < 1e-9 else "linha", 1.2 if abs(v) < 1e-9 else 1, False))
        f.append(("txt", pl - 6, y(v) + 4, t, letter, "mut", "direita", False))
    excerpt = []
    for i, val in enumerate([*values, None]):
        if val is None:
            if len(excerpt) > 1:
                f.append(("cam", excerpt, "a", 2))
            excerpt = []
        else:
            excerpt.append((x(i), y(val)))
    for i, val in enumerate(values):
        if val is not None:
            f.append(("cir", x(i), y(val), 3.6, (colors or {}).get(i, "a")))
    sm = _jump(labels, (W - pl - pr) / n, letter)
    for i, r in enumerate(labels):
        if (i - n + 1) % sm == 0:
            f.append(("txt", x(i), H - 6, r, letter, "mut", "centro", False))
    return {"w": W, "h": H, "formas": f, "numbers": _numbers(labels, values, axis)}


def _cut(t, n):
    """O texto até n letras, com um ponto no lugar do resto (as frases dos indicadores; nos gráficos, o corte é pela largura)."""
    t = str(t)
    return t if len(t) <= n else t[:n - 1].rstrip() + "."


def ring(pct, color, radius=26, esp=7):
    """O anel do limite usado, com o % no meio."""
    c = radius + esp
    f = [("anel", c, c, radius, esp, 100, "linha")]
    if pct:
        f.append(("anel", c, c, radius, esp, min(100.0, pct), color))
    f.append(("txt", c, c + 5, _pct(r1(pct or 0)).replace(",0%", "%"), 13, "txt", "centro", True))
    return {"w": 2 * c, "h": 2 * c, "formas": f}


# ---------------------------------------------------------------- os gráficos do relatório (a mesma ordem da tela)

def _latest(months, n=MONTHS):
    return months[-n:]


def blocks(d, g, today, usage=None, **size):
    """Os gráficos do Relatório › Gráficos, na ordem da tela: [{id, titulo, ic, sinal, texto, desenho, legenda, nota,
    vazio, aneis}]. desenho: as formas; vazio: o aviso dos 2 meses no lugar dele. tam: a largura e a letra (W e letra)."""
    out = []
    r = g["renda"]
    ms = r["meses"]
    with_ = [x for x in ms if x["pct"] is not None]
    out.append({
        "id": "renda", "titulo": "Renda comprometida", "ic": "percent", "sinal": r["sinal"], "texto": income_text(r),
        "vazio": "" if len(with_) >= 2 else "O gráfico aparece depois de 2 meses de renda.",
        "desenho": bars([SHORT_MONTHS[int(x["mes"][5:7]) - 1] for x in ms],
                          [[(x["fixos"] / x["renda"] * 100, "fixos"), (x["parcelas"] / x["renda"] * 100, "parcelas"),
                            (x["assinaturas"] / x["renda"] * 100, "assinaturas")] if x["renda"] > 0 else [] for x in ms],
                          axis=axis_pct, ref=(INCOME_LIMIT, f"{calc.fmt_pct(INCOME_LIMIT)}%", "ruim"),
                          top=[(f"{calc.fmt_num(x['pct'], 0)}%" if x["pct"] is not None else "") for x in ms], emphasis=len(ms) - 1, **size),
        "legenda": [("fixos", "Fixos"), ("parcelas", "Parcelas"), ("assinaturas", "Assinaturas")],
        "nota": f"Da renda de cada mês (menos os descontos na fonte). Vermelho: passou de {calc.fmt_pct(INCOME_LIMIT)}% ou subiu {RISES} meses seguidos."})
    # Como nos Gráficos, um cartão contra o mês anterior (subiu) e outro contra a média de 3 meses (subiu3), cada um com o sinal
    s = g["subiu"]
    month = LONG_MONTHS[int(s["mes"][5:7]) - 1]
    for field, bid, title, contra in (("anterior", "subiu", "O que mais subiu no mês", "o mês anterior"),
                                       ("media", "subiu3", "O que mais subiu em 3 meses", "a média dos 3 meses antes")):
        rank = sorted(s["itens"], key=lambda x: (-(x["atual"] - x[field]), x["nome"]))
        rank = [x for x in rank if abs(x["atual"] - x[field]) >= 0.5]
        if len(rank) > RANKING:
            keep = set(id(x) for x in sorted(rank, key=lambda x: -abs(x["atual"] - x[field]))[:RANKING])
            rank = [x for x in rank if id(x) in keep]
        n = sum(1 for x in s["itens"] if rose(x, field))
        out.append({
            "id": bid, "titulo": title, "ic": "trend", "sinal": "ruim" if n else "bom" if s["itens"] else "neutro",
            "texto": (f"{n} {'categoria subiu' if n == 1 else 'categorias subiram'}{'. As 3 maiores' if n > 3 else ''}: {rose_text(s, field)}" if n
                      else "Nenhuma categoria subiu mais de R$ 20 e 10%"),
            "vazio": "" if rank else f"Nenhuma mudança nos gastos de {month} até o dia {s['dia']}.",
            "desenho": diverging(rank, field, **size) if rank else None,
            "legenda": [("ruim", "Subiu")] + ([("mut", "Subiu pouco")] if any(x["atual"] > x[field] and not rose(x, field) for x in rank) else []) + [("bom", "Caiu")],
            "nota": f"{month.capitalize()} até o dia {s['dia']}, contra {contra} até o mesmo dia. Pela data da compra. Vermelho: subiu pelo menos R$ 20 e 10%.",
            "tabela": [(x["nome"], x["atual"], x["anterior"], x["media"]) for x in rank]})
    sb = g["sobra"]
    ms = sb["meses"]
    sec = {i for i in range(len(ms) - sb["seguidos"], len(ms))} if sb["seguidos"] >= GOOD_STREAK else set()
    colors = {i: "ruim" if x["sobrou"] < 0 else "bom" if i in sec else "a" for i, x in enumerate(ms)}
    out.append({
        "id": "sobra", "titulo": "Quanto sobrou", "ic": "wallet", "sinal": sb["sinal"], "texto": leftover_text(sb),
        "vazio": "" if sum(1 for x in ms if x["pct"] is not None) >= 2 else "O gráfico aparece depois de 2 meses fechados.",
        "desenho": row([SHORT_MONTHS[int(x["mes"][5:7]) - 1] for x in ms], [x["pct"] for x in ms], band=SURPLUS_GOAL, colors=colors, **size),
        "legenda": [("a", "Da renda"), ("bom", f"Meta: {calc.fmt_pct(SURPLUS_GOAL[0])}% a {calc.fmt_pct(SURPLUS_GOAL[1])}%")],
        "nota": "Os meses fechados: a renda menos os gastos (os aportes contam como sobra)."})
    h = g["horas"]
    if h:
        ms = h["meses"]
        out.append({
            "id": "horas", "titulo": "Horas × previsão", "ic": "clock", "sinal": h["sinal"], "texto": hours_text(h), "vazio": "",
            "desenho": bars([SHORT_MONTHS[int(x["mes"][5:7]) - 1] for x in ms],
                              [[(x["horas"], "a")] + ([(max(0.0, x["previsao"] - x["horas"]), "a~")] if "previsao" in x else []) for x in ms],
                              axis=axis_h, ref=(h["estimativa"], f"{hourly_salary.fmt_h(h['estimativa'])} h", "mut"),
                              top=[hourly_salary.fmt_h(x.get("previsao", x["horas"])) for x in ms], emphasis=len(ms) - 1, **size),
            "legenda": [("a", "Horas"), ("a~", "Previsão"), ("mut", "Estimativa")],
            "nota": f"No mês de agora, a previsão pela média dos dias úteis. A hora vale {_brl(h['valor'], 2)}."})
    c = g["cartoes"]
    if c["cartoes"]:
        out.append({
            "id": "cartoes", "titulo": "Cartões", "ic": "card", "sinal": c["sinal"], "texto": card_text(c) or "Cadastre o limite em Bancos para ver o uso",
            "vazio": "", "desenho": None, "legenda": [],
            "nota": f"O limite usado: as compras ainda não pagas, as parcelas que vêm também. Vermelho: passou de {calc.fmt_pct(CARD_LIMIT)}%.",
            "aneis": [{"nome": x["nome"], "pct": x["pct"], "usado": x["usado"], "limite": x["limite"],
                       "anel": ring(x["pct"], "ruim" if (x["pct"] or 0) > CARD_LIMIT else "a") if x["pct"] is not None else None,
                       "faturas": bars([SHORT_MONTHS[int(f["mes"][5:7]) - 1] for f in x["faturas"]], [[(max(0.0, f["total"]), "a")] for f in x["faturas"]],
                                         H=120, top=[compact(f["total"]) if f["total"] else "" for f in x["faturas"]],
                                         emphasis=STATEMENT_MONTHS - 2, dash_line=(STATEMENT_MONTHS - 1,), **size),
                       "historico": _usage_history(usage, x["id"], **size)} for x in c["cartoes"]]})
    return out


def balance_block(d, today, balances, **size):
    """O Saldo em caixa do Relatório, com o sinal e a frase do month_cash (a mesma da tela): o saldo no fim de cada
    mês fechado (saldos: {mes: saldo}, o end_balances) e, no último ponto, o previsto para o fim deste; negativo em vermelho."""
    cm = month_cash(d, today)
    pts = [*list(balances.items()), (cm["mes"], cm["fim"])]
    return {"id": "saldo", "titulo": "Saldo em caixa", "ic": "wallet", "sinal": cm["sinal"], "texto": cm["texto"], "vazio": "",
            "desenho": row([SHORT_MONTHS[int(m[5:7]) - 1] for m, _ in pts], [v for _, v in pts], axis=axis,
                             colors={i: "ruim" if v < -0.004 else "a" for i, (_, v) in enumerate(pts)}, **size),
            "legenda": [], "nota": "No fim de cada mês fechado e, no último ponto, o previsto para o fim deste, pelo que está lançado."}


def evolution_block(d, **size):
    """A Evolução do patrimônio do Relatório, com o sinal e a frase da net_worth_change (os seus investimentos no
    fim de cada mês); None com menos de 2 meses."""
    evo = trend(d)[-MONTHS:]
    if len(evo) < 2:
        return None
    v = net_worth_change(d)
    return {"id": "evolucao", "titulo": "Evolução do patrimônio", "ic": "trend", "sinal": v["sinal"] if v else "neutro",
            "texto": v["texto"] if v else "", "vazio": "", "legenda": [], "nota": "Os seus investimentos no fim de cada mês.",
            "desenho": row([SHORT_MONTHS[int(p["mes"][5:7]) - 1] for p in evo], [p["valor"] for p in evo], axis=axis, **size)}


def _usage_history(usage, cid, **size):
    """O desenho do uso do limite mês a mês; None com menos de 2 meses (sem a frase repetida em cada cartão)."""
    pts = [(m, v[cid]) for m, v in screen_usage(usage).items() if cid in v][-MONTHS:]
    if len(pts) < 2:
        return None
    return row([SHORT_MONTHS[int(m[5:7]) - 1] for m, _ in pts], [p for _, p in pts], H=110,
                 colors={i: "ruim" if p > CARD_LIMIT else "a" for i, (_, p) in enumerate(pts)}, **size)

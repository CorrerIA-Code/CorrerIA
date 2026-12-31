"""O que os números dizem: comparar meses, o fora do padrão, a previsão, o agora e o fechar do mês."""

import re
from datetime import date
from datetime import timedelta
from services import calc
from services import yearly_bills
from services import hourly_salary
from services import cash_or_installments
from integrations import shared_data
from services import due_notices
from services import overdue
from services.number_options import NUMBERS
from shared import house_numbers
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from assistant import investments
from assistant import fixed
from assistant import hours


MONTH_NAMES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")


def _month_spending(d, ym, until_day):
    """{categoria: total} das despesas de um mês até um dia (sem os ajustes de saldo, os aportes, o pagamento de fatura e os pulados)."""
    out = {}
    for cid, v in calc.expenses_categories(d, ym, until_day).items():  # A mesma conta do O que mais subiu
        name = values._cat_name(d, cid) or "Sem categoria"
        out[name] = out.get(name, 0.0) + v
    return out


def _compare_months(d, a, today):
    """Os gastos por categoria de um mês contra outro, o que mais subiu primeiro."""
    def ym_from(v, field):
        s = str(v or "").strip()
        if not re.match(r"^\d{4}-(0[1-9]|1[0-2])$", s):
            raise definitions.ToolError(f"{field}: um mês, AAAA-MM.")
        return s
    now = today.isoformat()[:7]
    month = ym_from(a["mes"], "mes") if a.get("mes") else now
    with_ = ym_from(a["com"], "com") if a.get("com") else shared_data.add_ym(month, -1)
    if month == with_:
        raise definitions.ToolError("Os dois meses são o mesmo.")
    if max(month, with_) > now:
        raise definitions.ToolError("Um mês que ainda não chegou não tem gastos para comparar.")
    partial = now in (month, with_)
    day = today.day if partial else 31
    g1, g2 = _month_spending(d, month, day), _month_spending(d, with_, day)
    t1, t2 = sum(g1.values()), sum(g2.values())

    def name(ym):
        return f"{MONTH_NAMES[int(ym[5:7]) - 1]} de {ym[:4]}" + (f" (até o dia {day})" if partial else "")

    def pct(v, before):
        return f", {'+' if v >= before else '−'}{abs(round((v - before) / before * 100))}%" if before else ""
    rows = [f"Gastos de {name(month)}: {values._brl(t1)}; de {name(with_)}: {values._brl(t2)}{pct(t1, t2)}."]
    if not g1 and not g2:
        return rows[0] + " Nenhum gasto nos dois."
    diff = sorted(((g1.get(c, 0.0) - g2.get(c, 0.0), c) for c in set(g1) | set(g2)), key=lambda x: (-x[0], x[1]))
    rose = [(v, c) for v, c in diff if v >= 0.005]
    fell = [(v, c) for v, c in reversed(diff) if v <= -0.005]
    if rose:
        rows.append(f"Subiram ({len(rose)}):")
        rows += [f"- {c}: {values._brl(g1.get(c, 0))} (antes {values._brl(g2.get(c, 0))}; +{values._brl(v)}{pct(g1.get(c, 0), g2.get(c, 0))})" for v, c in rose[:10]]
    else:
        rows.append("Nenhuma categoria subiu.")
    if fell:
        rows.append(f"Caíram ({len(fell)}):")
        rows += [f"- {c}: {values._brl(g1.get(c, 0))} (antes {values._brl(g2.get(c, 0))}; −{values._brl(-v)})" for v, c in fell[:10]]
    return "\n".join(rows)


MOST_EXPENSIVE, MOST_EXPENSIVE_MIN = 1.3, 20.0     # 30% acima da média e pelo menos R$ 20 a mais
BIG, BIG_MIN, BIG_BASE = 3.0, 200.0, 5   # 3 vezes a mediana das compras, pelo menos R$ 200, com 5 compras para comparar


def _expense_key(text):
    """A descrição sem o que muda de um mês para outro: o mês, os números (a parcela 3/10, o ano) e a pontuação."""
    return calc.description_key(text)


def _month_expenses(d, ym, until_day):
    """As despesas de um mês até um dia, uma a uma (as mesmas do _month_spending): [(chave, descrição, valor, data, fixo)]."""
    out = []
    for l in calc.merge_purchase(calc.date_instances(d, ym)):  # A compra separada por categoria é uma só
        dt = str(l.get("data") or "")[:10]
        if dt[:7] != ym or int(dt[8:10] or 0) > until_day or l.get("tipo") == "receita" or l.get("ajuste") or l.get("aporte") or l.get("vinculo") or l.get("pulado"):
            continue
        desc = " ".join(str(l.get("descricao") or "").split())
        k, v = _expense_key(desc), calc.num(l.get("valor"))
        if k and v > 0:
            out.append((k, desc, v, dt, bool(l.get("recorrencia"))))
    return out


def _off_pattern(d, today):
    """O que foge do costume nos gastos do mês, só com a conta (sem a IA): mais caro que a média dos 3 meses anteriores,
    repetido (descrição, valor e dia iguais) e a compra grande que não é de costume."""
    ym = today.isoformat()[:7]
    now = _month_expenses(d, ym, today.day)
    before = [_month_expenses(d, shared_data.add_ym(ym, -i), 31) for i in (1, 2, 3)]
    by_month = []
    for m in before:
        t = {}
        for k, _, v, _, _ in m:
            t[k] = t.get(k, 0.0) + v
        by_month.append(t)
    total, name = {}, {}
    for k, desc, v, _, _ in now:
        total[k] = total.get(k, 0.0) + v
        name.setdefault(k, desc)
    expensive = []
    for k, v in total.items():
        vs = [t[k] for t in by_month if k in t]
        if len(vs) < 2:
            continue
        media = sum(vs) / len(vs)
        if v >= media * MOST_EXPENSIVE and v - media >= MOST_EXPENSIVE_MIN:
            expensive.append((v - media, f"- {name[k]}: {values._brl(v)} (a média de {len(vs)} meses é {values._brl(media)}; +{values._brl(v - media)}, +{round((v - media) / media * 100)}%)"))
    seen_items, rep = {}, []
    for k, desc, v, dt, _ in now:
        seen_items.setdefault((k, round(v, 2), dt), []).append(desc)
    for (k, v, dt), ls in seen_items.items():
        if len(ls) > 1 and v >= 5:
            rep.append((dt, f"- {ls[0]}: {len(ls)} vezes de {values._brl(v)} em {values._br_date(dt)}"))
    base = sorted(v for m in before for _, _, v, _, _ in m)
    big = []
    if len(base) >= BIG_BASE:
        median = base[len(base) // 2] if len(base) % 2 else (base[len(base) // 2 - 1] + base[len(base) // 2]) / 2
        known = set().union(*by_month) if by_month else set()
        for k, desc, v, dt, recurring in now:
            if not recurring and k not in known and v >= BIG_MIN and v >= median * BIG:
                big.append((-v, f"- {desc}: {values._brl(v)} em {values._br_date(dt)} (uma compra de costume fica perto de {values._brl(median)})"))
    n = len(expensive) + len(rep) + len(big)
    month = f"{MONTH_NAMES[today.month - 1]} de {today.year} (até o dia {today.day})"
    if not n:
        return f"Nada fora do padrão nos gastos de {month}."
    rows = [f"Fora do padrão nos gastos de {month}: {n}."]
    for title, ls in (("Mais caro que o costume", sorted(expensive, key=lambda x: -x[0])), ("Parece repetido", sorted(rep)), ("Compra grande, fora do costume", sorted(big))):
        if ls:
            rows.append(f"{title} ({len(ls)}):")
            rows += [t for _, t in ls[:10]]
    return "\n".join(rows)


def _forecast_month(d, today):
    """A previsão de gastos do mês, pela conta do calc.previsao_mes (a mesma do cartão do Agora)."""
    p = calc.month_forecast(d, today)
    # O mês do caixa (O mês fecha); fora do dia 1, com o começo e o fim
    month = f"{MONTH_NAMES[int(p['mes'][5:7]) - 1]} de {p['mes'][:4]}"
    if p["inicio"][8:] != "01":
        month += f" (de {values._dm(p['inicio'])[:5]} a {values._dm(p['fim'])[:5]})"
    missing = p["dias_mes"] - p["dia"]
    # Primeiro, como o mês fecha (o cartão Fim do mês do Agora, calc.fim_do_mes)
    f = calc.month_end(d, today)
    res = round(f["resultado"])
    closes = "fecha no zero" if not res else f"vai {'sobrar' if res > 0 else 'faltar'} {values._brl(abs(f['resultado']))}"
    leaves = f"sai {values._brl(f['sai'])}" + (f" e mais {values._brl(f['dia_a_dia'])} do dia a dia" if f["dia_a_dia"] else "")
    rows = [f"Fim de {month}: {closes} (entra {values._brl(f['entra'])}, {leaves}).",
              f"Previsão de gastos de {month}: {values._brl(p['previsto'])}.",
              f"- Até hoje (dia {p['dia']}): {values._brl(p['ate_hoje'])}",
              f"- Já marcado até o fim do mês (fixos, parcelas e contas lançadas): {values._brl(p['marcado'])}"]
    if p["meses_base"] and missing:
        rows.append(f"- Dia a dia que ainda deve vir ({values._brl(p['por_dia'])} por dia, a média de {p['meses_base']} "
                      f"{'mês' if p['meses_base'] == 1 else 'meses'}, em {missing} {'dia' if missing == 1 else 'dias'}): {values._brl(p['dia_a_dia'])}")
    if p["meses_base"]:
        diff = p["previsto"] - p["media"]
        pct = f", {abs(round(diff / p['media'] * 100))}% {'acima' if diff >= 0 else 'abaixo'}" if p["media"] else ""
        rows.append((f"A média dos últimos {p['meses_base']} meses foi" if p["meses_base"] > 1 else "O mês anterior com gastos somou") + f" {values._brl(p['media'])}{pct}.")
    else:
        rows.append("Sem meses anteriores para comparar: a previsão é só o que já saiu e o que está marcado.")
    return "\n".join(rows)


NOW_MAX = 40  # as linhas do agora: cada quadro do CorrerIA mostra só um tipo, e poucas esconderiam as dele
NOW_DAYS = 3
NOTICE_TONE = {"erro": "atrasado", "senha": "atrasado", "venceu": "atrasado", "email": "hoje", "whatsapp": "hoje", "compra": "hoje", "vence": "hoje"}
# O que é cada aviso, para o ícone de cada linha no Agora do CorrerIA
NOTICE_KIND = {"email": "fatura", "senha": "fatura", "whatsapp": "fatura", "compra": "fatura", "venceu": "oportunidade", "vence": "oportunidade", "valores": "oportunidade",
              "indices": "oportunidade", "beneficio": "beneficio", "beneficio_para": "beneficio"}
SIGNAL_KIND = {"renda": "aviso", "sobra": "saldo", "cartao": "aviso"}  # O ícone de cada sinal no Hoje do CorrerIA


def now_text(d, today, notices=(), signals=()):
    """O que vale agora, para o Agora do CorrerIA: {linhas: [{texto, detalhe?, tom?: atrasado|hoje}], total}. As contas atrasadas (uma linha
    por nome), as de hoje e as dos próximos dias (as da list_items, as mesmas do CronologIA) e os avisos do Início."""
    items = []
    bills = [c for c in shared_data.list_items(d, today, today + timedelta(days=NOW_DAYS), today)["contas"] if not c["pago"]]
    for g in overdue.by_name([c for c in bills if c["atrasada"]]):
        times, day = ("atrasada", "venceu") if g["vezes"] == 1 else (f"{g['vezes']} atrasadas", "desde")
        items.append((0, g["desde"], {"texto": g["descricao"], "detalhe": f"{times} · {values._brl(g['valor'])} · {day} {overdue.since_text(g['desde'], today)}", "tom": "atrasado", "tipo": "conta"}))
    for c in bills:
        if c["atrasada"]:
            continue
        v, value = date.fromisoformat(c["vencimento"]), values._brl(c["valor"])
        if v == today:
            items.append((1, c["vencimento"], {"texto": c["descricao"], "detalhe": f"vence hoje · {value}", "tom": "hoje", "tipo": "conta"}))
        else:
            items.append((3, c["vencimento"], {"texto": c["descricao"], "detalhe": f"vence {'amanhã' if v == today + timedelta(days=1) else values._dm(c['vencimento'])[:5]} · {value}", "tipo": "conta"}))
    for a in notices or ():
        hue = NOTICE_TONE.get(a.get("tipo"), "")
        if a.get("titulo"):
            items.append((0 if hue == "atrasado" else 2, "~", {"texto": str(a["titulo"]), **({"detalhe": str(a["texto"])} if a.get("texto") else {}), **({"tom": hue} if hue else {}),
                                                        "tipo": NOTICE_KIND.get(a.get("tipo"), "aviso")}))
    for s in signals or ():  # Os sinais vermelhos dos Gráficos (graficos.sinais), depois das contas de hoje
        items.append((2, "~g", {"texto": s["titulo"], "detalhe": s["texto"], "tom": "atrasado", "tipo": SIGNAL_KIND.get(s["id"], "aviso")}))
    e = hourly_salary.state(d, today)
    if e["pronto"]:
        # O novo abre o Lançar horas do GerencIA pelo Adicionar do CorrerIA
        still_missing = hourly_salary.days_without_time(d, today)
        if still_missing:  # A linha dos Avisos do Agora, com os dias
            items.append((0, "~h", {"texto": _days_without_time(len(still_missing)), "detalhe": _day_list(still_missing), "tom": "atrasado", "tipo": "horas"}))
        det = (f"{hourly_salary.fmt_h(e['horas'])} h lançadas · previsão de {hourly_salary.fmt_h(e['previsao'])} h · {values._brl(e['projetado'])}"
               if e["horas"] else f"nenhuma hora lançada · estimativa de {hourly_salary.fmt_h(e['previsao'])} h")
        without = calc.business_day(today) and hourly_salary.left_today(d, today.isoformat())
        items.append((1 if without else 2, "~h", {"texto": f"Horas de {hourly_salary.month_name(e['mes'])}", "detalhe": ("hoje sem horas · " if without else "") + det,
                                              **({"tom": "hoje"} if without else {}), "tipo": "horas", "novo": "horas"}))
    for x in calc.month_limits(d, today):  # A que chegou a 90% do Limite por mês; só informa (sem tom)
        if x["perto"]:
            items.append((3, "~l", {"texto": f"{x['nome']} {calc.limit_as(x)}", "detalhe": f"{calc.fmt_brl(x['gasto'], 0)} de {calc.fmt_brl(x['limite'], 0)} neste mês", "tipo": "aviso"}))
    items.sort(key=lambda x: (x[0], x[1]))
    return values._json({"linhas": [x[2] for x in items[:NOW_MAX]], "total": len(items)})


def _days_without_time(n):
    return "1 dia sem horas" if n == 1 else f"{n} dias sem horas"


def _day_list(days, n=5):
    """«seg, 21/12 · ter, 22/12», os n primeiros e quantos mais."""
    return " · ".join([hours._day_h(x) for x in days[:n]] + ([f"mais {len(days) - n}"] if len(days) > n else []))


def _bills_to_pay(d, a, today):
    src = values._data(a.get("de"), today, "de") if a.get("de") else today
    until = values._data(a.get("ate"), today, "ate") if a.get("ate") else today + timedelta(days=45)
    try:
        r = shared_data.list_items(d, src, until, today)
    except ValueError as e:
        raise definitions.ToolError(str(e)) from None
    out = []
    for c in r["contas"]:
        it = {"id": c["id"], "tipo": c["tipo"], "descricao": c["descricao"], "valor": c["valor"], "vencimento": c["vencimento"],
              "situacao": "paga" if c["pago"] else "atrasada" if c.get("atrasada") else "a pagar"}
        for k in ("categoria", "conta"):
            if c.get(k):
                it[k] = c[k]
        if c.get("itens"):
            it["compras"] = c["itens"]
        if c.get("codigo"):  # O código do boleto nunca vai para a IA, só que ele está guardado e o que não bate
            it["codigo_do_boleto"] = c.get("codigo_aviso") or "Guardado: copie nas Contas a pagar do GerencIA ou do CronologIA."
        out.append(it)
    open_ones = [c for c in out if c["situacao"] != "paga"]
    return values._json({"hoje": today.isoformat(), "a_pagar": round(sum(c["valor"] for c in open_ones), 2),
                  "atrasadas": round(sum(c["valor"] for c in open_ones if c["situacao"] == "atrasada"), 2), "contas": out})


def _month_close(d, a, today):
    aj = d.setdefault("ajustes", {})
    mode = str(a.get("modo") or "")
    if mode not in calc.CLOSE_MODES:
        raise definitions.ToolError("modo: ultimo, dia ou salario.")
    if mode == "dia":
        day = int(calc.num(a.get("dia"), calc.DEFAULT_CLOSING_DAY))
        if not 1 <= day <= 28:
            raise definitions.ToolError("dia: de 1 a 28.")
        aj["mes_dia"] = day
    if mode == "salario":
        v = a.get("recebimento") or aj.get("mes_fixo") or aj.get("hora_fixo")
        if not v:
            raise definitions.ToolError("Diga o fixo de recebimento (recebimento).")
        r = fixed._recurring(d, v)
        if r.get("tipo") != "receita":
            raise definitions.ToolError(f"{r.get('descricao')} é um gasto: escolha um fixo de recebimento.")
        aj["mes_fixo"] = r["id"]
    aj["mes_fecha"] = mode
    p = calc.month_forecast(d, today)
    how = {"ultimo": "no último dia", "dia": f"no dia {aj.get('mes_dia')}", "salario": "no dia em que o salário entra"}[mode]
    return (f"O mês do caixa fecha {how}. O mês de agora ({MONTH_NAMES[int(p['mes'][5:7]) - 1]}) vai de {values._dm(p['inicio'])} "
            f"a {values._dm(p['fim'])}.")


def _store_year(d, a, today):
    """O Ajustar das Contas do ano (o open_year_accounts da tela)."""
    aj = d.setdefault("ajustes", {})
    if a.get("investimento") is None and a.get("entradas") is None:
        raise definitions.ToolError("Diga o investimento, as entradas ou os dois.")
    if a.get("investimento") is not None:
        inv = None if values._norm(a["investimento"]) in ("nenhum", "") else investments._inv(d, a["investimento"], "investimento")
        if inv and inv.get("titular") == "terceiros":
            raise definitions.ToolError(f"{inv.get('nome')} é de outra pessoa: escolha um investimento da casa.")
        aj["ano_inv"] = inv["id"] if inv else ""
    if a.get("entradas") is not None:
        they_can = {x["fixo"]: x for x in yearly_bills.inputs(d, today)}
        ids = [fixed._recurring(d, v)["id"] for v in a["entradas"]]
        bad = next((i for i in ids if i not in they_can), None)
        if bad:
            raise definitions.ToolError(f"{fixed._recurring(d, bad).get('descricao')} não é um recebimento de uma vez por ano.")
        aj["ano_conta"] = list(dict.fromkeys(ids))
    r = yearly_bills.summary(d, today)
    if not r:
        return "Guardado. Falta cadastrar as contas do ano, como o IPVA e o IPTU: fixos com o Repetir em Todo ano."
    return f"Guardado. Para as contas do ano, {values._brl(r['mes'])} por mês." + (f" Em {r['inv'].get('nome')} já há {values._brl(r['guardado'])}." if r["inv"] else "")


def _cash_price(d, a, today):
    """A conta do À vista ou parcelado? (o open_cash_price da tela)."""
    n = a.get("parcelas")
    if not isinstance(n, int) or isinstance(n, bool) or not cash_or_installments.TIMES[0] <= n <= cash_or_installments.TIMES[1]:
        raise definitions.ToolError(f"parcelas: de {cash_or_installments.TIMES[0]} a {cash_or_installments.TIMES[1]}.")
    price, total = calc.num(a.get("preco_a_vista")), calc.num(a.get("total_parcelado"))
    installment = calc.num(a.get("valor_da_parcela")) or total / n
    if price <= 0 or installment <= 0:
        raise definitions.ToolError("Diga o preço à vista e o valor da parcela, os dois maiores que zero.")
    r = cash_or_installments.compare(d, price, n, installment, today)
    return {"melhor": {"avista": "à vista", "parcelado": "parcelado", "tanto_faz": "dá quase na mesma"}[r["melhor"]], "diferenca": r["dif"],
            "valor_da_parcela": round(installment, 2), "total_parcelado": r["total"], "a_vista_falta_no_mes": r["falta"], "mes": r["mes"],
            "como_conta": "A diferença já desconta o que o dinheiro renderia até pagar as parcelas, com o imposto. Parcelar só compensa se o dinheiro ficar investido."}


def _due_notices(d, a, today=None):
    """A chave, o Horário e o Quantos dias antes dos avisos do que vence (as mesmas da tela)."""
    aj, so = d.setdefault("ajustes", {}), a.get("assunto")
    if so not in (None, "", *due_notices.SUBJECTS):
        raise definitions.ToolError("assunto: contas ou investimentos.")
    name = {"contas": "Contas que vencem", "investimentos": "Investimentos que vencem"}
    if _change_notices(a):
        if not so:
            raise definitions.ToolError("Diga o assunto: contas ou investimentos.")
        if a.get("horario") is not None and not due_notices.TIME_RE.fullmatch(str(a["horario"]).strip()):
            raise definitions.ToolError("horario: HH:MM (09:00).")
        n = a.get("dias_antes")
        if n is not None and so == "investimentos":
            if house_numbers.valid(NUMBERS["inv_aviso_dias"], n) is None:
                raise definitions.ToolError("dias_antes: " + house_numbers.range_text(NUMBERS["inv_aviso_dias"]).lower())
            aj["inv_aviso_dias"] = n
        elif n is not None:
            if not isinstance(n, int) or isinstance(n, bool) or not 0 <= n <= due_notices.DAYS_UNTIL:
                raise definitions.ToolError(f"dias_antes: de 0 a {due_notices.DAYS_UNTIL}.")
            aj["conta_aviso_dias"] = n
        if a.get("horario") is not None:
            aj[due_notices.SUBJECTS[so]["hora"]] = str(a["horario"]).strip()
        if isinstance(a.get("ligado"), bool):
            aj[due_notices.SUBJECTS[so]["on"]] = a["ligado"]
    return "\n".join(f"{name[k]}: {due_notices.how_it_is(aj, k)}." for k in ([so] if so else name))


def _change_notices(a):
    return isinstance(a.get("ligado"), bool) or a.get("horario") is not None or a.get("dias_antes") is not None


def _projection(d, a, today):
    """Os seus investimentos daqui a tantos meses (calc.valor_em, a projeção da tela), com o aporte de cada mês pela taxa média."""
    months = int(calc.num(a.get("meses"), 12) or 12)
    if not 1 <= months <= 480:
        raise definitions.ToolError("meses: de 1 a 480.")
    contribution = values._value(a.get("aporte_mensal"), "aporte_mensal", zero=True) if a.get("aporte_mensal") is not None else 0.0
    ind, fix_up = d.get("indices", {}), calc.fix_values(d)
    mine_list = [i for i in d.get("investimentos", []) if i.get("titular") != "terceiros" and i.get("tipo") != "bens"]
    if not mine_list and not contribution:
        return "Nenhum investimento seu cadastrado para projetar."
    rows, today_t, after_t = [], 0.0, 0.0
    for i in mine_list:
        v0, v1 = calc.today_value(i, ind, fix_up, today), calc.value_at(i, ind, months / 12, fix_up, today)
        today_t, after_t = today_t + v0, after_t + v1
        rows.append((v1, f"- {i.get('nome', '')}: {values._brl(v0)} → {values._brl(v1)} ({calc.rate_label(i)})"))
    rate = (sum(calc.today_value(i, ind, fix_up, today) * calc.annual_rate(i, ind) for i in mine_list) / today_t) if today_t else calc.annual_rate({"indexador": "cdi_pct", "taxa": 100}, ind)
    when = f"{months} {'mês' if months == 1 else 'meses'}" + (f" ({months // 12} {'ano' if months == 12 else 'anos'})" if months % 12 == 0 else "")
    out = [f"Hoje: {values._brl(today_t)}. Em {when}, sem aportes: {values._brl(after_t)} (+{values._brl(after_t - today_t)}), antes do IR, com a taxa de hoje de cada um."]
    if contribution:
        m = (1 + rate) ** (1 / 12) - 1
        of_contributions = contribution * (((1 + m) ** months - 1) / m if m else months)
        out.append(f"Com {values._brl(contribution)} por mês: {values._brl(after_t + of_contributions)} ({values._brl(contribution * months)} de aportes e {values._brl(of_contributions - contribution * months)} do que eles rendem, pela taxa média de {f'{rate * 100:.1f}'.replace('.', ',')}% ao ano).")
    out += [t for _, t in sorted(rows, key=lambda x: -x[0])]
    return "\n".join(out)

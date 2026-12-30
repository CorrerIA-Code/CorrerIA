"""As contas dos gráficos que levam a uma ação, as mesmas da tela Gráficos (o e2e_action_charts confere), do relatório em PDF e da
ferramenta indicadores do CorrerIA. Cada um traz a frase que diz se a notícia é boa ou ruim (sinal: bom, ruim ou neutro).

- O que acaba e quando: os consumíveis pelo Dura até (os grupos do Vencimento).
- Garantias vencendo: as que acabam nos próximos 90 dias, com o anexo do item, quando há.
- Valor dos bens daqui a um ano: de 11 meses atrás a daqui a 12 meses, com o Valor de hoje (a taxa do GerencIA).
- Os itens da casa de R$ 1 mil ou mais (VALIOSO, pelo valor de hoje) sem foto ou, com os Anexos, sem nenhum anexo.
- Só nos números do indicadores: os amados e odiados, as garantias que acabam em 30 dias e os consumíveis comprados este mês, contra a
média dos 3 meses de antes (o app não guarda o preço de um consumível: a conta é de quantos).

O mensal dos 12 meses tira das datas dos itens o que tem data (DATADOS); o resto vem do log (/data/indicadores.json: um registro por mês,
36 meses, gravado pelo numbers.py)."""
from __future__ import annotations
from shared import pdf_parts

import calendar
from datetime import date, timedelta

from reports.report_inventaria import CARDS as REL_CARDS, brl, plural

WAR_WINDOW = 90  # as garantias que acabam nos próximos 90 dias
WAR_LOGO = 30  # As que acabam nos próximos 30 dias (o garantias_30_dias)
RUNS_OUT_DAYS = 14  # o que acaba nos próximos 14 dias (o do CorrerIA)
DUE = (("acabou", "Já acabou"), ("esta_semana", "Esta semana"), ("semana_que_vem", "Semana que vem"),
         ("este_mes", "Este mês"), ("mes_que_vem", "Mês que vem"), ("depois", "Depois"))
MONTH_C = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
LOG_MONTHS = 36
MONTHLY = 12
VALUABLE = 1000  # Um item valioso, de R$ 1 mil ou mais (o valor de hoje)
CONSUMPTION_MONTHS = 3  # A média do consumo_mes, dos 3 meses fechados de antes (como o Orçamento × realizado do CorrerIA)
# Os números do mensal que saem das datas dos itens, nos 12 meses (o log só começa na instalação)
DATED_METRICS = frozenset({"garantias_30_dias", "garantias_90_dias", "bens_valor_hoje", "bens_12_meses"})


def _day(s):
    try:
        return date.fromisoformat(str(s or "")[:10])
    except ValueError:
        return None


def dm(d) -> str:
    return f"{d.day:02d}/{d.month:02d}"


def month_plus(today, k) -> date:
    """O mesmo dia, k meses depois; o dia 31 num mês de 30 vira o 30."""
    y, m = divmod(today.month - 1 + k, 12)
    year, month = today.year + y, m + 1
    return date(year, month, min(today.day, calendar.monthrange(year, month)[1]))


def month_close(d) -> date:
    return date(d.year, d.month, calendar.monthrange(d.year, d.month)[1])


def months_before(today, n=MONTHLY - 1) -> list:
    """Os n meses antes do de hoje, do mais antigo ao mais novo: [(AAAA-MM, o último dia dele)]."""
    one = date(today.year, today.month, 1)
    return [(m.isoformat()[:7], month_close(m)) for k in range(-n, 0) for m in [month_plus(one, k)]]


def due_group(end, today) -> str:
    from assistant import definitions_inventaria as definitions  # o grupo do Vencimento é o do buscar_itens (due_group), o mesmo do due_group da tela
    return definitions.due_group(end, today)


def runs_out(cons, today, dur_until_at, due=lambda it: False):
    """cons: os consumíveis em uso; dur_until_at(it): até quando dura ou vale (AAAA-MM-DD; vazio sem nenhum dos dois); vence(it): a data é a da validade.
    None sem nenhum com data."""
    with_ = sorted(((it, f) for it in cons for f in [dur_until_at(it)] if f), key=lambda x: (x[1], x[0].get("name") or ""))
    if not with_:
        return None
    groups = [{"id": k, "nome": name, "itens": [it.get("name") or "" for it, f in with_ if due_group(f, today) == k]} for k, name in DUE]
    for g in groups:
        g["n"] = len(g["itens"])
    ran_out, week = groups[0]["n"], groups[1]["n"]
    until = (today + timedelta(days=RUNS_OUT_DAYS)).isoformat()
    in14 = [it.get("name") or "" for it, f in with_ if today.isoformat() <= f <= until]
    nxt = next(((it, f) for it, f in with_ if f >= today.isoformat()), None)
    passed, arrives = (any(due(it) for it, f in with_ if due_group(f, today) == k) for k in ("acabou", "esta_semana"))
    if ran_out:
        sentence, signal = plural(ran_out, f"consumível já acabou{' ou venceu' if passed else ''}", f"consumíveis já acabaram{' ou venceram' if passed else ''}") \
            + ": hora de comprar de novo.", "ruim"
    elif week:
        sentence, signal = plural(week, f"consumível acaba{' ou vence' if arrives else ''}", f"consumíveis acabam{' ou vencem' if arrives else ''}") + " esta semana.", "ruim"
    elif nxt:
        sentence, signal = f"Nada acaba esta semana: o próximo, {nxt[0].get('name') or ''}, {'vence em' if due(nxt[0]) else 'dura até'} {dm(_day(nxt[1]))}.", "bom"
    else:
        sentence, signal = "Nada acaba esta semana.", "bom"
    return {"grupos": groups, "acabou": ran_out, "semana": week, "em14": in14, "total": len(with_), "sem": len(cons) - len(with_),
            "venceu": passed, "frase": sentence, "sinal": signal}


def warranties(items, today, days_of, attachment_of=lambda it: None, until_of=lambda it: it.get("warranty")):
    """items: os itens da casa e os bens; days_of(it): quantos dias faltam (None sem garantia); attachment_of(it): o primeiro anexo ({file, nome}) ou
    None; until_of(it): até quando vai (com a do cartão). None sem nenhuma garantia."""
    with_ = [(it, n) for it in items for n in [days_of(it)] if n is not None]
    if not with_:
        return None
    nxt = sorted(((it, n) for it, n in with_ if 0 <= n <= WAR_WINDOW), key=lambda x: (x[1], x[0].get("name") or ""))
    rows = [{"id": it.get("id"), "nome": it.get("name") or "", "ate": str(until_of(it))[:10], "dias": n,
               **({"anexo": a} if (a := attachment_of(it)) else {})} for it, n in nxt]
    if rows:
        p = rows[0]
        when = "hoje" if p["dias"] == 0 else f"em {dm(_day(p['ate']))}"
        one = len(rows) == 1
        sentence = (f"{plural(len(rows), 'garantia acaba', 'garantias acabam')} nos próximos {WAR_WINDOW} dias"
                 f"{': ' if one else '; a primeira, '}{p['nome']}, {when}.")
        signal = "ruim"
    else:
        sentence, signal = f"Nenhuma garantia acaba nos próximos {WAR_WINDOW} dias.", "bom"
    # No fim de cada um dos 11 meses de antes, quantas acabavam em 30 e em 90 dias (pela data de cada garantia)
    monthly = {ym: {"garantias_30_dias": sum(1 for _it, n in with_ if 0 <= n + (today - end).days <= WAR_LOGO),
                   "garantias_90_dias": sum(1 for _it, n in with_ if 0 <= n + (today - end).days <= WAR_WINDOW)}
              for ym, end in months_before(today)}
    return {"linhas": rows, "total": len(with_), "com_anexo": sum(1 for x in rows if "anexo" in x), "frase": sentence, "sinal": signal,
            "mensal": monthly}


def valuables(items, value_of, room_of=lambda it: ""):
    """items: os itens da casa (sem os bens nem os consumíveis); value_of(it): o valor de hoje; room_of(it): o nome do cômodo.
    As linhas: os de R$ 1 mil ou mais sem foto, o mais caro primeiro. None sem nenhum item de R$ 1 mil ou mais."""
    expensive = sorted(((it, v) for it in items for v in [value_of(it)] if v >= VALUABLE), key=lambda x: (-x[1], x[0].get("name") or ""))
    if not expensive:
        return None
    rows = []
    for it, v in expensive:
        if not it.get("photos"):
            rows.append({"id": it.get("id"), "nome": it.get("name") or "", "v": round(v, 2), "sala": room_of(it)})
    total = sum(x["v"] for x in rows)
    if len(rows) == 1:
        p = rows[0]
        sentence, signal = f"{p['nome']}, de {brl(p['v'], False)}, está sem foto.", "ruim"
    elif rows:
        sentence = (f"{plural(len(rows), 'item', 'itens')} de R$ 1 mil ou mais estão sem foto, {brl(total, False)} ao todo; "
                 f"o mais caro, {rows[0]['nome']}.")
        signal = "ruim"
    else:
        one = len(expensive) == 1
        sentence = "O item de R$ 1 mil ou mais tem foto." if one else f"Os {plural(len(expensive), 'item', 'itens')} de R$ 1 mil ou mais têm foto."
        signal = "bom"
    return {"linhas": rows, "total": len(expensive), "soma": round(total, 2), "frase": sentence, "sinal": signal}


def _taste(it):
    g = it.get("gosto")
    return g.get("v") if isinstance(g, dict) and g.get("v") in ("amei", "odiei") else None


def tastes(cons, loved, disliked, cats):
    """cons: os consumíveis, também os arquivados; amados e odiados: as marcas e os produtos de fora do inventário; cats:
    {id: nome} das categorias dos consumíveis. None sem nada marcado."""
    am = [it for it in cons if _taste(it) == "amei"]
    od = [it for it in cons if _taste(it) == "odiei"]
    if not (am or od or loved or disliked):
        return None
    in_use = [it for it in od if not it.get("archived")]
    echo = sum(1 for it in am + od if it["gosto"].get("by") == "EconomIA") + sum(1 for o in loved + disliked if o.get("by") == "EconomIA")
    by = {}
    for it, k in [(x, "a") for x in am] + [(x, "o") for x in od]:
        c = it.get("cat") if it.get("cat") in cats else "c-outros"
        by.setdefault(c, {"nome": cats.get(c, "Outros"), "a": 0, "o": 0})[k] += 1
    rows = sorted(by.values(), key=lambda x: (-(x["a"] + x["o"]), x["nome"]))
    # As marcas e depois os produtos, cada um na sua linha (só com algum)
    for kind, name in (("marca", "Marcas"), ("produto", "Produtos")):
        a, o = (sum(1 for x in item_list if (x.get("tipo") if x.get("tipo") in ("marca", "produto") else "marca") == kind) for item_list in (loved, disliked))
        if a or o:
            rows.append({"nome": name, "a": a, "o": o})
    na, no = len(am) + len(loved), len(od) + len(disliked)
    if len(in_use) == 1:
        sentence, signal = f"{in_use[0].get('name') or ''} é odiado e ainda está em uso: troque no Substituir.", "ruim"
    elif in_use:
        sentence, signal = f"{len(in_use)} odiados ainda estão em uso: troque no Substituir.", "ruim"
    else:
        sentence, signal = f"Nada do que vocês odeiam está em uso: {plural(na, 'amado', 'amados')} e {plural(no, 'odiado', 'odiados')}.", "bom"
    return {"linhas": rows, "amados": na, "odiados": no, "em_uso": [it.get("name") or "" for it in in_use], "economia": echo,
            "frase": sentence, "sinal": signal}


def depreciation(assets, rate_of, today, today_value):
    """bens: os bens (com valor e data); rate_of(it): a perda por ano em %; valor_hoje(valor, valor_em, taxa, dia): a conta
    do server.py. A série vai de 11 meses atrás a daqui a 12 (24 pontos; o 12º é hoje); um bem conta do dia do valor dele.
    None sem nenhum bem com valor."""
    with_ = [(it, d0) for it in assets for d0 in [_day(it.get("valueAt") or it.get("createdAt"))] if d0 and float(it.get("value") or 0) > 0]
    if not with_:
        return None
    series = []
    for k in range(-11, 13):
        d = month_plus(today, k)
        v = sum(today_value(float(it["value"]), it.get("valueAt") or it.get("createdAt"), rate_of(it), d) for it, d0 in with_ if d >= d0)
        series.append({"mes": d.isoformat()[:7], "rotulo": f"{MONTH_C[d.month - 1]}/{str(d.year)[2:]}", "v": round(v, 2), **({"previsao": True} if k > 0 else {})})
    now, year = series[11]["v"], series[23]["v"]
    diff = year - now
    if round(diff) < 0:
        sentence, signal = f"Os bens perdem {brl(-diff, False)} ({pdf_parts.part(-diff, now)}) nos próximos 12 meses: de {brl(now, False)} para {brl(year, False)}.", "ruim"
    elif round(diff) > 0:
        sentence, signal = f"Os bens ganham {brl(diff, False)} ({pdf_parts.part(diff, now)}) nos próximos 12 meses: de {brl(now, False)} para {brl(year, False)}.", "bom"
    else:
        sentence, signal = "Os bens não perdem valor nos próximos 12 meses.", "neutro"
    # No fim de cada um dos 11 meses de antes, o valor dos bens que já eram da casa e quanto eles perdiam em 12 meses
    monthly = {}
    for ym, end in months_before(today):
        has = [it for it, d0 in with_ if end >= d0]
        if has:
            v = sum(today_value(float(it["value"]), it.get("valueAt") or it.get("createdAt"), rate_of(it), end) for it in has)
            v12 = sum(today_value(float(it["value"]), it.get("valueAt") or it.get("createdAt"), rate_of(it), month_plus(end, 12)) for it in has)
            monthly[ym] = {"bens_valor_hoje": round(v), "bens_12_meses": round(v12 - v)}
    return {"serie": series, "hoje": now, "ano": year, "dif": round(diff, 2), "n": len(with_), "frase": sentence, "sinal": signal, "mensal": monthly}


def bought_at(it):
    """O dia da última compra de um consumível: o dia de onde o Dura até conta (o cadastro, o Comprei, o Comprei hoje
    do EconomIA, o Substituir) ou, sem ele, o do cadastro. None sem data."""
    return _day(it.get("durAt") or it.get("createdAt"))


def consumption(cons, today, bought=bought_at):
    """Os consumíveis em uso comprados no mês de hoje (novos ou repostos), o mais recente primeiro. None sem nenhum
    consumível."""
    if not cons:
        return None
    one = date(today.year, today.month, 1)
    with_ = sorted(((d, it.get("name") or "") for it in cons for d in [bought(it)] if d and one <= d <= today), key=lambda x: (-x[0].toordinal(), x[1]))
    return {"n": len(with_), "nomes": [n for _d, n in with_]}


# ---------------------------------------------------------------- o PDF: os mesmos gráficos, no formato do relatorio.py

def to_pdf(ctx) -> list:
    """Os gráficos novos no formato do relatorio.gerar_pdf (a frase embaixo do título; o sinal na cor dela); Com o id do cartão, para a Ordem dos
    cartões."""
    out = []
    a = ctx.get("acaba")
    if a:
        out.append({"id": "acaba", "titulo": "O que acaba e quando", "frase": a["frase"], "sinal": a["sinal"], "conta": True, "total": a["total"],
                    "linhas": [{"nome": g["nome"], "sub": ", ".join(g["itens"][:2]) + ("…" if g["n"] > 2 else ""), "v": g["n"]}
                               for g in a["grupos"] if g["n"]]})
    g = ctx.get("garantias")
    if g:
        out.append({"id": "garantias", "titulo": "Garantias vencendo", "frase": g["frase"], "sinal": g["sinal"], "total": WAR_WINDOW, "mx": WAR_WINDOW,
                    "linhas": [{"nome": x["nome"], "sub": "com anexo" if "anexo" in x else "", "v": x["dias"], "txt": dm(_day(x["ate"])),
                                "pv": "hoje" if x["dias"] == 0 else plural(x["dias"], "dia", "dias")} for x in g["linhas"][:10]]})
    v = ctx.get("valiosos")
    if v:
        out.append({"id": "valiosos", "titulo": "Valiosos sem foto", "frase": v["frase"], "sinal": v["sinal"], "total": v["soma"],
                    "linhas": [{"nome": x["nome"], "sub": x["sala"], "v": x["v"], "pv": ""} for x in v["linhas"][:10]]})
    d = ctx.get("deprec")
    if d:
        out.append({"id": "deprec", "titulo": "Valor dos bens daqui a um ano", "frase": d["frase"], "sinal": d["sinal"], "serie": d["serie"]})
    return out


# ---------------------------------------------------------------- a ferramenta indicadores do CorrerIA

def _names(item_list, n=3) -> str:
    item_list = [" ".join(str(x).split())[:40] for x in item_list]
    return ", ".join(item_list[:n]) + (f" e mais {len(item_list) - n}" if len(item_list) > n else "")


def _war_names(rows) -> str:
    return "; ".join(f"{x['nome'][:40]} em {dm(_day(x['ate']))}" for x in rows[:3]) or "nenhuma"


def _one(v) -> str:
    return f"{v:.1f}".replace(".", ",").removesuffix(",0")


def items(ctx) -> list:
    out = []
    a = ctx.get("acaba")
    if a:
        out.append({"id": "consumiveis_acabaram", "titulo": "Consumíveis que já acabaram" + (" ou venceram" if a["venceu"] else ""), "valor": a["acabou"], "unidade": "consumíveis",
                    "sinal": "ruim" if a["acabou"] else "bom", "detalhe": _names(a["grupos"][0]["itens"]) or "nenhum"})
        out.append({"id": "acabam_14_dias", "titulo": "Acabam nos próximos 14 dias", "valor": len(a["em14"]), "unidade": "consumíveis",
                    "sinal": "ruim" if a["em14"] else "bom", "detalhe": _names(a["em14"]) or "nenhum"})
    c = ctx.get("consumo")
    if c:  # O sinal, contra a média dos meses de antes, vem no indicadores (_consumption_signal), que tem o mensal
        out.append({"id": "consumo_mes", "titulo": "Consumíveis comprados este mês", "valor": c["n"], "unidade": "consumíveis", "sinal": "neutro",
                    "detalhe": _names(c["nomes"]) or "nenhum"})
    g = ctx.get("garantias")
    if g:
        g30 = [x for x in g["linhas"] if x["dias"] <= WAR_LOGO]
        out.append({"id": "garantias_30_dias", "titulo": "Garantias que acabam em 30 dias", "valor": len(g30), "unidade": "garantias",
                    "sinal": "ruim" if g30 else "bom", "detalhe": _war_names(g30)})
        out.append({"id": "garantias_90_dias", "titulo": "Garantias que acabam em 90 dias", "valor": len(g["linhas"]), "unidade": "garantias",
                    "sinal": g["sinal"], "detalhe": _war_names(g["linhas"])})
    v = ctx.get("valiosos")
    if v:
        out.append({"id": "valiosos_sem_foto", "titulo": "Itens de R$ 1 mil ou mais sem foto",
                    "valor": len(v["linhas"]), "unidade": "itens", "sinal": v["sinal"],
                    "detalhe": _names([x["nome"] for x in v["linhas"]]) or f"os {v['total']} têm foto"})
    rc = ctx.get("recalls")  # A conferência de recall do mês (busca.recalls)
    if rc:
        out.append({"id": "recalls", "titulo": "Itens com recall aberto", "valor": rc["n"], "unidade": "itens",
                    "sinal": "ruim" if rc["n"] else "bom", "detalhe": _names(rc["nomes"]) or "nenhum recall nos itens conferidos"})
    s = ctx.get("gostos")
    if s:
        out.append({"id": "odiados_em_uso", "titulo": "Odiados ainda em uso", "valor": len(s["em_uso"]), "unidade": "consumíveis",
                    "sinal": s["sinal"], "detalhe": _names(s["em_uso"]) or "nenhum"})
        out.append({"id": "amados", "titulo": "Amados", "valor": s["amados"], "unidade": "consumíveis, marcas e produtos", "sinal": "neutro",
                    "detalhe": f"{s['economia']} marcados pelo EconomIA" if s["economia"] else ""})
        out.append({"id": "odiados", "titulo": "Odiados", "valor": s["odiados"], "unidade": "consumíveis, marcas e produtos", "sinal": "neutro", "detalhe": ""})
    d = ctx.get("deprec")
    if d:
        out.append({"id": "bens_valor_hoje", "titulo": "Valor dos bens hoje", "valor": round(d["hoje"]), "unidade": "R$", "sinal": "neutro",
                    "detalhe": plural(d["n"], "bem", "bens")})
        out.append({"id": "bens_12_meses", "titulo": "Os bens nos próximos 12 meses", "valor": round(d["dif"]), "unidade": "R$", "sinal": d["sinal"],
                    "detalhe": d["frase"]})
    return out


def compact_charts(ctx) -> list:
    """Com graficos: true, os números de cada gráfico, compactos (até 24 pontos), para a Conversa do CorrerIA analisar."""
    out = []
    a = ctx.get("acaba")
    if a:
        out.append({"id": "o_que_acaba", "titulo": "O que acaba e quando", "pergunta": "Quantos consumíveis acabam em cada período?",
                    "sinal": a["sinal"], "frase": a["frase"], "serie": [{"rotulo": g["nome"], "n": g["n"]} for g in a["grupos"]]})
    g = ctx.get("garantias")
    if g:
        out.append({"id": "garantias_vencendo", "titulo": "Garantias vencendo", "pergunta": f"Que garantias acabam nos próximos {WAR_WINDOW} dias?",
                    "sinal": g["sinal"], "frase": g["frase"],
                    "serie": [{"rotulo": x["nome"][:40], "dias": x["dias"], **({"anexo": True} if "anexo" in x else {})} for x in g["linhas"][:24]]})
    v = ctx.get("valiosos")
    if v:
        out.append({"id": "valiosos_sem_foto", "titulo": "Valiosos sem foto", "pergunta": "Que itens de R$ 1 mil ou mais estão sem foto?",
                    "sinal": v["sinal"], "frase": v["frase"], "serie": [{"rotulo": x["nome"][:40], "v": round(x["v"])} for x in v["linhas"][:24]]})
    d = ctx.get("deprec")
    if d:
        out.append({"id": "depreciacao", "titulo": "Valor dos bens daqui a um ano", "pergunta": "Quanto valem os bens mês a mês, com a previsão de 12 meses?",
                    "sinal": d["sinal"], "frase": d["frase"],
                    "serie": [{"mes": x["mes"], "v": round(x["v"]), **({"previsao": True} if x.get("previsao") else {})} for x in d["serie"]]})
    return out


def monthly(ctx, its, today, log=None) -> list:
    """Os 12 meses, o de hoje por último, com parcial (os números de agora). Nos 11 de antes, o que tem data sai das datas dos itens
    (DATADOS); o resto, do log, desde a instalação. Só os números do que está ligado agora (os de its); um mês sem nenhum fica de fora."""
    alive_items = {x["id"]: x["valor"] for x in its if isinstance(x["valor"], (int, float))}
    months = (log or {}).get("meses") if isinstance((log or {}).get("meses"), dict) else {}
    dated_values = {}
    for k in ("garantias", "deprec"):
        for ym, v in ((ctx.get(k) or {}).get("mensal") or {}).items():
            dated_values.setdefault(ym, {}).update(v)
    out = []
    for ym, _end in months_before(today):
        reg = months.get(ym) if isinstance(months.get(ym), dict) else {}
        v = {k: n for k, n in reg.items() if k in alive_items and k not in DATED_METRICS and isinstance(n, (int, float)) and not isinstance(n, bool)}
        v.update({k: n for k, n in dated_values.get(ym, {}).items() if k in alive_items})
        if v:
            out.append({"mes": ym, **v})
    if alive_items:
        out.append({"mes": today.isoformat()[:7], "parcial": True, **alive_items})
    return out


def _consumption_signal(its, mens) -> None:
    """O consumo_mes contra a média dos meses fechados de antes (até 3): acima de 10% a mais, ruim; senão, bom; sem
    nenhum mês de antes no log, neutro."""
    x = next((x for x in its if x["id"] == "consumo_mes"), None)
    if not x:
        return
    base = [m["consumo_mes"] for m in mens if not m.get("parcial") and "consumo_mes" in m][-CONSUMPTION_MONTHS:]
    if not base:
        x["detalhe"] += "; ainda sem a média dos meses de antes"
        return
    media = sum(base) / len(base)
    x["sinal"] = "ruim" if x["valor"] > media * 1.1 else "bom"
    x["detalhe"] += f"; média de {_one(media)} por mês ({plural(len(base), 'mês', 'meses')} de antes)"


def indicators(ctx, today, log=None, with_charts=False) -> dict:
    """A ferramenta indicadores: {app, em, itens, mensal[, graficos]}; o mensal: os 12 meses (o mensal)."""
    its = items(ctx)
    mens = monthly(ctx, its, today, log)
    _consumption_signal(its, mens)
    out = {"app": "inventario", "em": today.isoformat(), "itens": its, "mensal": mens}
    if with_charts:
        out["graficos"] = compact_charts(ctx)
    return out


# ---------------------------------------------------------------- o log (/data/indicadores.json)

def record(log, ctx, today) -> bool:
    """Guarda os números de hoje no mês de hoje (o último do mês fica); 36 meses. True se mudou. Só os que não têm data (os DATADOS saem das datas
    dos itens)."""
    if not isinstance(log.get("meses"), dict):
        log["meses"] = {}
    months = log["meses"]
    new_item = {x["id"]: x["valor"] for x in items(ctx) if isinstance(x["valor"], (int, float)) and x["id"] not in DATED_METRICS}
    ym, changed = today.isoformat()[:7], False
    if new_item and months.get(ym) != new_item:
        months[ym] = new_item
        changed = True
    for stale in sorted(months)[:-LOG_MONTHS]:
        del months[stale]
        changed = True
    return changed


# ---------------------------------------------------------------- a Ordem dos cartões da tela Gráficos

# Os cartões da tela Gráficos, na ordem de fábrica (o CARD_GRAPHS da tela; o id é o do cartão, sem o g-). Os ajustes guardam a ordem da
# casa (graficos_ordem; vazia, esta) e os escondidos (graficos_ocultos), os mesmos em todo aparelho. Um cartão novo entra aqui e na tela.
CARD_GRAPHS = ("kpis", "acaba", "garantias", "valiosos", "luz", "deprec", "time", "valor", "cotas", "uso_ia")  # O Gasto de luz; O gostos saiu; Limites das integrações nos Gráficos; O Uso da IA
# Os cartões do Agora que mudam de ordem (o NOW_CARDS da tela), guardados em agora_ordem e agora_ocultos, com as mesmas funções.
# Primeiro os que pedem ação; depois, os que só informam (as Garantias vencendo)
NOW_CARDS = ("cons", "pilhas", "notas", "novas", "bilhetes", "devolver", "garantias", "comodos", "bens", "recentes")
# Os do Relatório (o REL_CARDS da tela e do relatorio.py), em relatorio_ordem e relatorio_ocultos: a tela e o PDF. ORDENS: cada tela com a Ordem
# dos cartões
SORT_ORDERS = {"graficos": CARD_GRAPHS, "agora": NOW_CARDS, "relatorio": REL_CARDS}


def order_now(saves) -> list:
    """A ordem do Agora guardada. Uma sem o novas é antiga (a janela manda sempre a ordem inteira): nela os Consumíveis passam para antes
    dos Cômodos, se estavam depois, e os cartões que ela não tinha entram logo depois deles. Com o novas, vale a ordem que a pessoa
    arrastou. Vazia, continua vazia."""
    stale = chart_cards(saves, NOW_CARDS)
    if "novas" in stale and "pilhas" not in stale:  # As Pilhas fracas entram logo depois dos Consumíveis acabando
        stale.insert(stale.index("cons") + 1 if "cons" in stale else 0, "pilhas")
    if "garantias" in stale and "novas" in stale and "devolver" not in stale:  # O Dá para devolver entra logo antes das Garantias vencendo
        stale.insert(stale.index("garantias"), "devolver")
    if "novas" in stale and "bilhetes" not in stale:  # Os Bilhetes para emitir entram logo depois das Novidades para ler
        stale.insert(stale.index("novas") + 1, "bilhetes")
    if not stale or "novas" in stale:
        return stale
    order = charts_order(stale, ("comodos", "bens", "cons", "recentes"))  # a ordem de fábrica antiga, para um cartão que ela não tinha
    if order.index("cons") > order.index("comodos"):
        order.remove("cons")
        order.insert(order.index("comodos"), "cons")
    i = order.index("cons") + 1
    order[i:i] = ["pilhas", "notas", "novas", "bilhetes", "devolver", "garantias"]
    return order_to_store(order, NOW_CARDS)


def chart_cards(item_list, all_items=CARD_GRAPHS) -> list:
    """Os ids guardados que existem, sem repetir (um desconhecido sai)."""
    return list(dict.fromkeys(x for x in item_list if isinstance(x, str) and x in all_items)) if isinstance(item_list, list) else []


def charts_order(saves, all_items=CARD_GRAPHS) -> list:
    """A ordem guardada primeiro; um cartão que ela não tem (um novo) vai para o fim (o charts_sort_order do card-order.js)."""
    stays = chart_cards(saves, all_items)
    return stays + [x for x in all_items if x not in stays]


def charts_to_show(settings, all_items=CARD_GRAPHS, screen="graficos") -> list:
    """Os cartões da tela (Gráficos ou Relatório) na ordem da casa, sem os escondidos (um novo entra ligado; o charts_to_show
    da tela)."""
    aj = settings if isinstance(settings, dict) else {}
    hidden_items = set(chart_cards(aj.get(f"{screen}_ocultos"), all_items))
    return [x for x in charts_order(aj.get(f"{screen}_ordem"), all_items) if x not in hidden_items]


def order_to_store(item_list, all_items=CARD_GRAPHS) -> list:
    """O que vai para o graficos_ordem: só os que existem; a ordem de sempre fica vazia (assim um cartão novo vai para o lugar
    dele na ordem de sempre, não para o fim)."""
    order = chart_cards(item_list, all_items)
    return [] if charts_order(order, all_items) == list(all_items) else order

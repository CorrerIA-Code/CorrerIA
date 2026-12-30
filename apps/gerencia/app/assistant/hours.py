"""As horas trabalhadas e o salário por hora."""

from datetime import date
from services import calc
from services import hourly_salary
from integrations import shared_data
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from assistant import analysis
from assistant import fixed


def _without_hours(d):
    c = hourly_salary.config(d)
    if not c["ligado"]:
        raise definitions.ToolError("O Salário por hora está desligado: ligue em Mais › Configurações › Integrações (ou com gerencia_salario_por_hora).")
    if not hourly_salary._recurring(d, c):
        raise definitions.ToolError("Falta escolher o fixo do salário (gerencia_salario_por_hora com fixo).")
    if c["valor"] <= 0:
        raise definitions.ToolError("Falta o valor da hora (gerencia_salario_por_hora com valor_hora).")
    return c


def _day_h(iso):
    dt = date.fromisoformat(iso)
    return f"{SHORT_WEEKDAYS[dt.weekday()]}, {values._dm(iso)[:5]}"


SHORT_WEEKDAYS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def _hours(d, a, today):
    """O Ver horas da tela, em texto."""
    c = hourly_salary.config(d)
    if not c["ligado"]:
        return "O Salário por hora está desligado (Mais › Configurações › Integrações). Com ele, um fixo de recebimento vem das horas lançadas."
    ym, e, r = values._ym_month(a.get("mes"), today), hourly_salary.state(d, today), hourly_salary._recurring(d, c)
    rows = sorted((x for x in hourly_salary.hour_entries(d) if str(x.get("data") or "")[:7] == ym), key=lambda x: x["data"])
    tot = hourly_salary.of_month(d, ym)
    out = [f"Salário por hora: {values._brl(c['valor'])} a hora, estimativa de {hourly_salary.fmt_h(c['estimativa'])} h por mês"
           + (f", no fixo {r.get('descricao')} ({r['id']})." if r else ". Falta escolher o fixo do salário.")]
    enters = hourly_salary._enters(d, r, calc._ym_plus(ym, 1)) if r else ""
    when = f" (entra em {values._dm(enters)})" if enters else ""
    if ym == e["mes"]:
        out.append(f"Horas de {hourly_salary.month_name(ym)}: {hourly_salary.fmt_h(e['horas'])} h em {e['uteis']} de {e['uteis_mes']} dias úteis"
                   + (f", {hourly_salary.fmt_h(e['media'])} h por dia útil." if e["media"] else "."))
        out.append(f"Previsão do mês: {hourly_salary.fmt_h(e['previsao'])} h ({'pela média' if e['fonte'] == 'media' else 'pela estimativa'}), "
                   f"{values._brl(e['projetado'])} no salário de {hourly_salary.month_name(ym)}{when}.")
    else:
        out.append(f"Horas de {hourly_salary.month_name(ym)} de {ym[:4]}: {hourly_salary.fmt_h(tot)} h, {values._brl(calc._r2(tot * c['valor']))} no salário{when}.")
    if rows:
        out.append("Lançadas:")
        out += [f"- {_day_h(x['data'])}: {hourly_salary.fmt_move(x['horas'])} h" + (f" · {x['obs']}" if x.get("obs") else "") + f" · id: {x['id']}" for x in rows]
    else:
        out.append("Nenhuma hora lançada nesse mês.")
    # O que a tela mostra nos Avisos do Agora e no Ver horas
    still_missing = [x for x in hourly_salary.days_without_time(d, today) if x[:7] == ym]
    if still_missing:
        out.append(f"{analysis._days_without_time(len(still_missing))}: {analysis._day_list(still_missing, 62)}.")
    free_list = sorted(x for x in hourly_salary.days_off(d) if x[:7] == ym)
    if free_list:
        out.append(f"Não trabalhei: {analysis._day_list(free_list, 62)}.")
    return "\n".join(out)


def _post_hours(d, a, today):
    c = _without_hours(d)
    h = hourly_salary.hours_of(a.get("horas"))
    if h is None:
        raise definitions.ToolError(f"Horas inválidas: {a.get('horas')}. Como 8, 7,5 ou 7:30, até {hourly_salary.MAX_HOUR_TOTAL}.")
    day = values._data(a.get("data"), today)
    if day > today:
        raise definitions.ToolError("Só dá para lançar horas até hoje.")
    o = {"id": shared_data.uid(), "data": day.isoformat(), "horas": h}
    obs = values._text(a.get("obs"), hourly_salary.MAX_REMARK)
    if obs:
        o["obs"] = obs
    d.setdefault("horas", []).append(o)
    d["horas"] = hourly_salary.clear_hour_entries(d["horas"])
    hourly_salary.apply(d, today, shared_data.uid)
    e = hourly_salary.state(d, today)
    ym = o["data"][:7]
    tot = hourly_salary.of_month(d, ym)
    end = (f" Previsão de {hourly_salary.month_name(ym)}: {hourly_salary.fmt_h(e['previsao'])} h, {values._brl(e['projetado'])} no salário."
           if ym == e["mes"] else f" Total de {hourly_salary.month_name(ym)}: {hourly_salary.fmt_h(tot)} h, {values._brl(calc._r2(tot * c['valor']))}.")
    return f"Lançadas {hourly_salary.fmt_move(h)} h em {_day_h(o['data'])}." + end + f" id: {o['id']}"


def _delete_hours(d, a, today):
    ls = hourly_salary.hour_entries(d)
    if a.get("id"):
        x = next((y for y in ls if y.get("id") == str(a["id"])), None)
        if not x:
            raise definitions.ToolError(f"Horas não encontradas: {a['id']}. Veja os ids em gerencia_horas.")
    elif a.get("data"):
        day = values._data(a["data"], today).isoformat()
        findings = [y for y in ls if y.get("data") == day]
        if not findings:
            raise definitions.ToolError(f"Nenhuma hora lançada em {values._dm(day)}.")
        if len(findings) > 1:
            raise definitions.ToolError(f"{values._dm(day)} tem {len(findings)} linhas: diga o id (" + ", ".join(f"{hourly_salary.fmt_move(y['horas'])} h: {y['id']}" for y in findings) + ").")
        x = findings[0]
    else:
        raise definitions.ToolError("Diga o id (de gerencia_horas) ou a data.")
    d["horas"] = [y for y in ls if y is not x]
    hourly_salary.apply(d, today, shared_data.uid)
    return f"Apagadas {hourly_salary.fmt_move(x['horas'])} h de {_day_h(x['data'])}."


def _did_not_work(d, a, today):
    """O Não trabalhei e o Desfazer dele. As folgas ficam nos ajustes das horas (horas.limpar_folgas)."""
    _without_hours(d)
    v = a.get("datas") if isinstance(a.get("datas"), list) else [a.get("datas")]
    v = [x for x in v if x not in (None, "")]
    if not v:
        raise definitions.ToolError("Falta dizer os dias (datas).")
    days = sorted({values._data(x, today, "data", default_value=False) for x in v})
    free_list = hourly_salary.days_off(d)
    if a.get("desfazer") is True:
        mud = [x.isoformat() for x in days if x.isoformat() in free_list]
        if not mud:
            raise definitions.ToolError("Nenhum desses dias está como Não trabalhei. Veja os dias em gerencia_horas.")
        d["ajustes"]["hora_folgas"] = hourly_salary.clear_days_off(sorted(free_list - set(mud)))
        return f"Desfeito o Não trabalhei: {analysis._day_list(mud, 62)}."
    if days[-1] > today:
        raise definitions.ToolError("Só dá para marcar até hoje.")
    with_ = {str(x.get("data") or "")[:10] for x in hourly_salary.hour_entries(d)}
    outside = [f"{_day_h(x.isoformat())} ({'com horas lançadas' if x.isoformat() in with_ else 'fim de semana ou feriado'})"
            for x in days if x.isoformat() in with_ or not calc.business_day(x)]
    mud = [x.isoformat() for x in days if x.isoformat() not in with_ and calc.business_day(x)]
    if not mud:
        raise definitions.ToolError(f"Nada para marcar: {', '.join(outside)}.")
    d["ajustes"]["hora_folgas"] = hourly_salary.clear_days_off(sorted(free_list | set(mud)))
    return f"Não trabalhei: {analysis._day_list(mud, 62)}." + (f" Ficaram de fora: {', '.join(outside)}." if outside else "")


def _salary_per_hour(d, a, today):
    aj = d.setdefault("ajustes", {})
    mud = []
    if a.get("fixo") not in (None, ""):
        r = fixed._recurring(d, a["fixo"])
        if r.get("tipo") != "receita":
            raise definitions.ToolError(f"{r.get('descricao')} é um gasto: escolha um fixo de recebimento.")
        aj["hora_fixo"] = r["id"]
        mud.append(f"fixo {r.get('descricao')}")
    if a.get("valor_hora") is not None:
        v = calc.num(a["valor_hora"], -1)
        if not 0 <= v <= hourly_salary.MAX_VALUE:
            raise definitions.ToolError("valor_hora inválido.")
        aj["hora_valor"] = calc._r2(v)
        mud.append(f"hora a {values._brl(v)}")
    if a.get("estimativa_mes") is not None:
        v = calc.num(a["estimativa_mes"], -1)
        if not 0 <= v <= hourly_salary.MAX_PER_MONTH:
            raise definitions.ToolError("estimativa_mes: de 0 a 744 horas.")
        aj["hora_mes"] = calc._r2(v)
        mud.append(f"estimativa de {hourly_salary.fmt_h(v)} h")
    if isinstance(a.get("ligado"), bool):
        aj["hora_on"] = a["ligado"]
        if a["ligado"] and not aj.get("hora_fixo"):
            r = next((x for x in d.get("recorrencias", []) if x.get("tipo") == "receita"), None)
            if r:
                aj["hora_fixo"] = r["id"]
        mud.append("ligado" if a["ligado"] else "desligado")
    if not mud:
        raise definitions.ToolError("Diga o que muda: ligado, fixo, valor_hora ou estimativa_mes.")
    hourly_salary.apply(d, today, shared_data.uid)
    e = hourly_salary.state(d, today)
    end = (f" Previsão de {hourly_salary.month_name(e['mes'])}: {hourly_salary.fmt_h(e['previsao'])} h, {values._brl(e['projetado'])} no salário."
           if e["pronto"] else (" Falta o fixo ou o valor da hora." if e["ligado"] else ""))
    return f"Salário por hora: {', '.join(mud)}." + end

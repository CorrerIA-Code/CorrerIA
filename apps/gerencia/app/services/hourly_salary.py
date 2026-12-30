"""Salário por hora: as horas lançadas (d["horas"]: {id, data, horas, obs}) de um mês viram o salário do mês seguinte.

No mês de agora, a previsão é a média por dia útil já passado vezes os dias úteis do mês (sem sábado, domingo e feriado nacional); sem
horas ainda, a estimativa do mês. O salário do mês seguinte fica com a previsão, e o deste mês, com as horas do mês passado, enquanto não
forem recebidos; o valor padrão do fixo fica com a estimativa. A mesma conta da tela (hours_state, apply_hours): as duas escrevem a
mesma coisa."""

import calendar
import copy
import re
from datetime import date, timedelta

from services import calc

MAX_HOUR_TOTAL = 744  # numa linha: até um mês inteiro (quem lança o total do mês)
MAX_VALUE = 100000.0  # o valor da hora
MAX_PER_MONTH = 744.0  # a estimativa do mês
MAX_HOUR_ENTRIES = 5000
MAX_PER_DAY = 24  # Acima disto numa linha, é o total de vários dias
MAX_DAYS_OFF = 400  # Os dias marcados com Não trabalhei
MAX_REMARK = 200
DEFAULT_ESTIMATE = 160
NOTICE_HOUR = "18:00"  # O aviso das horas do dia
NOTICE_DAYS = (1, 2, 3, 4, 5)  # os dias da semana como na tela (0 domingo … 6 sábado): de segunda a sexta
MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
OBS_RE = re.compile(r"(?:^| · )?Horas: .*$")
_HM_RE = re.compile(r"(\d{1,3})\s*(?:h|:)\s*(\d{1,2})?\s*(?:min|m)?")
_DATA_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")  # O Início e o Fim


def hours_of(v):
    """As horas como a pessoa escreve: «6», «6,5», «7.5», «6:30», «6h30», «6h»; None fora de (0, 744]."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        n = float(v)
    else:
        t = str(v).strip().lower().replace(" ", "")
        m = _HM_RE.fullmatch(t)
        if m:
            mi = int(m.group(2) or 0)
            if mi >= 60:
                return None
            n = int(m.group(1)) + mi / 60
        else:
            n = calc.num_br(t, None)
            if n is None:
                return None
    n = calc._r2(n)
    return n if 0 < n <= MAX_HOUR_TOTAL else None


def fmt_h(h):
    """«7,5», «172» (uma casa, sem o «,0»): o mesmo do fmtH da tela."""
    x = calc._r2(h)
    x = int(x * 10 + 0.5) / 10 if x >= 0 else -int(-x * 10 + 0.5) / 10
    t = f"{x:.1f}".replace(".", ",")
    return t[:-2] if t.endswith(",0") else t


def fmt_move(h):
    """«9,25», «7,5», «8»: as horas de uma linha como foram lançadas; o mesmo do hours_txt da tela (os totais: fmt_h)."""
    return f"{calc._r2(calc.num(h)):.2f}".rstrip("0").rstrip(".").replace(".", ",")


def pause_txt(n):
    """A pausa como nos botões da tela: «45 min», «1 h», «1h30», «2 h»; o mesmo do pause_txt da tela."""
    return f"{n} min" if n < 60 else f"{n // 60}h{n % 60:02d}" if n % 60 else f"{n // 60} h"


def config(d):
    a = d.get("ajustes") or {}
    return {"ligado": a.get("hora_on") is True, "fixo": str(a.get("hora_fixo") or ""),
            "valor": calc.num(a.get("hora_valor")), "estimativa": calc.num(a.get("hora_mes"), DEFAULT_ESTIMATE)}


def clean_settings(aj):
    """O que vale nos ajustes (o normalizar do server.py)."""
    aj["hora_on"] = aj.get("hora_on") is True
    aj["hora_fixo"] = str(aj.get("hora_fixo") or "")[:40] if isinstance(aj.get("hora_fixo"), str) else ""
    v = aj.get("hora_valor")
    aj["hora_valor"] = calc._r2(float(v)) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= MAX_VALUE else 0
    e = aj.get("hora_mes")
    aj["hora_mes"] = calc._r2(float(e)) if isinstance(e, (int, float)) and not isinstance(e, bool) and 0 <= e <= MAX_PER_MONTH else DEFAULT_ESTIMATE
    aj["hora_aviso"] = aj.get("hora_aviso") is True
    h = aj.get("hora_aviso_hora")
    aj["hora_aviso_hora"] = h if isinstance(h, str) and _TIME_RE.match(h) else NOTICE_HOUR
    ds = aj.get("hora_aviso_dias")
    ds = sorted({x for x in ds if isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= 6}) if isinstance(ds, list) else []
    aj["hora_aviso_dias"] = ds or list(NOTICE_DAYS)
    aj["hora_folgas"] = clear_days_off(aj.get("hora_folgas"))


def clear_days_off(v):
    """Os dias marcados com Não trabalhei (AAAA-MM-DD): só os que existem, sem repetir, em ordem; os últimos MAX_DAYS_OFF."""
    v = v if isinstance(v, list) else []
    return sorted({x for x in v if isinstance(x, str) and _DATA_RE.match(x) and calc.parse_data(x)})[-MAX_DAYS_OFF:]


def days_off(d):
    """Os dias marcados com Não trabalhei."""
    v = (d.get("ajustes") or {}).get("hora_folgas")
    return {x for x in v if isinstance(x, str)} if isinstance(v, list) else set()


def is_time_to_notify(aj, now):
    """Hoje é um dos dias escolhidos e já passou do horário do aviso das horas?"""
    if (now.weekday() + 1) % 7 not in (aj.get("hora_aviso_dias") or NOTICE_DAYS):
        return False
    h, m = (int(x) for x in str(aj.get("hora_aviso_hora") or NOTICE_HOUR).split(":"))
    return (now.hour, now.minute) >= (h, m)


def left_today(d, today):
    """Nenhuma linha de horas com a data de hoje (AAAA-MM-DD)? O dia marcado com Não trabalhei não falta."""
    return today not in days_off(d) and not any(x.get("data") == today for x in hour_entries(d))


def clear_hour_entries(item_list):
    """As linhas de horas que valem: o id, a data (AAAA-MM-DD), as horas e a observação; as últimas MAX_HOUR_ENTRIES."""
    out = []
    for x in item_list if isinstance(item_list, list) else []:
        if not isinstance(x, dict) or not _DATA_RE.match(str(x.get("data") or "")) or not calc.parse_data(x["data"]):
            continue
        h = hours_of(x.get("horas"))
        if h is None or not isinstance(x.get("id"), str) or not x["id"]:
            continue
        o = {"id": x["id"][:40], "data": x["data"], "horas": h}
        # O horário de onde as horas saíram (o Início, o Fim e a Pausa, em minutos), quando vem inteiro
        ini, end, pause = str(x.get("ini") or ""), str(x.get("fim") or ""), x.get("pausa")
        if _TIME_RE.match(ini) and _TIME_RE.match(end) and isinstance(pause, int) and not isinstance(pause, bool) and 0 <= pause <= 600:
            o.update(ini=ini, fim=end, pausa=pause)
        obs = " ".join(str(x.get("obs") or "").split())[:MAX_REMARK]
        if obs:
            o["obs"] = obs
        out.append(o)
    return out[-MAX_HOUR_ENTRIES:]


def hour_entries(d):
    return [x for x in d.get("horas") or [] if isinstance(x, dict)]


def of_month(d, ym):
    s = 0.0
    for x in hour_entries(d):
        if str(x.get("data") or "")[:7] == ym:
            s += calc.num(x.get("horas"))
    return calc._r2(s)


def workdays(a, m, until):
    """Os dias úteis (segunda a sexta, sem os feriados nacionais) do dia 1 ao dia `ate` do mês."""
    return sum(1 for day in range(1, until + 1) if calc.business_day(date(a, m, day)))


def month_of(d, today):
    """As horas do mês de hoje: lançadas, os dias úteis passados (hoje conta quando já tem horas lançadas), a média por dia
    útil e a previsão do mês (a média vezes os dias úteis do mês; sem horas, a estimativa)."""
    c = config(d)
    ym, a, m = today.isoformat()[:7], today.year, today.month
    total = workdays(a, m, calendar.monthrange(a, m)[1])
    done_list = of_month(d, ym)
    today_has = any(str(x.get("data") or "") == today.isoformat() for x in hour_entries(d))
    past_items = workdays(a, m, today.day - 1) + (1 if calc.business_day(today) and today_has else 0)
    if done_list > 0 and past_items > 0:
        media, forecast, source = calc._r2(done_list / past_items), calc._r2(max(done_list, done_list / past_items * total)), "media"
    else:
        media, forecast, source = 0.0, calc._r2(max(done_list, c["estimativa"])), "estimativa"
    return {"mes": ym, "horas": done_list, "uteis": past_items, "uteis_mes": total, "media": media, "previsao": forecast, "fonte": source}


def _recurring(d, c):
    return next((r for r in d.get("recorrencias", []) if isinstance(r, dict) and r.get("id") == c["fixo"] and r.get("tipo") == "receita"), None)


def _enters(d, r, ym):
    """O dia em que o salário daquele mês entra: o do lançamento, se já tem um (e não foi pulado), ou o dia do fixo."""
    x = next((l for l in d.get("lancamentos", []) if isinstance(l, dict) and l.get("recorrencia") == r["id"]
              and l.get("competencia") == ym and not l.get("pulado")), None)
    if x and calc.parse_data(x.get("data")):
        return str(x["data"])[:10]
    return calc.recurring_date_ym(r, ym).isoformat()


def state(d, today=None):
    """Tudo o que a tela e as ferramentas mostram: os ajustes, o fixo, o mês de agora, a previsão e os valores."""
    today = today or date.today()
    c = config(d)
    r = _recurring(d, c)
    me = month_of(d, today)
    ant = calc._ym_plus(me["mes"], -1)
    h_prev, v = of_month(d, ant), c["valor"]
    return dict(c, **me, fixo_nome=str((r or {}).get("descricao") or ""), pronto=bool(c["ligado"] and r and v > 0),
                para=calc._ym_plus(me["mes"], 1), entra=_enters(d, r, calc._ym_plus(me["mes"], 1)) if r else "", atual=calc._r2(me["horas"] * v), projetado=calc._r2(me["previsao"] * v),
                anterior={"mes": ant, "horas": h_prev, "valor": calc._r2(h_prev * v)})


def days_without_time(d, today=None):
    """Os dias úteis sem nenhuma hora lançada, até ontem: os deste mês e, enquanto o salário das horas do mês passado não foi recebido (nem
    pulado), os dele também. Ficam de fora os dias até o primeiro com horas (quem começou ontem não abre devendo o mês), os marcados com
    Não trabalhei e o mês com uma linha acima de 24 h (o total da semana ou do mês). Igual ao days_without_time da tela, que põe também o de
    hoje depois do horário do aviso."""
    today = today or date.today()
    c = config(d)
    r = _recurring(d, c)
    with_ = {str(x.get("data") or "")[:10] for x in hour_entries(d)} - {""}
    if not (c["ligado"] and r and c["valor"] > 0 and with_):
        return []
    ym = today.isoformat()[:7]
    x = next((l for l in d.get("lancamentos") or [] if isinstance(l, dict) and l.get("recorrencia") == r["id"] and l.get("competencia") == ym), None)
    is_open = calc.active_in(r, ym) and not (x and (x.get("pago") or x.get("pulado")))
    totals_list = {str(x.get("data") or "")[:7] for x in hour_entries(d) if calc.num(x.get("horas")) > MAX_PER_DAY}
    outside, first = with_ | days_off(d), min(with_)
    day, out = date.fromisoformat((calc._ym_plus(ym, -1) if is_open else ym) + "-01"), []
    while day < today:
        s = day.isoformat()
        if s > first and s not in outside and s[:7] not in totals_list and calc.business_day(day):
            out.append(s)
        day += timedelta(days=1)
    return out


def month_name(ym):
    return MONTHS[int(ym[5:7]) - 1]


SHORT_DAYS = ("seg", "ter", "qua", "qui", "sex", "sáb", "dom")


def time_log(d, today):
    """As horas lançadas do mês
    passado e do mês de hoje, dia a dia, para o Relatório › Financeiro. Cada mês: o nome, as linhas (o dia, o horário, as
    horas e a observação), o total e o que dá no salário. Sem o Salário por hora ligado, nada."""
    c = config(d)
    if not c["ligado"]:
        return []
    current = f"{today.year:04d}-{today.month:02d}"
    before = f"{today.year - (today.month == 1):04d}-{12 if today.month == 1 else today.month - 1:02d}"
    out = []
    for ym in (before, current):
        xs = sorted((x for x in hour_entries(d) if str(x.get("data") or "")[:7] == ym), key=lambda x: (str(x.get("data")), str(x.get("ini") or "")))
        if not xs:
            continue
        rows = []
        for x in xs:
            dt = calc.parse_data(x["data"])
            day = f"{SHORT_DAYS[dt.weekday()]}, {dt.day:02d}/{dt.month:02d}" if dt else str(x["data"])
            hor = f"{x['ini']} às {x['fim']}" + (f" ({pause_txt(x['pausa'])} de pausa)" if x.get("pausa") else "") if x.get("ini") else ""
            rows.append((day, hor, fmt_move(x.get("horas")) + " h", str(x.get("obs") or "")))
        tot = of_month(d, ym)
        out.append({"mes": f"{month_name(ym)} de {ym[:4]}", "linhas": rows, "total": fmt_h(tot) + " h",
                    "salario": calc.fmt_brl(calc._r2(tot * c["valor"]), 0) if c["valor"] else ""})
    return out


def _days(n):
    return f"{n} dia útil" if n == 1 else f"{n} dias úteis"


def forecast_obs(e):
    """A linha que o salário do mês seguinte leva na observação (o «Energia: …» da conta de luz)."""
    m = month_name(e["mes"])
    if e["fonte"] == "media":
        return (f"Horas: {m}, {fmt_h(e['horas'])} h em {_days(e['uteis'])} ({fmt_h(e['media'])} h por dia) · "
                f"previsão de {fmt_h(e['previsao'])} h em {_days(e['uteis_mes'])}")
    if e["horas"] > 0:
        return f"Horas: {m}, {fmt_h(e['horas'])} h até agora · previsão de {fmt_h(e['previsao'])} h pela estimativa"
    return f"Horas: {m}, previsão de {fmt_h(e['previsao'])} h pela estimativa"


def final_obs(ym, h):
    return f"Horas: {month_name(ym)}, {fmt_h(h)} h"


def _materialize(r, ym, new_item_id):
    """O fixo daquele mês virando um lançamento (o materialize(instance(r, ym)) da tela)."""
    a, m = int(ym[:4]), int(ym[5:7])
    o = {"id": new_item_id, "tipo": "receita", "descricao": r.get("descricao", ""), "valor": calc.num(r.get("valor")),
         "categoria": r.get("categoria", ""), "conta": r.get("conta", ""), "cartao": bool(r.get("cartao")),
         "data": calc.recurring_date(r, a, m).isoformat(), "pago": False, "obs": r.get("obs", ""),
         "recorrencia": r["id"], "competencia": ym}
    for k in ("aporte", "vinculo", "partes", "descontos"):
        if r.get(k):
            o[k] = copy.deepcopy(r[k])
    return o


def apply(d, today, new_item_id):
    """Põe as horas no salário: o deste mês (as horas do mês passado, se tem alguma) e o do mês seguinte (a previsão), os dois enquanto não forem
    recebidos nem pulados; e o valor padrão do fixo, a estimativa vezes a hora. True se mudou. new_item_id: o id de um lançamento novo."""
    e = state(d, today)
    if not e["pronto"]:
        return False
    r = _recurring(d, e)
    targets = []
    if e["anterior"]["horas"] > 0:
        targets.append((e["mes"], e["anterior"]["horas"], final_obs(e["anterior"]["mes"], e["anterior"]["horas"])))
    targets.append((e["para"], e["previsao"], forecast_obs(e)))
    changed = False
    d.setdefault("lancamentos", [])
    for ym, h, obs in targets:
        if not calc.active_in(r, ym):
            continue
        x = next((l for l in d["lancamentos"] if l.get("recorrencia") == r["id"] and l.get("competencia") == ym), None)
        if x and (x.get("pago") or x.get("pulado")):
            continue
        if not x:
            x = _materialize(r, ym, new_item_id())
            d["lancamentos"].append(x)
            changed = True
        value = calc._r2(h * e["valor"])
        rest = OBS_RE.sub("", str(x.get("obs") or "")).strip(" ·")
        new_obs = (rest + " · " if rest else "") + obs
        if x.get("valor") != value or x.get("obs") != new_obs:
            x.update(valor=value, obs=new_obs)
            changed = True
    default_value = calc._r2(e["estimativa"] * e["valor"])
    if default_value > 0 and calc.num(r.get("valor")) != default_value:
        r["valor"] = default_value
        changed = True
    return changed


def stuck(d, l, today=None):
    """O lançamento é um mês ainda não recebido do fixo do salário por hora, deste mês em diante (o valor vem das horas;
    o is_hour_locked da tela)."""
    e = config(d)
    ym = str(l.get("competencia") or l.get("data") or "")[:7]
    return bool(e["ligado"] and e["fixo"] and l.get("recorrencia") == e["fixo"] and l.get("tipo") == "receita"
                and not l.get("pago") and ym >= (today or date.today()).isoformat()[:7])

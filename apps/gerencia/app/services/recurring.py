"""Os fixos: de quanto em quanto tempo se repetem, em que mês valem, os descontos do salário, o dia em que o mês fecha e os lançamentos de cada mês."""
import re
from datetime import date, timedelta

from services.month_dates import _month_date, _ym_from, _ym_plus, recurring_date, recurring_date_ym
from services.number_text import _r2, num, parse_data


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
OTHER_UNTIL = {"dias": 3650, "meses": 600}  # o número do Outro: só contra um digitado errado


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

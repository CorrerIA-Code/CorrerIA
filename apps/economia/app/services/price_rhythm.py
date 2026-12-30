"""De quanto em quanto tempo o preço de um item cai, pelo histórico de preços daqui. O passado não garante: a frase diz sempre «costuma».

Uma baixa é o preço cair até BAIXO vezes o normal dele e depois voltar. O normal de cada dia é a mediana dos preços de JANELA dias antes
e depois, para o preço que sobe ao longo do ano não virar baixa no começo nem alta no fim."""
from bisect import bisect_left, bisect_right, insort
from datetime import date, timedelta

LOW = 0.92     # o «Bom» do Esse preço está bom? (GOOD_PRICE_CHEAP, no fair_price.py): as duas contas nunca se desmentem
DIALOG = 90      # os dias de cada lado que dizem o normal
MERGE_WINDOW = 7        # preço baixo de novo em até 7 dias: a mesma baixa (a loja que falhou num dia, a promoção da semana)
MINIMUM = 3       # as baixas que já voltaram: com menos, nada
EVERY_MIN = 10    # mais perto que isso não é baixa, é o preço que oscila
SLACK = 0.4      # o intervalo a até 40% da mediana é regular; pelo menos três em cada quatro têm de ser
STALE = 10       # o preço mais novo com mais dias que isso não diz nada de hoje
NB = "\u00a0"


def _day(s):
    try:
        return date.fromisoformat(s) if isinstance(s, str) and len(s) == 10 else None
    except ValueError:
        return None


def _median(s):  # de uma lista em ordem
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def _prices(days, today):
    """[(dia, preço)] em ordem, até hoje."""
    out = []
    for d, v in (days.items() if isinstance(days, dict) else ()):
        p = v[0] if isinstance(v, list) and v else None
        dd = _day(d)
        if dd and dd <= today and isinstance(p, (int, float)) and not isinstance(p, bool) and 0 < p < 1e7:
            out.append((dd, float(p)))
    return sorted(out)


def _usual(ps):
    """O normal em cada dia: a mediana dos preços de JANELA dias antes e depois."""
    order, ini, end, out = [], 0, 0, []
    for d, _ in ps:
        while end < len(ps) and (ps[end][0] - d).days <= DIALOG:
            insort(order, ps[end][1])
            end += 1
        while (d - ps[ini][0]).days > DIALOG:
            del order[bisect_left(order, ps[ini][1])]
            ini += 1
        out.append(_median(order))
    return out


def account(days, today):
    """{cada (dias), ultima, proxima (AAAA-MM-DD), agora, vezes} ou None. dias: {AAAA-MM-DD: [preço, loja...]}; cada: a mediana dos dias
    entre o começo de uma baixa e o da outra; agora: o preço de hoje está numa baixa."""
    today = _day(today)
    ps = _prices(days, today) if today else []
    if len(ps) < 2 * MINIMUM or (today - ps[-1][0]).days > STALE:
        return None
    low = [p <= n * LOW for (_, p), n in zip(ps, _usual(ps))]
    excerpts = []  # [o primeiro, o último] de cada baixa
    for i, b in enumerate(low):
        if b and excerpts and (excerpts[-1][1] == i - 1 or (ps[i][0] - ps[excerpts[-1][1]][0]).days <= MERGE_WINDOW):
            excerpts[-1][1] = i
        elif b:
            excerpts.append([i, i])
    # caiu de verdade (não é o começo do histórico nem o normal que subiu) e voltou (não é o preço que ficou mais barato para sempre)
    fell = [t for t in excerpts if t[0] and ps[t[0] - 1][1] > ps[t[0]][1]]
    came_back = [t for t in fell if t[1] + 1 < len(ps) and ps[t[1] + 1][1] > ps[t[1]][1]]
    if len(came_back) < MINIMUM:
        return None
    now = low[-1]
    beginnings = [ps[t[0]][0] for t in fell if t in came_back or t[1] == len(ps) - 1]
    between = sorted((b - a).days for a, b in zip(beginnings, beginnings[1:]))
    each = round(_median(between))
    correct = bisect_right(between, each * (1 + SLACK)) - bisect_left(between, each * (1 - SLACK))
    if each < EVERY_MIN or correct * 4 < len(between) * 3 or (today - beginnings[-1]).days > 2 * each:  # sem ritmo, ou parou de baixar
        return None
    return {"cada": each, "ultima": beginnings[-1].isoformat(), "proxima": (beginnings[-1] + timedelta(days=each)).isoformat(), "agora": now, "vezes": len(came_back)}


def _weeks(d):
    return max(1, round(d / 7))


def _months(d):
    return max(1, round(d / 30.44))


def _in_weeks(each):
    return _weeks(each) < 10


def every(each):
    """«toda semana», «a cada 6 semanas» ou, de 10 semanas para cima, «a cada 3 meses»."""
    if _in_weeks(each):
        n = _weeks(each)
        return "toda semana" if n == 1 else f"a cada {n}{NB}semanas"
    return f"a cada {_months(each)}{NB}meses"


def _ha(days, each):
    """Há quanto tempo foi a última, sem repetir a unidade do «a cada» («a cada 6 semanas. A última foi há 5»)."""
    if days < 7:
        return "hoje" if days < 1 else "ontem" if days == 1 else f"há {days}{NB}dias"
    if _in_weeks(each) or days < 25:
        n = _weeks(days)
        return f"há 1{NB}semana" if n == 1 else f"há {n}" + (f"{NB}semanas" if not _in_weeks(each) or _weeks(each) == 1 else "")
    n = _months(days)
    return f"há 1{NB}mês" if n == 1 else f"há {n}"


def sentence(b, today):
    """A linha da ficha: «Costuma baixar a cada 6 semanas. A última foi há 5.» ou, com o preço baixo hoje, «Está na baixa…»."""
    if not b:
        return ""
    if b["agora"]:
        return f"Está na baixa. Costuma baixar {every(b['cada'])}."
    return f"Costuma baixar {every(b['cada'])}. A última foi {_ha((_day(today) - _day(b['ultima'])).days, b['cada'])}."


def can_be_awaited(b, has_until, today):
    """has_until: o dia até quando o que há em casa dura (None: não se sabe)."""
    return bool(b and not b["agora"] and has_until and today < b["proxima"] <= has_until)

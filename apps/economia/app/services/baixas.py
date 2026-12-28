"""De quanto em quanto tempo o preço de um item cai, pelo histórico de preços daqui.

conta(dias, hoje): o ritmo das baixas de um item, ou None; frase(b, hoje): a linha da ficha do item; da_para_esperar(b, tem_ate, hoje): o que há em
casa dura até a próxima baixa provável. O passado não garante: a frase diz sempre «costuma».

Uma baixa é o preço cair até BAIXO vezes o normal dele e depois voltar. O normal de cada dia é a mediana dos preços de JANELA dias antes e depois
(180 dias, como no Esse preço está bom?), para o preço que sobe ao longo do ano não virar baixa no começo nem alta no fim."""
from bisect import bisect_left, bisect_right, insort
from datetime import date, timedelta

BAIXO = 0.92     # o «Bom» do Esse preço está bom? (PRECO_BOM_BARATO, no fair_price.py): as duas contas nunca se desmentem
JANELA = 90      # os dias de cada lado que dizem o normal
JUNTA = 7        # preço baixo de novo em até 7 dias: a mesma baixa (a loja que falhou num dia, a promoção da semana)
MINIMO = 3       # as baixas que já voltaram: com menos, nada
CADA_MIN = 10    # mais perto que isso não é baixa, é o preço que oscila
FOLGA = 0.4      # o intervalo a até 40% da mediana é regular; pelo menos três em cada quatro têm de ser
VELHO = 10       # o preço mais novo com mais dias que isso não diz nada de hoje
NB = "\u00a0"


def _dia(s):
    try:
        return date.fromisoformat(s) if isinstance(s, str) and len(s) == 10 else None
    except ValueError:
        return None


def _mediana(s):  # de uma lista em ordem
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def _precos(dias, hoje):
    """[(dia, preço)] em ordem, até hoje."""
    out = []
    for d, v in (dias.items() if isinstance(dias, dict) else ()):
        p = v[0] if isinstance(v, list) and v else None
        dd = _dia(d)
        if dd and dd <= hoje and isinstance(p, (int, float)) and not isinstance(p, bool) and 0 < p < 1e7:
            out.append((dd, float(p)))
    return sorted(out)


def _normais(ps):
    """O normal em cada dia: a mediana dos preços de JANELA dias antes e depois."""
    ordem, ini, fim, out = [], 0, 0, []
    for d, _ in ps:
        while fim < len(ps) and (ps[fim][0] - d).days <= JANELA:
            insort(ordem, ps[fim][1])
            fim += 1
        while (d - ps[ini][0]).days > JANELA:
            del ordem[bisect_left(ordem, ps[ini][1])]
            ini += 1
        out.append(_mediana(ordem))
    return out


def conta(dias, hoje):
    """{cada (dias), ultima, proxima (AAAA-MM-DD), agora, vezes} ou None. dias: {AAAA-MM-DD: [preço, loja...]}, o do precos_dia.json;
    cada: a mediana dos dias entre o começo de uma baixa e o da outra; agora: o preço de hoje está numa baixa."""
    hoje = _dia(hoje)
    ps = _precos(dias, hoje) if hoje else []
    if len(ps) < 2 * MINIMO or (hoje - ps[-1][0]).days > VELHO:
        return None
    baixo = [p <= n * BAIXO for (_, p), n in zip(ps, _normais(ps))]
    trechos = []  # [o primeiro, o último] de cada baixa
    for i, b in enumerate(baixo):
        if b and trechos and (trechos[-1][1] == i - 1 or (ps[i][0] - ps[trechos[-1][1]][0]).days <= JUNTA):
            trechos[-1][1] = i
        elif b:
            trechos.append([i, i])
    # caiu de verdade (não é o começo do histórico nem o normal que subiu) e voltou (não é o preço que ficou mais barato para sempre)
    caiu = [t for t in trechos if t[0] and ps[t[0] - 1][1] > ps[t[0]][1]]
    voltou = [t for t in caiu if t[1] + 1 < len(ps) and ps[t[1] + 1][1] > ps[t[1]][1]]
    if len(voltou) < MINIMO:
        return None
    agora = baixo[-1]
    comecos = [ps[t[0]][0] for t in caiu if t in voltou or t[1] == len(ps) - 1]
    entre = sorted((b - a).days for a, b in zip(comecos, comecos[1:]))
    cada = round(_mediana(entre))
    certos = bisect_right(entre, cada * (1 + FOLGA)) - bisect_left(entre, cada * (1 - FOLGA))
    if cada < CADA_MIN or certos * 4 < len(entre) * 3 or (hoje - comecos[-1]).days > 2 * cada:  # sem ritmo, ou parou de baixar
        return None
    return {"cada": cada, "ultima": comecos[-1].isoformat(), "proxima": (comecos[-1] + timedelta(days=cada)).isoformat(), "agora": agora, "vezes": len(voltou)}


def _semanas(d):
    return max(1, round(d / 7))


def _meses(d):
    return max(1, round(d / 30.44))


def _em_semanas(cada):
    return _semanas(cada) < 10


def a_cada(cada):
    """«toda semana», «a cada 6 semanas» ou, de 10 semanas para cima, «a cada 3 meses»."""
    if _em_semanas(cada):
        n = _semanas(cada)
        return "toda semana" if n == 1 else f"a cada {n}{NB}semanas"
    return f"a cada {_meses(cada)}{NB}meses"


def _ha(dias, cada):
    """Há quanto tempo foi a última, sem repetir a unidade do «a cada» («a cada 6 semanas. A última foi há 5»)."""
    if dias < 7:
        return "hoje" if dias < 1 else "ontem" if dias == 1 else f"há {dias}{NB}dias"
    if _em_semanas(cada) or dias < 25:
        n = _semanas(dias)
        return f"há 1{NB}semana" if n == 1 else f"há {n}" + (f"{NB}semanas" if not _em_semanas(cada) or _semanas(cada) == 1 else "")
    n = _meses(dias)
    return f"há 1{NB}mês" if n == 1 else f"há {n}"


def frase(b, hoje):
    """A linha da ficha: «Costuma baixar a cada 6 semanas. A última foi há 5.» ou, com o preço baixo hoje, «Está na baixa…»."""
    if not b:
        return ""
    if b["agora"]:
        return f"Está na baixa. Costuma baixar {a_cada(b['cada'])}."
    return f"Costuma baixar {a_cada(b['cada'])}. A última foi {_ha((_dia(hoje) - _dia(b['ultima'])).days, b['cada'])}."


def da_para_esperar(b, tem_ate, hoje):
    """tem_ate: o dia até quando o que há em casa dura (None: não se sabe)."""
    return bool(b and not b["agora"] and tem_ate and hoje < b["proxima"] <= tem_ate)

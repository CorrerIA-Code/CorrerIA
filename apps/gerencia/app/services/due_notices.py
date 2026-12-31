"""Os avisos no celular do que vence: a conta e o investimento. Uma mensagem por dia de cada assunto, e nada avisa duas vezes: a conta, uma
vez antes de vencer (ou no dia) e outra quando atrasa; o investimento, tantos dias antes e no dia. Aqui ficam os ajustes, o que avisar e o
texto; quem manda, e guarda o que já foi, é o due_dates.py (due_time)."""
import re
from datetime import date, timedelta

from services import calc
from services import free_trials
from services import overdue
from services.number_options import NUMBERS
from integrations import shared_data
from shared import house_numbers, phone_notice

TIME_RE = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
HOUR, DAYS, DAYS_UNTIL = "09:00", 1, 30
SETTINGS = {"conta_aviso": False, "conta_aviso_para": [], "conta_aviso_hora": HOUR, "conta_aviso_dias": DAYS, "inv_aviso": False, "inv_aviso_para": [], "inv_aviso_hora": HOUR}
# de cada assunto: a chave, quem recebe e o horário nos ajustes, a tela que o toque abre, o nome do canal
# no Android (a tag e o grupo separam os dois) e o que o Testar manda quando nada vence
SUBJECTS = {
    "contas": {"on": "conta_aviso", "para": "conta_aviso_para", "hora": "conta_aviso_hora", "caminho": "/caixa", "canal": "Contas que vencem", "tag": "gerencia-contas",
               "nada": {"title": "💸 Contas a pagar", "message": "Nenhuma conta para avisar agora. Quando uma for vencer, o aviso vem assim."}},
    "investimentos": {"on": "inv_aviso", "para": "inv_aviso_para", "hora": "inv_aviso_hora", "caminho": "/investimentos", "canal": "Investimentos que vencem", "tag": "gerencia-investimentos",
                      "nada": {"title": "🏦 Investimentos que vencem", "message": "Nenhum investimento vence nos próximos dias. Quando um for vencer, o aviso vem assim."}},
}
# O teste grátis que acaba, com a chave, quem recebe e o horário das contas (sem chave própria na tela)
ALL = {**SUBJECTS, "testes": {**SUBJECTS["contas"], "caminho": "/agora", "canal": "Teste grátis que acaba", "tag": "gerencia-testes"}}
BEFORE, AFTER = 1, 2  # o que já foi avisado: antes de vencer; a conta que atrasou ou o investimento no dia
MAX_LINES = 5
STORES = 120  # por quantos dias depois do vencimento a marca fica; a atrasada há mais tempo não avisa sozinha: vai junto das outras
WEEK = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")


def clean_settings(aj):
    """Os ajustes dos dois avisos como valem (o normalizar do server.py)."""
    for a in SUBJECTS.values():
        aj[a["on"]] = aj.get(a["on"]) is True
        to = aj.get(a["para"]) if isinstance(aj.get(a["para"]), list) else []
        aj[a["para"]] = list(dict.fromkeys(p for p in to if isinstance(p, str) and phone_notice.PERSON_RE.match(p)))
        aj[a["hora"]] = str(aj.get(a["hora"]) or "") if TIME_RE.fullmatch(str(aj.get(a["hora"]) or "")) else HOUR
    n = aj.get("conta_aviso_dias")
    aj["conta_aviso_dias"] = int(n) if isinstance(n, (int, float)) and not isinstance(n, bool) and 0 <= n <= DAYS_UNTIL and n == int(n) else DAYS


def immediately(subject, aj, now):
    """Já passou do horário do aviso?"""
    return now.strftime("%H:%M") >= str(aj.get(ALL[subject]["hora"]) or HOUR)


def when(v, today):
    """«Hoje», «Amanhã» ou o dia («Seg, 28/12»)."""
    n = (v - today).days
    return "Hoje" if n == 0 else "Amanhã" if n == 1 else f"{WEEK[v.weekday()]}, {v:%d/%m}"


def _text(emoji, name, rows, total=None, end=()):
    """O aviso: o título com a conta e uma linha por item (até 5 e «e mais 2»), o total das que vencem e, no fim, as atrasadas."""
    n, p = len(rows) + len(end), "• " if len(rows) + len(end) > 1 else ""
    until = lambda xs: [p + x for x in xs[:MAX_LINES]] + ([f"e mais {len(xs) - MAX_LINES}"] if len(xs) > MAX_LINES else [])  # noqa: E731
    return {"title": f"{emoji} {name[0] if n == 1 else f'{name[1]}: {n}'}",
            "message": "\n".join(until(rows) + ([f"Total: {calc.fmt_brl(total)}"] if len(rows) > 1 and total is not None else []) + until(list(end)))}


def _accounts(d, today, done_list):
    """As contas que vencem nos próximos tantos dias (0: só hoje) e que ninguém avisou, com todas as atrasadas no fim. Nada novo, nada:
    uma conta atrasada avisa uma vez só e depois vai junto das outras, uma linha por nome. A lista é a do CronologIA (list_items): sem as pagas."""
    open_ones = [c for c in shared_data.list_items(d, today, today + timedelta(days=d["ajustes"].get("conta_aviso_dias", DAYS)), today)["contas"] if not c["pago"]]
    testes = tuple(f"v:{x['id']}:" for x in free_trials.open_items(d, today))  # O teste grátis que acaba tem a mensagem dele (_tests)
    open_ones = [c for c in open_ones if c["atrasada"] or not c["id"].startswith(testes)] if testes else open_ones
    key = lambda c: f"{c['id']}|{c['vencimento']}"  # noqa: E731
    are_due = [c for c in open_ones if not c["atrasada"] and not done_list.get(key(c))]
    late = [c for c in open_ones if c["atrasada"]]
    unmarked = {key(c) for c in late if done_list.get(key(c)) != AFTER} & set(stash({key(c): AFTER for c in late}, today))
    if not are_due and not unmarked:
        return None
    names = overdue.by_name(late)
    if len(names) > MAX_LINES:  # a que atrasou agora não fica escondida no «e mais 7»
        names.sort(key=lambda g: not any(key(c) in unmarked for c in g["contas"]))
    row = lambda c, before: f"{before}: {c['descricao']}, {calc.fmt_brl(c['valor'])}"  # noqa: E731
    day = lambda c: date.fromisoformat(c["vencimento"])  # noqa: E731
    return (_text("💸", ("Conta a pagar", "Contas a pagar") if are_due else ("Conta atrasada", "Contas atrasadas"),
                   [row(c, when(day(c), today)) for c in are_due], sum(c["valor"] for c in are_due),
                   [row(g, ("Atrasada" if g["vezes"] == 1 else f"{g['vezes']} atrasadas") + f" desde {overdue.since_text(g['desde'], today)}") for g in names]),
            {**{key(c): BEFORE for c in are_due}, **{key(c): AFTER for c in late}})


def _investments(d, today, done_list):
    """Os investimentos que vencem nos próximos dias que a casa escolheu (a primeira vez) e os que vencem hoje, com o valor de hoje."""
    ahead = _days_ahead(d["ajustes"])
    rows, brands, ind, fix_up = [], {}, d.get("indices") or {}, calc.fix_values(d)
    for i in d.get("investimentos") or []:
        v = calc.parse_data(i.get("vencimento"))
        n = (v - today).days if v else -1
        k, stage = f"{i.get('id')}|{v}", BEFORE if n else AFTER
        if 0 <= n <= ahead and done_list.get(k, 0) < stage:
            rows.append((n, f"{when(v, today)}: {i.get('nome') or 'Investimento'}, {calc.fmt_brl(calc.today_value(i, ind, fix_up, today))}"))
            brands[k] = stage
    return (_text("🏦", ("Investimento que vence", "Investimentos que vencem"), [x for _, x in sorted(rows)]), brands) if rows else None


def _tests(d, today, done_list):
    """Os testes grátis que acabam: 3 dias antes e na véspera (ou no dia, se a véspera passou sem aviso)."""
    rows, brands = [], {}
    for x in free_trials.open_items(d, today):
        k, stage = f"{x['id']}|{x['dia']}", BEFORE if x["faltam"] > 1 else AFTER
        if x["faltam"] >= 0 and done_list.get(k, 0) < stage:
            rows.append(f"{when(x['dia'], today)}: {x['nome']}. Depois, {calc.fmt_brl(x['valor'])} {x['cada']}")
            brands[k] = stage
    return (_text("⏳", ("Teste grátis que acaba", "Testes grátis que acabam"), rows), brands) if rows else None


def what_to_notify(subject, d, today, done_list=None):
    """(o texto, as marcas a guardar) do que é novo, ou None. feitas: {"id|vencimento": ANTES ou DEPOIS}; vazio, tudo o que há (o Testar)."""
    return {"contas": _accounts, "investimentos": _investments, "testes": _tests}[subject](d, today, done_list or {})


def stash(done_list, today):
    """Só as marcas que podem voltar a aparecer."""
    cutoff = (today - timedelta(days=STORES)).isoformat()
    return {k: v for k, v in done_list.items() if k.rsplit("|", 1)[-1] >= cutoff}


def _days_ahead(aj):
    return house_numbers.get(NUMBERS, aj, "inv_aviso_dias")


def how_it_is(aj, subject):
    """«ligado, às 09:00, 1 dia antes», para o CorrerIA."""
    a = SUBJECTS[subject]
    if aj.get(a["on"]) is not True:
        return "desligado"
    n = aj.get("conta_aviso_dias", DAYS) if subject == "contas" else _days_ahead(aj)
    before = ("no dia" if not n else f"{n} dia{'' if n == 1 else 's'} antes") + (" e no dia" if subject != "contas" else "")
    return f"ligado, às {aj.get(a['hora']) or HOUR}, {before}" + ("" if aj.get(a["para"]) else ". Ninguém recebe: escolha quem na tela, em Configurações › Opções")

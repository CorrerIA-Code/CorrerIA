"""Os dias do calendário: os feriados, os dias úteis, o dia que cai no fim de semana e a data de um fixo em cada mês."""
import calendar
import re
from datetime import date, timedelta

from services import holidays
from services.number_text import parse_data


def business_days(d0, d1):
    """Dias úteis depois de d0 até d1, inclusive: de segunda a sexta, sem os feriados nacionais (os mesmos do feriado; o business_days da tela faz a
    mesma conta)."""
    if d0 is None or d1 is None or d1 <= d0:
        return 0
    total = (d1 - d0).days
    week_list, rest = divmod(total, 7)
    n = week_list * 5
    wd = d0.weekday()
    for i in range(1, rest + 1):
        if (wd + i) % 7 < 5:
            n += 1
    for a in range(d0.year, d1.year + 1):
        for s in year_holidays(a):
            f = parse_data(s)
            if f and d0 < f <= d1 and f.weekday() < 5:
                n -= 1
    return n


def _month_date(a, m, day):
    """Data do dia `dia` no mês (a, m), com m podendo passar de 12; dia limitado ao fim do mês."""
    a += (m - 1) // 12
    m = (m - 1) % 12 + 1
    last = (date(a + (m == 12), m % 12 + 1, 1) - date(a, m, 1)).days
    return date(a, m, max(1, min(int(day or 1), last)))


# Os feriados nacionais. A lista vem da BrasilAPI (o brasilapi.py guarda por ano e põe em HOLIDAYS); o ano que não veio é calculado, com as datas da
# tabela (services/holidays.py). O app nunca depende da internet para isso.
HOLIDAYS = {}  # {ano: {AAAA-MM-DD: nome}}: os da BrasilAPI


def year_holidays(a):
    return HOLIDAYS.get(a) or holidays.calculated(a)


def holiday(d):
    """O nome do feriado nacional no dia (date ou AAAA-MM-DD); "" se não é feriado."""
    s = d.isoformat() if isinstance(d, date) else str(d or "")[:10]
    return year_holidays(int(s[:4])).get(s, "") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s) else ""


def business_day(d):
    return d.weekday() < 5 and not holiday(d)


# O fixo guarda o fds, «seg» ou «sex»; sem ele, o dia fica onde cai. O feriado também: «seg» é o dia útil seguinte e «sex», o dia útil anterior. A
# mesma conta do recurring_date da tela.
FDS = ("seg", "sex")
FDS_TXT = {"seg": "no fim de semana ou feriado, no dia útil seguinte", "sex": "no fim de semana ou feriado, no dia útil anterior"}


def adjust_weekend(d, fds):
    """O dia num sábado, domingo ou feriado vai para o dia útil seguinte («seg») ou para o anterior («sex»)."""
    if fds not in FDS:
        return d
    step = timedelta(days=1 if fds == "seg" else -1)
    while not business_day(d):
        d += step
    return d


def _so_fds(d, fds):
    """A regra de antes (só o sábado e o domingo), para achar os meses lançados por ela."""
    wd = d.weekday()
    if wd < 5 or fds not in FDS:
        return d
    return d + timedelta(days=7 - wd) if fds == "seg" else d - timedelta(days=wd - 4)


def realign_holidays(data, since):
    """Os meses já lançados de um fixo que caem num feriado passam para o dia útil: a partir de `desde` (AAAA-MM), só os não pagos nem
    pulados que ainda estão no dia da regra que só via o fim de semana. Quantos mudaram."""
    recurrings = {r.get("id"): r for r in data.get("recorrencias", []) if isinstance(r, dict) and weekend_of(r)}
    n = 0
    for l in data.get("lancamentos", []) if recurrings else []:
        r, ym = recurrings.get(l.get("recorrencia")), str(l.get("competencia") or "")
        if not r or not re.fullmatch(r"\d{4}-\d{2}", ym) or ym < since or l.get("pago") or l.get("pulado"):
            continue
        stale, new_item = _so_fds(_month_date(int(ym[:4]), int(ym[5:7]), r.get("dia")), r["fds"]).isoformat(), recurring_date_ym(r, ym).isoformat()
        if new_item != stale and str(l.get("data") or "")[:10] == stale:
            l["data"] = new_item
            n += 1
    return n


def recurring_date(r, a, m):
    """O dia em que o fixo `r` cai no mês (a, m): o dia dele, no fim do mês se o mês é mais curto, e o fim de semana."""
    return adjust_weekend(_month_date(a, m, r.get("dia")), r.get("fds"))


def recurring_date_ym(r, ym):
    return recurring_date(r, int(ym[:4]), int(ym[5:7]))


def weekend_of(r):
    return r.get("fds") if r.get("fds") in FDS else ""


def realign(data, before, r, since):
    """Depois de mudar o dia ou o fim de semana de um fixo: os meses já lançados, a partir de `desde` (AAAA-MM), ainda não pagos nem pulados
    e no dia que a regra anterior dava, passam para o dia da regra nova. Quantos mudaram. Igual ao realign_recurring da tela."""
    n = 0
    for l in data.get("lancamentos", []):
        ym = str(l.get("competencia") or "")
        if (l.get("recorrencia") != r.get("id") or not re.fullmatch(r"\d{4}-\d{2}", ym) or ym < since or l.get("pago")
                or l.get("pulado") or str(l.get("data") or "")[:10] != recurring_date_ym(before, ym).isoformat()):
            continue
        new_item = recurring_date_ym(r, ym).isoformat()
        if new_item != l.get("data"):
            l["data"] = new_item
            n += 1
    return n


def _ym_from(ym):
    return int(ym[:4]), int(ym[5:7])


def add_months(d, n):
    """A mesma data n meses depois; o dia vai até o último do mês (31/01 + 1 mês = 28/02)."""
    m = d.month - 1 + n
    a, m = d.year + m // 12, m % 12 + 1
    return date(a, m, min(d.day, calendar.monthrange(a, m)[1]))


def _ym_plus(ym, n):
    a, m = int(ym[:4]), int(ym[5:7]) - 1 + n
    return f"{a + m // 12:04d}-{m % 12 + 1:02d}"

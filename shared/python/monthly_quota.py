"""A conta de um serviço com limite por mês (o SerpApi): {mes, usadas, restam, renova}, com `renova` no dia em que o plano começa de novo."""
import calendar
from datetime import date

from shared import dates


def renewal(value, today):
    """O dia AAAA-MM-DD em que o plano renova, só quando ainda não chegou; senão, None."""
    day = dates.day_or_none(value)
    return day.isoformat() if day and day.isoformat() > today else None


def this_month(account, today):
    """A conta como está em `today` (AAAA-MM-DD). Passado o dia de renovar, as usadas voltam a zero e `renova` vai para o mês seguinte: sem isso, a tela
    seguia com o que restava no mês passado até alguém testar a chave."""
    day = dates.day_or_none(account.get("renova")) if isinstance(account, dict) and account.get("mes") else None
    if not day or day.isoformat() > today:
        return account
    now = date.fromisoformat(today)
    y, m = now.year, now.month
    if now.day >= min(day.day, calendar.monthrange(y, m)[1]):
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return {**account, "usadas": 0, "restam": account["mes"], "renova": date(y, m, min(day.day, calendar.monthrange(y, m)[1])).isoformat()}

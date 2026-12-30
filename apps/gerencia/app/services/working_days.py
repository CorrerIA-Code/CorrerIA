"""Há quantos dias úteis uma informação de fora não muda: as taxas do Tesouro Direto e a cota de um fundo. Um fim de semana ou um feriado não conta."""
from datetime import date, timedelta

from services import calc

MAX_DAYS = 400


def since(day, today=None):
    """Quantos dias úteis passaram depois do dia (AAAA-MM-DD), sem contar hoje; 0 sem um dia que valha."""
    start, today = calc.parse_data(str(day or "")), today or date.today()
    if not start:
        return 0
    return sum(calc.business_day(start + timedelta(days=n)) for n in range(1, min((today - start).days, MAX_DAYS)))

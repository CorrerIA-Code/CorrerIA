"""Ler o dia e a hora de um texto que pode não ter nenhum."""
from datetime import date, datetime


def day_or_none(value):
    """A data de um texto que começa por AAAA-MM-DD (a hora depois não conta), ou None."""
    try:
        return date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return None


def moment_or_none(value):
    """O dia e a hora de um texto ISO («2026-12-30T10:20:00Z»), com o fuso só quando ele diz, ou None."""
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None

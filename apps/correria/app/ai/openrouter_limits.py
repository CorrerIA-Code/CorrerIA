"""Os limites grátis do OpenRouter, da tabela openrouter-limits: a reserva para antes de ele responder. Os da conta da pessoa vêm na resposta dele (openrouter.py)."""
import json
import os
import re

TABLE, TITLE = "openrouter-limits", "Limites do OpenRouter"
NUMBERS = ("por_minuto", "por_dia", "por_dia_com_credito", "creditos")
AUTOMATIC = re.compile(r"openrouter/[a-z0-9-]{2,40}")
LIMITS = {}  # muda no lugar quando a tabela muda


def check_table(data):
    """Confere a tabela inteira; levanta ValueError."""
    numbers = [data.get(k) for k in NUMBERS] if isinstance(data, dict) else [None]
    if not all(type(n) is int and 0 < n <= 1_000_000 for n in numbers) or not numbers[1] <= numbers[2]:
        raise ValueError("os limites do OpenRouter não valem")
    if not isinstance(data.get("automatico"), str) or not AUTOMATIC.fullmatch(data["automatico"]):
        raise ValueError("o automático do OpenRouter não vale")


def bundled():
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", f"{TABLE}.json"), encoding="utf-8") as f:
        return json.load(f)["data"]

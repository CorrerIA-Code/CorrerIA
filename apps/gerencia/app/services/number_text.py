"""O número e a data do jeito brasileiro: ler o que foi escrito, arredondar e escrever de volta."""
import math
import re
import unicodedata
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation


def parse_data(s):
    if not s:
        return None
    try:
        return datetime.strptime(str(s)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def num(v, default_value=0.0):
    """Um número; o que não é (e NaN ou infinito, que vêm de um texto como «inf»): o padrão."""
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return default_value
    return x if math.isfinite(x) else default_value


def num_br(v, default_value=0.0):
    """Número vindo da IA ou de texto, entendendo o jeito brasileiro: "15.000" = 15000, "15.000,50" = 15000.5,
    "R$ 1.234,56" = 1234.56, "13,65" = 13.65; e também "1,234.56" e "6.50"."""
    if isinstance(v, bool):
        return default_value
    if isinstance(v, (int, float)):
        return num(v, default_value)
    t = re.sub(r"[^\d,.\-]", "", str(v or "").replace("−", "-"))
    if not re.search(r"\d", t):
        return default_value
    neg = t.startswith("-")
    t = t.replace("-", "")
    if "," in t and "." in t:
        dec = "," if t.rfind(",") > t.rfind(".") else "."
        t = t.replace("." if dec == "," else ",", "").replace(dec, ".")
    elif "," in t:
        parts = t.split(",")
        t = t.replace(",", "") if len(parts) > 2 or len(parts[1]) == 3 and parts[0].strip("0") else t.replace(",", ".")
    elif "." in t:
        parts = t.split(".")
        # "15.000" e "1.234.567": separador de milhar (três dígitos depois de cada ponto); depois de um zero, "0.985", são as casas
        if len(parts) > 2 or (len(parts[1]) == 3 and len(parts[0]) <= 3 and parts[0].strip("0")):
            t = t.replace(".", "")
    try:
        x = float(t)
    except ValueError:
        return default_value
    if not math.isfinite(x):  # 400 dígitos viram infinito
        return default_value
    return -x if neg else x


def rate_br(v, default_value=0.0):
    """Uma taxa em %, como a pessoa ou o site escreve: «7,125%» são sete e pouco, porque ninguém escreve milhar numa taxa. O resto, como o num_br."""
    m = re.fullmatch(r"\s*([+-]?\d+)[.,](\d+)\s*%?\s*", str(v)) if isinstance(v, str) else None
    return num(f"{m[1]}.{m[2]}", default_value) if m else num_br(v, default_value)


def fmt_num(x, homes=2):
    """«1.234,50». A metade sobe, como na tela (44,5 vira 45; o formato do Python ia para o par, 44)."""
    try:
        x = Decimal(str(x)).quantize(Decimal(1).scaleb(-homes), ROUND_HALF_UP)
    except InvalidOperation:  # sem número (nan, inf) ou grande demais
        pass
    s = f"{x:,.{homes}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_pct(x):
    s = fmt_num(x, 2)
    if "," in s:
        s = s.rstrip("0").rstrip(",")
    return s


def fmt_brl(x, homes=2):
    """«R$ 1.234,50». O negativo com o sinal na frente, «−R$ 5,00», e o que arredonda para zero sem ele, como o brl da tela."""
    t = fmt_num(x, homes)
    return ("−" if t.startswith("-") and t.strip("-0,.") else "") + "R$ " + t.lstrip("-")


def _r2(v):
    """Arredonda como o app (Math.round)."""
    return math.floor(v * 100 + 0.5) / 100 if v >= 0 else -math.floor(-v * 100 + 0.5) / 100


def _strip_accent(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn").lower().strip()

"""A hora mais cara da luz de cada distribuidora, na tarifa branca, da tabela que fica no GitHub (shared/tables/peak-hours.json). A ANEEL só a mostra num painel, e não
nos dados abertos: uma pessoa confere, e o GerencIA diz o dia em que a lista foi lida."""
import re

from shared.live_tables import is_page

BETWEEN = 60  # os minutos do preço do meio de quem não está na lista: uma hora antes e uma depois
FIRST, LAST = 15 * 60, 21 * 60  # de quando a quando a hora mais cara pode começar
CLOCK = re.compile(r"([01]\d|2[0-3]):(00|30)")
MAX_NAME, MAX_ROWS = 60, 400
_rows, _length = {}, 0


def _start(text):
    """«18:30» em minutos; None no que não é, ou fora do intervalo."""
    m = CLOCK.fullmatch(text) if isinstance(text, str) else None
    minutes = int(m.group(1)) * 60 + int(m.group(2)) if m else None
    return minutes if minutes is not None and FIRST <= minutes <= LAST else None


def check_table(data):
    """Confere a tabela inteira ({"horas_da_ponta", "horas_fonte", "distribuidoras": {sigla: {nome?, cara?, antes, depois}}}); levanta ValueError no primeiro erro."""
    rows = data.get("distribuidoras") if isinstance(data, dict) else None
    if not isinstance(rows, dict) or not 50 <= len(rows) <= MAX_ROWS:
        raise ValueError("a hora mais cara da luz: as distribuidoras")
    if type(data.get("horas_da_ponta")) is not int or not 1 <= data["horas_da_ponta"] <= 6 or not is_page(data.get("horas_fonte"), "gov.br"):
        raise ValueError("a hora mais cara da luz: quanto ela dura")
    for code, row in rows.items():
        if not isinstance(row, dict) or not 1 <= len(code) <= MAX_NAME or not isinstance(row.get("nome", ""), str) or len(row.get("nome", "")) > MAX_NAME:
            raise ValueError(f"a hora mais cara da luz: {code}")
        if "cara" in row and (_start(row["cara"]) is None or any(type(row.get(k)) is not int or not 0 <= row[k] <= 180 for k in ("antes", "depois"))):
            raise ValueError(f"a hora mais cara da luz: as horas de {code}")


def use_table(data):
    global _rows, _length
    _rows, _length = data["distribuidoras"], data["horas_da_ponta"] * 60


def length():
    """Quantos minutos seguidos a hora mais cara dura."""
    return _length


def name(code):
    """O nome que a conta de luz mostra (nos dados da ANEEL, muitos são siglas); sem ele, como vem."""
    return _rows.get(code, {}).get("nome") or " ".join(str(code or "").split())


def hours(code):
    """(minutos do preço do meio antes, começo da hora mais cara, minutos do preço do meio depois); o começo é 0 em quem não está na lista."""
    row = _rows.get(code, {})
    return (row["antes"], _start(row["cara"]), row["depois"]) if "cara" in row else (BETWEEN, 0, BETWEEN)

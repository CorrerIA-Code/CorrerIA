"""A idade indicada no Brasil: «L» (livre) ou o número de anos. As faixas são do Ministério da Justiça e vêm da tabela age-ratings; uma faixa nova que chega num título
vale também, na ordem da idade."""
import re

TABLE, TITLE = "age-ratings", "Classificação indicativa"
AGE = re.compile(r"L|[1-9]|1\d|2[01]")
WRITTEN = re.compile(r"A?(L|LIVRE|[1-9]|1\d|2[01])(?: ANOS)?")  # «A14» é a que a emissora deu


def is_age(value):
    return isinstance(value, str) and AGE.fullmatch(value) is not None


def order(age):
    """A livre vem antes de todas."""
    return 0 if age == "L" else int(age)


def read(value):
    """A idade como o Brasil escreve: «14», «A14» e «Livre» viram 14, 14 e L; o que não é uma faixa, vazio."""
    m = WRITTEN.fullmatch(str(value or "").strip().upper())
    return ("L" if m[1].startswith("L") else m[1]) if m else ""


def check_table(data):
    """Confere a tabela ({"faixas": da livre à mais alta}); levanta ValueError."""
    bands = data.get("faixas") if isinstance(data, dict) else None
    if not isinstance(bands, list) or not 3 <= len(bands) <= 15 or not all(map(is_age, bands)) or bands[0] != "L" or [order(b) for b in bands] != sorted({order(b) for b in bands}):
        raise ValueError("as faixas da classificação indicativa")


def bands(table, titles):
    """As faixas do filtro: as da tabela e as que os títulos têm."""
    return sorted({*table["faixas"], *(t["idade"] for t in titles if is_age(t.get("idade")))}, key=order)

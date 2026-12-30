"""De que tipo é um produto (pets, limpeza, casa…) pelo código fiscal da nota, o NCM: a tabela que fica no GitHub (shared/tables/product-codes.json). É só o primeiro palpite: o que a pessoa
escolhe vale mais (o split_receipt.py)."""
import re

TABLE, TITLE = "product-codes", "Códigos fiscais dos produtos"
CODE = re.compile(r"\d{2,8}")
KIND = re.compile(r"[a-z]{3,20}")
LEAST, MOST, MAX_NAME = 50, 2000, 2000
_kinds = {}


def check_table(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro. Um tipo que este módulo não conhece passa: o produto dele fica na categoria de sempre."""
    kinds = data.get("tipos") if isinstance(data, dict) else None
    if not isinstance(kinds, dict) or not all(KIND.fullmatch(kind) and isinstance(codes, dict) and codes for kind, codes in kinds.items()):
        raise ValueError("os tipos dos códigos fiscais")
    rows = [(code, name) for codes in kinds.values() for code, name in codes.items()]
    if not LEAST <= len(rows) <= MOST or len({code for code, _ in rows}) != len(rows):
        raise ValueError("os códigos fiscais: faltam, sobram ou se repetem")
    for code, name in rows:
        if not CODE.fullmatch(code) or not isinstance(name, str) or not 1 <= len(name) <= MAX_NAME:
            raise ValueError(f"o código fiscal {code}"[:60])


def use_table(data):
    global _kinds
    _kinds = {code: kind for kind, codes in data["tipos"].items() for code in codes}


def kind_of(ncm):
    """O tipo do produto: vale o começo mais comprido do código. Vazio: comida, bebida comum e o que a tabela não tem."""
    digits = re.sub(r"\D", "", str(ncm or ""))
    return next((_kinds[digits[:n]] for n in range(min(8, len(digits)), 1, -1) if digits[:n] in _kinds), "")

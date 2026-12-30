"""A lista que vai num sensor do Home Assistant: inteira, até o tamanho de atributos que ele guarda no histórico (home_assistant.atributos_bytes, na tabela service-limits).
O que não couber é dito no atributo «mais»."""
import json

TABLE = "service-limits"
SPAN = (1_024, 1_048_576)  # entre que valores o número da tabela faz sentido


def check_limits(data):
    """O pedaço da tabela que os sensores usam; levanta ValueError."""
    part = data.get("home_assistant") if isinstance(data, dict) else None
    most = part.get("atributos_bytes") if isinstance(part, dict) else None
    if type(most) is not int or not SPAN[0] <= most <= SPAN[1]:
        raise ValueError("o limite home_assistant.atributos_bytes")


def fit(attributes, key, table):
    """Os atributos com a lista `key` do tamanho que cabe. table: o data da service-limits."""
    rows, most = attributes[key], table["home_assistant"]["atributos_bytes"]

    def cut(n):
        return {**attributes, key: rows[:n], **({"mais": len(rows) - n} if n < len(rows) else {})}

    def fits(n):
        return len(json.dumps(cut(n), ensure_ascii=False, separators=(",", ":")).encode()) <= most
    if fits(len(rows)):
        return attributes
    low, high = 0, len(rows) - 1
    while low < high:
        middle = (low + high + 1) // 2
        low, high = (middle, high) if fits(middle) else (low, middle - 1)
    return cut(low)

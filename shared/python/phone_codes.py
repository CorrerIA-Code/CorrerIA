"""O código de telefone de cada país (tables/phone-codes.json), o par em Python do shared/node/phone-codes.js. O país da casa vem do Home Assistant ou, no site, do lugar da
casa; sem ninguém dizer, é o Brasil."""
import re

TABLE = "phone-codes"
HOME = "BR"
_now = {"countries": {HOME: "55"}, "home": HOME}


def check_table(data):
    """Confere a tabela; levanta ValueError."""
    rows = data.get("paises") if isinstance(data, dict) else None
    if not isinstance(rows, dict) or not 100 <= len(rows) <= 400 or rows.get(HOME) != "55" \
            or not all(re.fullmatch(r"[A-Z]{2}", k) and isinstance(v, str) and re.fullmatch(r"[1-9]\d{0,2}", v) for k, v in rows.items()):
        raise ValueError("os códigos dos países")


def use_table(data):
    _now["countries"] = data["paises"]


def set_country(code):
    """O país da casa («BR»); o que a tabela não conhece fica como o Brasil."""
    _now["home"] = code if code in _now["countries"] else HOME


def house_dial():
    return _now["countries"].get(_now["home"]) or _now["countries"][HOME]


def whole_phone(text):
    """O telefone com o código do país, só os números. O que começa com + já tem o dele; o do Brasil sem ele tem 10 ou 11 números; noutro país, o que não começa
    com o código da casa leva esse código."""
    n, dial = re.sub(r"\D", "", str(text or "")), house_dial()
    if str(text or "").strip().startswith("+") or not n:
        return n
    if dial == "55":
        return dial + n if len(n) in (10, 11) else n
    if len(n) > 11 or (n.startswith(dial) and len(n) - len(dial) >= 8):
        return n
    n = n.lstrip("0")
    return dial + n if len(n) >= 6 else n

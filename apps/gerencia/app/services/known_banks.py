"""Os bancos mais comuns, da tabela que fica no GitHub (shared/tables/banks.json): o código e o nome como a gente fala, os nomes que o Novo banco sugere e a página em que
o banco escreve a taxa das aplicações. A lista inteira dos bancos vem da BrasilAPI (integrations/brasilapi.py)."""
import re

from shared.live_tables import is_page

MAX_ROWS, MAX_NAME = 200, 40
NICKNAME = re.compile(r"[a-z0-9]+(?: [a-z0-9]+)*")
_now = {"bancos": [], "sugestoes": []}


def _is_name(value):
    return isinstance(value, str) and 1 <= len(value.strip()) == len(value) <= MAX_NAME and value.isprintable()


def check_table(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro."""
    rows, suggestions = (data.get("bancos"), data.get("sugestoes")) if isinstance(data, dict) else (None, None)
    if not isinstance(rows, list) or not 10 <= len(rows) <= MAX_ROWS or not isinstance(suggestions, list) or not 5 <= len(suggestions) <= MAX_ROWS or not all(map(_is_name, suggestions)):
        raise ValueError("os bancos: a forma")
    for row in rows:
        if not isinstance(row, dict) or not _is_name(row.get("nome")) or not re.fullmatch(r"\d{3}", str(row.get("codigo"))) or not re.fullmatch(r"\d{8}", str(row.get("ispb"))):
            raise ValueError(f"os bancos: {row}"[:120])
        nicknames = row.get("apelidos", [])
        if not isinstance(nicknames, list) or not all(isinstance(n, str) and len(n) <= MAX_NAME and NICKNAME.fullmatch(n) for n in nicknames) or bool(nicknames) != ("ofertas" in row):
            raise ValueError(f"os bancos: os apelidos do {row['nome']}")
        if "ofertas" in row and not is_page(row["ofertas"]):
            raise ValueError(f"os bancos: a página do {row['nome']}")
    if len({row["codigo"] for row in rows}) != len(rows) or len({row["nome"] for row in rows}) != len(rows):
        raise ValueError("os bancos: um repetido")


def use_table(data):
    global _now
    _now = data


def rows():
    return _now["bancos"]


def friendly():
    """{código: o nome como a gente fala}."""
    return {row["codigo"]: row["nome"] for row in rows()}


def offers_page(name):
    """A página de ofertas do banco com este nome, já sem acento, sem pontuação e sem o «banco» do começo; "" sem ela."""
    return next((row["ofertas"] for row in rows() if any(name == n or name.startswith(n + " ") for n in row.get("apelidos", ()))), "")

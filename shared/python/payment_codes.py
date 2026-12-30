"""Como a compra foi paga, pelo código da nota fiscal: a forma de pagamento (tPag) e a bandeira do cartão (tBand), da tabela que fica no GitHub
(shared/tables/payment-codes.json), tirada das duas do Portal da NF-e. Um código que a tabela não tem nunca para a leitura: vira «Outra forma», e o código fica guardado."""
import re
import unicodedata

TABLE, TITLE = "payment-codes", "Formas de pagamento da nota"
# o que os módulos sabem fazer com cada forma: o Cartão de crédito escolhe a conta com cartão
KINDS = {"dinheiro", "cheque", "credito", "debito", "vale", "pix", "boleto", "transferencia", "loja", "depois", "sem", "outro"}
CARDS = ("credito", "debito")
OTHER, OTHER_CODE = {"meio": "outro", "nome": "Outra forma"}, "99"
CODE = re.compile(r"\d{2}")
FIRST_CODE = re.compile(r"(\d{1,2})\b[\s.:-]*")
MAX_ROWS, MAX_NAME, MAX_OFFICIAL = 100, 32, 120
_now = {"formas": {}, "bandeiras": {}, "nomes": []}


def _fold(text):
    text = unicodedata.normalize("NFKD", str(text or "").lower())
    return " ".join(re.sub(r"[^a-z0-9]+", " ", "".join(c for c in text if not unicodedata.combining(c))).split())


def _is_text(value, limit):
    return isinstance(value, str) and 1 <= len(value.strip()) == len(value) <= limit and value.isprintable()


def check_table(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro."""
    for part, least in (("formas", 10), ("bandeiras", 5)):
        rows = data.get(part) if isinstance(data, dict) else None
        if not isinstance(rows, list) or not least <= len(rows) <= MAX_ROWS:
            raise ValueError(f"os códigos da nota: {part}")
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("codigo"), str) or not CODE.fullmatch(row["codigo"]) or not _is_text(row.get("nome"), MAX_NAME) or not _is_text(row.get("oficial", row["nome"]), MAX_OFFICIAL):
                raise ValueError(f"os códigos da nota: {row}"[:120])
            if part == "formas" and row.get("meio") not in KINDS:
                raise ValueError(f"os códigos da nota: o meio do {row['codigo']}")
        if len({row["codigo"] for row in rows}) != len(rows) or len({_fold(row["nome"]) for row in rows}) != len(rows):
            raise ValueError(f"os códigos da nota: um repetido em {part}")


def use_table(data):
    global _now
    kinds = {row["codigo"]: row for row in data["formas"]}
    # o nome mais comprido primeiro: «Crédito em loja» não é o cartão de crédito
    names = sorted(((_fold(name), row) for row in data["formas"] for name in {row["nome"], row.get("oficial", row["nome"])}), key=lambda x: -len(x[0]))
    _now = {"formas": kinds, "bandeiras": {row["codigo"]: row["nome"] for row in data["bandeiras"]}, "nomes": names}


def _by_words(text):
    """A página de cada estado escreve do jeito dela: pelo nome da tabela e, depois, pelas palavras de sempre."""
    folded = f" {_fold(text)} "
    for name, row in _now["nomes"]:
        if f" {name} " in folded:
            return row
    for word, kind, name in (("credito", "credito", "Cartão de crédito"), ("debito", "debito", "Cartão de débito"), ("pix", "pix", "PIX"), ("instantaneo", "pix", "PIX"), ("dinheiro", "dinheiro", "Dinheiro"), ("vale", "vale", "Vale")):
        if f" {word} " in folded:
            return {"meio": kind, "nome": name}
    return None


def _brand(text):
    """(o nome da bandeira, o código que a tabela não tem)."""
    found = FIRST_CODE.match(text)
    code, name = (found[1].zfill(2), text[found.end():].strip()) if found else ("", text)
    if code in _now["bandeiras"]:
        return "" if code == OTHER_CODE else _now["bandeiras"][code], ""
    return name[:30], "" if name or code == OTHER_CODE else code


def read(kind="", brand=""):
    """{meio, rotulo}, do código ou do texto da nota. codigo e bandeira: só os que a tabela não tem, como vieram, para um dia se saber o que eram."""
    kind, brand = " ".join(str(kind or "").split()), " ".join(str(brand or "").split())
    found = FIRST_CODE.match(kind)
    code = found[1].zfill(2) if found else ""
    row = _now["formas"].get(code) or _by_words(kind[found.end():] if found else kind)
    if not row and not code:
        return {"meio": "", "rotulo": ""}
    out = {"meio": (row or OTHER)["meio"], "rotulo": (row or OTHER)["nome"]}
    if not row:
        out["codigo"] = code
    if out["meio"] in CARDS and brand:
        name, unknown = _brand(brand)
        out |= {"rotulo": f"{out['rotulo']} ({name})"} if name else {}
        out |= {"bandeira": unknown} if unknown else {}
    return out

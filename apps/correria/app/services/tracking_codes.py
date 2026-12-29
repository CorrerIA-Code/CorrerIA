"""O código de rastreio de uma encomenda: o que se escreve à mão e o que dá para reconhecer num e-mail.

No e-mail, só o dos Correios (AA123456789BR), que tem um dígito para conferir: um número de pedido nunca passa por ele. O das outras
transportadoras é só uma fila de números, igual a um pedido ou a um CNPJ, e cada consulta conta na cota."""
import re

MAX_CODE = 40  # o limite do PacoteVício
ANY_RE = re.compile(rf"[A-Z0-9-]{{1,{MAX_CODE}}}")
CORREIOS_RE = re.compile(r"[A-Z]{2}\d{9}BR")
IN_TEXT_RE = re.compile(r"(?<![A-Z0-9])([A-Z]{2}) ?((?:\d ?){9})(BR)(?![A-Z0-9])", re.I)
WEIGHTS = (8, 6, 4, 2, 3, 5, 9, 7)  # do padrão S10, o dos objetos postais do mundo todo


def is_correios(code):
    """O código dos Correios com o dígito certo."""
    if not CORREIOS_RE.fullmatch(code):
        return False
    rest = 11 - sum(int(n) * w for n, w in zip(code[2:10], WEIGHTS)) % 11
    return int(code[10]) == {10: 0, 11: 5}.get(rest, rest)


def clean(text):
    """O código que a pessoa escreveu, sem os espaços e em maiúsculas; ValueError diz o que há com ele."""
    code = re.sub(r"\s+", "", str(text or "")).upper()
    if not code:
        raise ValueError("Escreva o código de rastreio.")
    if len(code) > MAX_CODE:
        raise ValueError(f"Esse código é comprido demais. O de rastreio tem até {MAX_CODE} letras e números.")
    if not ANY_RE.fullmatch(code) or not any(c.isdigit() for c in code):
        raise ValueError("O código de rastreio só tem letras, números e hífen. Confira e cole de novo.")
    if CORREIOS_RE.fullmatch(code) and not is_correios(code):
        raise ValueError("Esse código dos Correios tem uma letra ou um número trocado. Confira e cole de novo.")
    return code


def find(text):
    """O primeiro código dos Correios escrito no texto; vazio quando não há."""
    found = ("".join(m.groups()).replace(" ", "").upper() for m in IN_TEXT_RE.finditer(str(text or "")))
    return next((code for code in found if is_correios(code)), "")


def bare(code):
    """Só as letras e os números, para comparar com o número que veio num e-mail."""
    return re.sub(r"[^A-Z0-9]", "", str(code or "").upper())

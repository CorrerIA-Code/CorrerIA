"""Tira de um texto o IMEI, o número de série e o telefone: nenhum deles fica guardado em lugar nenhum."""
import re

# O que sai do nome, dos detalhes, da zona e da observação de um item: a palavra com o número que vem com ela, e os 15 dígitos que são um IMEI de
# verdade. Um número comprido sozinho fica: é o código de barras, o modelo ou a chave da nota.
_IMEI_NUM = (r"(?:\d{14,16}|\d{2}[ .\-/]\d{6}[ .\-/]\d{6}[ .\-/]\d{1,2}|\d{6}[ .\-/]\d{2}[ .\-/]\d{6}[ .\-/]\d{1,2}"
             r"|\d{8}[ .\-/]\d{6}[ .\-/]\d|\d{4}[ .\-]\d{4}[ .\-]\d{4}[ .\-]\d{3}|\d{5,})(?!\d)")  # junto ou em grupos, como na caixa
_CODE_ID = r"(?=[A-Z0-9\-]*\d)[A-Z0-9](?:[A-Z0-9]|-(?=[A-Z0-9])){%d,}(?![A-Z0-9])"  # letras e números, com pelo menos um número
_MIDDLE = r"[\s:=#.\-–]*"
_NUM = r"(?:n[º°o]?\.?|n[uú]m(?:ero|\.)?)"
_DDD = r"\(?0?[1-9]\d\)?[\s.\-]?"
_PHONE_NUM = r"(?:9\d{4}|[2-5]\d{3})"
_END = r"(?![\dA-Za-z])"
_PHONE_DDD = r"(?:\+?55[\s.\-]?)?" + _DDD + _PHONE_NUM + r"[\s.\-]?\d{4}" + _END
_PHONE_0800 = r"0[3-9]00[\s.\-]?\d{3}[\s.\-]?\d{3,4}" + _END
_TEL = r"(?:tel(?:efones?|s)?|fones?|whats(?:app)?|zap"
_IDS = (
    ("o IMEI", re.compile(r"\b(?:imei|meid)s?(?:\s*/\s*meid)?(?:\s*" + _NUM + r")?(?:\s*[12](?:\s*[/e]\s*[12])?(?!\d))?" + _MIDDLE + _IMEI_NUM, re.I)),
    ("o número de série", re.compile(
        r"(?:\b" + _NUM + r"\s*(?:de\s+)?s[ée]rie\b|\bs[ée]rie\s*n(?:[º°.]|o\b)\.?|\bserial\s+(?:number|num(?:ber)?\b\.?|n[º°.o]+)|\b[sn]/[sn]\b)"
        + _MIDDLE + _CODE_ID % 3
        + r"|\b(?:s[ée]rie|serial|sn|ns|n\.\s?s\.)\s*[:=#]\s*" + _CODE_ID % 4
        # sem os dois-pontos, só um código comprido: a «Série 8000» da TV e o «serial RS232» do cabo ficam
        + r"|\b(?:s[ée]rie|serial)\s+(?:\d{7,}|(?=(?:[A-Z]*\d){6})(?=\d*[A-Z])[A-Z0-9]{11,})(?![A-Z0-9])"
        + r"|\b(?:sn|ns)\s+(?:\d{8,}|(?=(?:[A-Z]*\d){3})(?=\d*[A-Z])[A-Z0-9]{8,})(?![A-Z0-9])", re.I)),
    ("o telefone", re.compile(
        r"\b" + _TEL + r")\b" + _MIDDLE + r"(?:" + _NUM + _MIDDLE + r")?(?:" + _PHONE_0800 + "|" + _PHONE_DDD + "|" + _PHONE_NUM + r"-\d{4}" + _END + ")"
        + r"|\b" + _TEL + r"|contato|cel(?:ular)?)\s*[:=]\s*(?:" + _PHONE_0800 + "|" + _PHONE_DDD + r"|9?\d{8}" + _END + ")"
        + r"|\bcel(?:ular)?\b" + _MIDDLE + _DDD + r"9\d{4}[\s.\-]?\d{4}" + _END
        + r"|(?<![\d(])\(0?[1-9]\d\)\s?" + _PHONE_NUM + r"[\s.\-]\d{4}" + _END
        + r"|(?<![\d+])\+55[\s.\-]?" + _DDD + _PHONE_NUM + r"[\s.\-]?\d{4}" + _END, re.I)),
)
_FIFTEEN = re.compile(r"(?<!\d)(?<!\d[ .\-/])(?:\d{15}|\d{2}[ .\-/]\d{6}[ .\-/]\d{6}[ .\-/]\d|\d{6}[ .\-/]\d{2}[ .\-/]\d{6}[ .\-/]\d)(?![ .\-/]?\d)")
_HOLE = "\x00"  # onde estava o que saiu
_REMAINDER = r"[ \t,;:|/·•\-–]*"
_LABEL = re.compile(r"\b(?:imei|meid)s?\s*[12]?" + _REMAINDER + "(?=" + _HOLE + ")|(?<=" + _HOLE + ")" + _REMAINDER
                     + r"[(\[]?\s*\b(?:imei|meid)s?\b\s*[12]?\s*[)\]]?", re.I)


def _luhn(d: str) -> bool:
    """A conta do último dígito do IMEI (a mesma dos cartões)."""
    return sum(n if i % 2 == 0 else (n * 2 - 9 if n > 4 else n * 2) for i, n in enumerate(map(int, reversed(d)))) % 10 == 0


def _close(row: str) -> str:
    """Junta o texto em volta do que saiu, sem os separadores nem os parênteses que sobraram."""
    row = _LABEL.sub("", row)
    row = re.sub(f"[(\\[]{_REMAINDER}{_HOLE}(?:{_REMAINDER}{_HOLE})*{_REMAINDER}[)\\]]", _HOLE, row)
    row = re.sub(f"{_HOLE}(?:(?:{_REMAINDER}|\\s+e\\s+){_HOLE})+", _HOLE, row)

    def merge(m):
        before, after, point = m.groups()
        if m.start() == 0:
            return ""
        if point or m.end() == len(row) or row[m.end()] in ")]":  # o ponto que já havia antes não se repete
            return "" if point and row[m.start() - 1] in ".!?" else point
        return before if before.strip() else (after if after.strip() else " ")
    row = re.sub(f"({_REMAINDER}){_HOLE}({_REMAINDER})([.!?]?)", merge, row)
    return re.sub(r"[ \t]{2,}", " ", row).strip()


def without_ids(text) -> tuple[str, list]:
    """(o texto sem o IMEI, o número de série e o telefone, [o que saiu]); um texto sem nenhum deles volta igual."""
    s = "" if text is None else str(text)
    if not re.search(r"\d", s):
        return s, []
    has_left, out = [], []

    def fifteen(m):
        if not _luhn(re.sub(r"\D", "", m.group())):
            return m.group()
        has_left.append("o IMEI")
        return _HOLE
    for row in s.split("\n"):
        new_one = row
        for name, rx in _IDS:
            new_one, n = rx.subn(_HOLE, new_one)
            has_left += [name] * n
        new_one = _FIFTEEN.sub(fifteen, new_one)
        new_one = row if new_one == row else _close(new_one)
        if new_one or not row.strip():
            out.append(new_one)
    return "\n".join(out), list(dict.fromkeys(has_left))

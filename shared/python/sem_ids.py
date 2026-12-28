"""Tira de um texto o IMEI, o número de série e o telefone: nenhum deles fica guardado em lugar nenhum."""
import re

# O que sai do nome, dos detalhes, da zona e da observação de um item: a palavra com o número que vem com ela, e os 15 dígitos que são um IMEI de
# verdade. Um número comprido sozinho fica: é o código de barras, o modelo ou a chave da nota.
_IMEI_NUM = (r"(?:\d{14,16}|\d{2}[ .\-/]\d{6}[ .\-/]\d{6}[ .\-/]\d{1,2}|\d{6}[ .\-/]\d{2}[ .\-/]\d{6}[ .\-/]\d{1,2}"
             r"|\d{8}[ .\-/]\d{6}[ .\-/]\d|\d{4}[ .\-]\d{4}[ .\-]\d{4}[ .\-]\d{3}|\d{5,})(?!\d)")  # junto ou em grupos, como na caixa
_COD = r"(?=[A-Z0-9\-]*\d)[A-Z0-9](?:[A-Z0-9]|-(?=[A-Z0-9])){%d,}(?![A-Z0-9])"  # letras e números, com pelo menos um número
_MEIO = r"[\s:=#.\-–]*"
_NUM = r"(?:n[º°o]?\.?|n[uú]m(?:ero|\.)?)"
_DDD = r"\(?0?[1-9]\d\)?[\s.\-]?"
_FONE = r"(?:9\d{4}|[2-5]\d{3})"
_FIM = r"(?![\dA-Za-z])"
_FONE_DDD = r"(?:\+?55[\s.\-]?)?" + _DDD + _FONE + r"[\s.\-]?\d{4}" + _FIM
_FONE_0800 = r"0[3-9]00[\s.\-]?\d{3}[\s.\-]?\d{3,4}" + _FIM
_TEL = r"(?:tel(?:efones?|s)?|fones?|whats(?:app)?|zap"
_IDS = (
    ("o IMEI", re.compile(r"\b(?:imei|meid)s?(?:\s*/\s*meid)?(?:\s*" + _NUM + r")?(?:\s*[12](?:\s*[/e]\s*[12])?(?!\d))?" + _MEIO + _IMEI_NUM, re.I)),
    ("o número de série", re.compile(
        r"(?:\b" + _NUM + r"\s*(?:de\s+)?s[ée]rie\b|\bs[ée]rie\s*n(?:[º°.]|o\b)\.?|\bserial\s+(?:number|num(?:ber)?\b\.?|n[º°.o]+)|\b[sn]/[sn]\b)"
        + _MEIO + _COD % 3
        + r"|\b(?:s[ée]rie|serial|sn|ns|n\.\s?s\.)\s*[:=#]\s*" + _COD % 4
        # sem os dois-pontos, só um código comprido: a «Série 8000» da TV e o «serial RS232» do cabo ficam
        + r"|\b(?:s[ée]rie|serial)\s+(?:\d{7,}|(?=(?:[A-Z]*\d){6})(?=\d*[A-Z])[A-Z0-9]{11,})(?![A-Z0-9])"
        + r"|\b(?:sn|ns)\s+(?:\d{8,}|(?=(?:[A-Z]*\d){3})(?=\d*[A-Z])[A-Z0-9]{8,})(?![A-Z0-9])", re.I)),
    ("o telefone", re.compile(
        r"\b" + _TEL + r")\b" + _MEIO + r"(?:" + _NUM + _MEIO + r")?(?:" + _FONE_0800 + "|" + _FONE_DDD + "|" + _FONE + r"-\d{4}" + _FIM + ")"
        + r"|\b" + _TEL + r"|contato|cel(?:ular)?)\s*[:=]\s*(?:" + _FONE_0800 + "|" + _FONE_DDD + r"|9?\d{8}" + _FIM + ")"
        + r"|\bcel(?:ular)?\b" + _MEIO + _DDD + r"9\d{4}[\s.\-]?\d{4}" + _FIM
        + r"|(?<![\d(])\(0?[1-9]\d\)\s?" + _FONE + r"[\s.\-]\d{4}" + _FIM
        + r"|(?<![\d+])\+55[\s.\-]?" + _DDD + _FONE + r"[\s.\-]?\d{4}" + _FIM, re.I)),
)
_QUINZE = re.compile(r"(?<!\d)(?<!\d[ .\-/])(?:\d{15}|\d{2}[ .\-/]\d{6}[ .\-/]\d{6}[ .\-/]\d|\d{6}[ .\-/]\d{2}[ .\-/]\d{6}[ .\-/]\d)(?![ .\-/]?\d)")
_FURO = "\x00"  # onde estava o que saiu
_SOBRA = r"[ \t,;:|/·•\-–]*"
_ROTULO = re.compile(r"\b(?:imei|meid)s?\s*[12]?" + _SOBRA + "(?=" + _FURO + ")|(?<=" + _FURO + ")" + _SOBRA
                     + r"[(\[]?\s*\b(?:imei|meid)s?\b\s*[12]?\s*[)\]]?", re.I)


def _luhn(d: str) -> bool:
    """A conta do último dígito do IMEI (a mesma dos cartões)."""
    return sum(n if i % 2 == 0 else (n * 2 - 9 if n > 4 else n * 2) for i, n in enumerate(map(int, reversed(d)))) % 10 == 0


def _fechar(linha: str) -> str:
    """Junta o texto em volta do que saiu, sem os separadores nem os parênteses que sobraram."""
    linha = _ROTULO.sub("", linha)
    linha = re.sub(f"[(\\[]{_SOBRA}{_FURO}(?:{_SOBRA}{_FURO})*{_SOBRA}[)\\]]", _FURO, linha)
    linha = re.sub(f"{_FURO}(?:(?:{_SOBRA}|\\s+e\\s+){_FURO})+", _FURO, linha)

    def junta(m):
        antes, depois, ponto = m.groups()
        if m.start() == 0:
            return ""
        if ponto or m.end() == len(linha) or linha[m.end()] in ")]":  # o ponto que já havia antes não se repete
            return "" if ponto and linha[m.start() - 1] in ".!?" else ponto
        return antes if antes.strip() else (depois if depois.strip() else " ")
    linha = re.sub(f"({_SOBRA}){_FURO}({_SOBRA})([.!?]?)", junta, linha)
    return re.sub(r"[ \t]{2,}", " ", linha).strip()


def sem_ids(texto) -> tuple[str, list]:
    """(o texto sem o IMEI, o número de série e o telefone, [o que saiu]); um texto sem nenhum deles volta igual."""
    s = "" if texto is None else str(texto)
    if not re.search(r"\d", s):
        return s, []
    saiu, out = [], []

    def quinze(m):
        if not _luhn(re.sub(r"\D", "", m.group())):
            return m.group()
        saiu.append("o IMEI")
        return _FURO
    for linha in s.split("\n"):
        nova = linha
        for nome, rx in _IDS:
            nova, n = rx.subn(_FURO, nova)
            saiu += [nome] * n
        nova = _QUINZE.sub(quinze, nova)
        nova = linha if nova == linha else _fechar(nova)
        if nova or not linha.strip():
            out.append(nova)
    return "\n".join(out), list(dict.fromkeys(saiu))

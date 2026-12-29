"""O que nunca sai daqui: o IMEI, o número de série e o telefone, no texto que os módulos mandam para uma IA."""
import re

REMOVED = "[…]"
# o rótulo com o código («IMEI: 35…», «nº de série ABC123»): fica o rótulo, sai o código
LABELED = re.compile(r"\b(imei|n[uú]mero de s[eé]rie|n[ºo°]\.? de s[eé]rie|s[eé]rie|serial|s/n|sn)\s*[:#nº°.]*\s*(?=[A-Za-z0-9-]*\d)[A-Za-z0-9][A-Za-z0-9-]{4,}", re.I)
# o telefone (com o DDD, com ou sem o +55) e os números longos (11 a 17 dígitos: o IMEI, o celular sem espaço)
PHONE = re.compile(r"(?:\+?55[\s.-]?)?\(?\b\d{2}\)?[\s.-]?9?\d{4}[\s.-]\d{4}\b|\b\d{11,17}\b")
DATE = re.compile(r"\b\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}\b|\b\d{1,2}:\d{2}(?::\d{2})?\b")
# o que sobra parecido com um deles: o rótulo de novo ou 9 dígitos seguidos (com espaço, ponto ou traço entre eles)
LEFTOVER = re.compile(r"\b(?:imei|n[uú]mero de s[eé]rie|serial|s/n)\b|\d(?:[\s.-]?\d){8,}", re.I)


def clean(text):
    """O texto sem o IMEI, o número de série e o telefone (no lugar, «[…]»)."""
    unlabeled = LABELED.sub(lambda m: m.group(1) + " " + REMOVED, str(text or ""))
    return PHONE.sub(REMOVED, unlabeled)


def looks_private(text):
    """Ainda parece ter um IMEI, um número de série ou um telefone (as datas e as horas não contam)."""
    return bool(LEFTOVER.search(DATE.sub(" ", str(text or ""))))

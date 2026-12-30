"""As regras. Qual consumível do InventarIA é o item da lista (o
que foi comprado por último) e a foto que a própria pessoa pôs num item novo. Quem pede, guarda e mostra é o server.py. Só biblioteca
padrão."""
import contextlib
import base64
import binascii
import os
import re
import secrets
import time
from datetime import date, timedelta

from services import at_home_rules
from shared.text import fold_words

ID = re.compile(r"[0-9a-f]{16}")
MAX = 400_000       # a página manda com 900 px no lado maior: umas 100 mil letras
HOW_MANY_LIST = 80        # a casa inteira: vão no backup
REMAINDER = 2 * 86400   # a de um item que saiu (ou que ninguém adicionou) espera o Desfazer


def _bought(c):
    """O dia em que o consumível foi comprado: o de acabar menos quanto dura. "" sem os dois."""
    try:
        return (date.fromisoformat(c["dura_ate"]) - timedelta(days=int(c["dias"]))).isoformat()
    except (KeyError, TypeError, ValueError, OverflowError):
        return ""


def finds(request, consumables):
    """O consumível com foto que é o item da lista, ou None. Com vários (dois xampus), o de mesmo nome e, sem ele, o comprado por último."""
    target = fold_words(request)
    names = lambda c: [c.get("nome"), *(c.get("tambem") or [])]  # noqa: E731
    with_ = [c for c in consumables if c.get("foto")]
    equal = [c for c in with_ if target and target in map(fold_words, names(c))]
    return max(equal or [c for c in with_ if any(at_home_rules.matches(request, n) for n in names(c))], key=_bought, default=None)


def last(paid_items):
    """O último preço pago, de listas de [dia, preço, loja]: {dia, preco, loja}, ou {}."""
    x = max((p for ls in paid_items for p in ls), key=lambda p: p[0], default=None)
    return {"dia": x[0], "preco": x[1], "loja": str(x[2] if len(x) > 2 else "")} if x else {}


def le(datum):
    """Os bytes do JPEG que a página mandou (com ou sem o «data:image/jpeg;base64,»). ValueError com o motivo."""
    if not isinstance(datum, str) or len(datum) > MAX * 4 // 3 + 64:
        raise ValueError("A foto é grande demais.")
    try:
        d = base64.b64decode(re.sub(r"^data:image/jpeg;base64,", "", datum), validate=True)
    except (binascii.Error, ValueError):
        d = b""
    if d[:3] != b"\xff\xd8\xff" or len(d) > MAX:
        raise ValueError("Não consegui ler essa foto. Tente outra.")
    return d


def used(cfg):
    """As fotos dos itens da lista e do histórico (o item que volta traz a dele)."""
    return {i["foto"] for k in ("lista", "historico") for i in cfg.get(k) or [] if isinstance(i, dict) and ID.fullmatch(str(i.get("foto") or ""))}


def full_path(folder, fid):
    return os.path.join(folder, fid + ".jpg") if ID.fullmatch(str(fid or "")) else None


def clean(folder, they_stay, now=None):
    """Apaga as que nenhum item usa há dois dias. Devolve quantas ficaram."""
    n, now = 0, time.time() if now is None else now
    for name in os.listdir(folder) if os.path.isdir(folder) else []:
        file = os.path.join(folder, name)
        with contextlib.suppress(OSError):
            if name.removesuffix(".jpg") not in they_stay and now - os.path.getmtime(file) > REMAINDER:
                os.remove(file)
            else:
                n += 1
    return n


def stashes(folder, datum, cfg):
    """Guarda a foto e devolve o id dela. ValueError com o motivo."""
    d = le(datum)
    if clean(folder, used(cfg)) >= HOW_MANY_LIST:
        raise ValueError(f"A lista já tem {HOW_MANY_LIST} fotos. Tire a de um item para pôr outra.")
    os.makedirs(folder, exist_ok=True)
    fid = secrets.token_hex(8)
    writes(folder, fid, d)
    return fid


def writes(folder, fid, d):
    file = full_path(folder, fid)
    with open(file + ".tmp", "wb") as f:
        f.write(d)
    os.replace(file + ".tmp", file)


def opens(folder, fid):
    """Os bytes da foto, ou None."""
    try:
        with open(full_path(folder, fid) or "", "rb") as f:
            return f.read()
    except OSError:
        return None

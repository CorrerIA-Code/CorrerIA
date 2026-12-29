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

ID = re.compile(r"[0-9a-f]{16}")
MAX = 400_000       # a página manda com 900 px no lado maior: umas 100 mil letras
QUANTAS = 80        # a casa inteira: vão no backup
SOBRA = 2 * 86400   # a de um item que saiu (ou que ninguém adicionou) espera o Desfazer


def _comprado(c):
    """O dia em que o consumível foi comprado: o de acabar menos quanto dura. "" sem os dois."""
    try:
        return (date.fromisoformat(c["dura_ate"]) - timedelta(days=int(c["dias"]))).isoformat()
    except (KeyError, TypeError, ValueError, OverflowError):
        return ""


def acha(pedido, consumiveis):
    """O consumível com foto que é o item da lista, ou None. Com vários (dois xampus), o de mesmo nome e, sem ele, o comprado por último."""
    alvo = at_home_rules.simples(pedido)
    nomes = lambda c: [c.get("nome"), *(c.get("tambem") or [])]  # noqa: E731
    com = [c for c in consumiveis if c.get("foto")]
    iguais = [c for c in com if alvo and alvo in map(at_home_rules.simples, nomes(c))]
    return max(iguais or [c for c in com if any(at_home_rules.bate(pedido, n) for n in nomes(c))], key=_comprado, default=None)


def ultimo(pagos):
    """O último preço pago, de listas de [dia, preço, loja]: {dia, preco, loja}, ou {}."""
    x = max((p for ls in pagos for p in ls), key=lambda p: p[0], default=None)
    return {"dia": x[0], "preco": x[1], "loja": str(x[2] if len(x) > 2 else "")} if x else {}


def le(dado):
    """Os bytes do JPEG que a página mandou (com ou sem o «data:image/jpeg;base64,»). ValueError com o motivo."""
    if not isinstance(dado, str) or len(dado) > MAX * 4 // 3 + 64:
        raise ValueError("A foto é grande demais.")
    try:
        d = base64.b64decode(re.sub(r"^data:image/jpeg;base64,", "", dado), validate=True)
    except (binascii.Error, ValueError):
        d = b""
    if d[:3] != b"\xff\xd8\xff" or len(d) > MAX:
        raise ValueError("Não consegui ler essa foto. Tente outra.")
    return d


def usadas(cfg):
    """As fotos dos itens da lista e do histórico (o item que volta traz a dele)."""
    return {i["foto"] for k in ("lista", "historico") for i in cfg.get(k) or [] if isinstance(i, dict) and ID.fullmatch(str(i.get("foto") or ""))}


def caminho(pasta, fid):
    return os.path.join(pasta, fid + ".jpg") if ID.fullmatch(str(fid or "")) else None


def limpa(pasta, ficam, agora=None):
    """Apaga as que nenhum item usa há dois dias. Devolve quantas ficaram."""
    n, agora = 0, time.time() if agora is None else agora
    for nome in os.listdir(pasta) if os.path.isdir(pasta) else []:
        arq = os.path.join(pasta, nome)
        with contextlib.suppress(OSError):
            if nome.removesuffix(".jpg") not in ficam and agora - os.path.getmtime(arq) > SOBRA:
                os.remove(arq)
            else:
                n += 1
    return n


def guarda(pasta, dado, cfg):
    """Guarda a foto e devolve o id dela. ValueError com o motivo."""
    d = le(dado)
    if limpa(pasta, usadas(cfg)) >= QUANTAS:
        raise ValueError(f"A lista já tem {QUANTAS} fotos. Tire a de um item para pôr outra.")
    os.makedirs(pasta, exist_ok=True)
    fid = secrets.token_hex(8)
    grava(pasta, fid, d)
    return fid


def grava(pasta, fid, d):
    arq = caminho(pasta, fid)
    with open(arq + ".tmp", "wb") as f:
        f.write(d)
    os.replace(arq + ".tmp", arq)


def abre(pasta, fid):
    """Os bytes da foto, ou None."""
    try:
        with open(caminho(pasta, fid) or "", "rb") as f:
            return f.read()
    except OSError:
        return None

"""O país da casa, para o que muda de um para outro: onde assistir, o preço de um jogo, a notícia. É o que o Home Assistant sabe (Configurações › Sistema ›
Geral › País); sem ele, ou sem o país lá, é o Brasil. O módulo continua em português."""
import re
import time

START, EVERY, RETRY = "BR", 3600, 300
_now = {"code": START, "told": False, "until": 0.0, "read": None}


def use(read):
    """read(): a configuração do Home Assistant (o /api/config). Quem chama é o módulo, ao abrir."""
    _now.update(code=START, told=False, until=0.0, read=read)


def code():
    """As duas letras do país (BR). Pergunta de novo de hora em hora; o Home Assistant parado não muda o que já se sabia."""
    if _now["read"] and time.time() >= _now["until"]:
        _now["until"] = time.time() + RETRY
        try:
            found = str((_now["read"]() or {}).get("country") or "").upper()
        except Exception:  # noqa: BLE001  (sem a resposta, vale o de antes)
            return _now["code"]
        said = bool(re.fullmatch(r"[A-Z]{2}", found))
        _now.update(code=found if said else START, told=said, until=time.time() + EVERY)
    return _now["code"]


def told():
    """O país que o Home Assistant (ou o site) disse; "" quando ninguém disse, para quem só manda o país que sabe."""
    here = code()
    return here if _now["told"] else ""

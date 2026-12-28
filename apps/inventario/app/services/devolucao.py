"""IN-S01: até que dia dá para devolver o que veio pela internet. Só contas: o server.py diz o que está ligado e avisa.

Os prazos são os do Código de Defesa do Consumidor (Lei 8.078/1990): 7 dias para desistir de uma compra feita fora da loja, contados do dia em que
chegou (art. 49), e 90 dias para reclamar de um defeito num produto durável, contados da entrega (art. 26). A garantia que a loja ou a marca dá soma
com a da lei (art. 50): com ela, os 90 dias começam quando ela acaba."""
from datetime import date, timedelta

DESISTIR, DEFEITO = 7, 90
AVISA = 2  # quantos dias antes a mensagem vai para o celular


def _dia(v):
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def prazo(chegou, garantia, hoje):
    """(tipo, até quando, quantos dias faltam) do prazo que está valendo: "devolver" e, depois dele, "defeito". None sem o dia em
    que chegou ou com os dois prazos passados. O dia da chegada não conta: chegou em 26/12, dá para devolver até 02/01."""
    c = _dia(chegou)
    if not c:
        return None
    g = _dia(garantia)
    for tipo, ate in (("devolver", c + timedelta(days=DESISTIR)), ("defeito", max(c, g or c) + timedelta(days=DEFEITO))):
        if ate >= hoje:
            return tipo, ate.isoformat(), (ate - hoje).days
    return None

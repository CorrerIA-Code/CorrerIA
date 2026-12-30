"""Até que dia dá para devolver o que veio pela internet. Só contas. Os prazos são os do Código de Defesa do Consumidor (Lei 8.078/1990), da
tabela consumer-law: o de desistir de uma compra feita fora da loja, contado do dia em que chegou (art. 49), e o de reclamar de um defeito num produto durável, contado
da entrega (art. 26). A garantia que a loja ou a marca dá soma com a da lei (art. 50): com ela, o segundo começa quando ela acaba."""
from datetime import date, timedelta

from data import tables

NOTIFIES = 2  # quantos dias antes a mensagem vai para o celular


def _day(v):
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def due_date(arrived, warranty, today):
    """(tipo, até quando, quantos dias faltam) do prazo que está valendo: "devolver" e, depois dele, "defeito". None sem o dia em
    que chegou ou com os dois prazos passados. O dia da chegada não conta: chegou em 26/12, dá para devolver até 02/01."""
    c = _day(arrived)
    if not c:
        return None
    g, law = _day(warranty), tables.law()
    for kind, until in (("devolver", c + timedelta(days=law["desistir"])), ("defeito", max(c, g or c) + timedelta(days=law["reclamar_duravel"]))):
        if until >= today:
            return kind, until.isoformat(), (until - today).days
    return None

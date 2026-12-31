"""O que a IA relê da conversa a cada pergunta: as últimas mensagens que cabem, e não um número delas."""

ROOM = 120_000  # letras: umas 30 mil unidades de uma IA, que cabem nas de hoje sem pesar no preço de cada pergunta


def last_that_fit(messages, letters, room=ROOM):
    """As últimas de messages que cabem em room; letters diz o tamanho de uma. As mais velhas saem primeiro, e a última vai sempre."""
    used, first = 0, len(messages)
    while first and (first == len(messages) or used + letters(messages[first - 1]) <= room):
        first -= 1
        used += letters(messages[first])
    return messages[first:]

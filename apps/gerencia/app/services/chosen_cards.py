"""A ordem dos cartões dos Gráficos, do Agora e do Relatório, e quais aparecem."""
from shared.card_order import visible_cards

# Os cartões dos Gráficos, na ordem de fábrica (o CARD_GRAPHS da tela). Os ajustes guardam a ordem da casa (graficos_ordem; vazia, esta) e
# os escondidos (graficos_ocultos), os mesmos em todo aparelho. subiu3: o O que mais subiu contra a média de 3 meses; uso_ia: o custo do mês
# pelo CorrerIA
CARD_GRAPHS = ("resumo", "renda", "subiu", "subiu3", "sobra", "horas", "cartoes", "fluxo", "saldo", "evolucao", "cotas", "uso_ia")
# Os cartões do Agora que mudam de ordem (o NOW_CARDS da tela; o placar, o Procurar e o Resumo ficam fixos no alto), guardados em agora_ordem e
# agora_ocultos, com as mesmas funções
NOW_CARDS = ("horas", "fim", "caixa", "dicas", "avisos")
# Os cartões de cada aba do Relatório (o REL_CARDS da tela), na ordem de sempre: os números (o resumo de cada aba), cada gráfico e cada lista. As
# três abas numa lista só, em relatorio_ordem e relatorio_ocultos, com as mesmas funções; o PDF sai igual à tela
REL_CARDS = {"patrimonio": ("p_resumo", "dinheiro", "bens", "terceiros", "bancos"),
               "graficos": ("g_resumo", "renda", "subiu", "subiu3", "sobra", "horas", "cartoes", "fluxo", "saldo", "evolucao", "imposto", "apontamento"),
               "ob": ("o_resumo", "beneficios", "milhas", "metas", "pos", "pre", "ipca", "promos", "dicas")}
REL_ALL = tuple(x for tab in REL_CARDS.values() for x in tab)


def charts_to_show(settings, all_items=CARD_GRAPHS):
    """Os cartões dos Gráficos na ordem da casa, sem os escondidos."""
    return visible_cards(settings, all_items)


def report_to_show(settings, tab):
    """Os cartões de uma aba do Relatório na ordem da casa, sem os escondidos."""
    aj = settings if isinstance(settings, dict) else {}
    return charts_to_show({"graficos_ordem": aj.get("relatorio_ordem"), "graficos_ocultos": aj.get("relatorio_ocultos")}, REL_CARDS[tab])

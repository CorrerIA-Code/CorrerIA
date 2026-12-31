"""Onde cada gráfico fica vermelho ou verde: os números que a casa escolheu em Opções › Gráficos."""
from services.number_options import NUMBERS
from shared import house_numbers


def lines(d):
    """As linhas do vermelho e do verde que a casa escolheu (Opções › Gráficos), em % e em reais: {renda, cartao, sobra: [de, até], subiu: [reais, %]}."""
    n = lambda key: house_numbers.get(NUMBERS, d.get("ajustes"), key)  # noqa: E731
    return {"renda": n("renda_max"), "cartao": n("cartao_max"), "sobra": sorted((n("sobra_de"), n("sobra_ate"))), "subiu": [n("subiu_reais"), n("subiu_pct")]}

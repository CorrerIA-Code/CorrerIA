"""Os números das Opções do GerencIA (o que cada um é, o de início e a faixa). O shared/house_numbers.py diz como se guardam."""
from shared import kept_copies
from shared.house_numbers import Number

DAYS, PERCENT, REAIS = ("dia", "dias"), ("%", "%"), ("R$", "R$")
NUMBERS = {
    **kept_copies.NUMBERS,
    **kept_copies.VOICE_NUMBERS,
    **kept_copies.PHOTO_NUMBERS,
    "email_guardar": Number(30, 5, 1000, "Faturas e boletos resolvidos que ficam na lista", ("fatura", "faturas"), "Sem limite"),
    "renda_max": Number(70, 10, 100, "Gráficos: a renda comprometida fica vermelha acima de", PERCENT),
    "cartao_max": Number(70, 10, 100, "Gráficos: o cartão fica vermelho com o limite usado acima de", PERCENT),
    "sobra_de": Number(10, 1, 100, "Gráficos: a sobra boa da renda começa em", PERCENT),
    "sobra_ate": Number(20, 1, 100, "Gráficos: a sobra boa da renda vai até", PERCENT),
    "subiu_reais": Number(20, 1, 100_000, "Gráficos: a categoria que subiu fica vermelha com pelo menos", REAIS),
    "subiu_pct": Number(10, 1, 100, "Gráficos: e com pelo menos, a mais que no mês anterior", PERCENT),
    "agora_dias": Number(5, 1, 60, "Quantos dias antes mostrar nos Avisos a conta que vence", DAYS),
    "teste_dias": Number(3, 1, 30, "Quantos dias antes avisar o teste grátis que acaba", DAYS),
    "reembolso_dias": Number(7, 1, 90, "Depois de quantos dias lembrar do reembolso que você não pediu", DAYS),
    "inv_aviso_dias": Number(7, 1, 90, "Quantos dias antes avisar o investimento que vence", DAYS),
    "banco_dias": Number(7, 1, 60, "Por quanto tempo guardar o aviso do banco sem resposta", DAYS),
}

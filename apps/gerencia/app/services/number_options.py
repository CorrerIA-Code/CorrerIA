"""Os números das Opções do GerencIA (o que cada um é, o de início e a faixa). O shared/house_numbers.py diz como se guardam."""
from shared.house_numbers import Number

DAYS = ("dia", "dias")
NUMBERS = {
    "email_guardar": Number(30, 5, 1000, "Faturas e boletos resolvidos que ficam na lista", ("fatura", "faturas"), "Sem limite"),
    "banco_dias": Number(7, 1, 60, "Por quanto tempo o aviso do banco sem resposta fica guardado", DAYS),
}

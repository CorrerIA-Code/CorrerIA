"""Os números das Opções do InventarIA (o que cada um é, o de início e a faixa). O shared/house_numbers.py diz como se guardam."""
from shared import google_limits, house_numbers, kept_copies
from shared.house_numbers import Number

DAYS = ("dia", "dias")
NUMBERS = {
    **kept_copies.NUMBERS,
    **kept_copies.VOICE_NUMBERS,
    **kept_copies.PHOTO_NUMBERS,
    **kept_copies.DELETED_NUMBERS,
    **google_limits.NUMBERS,
    "garantia_dias": Number(30, 1, 365, "Quantos dias antes avisar a garantia que vence", DAYS),
    "devolver_dias": Number(2, 1, 30, "Quantos dias antes avisar o prazo de devolver", DAYS),
    "garantia_grafico": Number(90, 30, 730, "Quantos dias à frente o gráfico das garantias olha", DAYS),
    "valioso_reais": Number(1000, 1, 10_000_000, "A partir de quantos reais um item é valioso, nos Valiosos sem foto", ("real", "reais")),
}


def number(key):
    from data import store  # o store traz quase todo o app, e quem usa os números vem antes
    return house_numbers.get(NUMBERS, store.STORE.settings, key)


google_limits.use_percent(lambda: number("google_pct"))


def all_numbers():
    return {key: number(key) for key in NUMBERS}

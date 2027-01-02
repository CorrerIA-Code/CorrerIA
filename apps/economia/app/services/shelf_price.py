"""Qual dos dois sai mais em conta: o preço e o tamanho do que está na prateleira, sem busca, sem internet e sem IA. A irmã da tela é o
web/helpers/shelf-price.js: mudou uma, mude a outra (o tests/test_shelf_price.py compara as duas)."""
import re

from helpers import money

MOST = 3
WHICH = ("o primeiro", "o segundo", "o terceiro")
PER = {"kg": "o quilo", "L": "o litro", "m": "o metro", "un": "cada um"}
SHELF_SIZE = re.compile(r"(?:(\d{1,3}) ?x ?)?(\d+(?:[.,]\d+)?) ?([a-zA-Z]+)\.?")


def read_shelf_size(said):
    """(quantidade, unidade) de «800 g», «1,2 kg» ou «6 x 350 ml»; None sem entender."""
    found = SHELF_SIZE.fullmatch(" ".join(str(said or "").split()))
    size = found and money.measurement(float(found[2].replace(",", ".")) * int(found[1] or 1), found[3])
    return size or None


def _cents(value):
    return money.half_up(value * 100 + 1e-7) / 100  # 17,90 por 0,8 kg dá 22,374999…


def packs_of(option):
    """(quantos levar, quantos se pagam) da promoção: leve 3 e pague 2; a segunda com 50% é 2 por 1,5. Sem ela, 1 e 1."""
    take, pay, off = option.get("leve"), option.get("pague"), option.get("segunda_com")
    if take and pay and 1 <= pay < take <= 99:
        return take, pay
    return (2, 2 - off / 100) if off and 0 < off <= 100 else (1, 1)


def compare_shelf(options):
    """{"linhas": [{"cada", "un", "levar", "total", "tem"}], "melhor": a posição ou None no empate, "menos": [quanto se gasta a mais em cada outro, pela mesma
    quantidade do melhor]}; None quando um não diz o preço e o tamanho ou quando as medidas não se comparam (quilo com litro)."""
    rows = []
    for option in options:
        size, price = option.get("tamanho"), option.get("preco")
        if not size or not price:
            return None
        take, pay = packs_of(option)
        has, total = size[0] * take, price * pay
        rows.append({"cada": total / has, "un": size[1], "levar": take, "total": _cents(total), "tem": has})
    if len(rows) < 2 or len({r["un"] for r in rows}) > 1:
        return None
    best = min(range(len(rows)), key=lambda i: rows[i]["cada"])
    tie = sum(abs(r["cada"] - rows[best]["cada"]) <= rows[best]["cada"] * 0.001 for r in rows) > 1
    return {"linhas": rows, "melhor": None if tie else best, "menos": [_cents((r["cada"] - rows[best]["cada"]) * rows[best]["tem"]) for r in rows]}


def shelf_txt(found):
    """«O segundo sai mais barato: R$ 20,75 o quilo. O primeiro sai R$ 22,38: pela mesma quantidade, R$ 1,95 a mais.»"""
    rows, best = found["linhas"], found["melhor"]
    if best is None:
        return f'Dá no mesmo: {money.br_price(_cents(min(r["cada"] for r in rows)))} {PER[rows[0]["un"]]}.'
    first = WHICH[best][0].upper() + WHICH[best][1:]
    much = f', levando {rows[best]["levar"]} por {money.br_price(rows[best]["total"])}' if rows[best]["levar"] > 1 else ""
    return f'{first} sai mais barato{much}: {money.br_price(_cents(rows[best]["cada"]))} {PER[rows[best]["un"]]}. ' + " ".join(
        f'{WHICH[i][0].upper() + WHICH[i][1:]} sai {money.br_price(_cents(r["cada"]))}: pela mesma quantidade, {money.br_price(found["menos"][i])} a mais.' for i, r in enumerate(rows) if i != best)

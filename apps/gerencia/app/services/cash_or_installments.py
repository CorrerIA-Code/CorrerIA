"""À vista ou parcelado? Quanto precisaria estar rendendo hoje para pagar as parcelas (a primeira em 30 dias), no investimento de liquidez
diária da pessoa (calc.renda_reserva, já com o IR), contra o preço à vista. E se, à vista, o mês do caixa fecha no vermelho. As mesmas
contas do compares_purchase da tela."""
from datetime import date

from services import calc
from services import investment_tax

TIMES = (2, 600)


def compare(d, at_sight, times, installment, today=None):
    """{"melhor": avista | parcelado | tanto_faz, "dif": quanto um custa a mais que o outro, "total": a soma das parcelas,
    "falta": quanto o mês fica no vermelho à vista (0 sem aperto, ou quando já ia faltar), "mes"}"""
    today = today or date.today()
    rs = calc.income_reserve(d, today)
    rm = (1 + rs["r"]) ** (1 / 12) - 1
    pv = sum(installment / (1 + ((1 + rm) ** k - 1) * (1 - investment_tax.tax_rate(rs["tax"], k * 30.44))) for k in range(1, times + 1))
    diff = pv - at_sight
    f = calc.month_end(d, today)
    missing = at_sight - f["resultado"] if f["entra"] > 0 and f["resultado"] >= 0 else 0
    return {"melhor": "tanto_faz" if abs(diff) < max(1, at_sight * 0.005) else "avista" if diff > 0 else "parcelado", "dif": round(abs(diff), 2),
            "total": round(installment * times, 2), "falta": round(max(0, missing), 2), "mes": f["mes"]}

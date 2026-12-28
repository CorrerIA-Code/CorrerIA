"""À vista ou parcelado?

Quanto precisaria estar rendendo hoje para pagar as parcelas (a primeira em 30 dias), no investimento de liquidez diária da pessoa
(calc.renda_reserva, já com o IR), contra o preço à vista. E se, à vista, o mês do caixa fecha no vermelho. As mesmas contas do comparaCompra do
purchase-simulator.js. Só biblioteca padrão do Python."""
from datetime import date

from services import calc

VEZES = (2, 120)


def comparar(d, avista, vezes, parcela, hoje=None):
    """{"melhor": avista | parcelado | tanto_faz, "dif": quanto um custa a mais que o outro, "total": a soma das parcelas,
    "falta": quanto o mês fica no vermelho à vista (0 sem aperto, ou quando já ia faltar), "mes"}"""
    hoje = hoje or date.today()
    rs = calc.renda_reserva(d, hoje)
    rm = (1 + rs["r"]) ** (1 / 12) - 1
    pv = sum(parcela / (1 + ((1 + rm) ** k - 1) * (1 - calc.aliquota(rs["ir"], k * 30.44))) for k in range(1, vezes + 1))
    dif = pv - avista
    f = calc.fim_do_mes(d, hoje)
    falta = avista - f["resultado"] if f["entra"] > 0 and f["resultado"] >= 0 else 0
    return {"melhor": "tanto_faz" if abs(dif) < max(1, avista * 0.005) else "avista" if dif > 0 else "parcelado", "dif": round(abs(dif), 2),
            "total": round(parcela * vezes, 2), "falta": round(max(0, falta), 2), "mes": f["mes"]}

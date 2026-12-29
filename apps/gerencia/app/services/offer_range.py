"""A taxa que faz sentido numa oferta de renda fixa com FGC, pela Selic do Banco Central: fora dela, a IA leu outro número da página."""
from services import calc

LOWEST, HIGHEST = 2.0, 45.0  # a menor (2020) e a maior (1999) Selic que o Banco Central já pôs


def _by_selic(selic):
    return {
        # O prêmio do banco, em pontos por ano, é quase o mesmo com o juro baixo ou alto: com a Selic baixa, vira mais % do CDI
        "cdi_pct": (50, 200 + 700 / selic),
        "cdi_mais": (0.01, 15),  # já é só o prêmio, e não acompanha a Selic
        # O prefixado paga a Selic que o mercado espera até o vencimento: menos que a de hoje quando ela vai cair, mais quando vai subir
        "pre": (selic / 4, 2 * selic + 10),
        # O juro acima da inflação é uma parte da Selic, mais o prêmio do banco
        "ipca_mais": (min(0.5, selic / 30), selic + 6)}


def of(indices=None):
    """({indexador: (de, até)}, a Selic usada). Sem a do Banco Central nem a que a pessoa escreveu, vale da menor à maior que já houve, e a Selic volta None."""
    indices = indices if isinstance(indices, dict) else {}
    selic = calc.num(indices.get("selic"))
    if indices.get("fonte") != "padrao" and 0.1 <= selic <= 100:
        return _by_selic(selic), selic
    low, high = _by_selic(LOWEST), _by_selic(HIGHEST)
    return {k: (min(low[k][0], high[k][0]), max(low[k][1], high[k][1])) for k in low}, None

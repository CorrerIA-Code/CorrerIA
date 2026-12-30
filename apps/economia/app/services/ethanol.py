"""Etanol ou gasolina: até quantos % do preço da gasolina o etanol compensa no carro da casa. Cada carro tem o seu (`etanol_ate`, de Opções › Combustíveis)."""
ETHANOL_LIMIT = 70  # para quem ainda não pôs o número do carro
ETHANOL_RANGE = (50, 100)


def ethanol_limit(cfg):
    v = cfg.get("etanol_ate") if isinstance(cfg, dict) else None
    return v if type(v) is int and ETHANOL_RANGE[0] <= v <= ETHANOL_RANGE[1] else ETHANOL_LIMIT


def fuel_to_buy(ratio, limit):
    """«etanol» ou «gasolina», pela razão entre os dois preços; None sem ela."""
    return ("etanol" if round(ratio * 100) <= limit else "gasolina") if ratio else None

"""Etanol ou gasolina: até quantos % do preço da gasolina o etanol compensa no carro da casa. Cada carro tem o seu (`etanol_ate`, de Opções › Combustíveis)."""
ETHANOL_LIMIT = 70  # para quem ainda não pôs o número do carro
ETHANOL_RANGE = (50, 100)


def ethanol_limit(cfg):
    v = cfg.get("etanol_ate") if isinstance(cfg, dict) else None
    return v if type(v) is int and ETHANOL_RANGE[0] <= v <= ETHANOL_RANGE[1] else ETHANOL_LIMIT


def ethanol_share(ethanol_price, gasoline_price):
    """Quantos % da gasolina o etanol custa, com uma casa; None sem os dois preços."""
    return round(ethanol_price / gasoline_price * 100, 1) if ethanol_price and gasoline_price else None


def share_txt(share):
    return f"{share:.1f}".replace(".", ",").removesuffix(",0") + "%"


def fuel_to_buy(share, limit):
    """«etanol» ou «gasolina», pelo que o etanol custa da gasolina, em %; None sem os dois preços."""
    return ("etanol" if share <= limit else "gasolina") if share else None

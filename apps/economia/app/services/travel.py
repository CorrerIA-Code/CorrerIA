"""Como se vai às compras: até onde dá para ir e quanto pesa. A mesma conta do web/helpers/travel.js: mudou uma, mude a outra."""
from helpers import money
from services.item_record import half_up

# {a chave: (o nome, até quantos km, a partir de quantos quilos a entrega ajuda)}
WAYS = {"pe": ("a pé", 1.5, 8), "bici": ("de bicicleta", 4, 8), "onibus": ("de ônibus", 6, 10), "carro": ("de carro", 0, 0)}
HEAVY = 3


def within(distances, way):
    """As lojas que ficam: as que dá para ir e, sem nenhuma, a mais perto. distances: {loja: km}."""
    reach = WAYS.get(way, WAYS["carro"])[1]
    if not reach or not distances:
        return set(distances)
    return {s for s, km in distances.items() if km <= reach} or {min(distances, key=distances.get)}


def reaches(km, way):
    reach = WAYS.get(way, WAYS["carro"])[1]
    return not reach or km <= reach


def kilos(base, item, count):
    """Os quilos do que se leva de um item (o litro conta como um quilo); 0 no que não diz o tamanho."""
    size, chosen = money.measurement((base or {}).get("quantidade"), (base or {}).get("unidade")), item.get("escolha") if isinstance(item, dict) else None
    if not size or size[1] not in ("kg", "L", "l"):
        return 0
    times = chosen["q"] / chosen["q_base"] if isinstance(chosen, dict) and not chosen.get("sim") and chosen.get("q") and chosen.get("q_base") else 1
    return size[0] * times * count


def weight_txt(weights, way):
    """weights: [(o nome, os quilos)]. «São uns 14 quilos. …»; vazio de carro ou com pouco peso."""
    _, _, much = WAYS.get(way, WAYS["carro"])
    total = sum(w for _, w in weights)
    if not much or total < 1:
        return ""
    big = [n for n, w in sorted(weights, key=lambda x: -x[1]) if w >= HEAVY][:3] if total >= much else []
    kilos_said = half_up(total)
    tail = f' {", ".join(big[:-1])}{" e " if len(big) > 1 else ""}{big[-1]} {"vão" if len(big) > 1 else "vai"} melhor na entrega.' if big else ""
    return f'São uns {kilos_said} {"quilo" if kilos_said == 1 else "quilos"}.{tail}'

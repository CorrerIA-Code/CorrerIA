"""Os abastecimentos que a casa anota (`abastecimentos` da config): quanto cada carro faz por litro, quanto custa o quilômetro, até quantos % da gasolina
o etanol compensa nele, e o preço pago, que vale para o posto. A tela só mostra o que sai daqui."""
from datetime import date, timedelta

from helpers import dates, money, text_economia as text
from integrations import anp
from services import ethanol

FAMILY = {"gasolina aditivada": "gasolina", "diesel s10": "diesel"}  # para o consumo, é o mesmo combustível
TANKS = 2  # quantos abastecimentos de um combustível até a conta valer
KM_L_RANGE = (2, 40)  # fora disso, os quilômetros ou os litros foram anotados errados
PAID_DAYS = 30  # o preço pago num posto que a pesquisa não tem
LITER_RANGE = (1, 50)


def clean(x):
    """O abastecimento com os campos conferidos, ou None. {id, dia, combustivel, litros, valor, km?, parcial?, posto?, rua?, carro?}"""
    if not isinstance(x, dict) or anp.product(x.get("combustivel")) not in dict(anp.CAR_FUELS) or not dates.data_ok(x.get("dia")):
        return None
    liters, paid, km = money.number(x.get("litros"), price=False) or 0, money.number(x.get("valor")) or 0, money.number(x.get("km")) or 0
    if not 0 < liters <= 1000 or not LITER_RANGE[0] <= paid / liters <= LITER_RANGE[1]:
        return None
    words = {k: " ".join(str(x.get(k) or "").split())[:80] for k in ("posto", "rua", "carro")}
    return {"id": str(x.get("id") or ""), "dia": x["dia"], "combustivel": anp.product(x["combustivel"]), "litros": liters, "valor": paid,
            **({"km": km} if 0 < km < 10 ** 7 else {}), **({"parcial": True} if x.get("parcial") is True else {}), **{k: v for k, v in words.items() if v}}


def read_refuels(cfg):
    """Do mais antigo para o mais novo."""
    return sorted((c for c in map(clean, (cfg or {}).get("abastecimentos") or []) if c), key=lambda x: (x["dia"], x.get("km") or 0))


def car_names(cfg):
    names = (" ".join(str(n).split())[:40] for n in (cfg or {}).get("carros") or [] if isinstance(n, str))
    return list({text.norm(n): n for n in names if n}.values())


def car_of(x, cfg):
    """O carro do abastecimento; sem nome, o primeiro da casa."""
    names = car_names(cfg)
    return next((n for n in names if text.norm(n) == text.norm(x.get("carro"))), x.get("carro") or (names[0] if names else ""))


def _family(x):
    return FAMILY.get(x["combustivel"], x["combustivel"])


def _burned(entries):
    """{combustível: [km, litros]} de tanque cheio a tanque cheio: o que entra no segundo é o que gastou desde o primeiro. Com dois combustíveis no mesmo
    trecho, ele não conta."""
    out, start, liters, mixed = {}, None, 0, False
    for x in entries:
        is_full = not x.get("parcial")
        if start:
            liters += x["litros"]
        if not (is_full and x.get("km")):
            mixed = mixed or bool(start and _family(x) != _family(start))
            continue
        if start and not mixed and KM_L_RANGE[0] <= (x["km"] - start["km"]) / liters <= KM_L_RANGE[1]:
            total = out.setdefault(_family(start), [0, 0])
            total[0] += x["km"] - start["km"]
            total[1] += liters
        start, liters, mixed = x, 0, False
    return out


def consumption(cfg):
    """De cada carro, do que abasteceu por último para o mais antigo: {carro, ultimo, combustiveis: {nome: {km_l, custo_km}}, limite}. limite: até quantos %
    da gasolina o etanol compensa nele, ou None."""
    by_car = {}
    for x in read_refuels(cfg):
        by_car.setdefault(car_of(x, cfg), []).append(x)
    out = []
    for car, entries in by_car.items():
        fuels = {}
        for fuel, (km, liters) in _burned(entries).items():
            own = [x for x in entries if _family(x) == fuel]
            if len(own) >= TANKS:
                fuels[fuel] = {"km_l": round(km / liters, 1), "custo_km": round(own[-1]["valor"] / own[-1]["litros"] / (km / liters), 2)}
        limit = round(fuels["etanol"]["km_l"] / fuels["gasolina"]["km_l"] * 100) if {"etanol", "gasolina"} <= set(fuels) else None
        out.append({"carro": car, "ultimo": entries[-1]["dia"], "combustiveis": fuels,
                    "limite": limit if limit and ethanol.ETHANOL_RANGE[0] <= limit <= ethanol.ETHANOL_RANGE[1] else None})
    return sorted(out, key=lambda c: c["ultimo"], reverse=True)


def measured_limit(cfg):
    """Até quantos % o etanol compensa pelos tanques do carro que abasteceu por último; None sem a conta."""
    cars = consumption(cfg)
    return cars[0]["limite"] if cars else None


def ethanol_limit(cfg):
    """O dos abastecimentos, quando há; senão, o número das Opções."""
    return measured_limit(cfg) or ethanol.ethanol_limit(cfg)


def km_per_liter(cfg, fuel):
    cars = consumption(cfg)
    return (cars[0]["combustiveis"].get(FAMILY.get(fuel, fuel)) or {}).get("km_l") if cars else None


def put_paid(summary, cfg, known=(), today=None):
    """Põe o preço pago no resumo da ANP (anp.summary), no posto dele, se é mais novo que a coleta. known: os {(posto, rua)} da pesquisa da cidade toda; o
    que ela não tem entra também, e o que ficou de fora pela distância, não."""
    today, newest = today or dates.today_br(), {}
    for x in read_refuels(cfg):
        if x.get("posto"):
            newest[(x["combustivel"], text.norm(x["posto"]), text.norm(x.get("rua")))] = x
    surveyed, known = set(summary), {tuple(map(text.norm, k)) for k in known}
    for (fuel, *place), x in newest.items():
        found = summary.get(fuel) or {"data": x["dia"], "postos": []}
        row = {"preco": round(x["valor"] / x["litros"], 3), "data": x["dia"], "pago": True}
        at = next((i for i, s in enumerate(found["postos"]) if [text.norm(s["posto"]), text.norm(s["rua"])] == place), None)
        oldest = (date.fromisoformat(found["data"]) - timedelta(days=10)).isoformat() if found["postos"] else (date.fromisoformat(today) - timedelta(days=PAID_DAYS)).isoformat()
        if at is not None and x["dia"] >= found["postos"][at]["data"]:
            stations = [{**s, **row} if i == at else s for i, s in enumerate(found["postos"])]
        elif at is None and tuple(place) not in known and x["dia"] > oldest:
            stations = [*found["postos"], {"posto": x["posto"], "bairro": "", "rua": x.get("rua") or "", "bandeira": "", "produto": fuel, **row}]
        else:
            continue
        stations.sort(key=lambda s: (s["preco"], s["posto"]))
        summary[fuel] = {"data": found["data"] if fuel in surveyed else max(s["data"] for s in stations), "media": round(sum(s["preco"] for s in stations) / len(stations), 3), "n": len(stations), "postos": stations}
    return summary


def new_refuel(cfg, entry, entry_id):
    """Anota (ou corrige, com o id de um que já está) e devolve o que ficou, ou None se não vale."""
    done = clean({**entry, "id": entry_id})
    if done:
        cfg["abastecimentos"] = [x for x in cfg.get("abastecimentos") or [] if not (isinstance(x, dict) and x.get("id") == entry_id)] + [done]
    return done

"""Com o que abastecer: a conta de um lugar só, com os postos que contam, para a tela, a IA, os Gráficos, o Relatório e o sensor."""
import re

from data import config, files as data_files
from integrations import anp
from services import ethanol, fuel, refuels
from stores import names

TANK_LITERS = 40  # o tanque da conta de ir até o posto
SUPPOSED_KM_L = 10  # de quem ainda não anotou os abastecimentos


def where_txt(state):
    """De que postos é a média: os perto de casa ou os da cidade toda."""
    return f"nos postos a até {names._km_txt(state['raio_km'])} km de casa" if state.get("raio_km") else f"nos postos de {state['cidade']}"


def is_flex(cfg):
    """A casa vê os dois combustíveis? Quem tirou um deles das Opções não quer a comparação."""
    shown = fuel.fuels_cfg(cfg)
    return "etanol" in shown and ("gasolina" in shown or "gasolina aditivada" in shown)


def answer(state, cfg):
    """{gasolina, etanol, data, onde, perto, pct, limite, abasteca} dos preços do fuel_state; None sem preço de nenhum dos dois. Com a pesquisa parada
    há semanas, abasteca fica vazio: a conta seria com o preço de outro tempo."""
    found = {p["produto"]: p for p in state.get("produtos") or [] if p["produto"] in ("gasolina", "etanol")}
    if not found:
        return None
    average = {k: (found.get(k) or {}).get("media") for k in ("gasolina", "etanol")}
    share, limit = ethanol.ethanol_share(average["etanol"], average["gasolina"]), refuels.ethanol_limit(cfg)
    return {**average, "data": min(p["data"] for p in found.values()), "onde": where_txt(state), "perto": bool(state.get("raio_km")),
            "pct": share, "limite": limit, "abasteca": ethanol.fuel_to_buy(share, limit) if is_flex(cfg) and not state.get("velho") else None}


def saved_answer(cfg=None):
    """A resposta com os preços guardados, sem buscar nada; None sem eles."""
    saved = data_files.read_json(fuel.FUEL, {}) or {}
    if not isinstance(saved, dict) or not saved.get("linhas"):
        return None
    return answer(fuel.fuel_state(), config.load_config() if cfg is None else cfg)


LITTLE_WORDS = re.compile(r"(?<=\s)(?:Da|De|Do|Das|Dos|E)(?=\s)")


def pretty(name):
    """«Posto Da Ana» → «Posto da Ana»: a pesquisa manda tudo em maiúsculas."""
    return LITTLE_WORDS.sub(lambda m: m[0].lower(), str(name or ""))


def _address(street):
    return re.sub(r" (\d+[A-Za-z]?|[Ss]/?[Nn])$", r", \1", pretty(street))


def _main_fuel(prices, pick):
    """O combustível que a casa usa: o que compensa ou, sem a comparação, o primeiro das Opções que tem preço."""
    if pick and pick["abasteca"] in prices:
        return pick["abasteca"]
    return next(iter(prices), "")


def _about(v):
    return f"R$ {round(v)}" if v >= 1 else "menos de R$ 1"


def _trip_txt(saves, spends, km_l, is_worth):
    return (f"Em {TANK_LITERS} litros, economiza {_about(saves)} e gasta {'uns ' if spends >= 1 else ''}{_about(spends)} a mais para ir e voltar, "
            f"a {names._km_txt(km_l)} km por litro." + ("" if is_worth else " Não compensa."))


def _weigh_trips(stations, fuel_name, cfg):
    """Se vale ir até cada posto, contra o mais perto de casa que tem o combustível. ida: a frase; compensa: False desce para o fim."""
    priced = [s for s in stations if s["km"] is not None and s["preco"]]
    if not priced:
        return
    near, km_l = min(priced, key=lambda s: (s["km"], s["preco"])), refuels.km_per_liter(cfg, fuel_name) or SUPPOSED_KM_L
    for s in priced:
        saves, spends = (near["preco"] - s["preco"]) * TANK_LITERS, 2 * (s["km"] - near["km"]) / km_l * s["preco"]
        s["compensa"] = s is near or saves > spends
        if s is not near and saves > 0 and s["km"] > near["km"]:
            s["ida"] = _trip_txt(saves, spends, km_l, s["compensa"])


def stations(state, cfg, pick):
    """Cada posto uma vez só, com os preços dele: {posto, rua, nome, endereco, bairro, cidade, km, data, precos, preco, ida?, compensa}. Os que valem a
    viagem vêm primeiro, do mais barato para o mais caro no combustível que a casa usa."""
    shown, prices = [f for f in fuel.fuels_cfg(cfg) if f != anp.GAS], {p["produto"]: p for p in state.get("produtos") or []}
    prices = {f: prices[f] for f in shown if f in prices}
    main, by = _main_fuel(prices, pick), {}
    for name in sorted(prices, key=lambda f: f != main):
        for x in prices[name]["postos"]:
            s = by.setdefault((x["posto"], x["rua"], x.get("cidade")), {
                "posto": x["posto"], "rua": x["rua"], "nome": pretty(x["posto"]), "endereco": _address(x["rua"]), "bairro": pretty(x["bairro"]),
                "cidade": pretty(x.get("cidade")), "km": x.get("km"), "data": "", "precos": [], "preco": None, "compensa": True})
            s["precos"].append({"produto": name, "nome": prices[name]["nome"], "preco": x["preco"], "data": x["data"], **({"pago": True} if x.get("pago") else {})})
            s["data"] = max(s["data"], "" if x.get("pago") else x["data"])
            if name == main:
                s["preco"] = x["preco"]
    found = list(by.values())
    _weigh_trips(found, main, cfg)
    return sorted(found, key=lambda s: (not s["compensa"], s["preco"] is None, s["preco"] or 0, s["km"] or 0, s["nome"]))


def screen_state(fetch=False):
    """O que a tela Combustíveis mostra: o fuel_state, com a resposta, os postos e o que os abastecimentos dizem de cada carro."""
    cfg, state = config.load_config(), fuel.fuel_state(fetch=fetch)
    pick = answer(state, cfg)
    return {**state, "resposta": pick and {**pick, "medido": refuels.measured_limit(cfg) is not None}, "postos": stations(state, cfg, pick), "carros": refuels.consumption(cfg)}

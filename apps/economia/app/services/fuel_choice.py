"""Com o que abastecer: a conta de um lugar só, com os postos que contam, para a tela, a IA, os Gráficos, o Relatório e o sensor."""
from data import config, files as data_files
from services import ethanol, fuel
from stores import names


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
    share, limit = ethanol.ethanol_share(average["etanol"], average["gasolina"]), ethanol.ethanol_limit(cfg)
    return {**average, "data": min(p["data"] for p in found.values()), "onde": where_txt(state), "perto": bool(state.get("raio_km")),
            "pct": share, "limite": limit, "abasteca": ethanol.fuel_to_buy(share, limit) if is_flex(cfg) and not state.get("velho") else None}


def saved_answer(cfg=None):
    """A resposta com os preços guardados, sem buscar nada; None sem eles."""
    saved = data_files.read_json(fuel.FUEL, {}) or {}
    if not isinstance(saved, dict) or not saved.get("linhas"):
        return None
    return answer(fuel.fuel_state(), config.load_config() if cfg is None else cfg)

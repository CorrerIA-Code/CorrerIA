"""A Tabela FIPE pela marca, pelo modelo e pelo ano, para quem não tem o código: o que a janela Escolher marca e modelo faz, para a IA."""
import re

from assistant import values_inventaria as values
from integrations import fipe, vehicle_prices
from shared.text import fold

KINDS = {"carro": "carros", "moto": "motos", "caminhao": "caminhoes"}


def _matches(itens, wanted):
    """Os que têm todas as palavras pedidas; com o nome igual, só ele."""
    words = re.findall(r"[a-z0-9.]+", fold(wanted))
    same = [x for x in itens if fold(x["nome"]) == fold(wanted).strip()]
    return same or [x for x in itens if words and all(re.search(rf"(?<![a-z0-9]){re.escape(w)}", fold(x["nome"])) for w in words)]


def by_name(a):
    """{codigo, ano, …} do veículo achado, ou o que falta dizer: {modelos} ou {modelo, anos}."""
    make, model = str(a.get("marca") or "").strip(), str(a.get("modelo") or "").strip()
    if not make or not model:
        raise values.ToolError("Mande a marca e o modelo, como Fiat e Palio 1.0.")
    makes = []
    for kind in [KINDS[a["tipo"]]] if a.get("tipo") in KINDS else KINDS.values():
        for m in _matches(vehicle_prices.choose(kind), make):
            makes.append(m["nome"])
            models = _matches(vehicle_prices.choose(kind, m["id"]), model)
            if len(models) > 1:
                return {"marca": m["nome"], "modelos": [x["nome"] for x in models], "aviso": "Há mais de um. Pergunte qual é, e mande o nome inteiro em modelo."}
            if models:
                return _with_year(kind, m, models[0], a.get("ano"))
    if not makes:
        raise values.ToolError(f"A Tabela FIPE não tem a marca {make}.")
    raise values.ToolError(f"A Tabela FIPE não tem {model} da {' nem da '.join(dict.fromkeys(makes))}. Tente só o começo do nome.")


def _with_year(kind, make, model, asked):
    years = vehicle_prices.choose(kind, make["id"], model["id"])
    year = fipe.year(asked)
    those = [x for x in years if fipe.year(x["id"].split("-")[0]) == year]
    if not those:
        return {"marca": make["nome"], "modelo": model["nome"], "anos": sorted({fipe.year(x["id"].split("-")[0]) for x in years}, reverse=True),
                "aviso": f"Esse modelo não tem o ano {year} na tabela." if year else "Falta o ano-modelo."}
    return max((vehicle_prices.choose(kind, make["id"], model["id"], x["id"]) for x in those), key=lambda x: x["valor"])

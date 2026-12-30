"""Os remédios do CronologIA."""

from helpers import text_economia as text
from integrations import inventory


def cronologia_medicines():
    """Os remédios cadastrados no CronologIA (o `remedios` do integracao.json dele): o nome e a dose."""
    j = inventory._integration_of("cronologia") or {}
    if not isinstance(j.get("remedios"), list):
        return {"itens": [], "aviso": "Atualize o CronologIA (1.106.0 ou mais novo)."}
    items, seen_items = [], set()
    for r in j["remedios"][:200]:
        name = " ".join(str(r.get("nome") or "").split())[:120] if isinstance(r, dict) else ""
        if not name or text.norm(name) in seen_items:
            continue
        seen_items.add(text.norm(name))
        items.append({"nome": name, "detalhe": " ".join(str(r.get("dose") or "").split())[:60]})
    return {"itens": items, "aviso": ""}

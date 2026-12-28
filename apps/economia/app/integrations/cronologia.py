"""Os remédios do CronologIA."""

from helpers import text_economia as text
from integrations import inventory


def remedios_cronologia():
    """Os remédios cadastrados no CronologIA (o `remedios` do integracao.json dele): o nome e a dose."""
    j = inventory._integracao_de("cronologia") or {}
    if not isinstance(j.get("remedios"), list):
        return {"itens": [], "aviso": "Atualize o CronologIA (1.106.0 ou mais novo)."}
    itens, vistos = [], set()
    for r in j["remedios"][:200]:
        nome = " ".join(str(r.get("nome") or "").split())[:120] if isinstance(r, dict) else ""
        if not nome or text.norm(nome) in vistos:
            continue
        vistos.add(text.norm(nome))
        itens.append({"nome": nome, "detalhe": " ".join(str(r.get("dose") or "").split())[:60]})
    return {"itens": itens, "aviso": ""}

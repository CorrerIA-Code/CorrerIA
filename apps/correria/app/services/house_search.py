"""Procurar na casa toda."""

from integrations import apps
from services import search_apps
import context
from services import config
from board import now

# ---------------------------------------------------------------- Procurar na casa toda, sem IA (o search_apps.py)
PROCURAR_SEG = 20


def procurar_apps():
    """Os apps ligados que respondem ao Procurar, na ordem da tela."""
    lista = {a["app"]: a for a in context.APPS.lista() if a.get("ferramentas")}
    return [lista[k] for k in search_apps.ORDEM if k in lista]


def procurar_na_casa(c, pessoa):
    """POST /api/procurar {app, texto}: o que um app tem com o texto, como a pessoa da tela o vê."""
    if not config.ler_config()["procurar_on"]:
        raise ValueError("O Procurar na casa toda está desligado. Ligue em Mais › Configurações › Opções.")
    a = next((x for x in procurar_apps() if x["app"] == c.get("app")), None)
    if not a:
        raise ValueError("Esse módulo não está ligado ao CorrerIA.")

    def usar(nome, args):
        try:
            txt = context.APPS.usar(a, nome, args, pessoa, "CorrerIA", PROCURAR_SEG, maximo=None)
        except apps.ErroFerramenta:  # essa parte do app está desligada
            return ""
        return now._ler_json(txt) or txt
    try:
        r = search_apps.procura(a["app"], c.get("texto"), usar)
    except apps.ErroApp:
        return {"app": a["app"], "itens": [], "total": 0, "erro": True}
    painel = a.get("painel") or ""
    return {"app": a["app"], "total": r["total"], "itens": [{"nome": x["nome"], "diz": x["diz"], "href": painel and painel + x["caminho"]} for x in r["itens"]]}

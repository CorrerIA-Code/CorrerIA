"""Procurar na casa toda."""

from integrations import apps
from services import search_apps
import context
from services import config
from board import now

# ---------------------------------------------------------------- Procurar na casa toda, sem IA (o search_apps.py)
SEARCH_SEC = 20


def find_in_apps():
    """Os apps ligados que respondem ao Procurar, na ordem da tela."""
    item_list = {a["app"]: a for a in context.APPS.item_list() if a.get("ferramentas")}
    return [item_list[k] for k in search_apps.ORDER if k in item_list]


def search_home(c, person):
    """POST /api/procurar {app, texto, longe?}: o que um app tem com o texto, como a pessoa da tela o vê; longe: em todos os anos."""
    if not config.load_config()["procurar_on"]:
        raise ValueError("O Procurar na casa toda está desligado. Ligue em Mais › Configurações › Opções.")
    a = next((x for x in find_in_apps() if x["app"] == c.get("app")), None)
    if not a:
        raise ValueError("Esse módulo não está ligado ao CorrerIA.")

    def use(name, args):
        try:
            txt = context.APPS.use(a, name, args, person, "CorrerIA", SEARCH_SEC, maximum=None)
        except apps.ToolError:  # essa parte do app está desligada
            return ""
        return now._read_json(txt) or txt
    try:
        r = search_apps.search(a["app"], c.get("texto"), use, far=c.get("longe") is True)
    except apps.AppError:
        return {"app": a["app"], "itens": [], "total": 0, "erro": True}
    dashboard = a.get("painel") or ""
    return {"app": a["app"], "total": r["total"], **{k: True for k in ("longe", "faltou") if r.get(k)}, "itens": [{"nome": x["nome"], "diz": x["diz"], "href": dashboard and dashboard + x["caminho"]} for x in r["itens"]]}

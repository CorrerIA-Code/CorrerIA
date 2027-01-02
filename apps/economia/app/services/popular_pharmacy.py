"""De graça na Farmácia Popular."""

from services import farmacia_popular, generics, official_tables
from data import config
from helpers import text_economia as text
from services import restock

# ---------- De graça na Farmácia Popular ----------
# O que a casa compra e o programa do Ministério da Saúde dá: a conta é do farmacia_popular.py (a lista oficial fica em Dados › Tabelas; a
# conta é aqui, sem rede e sem IA). O do pet shop fica fora: o remédio de bicho pode ter o mesmo nome e a mesma dose.


def home_free_stuff(cfg):
    """{nome normalizado: {"nome", "para", "codigo"}} dos itens da lista e da Reposição que estão na lista oficial. O código de barras do
    item decide; sem ele, o nome com a dose."""
    item_list = [i for i in cfg.get("lista") or [] if config.name_of_item(i)]
    codes = {text.norm(config.name_of_item(i)): i.get("ean") for i in [*(cfg.get("historico") or []), *item_list] if isinstance(i, dict) and i.get("ean")}
    pet = {text.norm(config.name_of_item(i)) for i in item_list if isinstance(i, dict) and i.get("setor") == "petshops"}
    out = {}
    for name in dict.fromkeys([config.name_of_item(i) for i in item_list] + [r["nome"] for r in restock.restock_items(cfg)]):
        g = None if text.norm(name) in pet else farmacia_popular.checks(name[:200], str(codes.get(text.norm(name)) or ""))
        if g:
            out[text.norm(name)] = g
    return out


def free_offers(of):
    """O mesmo das ofertas, pelo nome delas: {produto: {...}}."""
    names = {str(o.get("produto") or "")[:200] for c in (of or {}).get("categorias") or [] if isinstance(c, dict) and c.get("id") != "petshops"
             for o in c.get("ofertas") or [] if isinstance(o, dict)}
    return {n: g for n in names if (g := farmacia_popular.checks(n))}


def free_screen(cfg, of):
    """O que a página recebe: o mês da lista, a busca oficial das farmácias e o que está nela."""
    return {"lista": farmacia_popular.list_month(), "farmacias": official_tables.address("popular_pharmacy_search"), "itens": home_free_stuff(cfg), "ofertas": free_offers(of)}


def recipe_row(cfg, of, wanted):
    """[«Leve a receita: …»] dos itens com estes nomes que pedem uma: pela tabela da Anvisa ou para sair de graça no programa."""
    free = home_free_stuff(cfg)
    asks = {*generics.with_recipe(cfg, of, wanted), *(n for n in wanted if not free.get(text.norm(n), {"talvez": True}).get("talvez"))}
    return [f"Leve a receita: {', '.join(n for n in wanted if n in asks)}."] if asks else []


def free_txt(g):
    """Para a Conversa e o CorrerIA: «de graça na Farmácia Popular…»; "" fora da lista."""
    if g and g.get("talvez"):
        return f'pode ser de graça na Farmácia Popular, para {g["quem"]} (levar: {" ".join(g["levar"])} Confirmar na farmácia)'
    return (f'de graça na Farmácia Popular pela lista de {farmacia_popular.list_month()} (para {g["para"]}; levar documento com foto e CPF e a '
            "receita médica na validade" + ("" if g["codigo"] else "; achado pelo nome e pela dose, confirmar na farmácia") + ")") if g else ""

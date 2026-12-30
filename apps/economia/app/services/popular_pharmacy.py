"""De graça na Farmácia Popular."""

from services import farmacia_popular, official_tables
from data import config
from helpers import text_economia as text
from services import restock

# ---------- De graça na Farmácia Popular ----------
# O que a casa compra e o programa do Ministério da Saúde dá: a conta é do farmacia_popular.py (a lista oficial fica em Dados › Tabelas; a
# conta é aqui, sem rede e sem IA). O do pet shop fica fora: o remédio de bicho pode ter o mesmo nome e a mesma dose.


def de_graca_da_casa(cfg):
    """{nome normalizado: {"nome", "para", "codigo"}} dos itens da lista e da Reposição que estão na lista oficial. O código de barras do
    item decide; sem ele, o nome com a dose."""
    lista = [i for i in cfg.get("lista") or [] if config.nome_item(i)]
    codigos = {text.norm(config.nome_item(i)): i.get("ean") for i in [*(cfg.get("historico") or []), *lista] if isinstance(i, dict) and i.get("ean")}
    pet = {text.norm(config.nome_item(i)) for i in lista if isinstance(i, dict) and i.get("setor") == "petshops"}
    out = {}
    for nome in dict.fromkeys([config.nome_item(i) for i in lista] + [r["nome"] for r in restock.itens_reposicao(cfg)]):
        g = None if text.norm(nome) in pet else farmacia_popular.confere(nome[:200], str(codigos.get(text.norm(nome)) or ""))
        if g:
            out[text.norm(nome)] = g
    return out


def de_graca_ofertas(of):
    """O mesmo das ofertas, pelo nome delas: {produto: {...}}."""
    nomes = {str(o.get("produto") or "")[:200] for c in (of or {}).get("categorias") or [] if isinstance(c, dict) and c.get("id") != "petshops"
             for o in c.get("ofertas") or [] if isinstance(o, dict)}
    return {n: g for n in nomes if (g := farmacia_popular.confere(n))}


def de_graca_tela(cfg, of):
    """O que a página recebe: o mês da lista, a busca oficial das farmácias e o que está nela."""
    return {"lista": farmacia_popular.mes_da_lista(), "farmacias": official_tables.address("popular_pharmacy_search"), "itens": de_graca_da_casa(cfg), "ofertas": de_graca_ofertas(of)}


def de_graca_txt(g):
    """Para a Conversa e o CorrerIA: «de graça na Farmácia Popular…»; "" fora da lista."""
    return (f'de graça na Farmácia Popular pela lista de {farmacia_popular.mes_da_lista()} (para {g["para"]}; levar documento com foto e CPF e a '
            "receita médica na validade" + ("" if g["codigo"] else "; achado pelo nome e pela dose, confirmar na farmácia") + ")") if g else ""

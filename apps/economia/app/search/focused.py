"""A pergunta só sobre os itens que ficaram sem preço."""
import time

from ai import requests_economia as requests, search_prompts, usage
from flyers import store_site
from helpers import dates, money, text_economia as text
from search import results
from services import tastes
import settings
from stores import store_list

MAX_FOCADA = 8


def instrucoes_focada(cfg, itens, cats):
    on = cfg.get("online") or {}
    locais = [settings.CATEGORIAS[c]["o_que"] for c in cats if c != "online"]
    mkts = search_prompts.mkts_online(cfg) if "online" in cats else []
    entrega = "online" in cats and search_prompts.entrega_ligada(cfg)
    assin = [store_list.ASSINATURAS.get(a, a) for a in (on.get("assinaturas") or [])]
    numerados = [f"{k}) {n}" for k, n in enumerate(itens, 1)]
    odiados = tastes.odiados_da_busca(cfg)
    return f"""Preciso do preço atual ({dates.hoje_br()}) destes itens de uma lista de compras, para o CEP {cfg.get('cep')}, no Brasil: {'; '.join(numerados)}.

Use a busca na web agora e procure item por item: no site e no app das lojas, em encartes, no Google Shopping e em comparadores de preço. Use só o que encontrar: não invente preços. {requests.REGRA_SEM_BUSCA}

Onde procurar: {', '.join(locais) or 'nenhuma loja física'}{f' num raio de {cfg.get("raio_km") or 2} km do CEP' if locais else ''}{('; e online em ' + ', '.join(mkts) + ' com entrega no CEP') if mkts else ''}{'; e em mercados que entregam no CEP, mesmo fora do raio (categoria "online")' if entrega else ''}.{'' if mkts else ' ' + search_prompts.SEM_MARKETPLACE}
Assinaturas do morador: {', '.join(assin) or 'nenhuma'}.{(chr(10) + 'Não traga: ' + ', '.join(odiados) + '.') if odiados else ''}
Se o item for genérico (por exemplo "pó lava louça"), procure as marcas mais vendidas e diga em "obs" qual produto e tamanho é cada preço. Traga até 4 preços por item, de lojas diferentes.
"categoria" é {', '.join(f'"{c}"' for c in cats)}. Online, informe "frete" (0 se grátis; "carrinho" se a loja só mostra no carrinho) e "prazo_dias". {search_prompts.PAGINA_PRODUTO if mkts else search_prompts.PAGINA_DO_SITE}

Em "fonte", ponha o link da página do produto ({'o anúncio no Mercado Livre, a página na Amazon, ' if mkts else ''}o produto no site da loja), não a página inicial.

Responda somente com um objeto JSON, sem texto antes ou depois:
{{"lista": [{{"item": 1, "produto": "texto do item", "base": {{"quantidade": 1, "unidade": "kg", "rotulo": null}}, "precos": [{{"rede": "nome da loja", "categoria": "mercados", "preco": 12.9, "preco_clube": null, "frete": null, "prazo_dias": null, "obs": "Marca 1 kg", "fonte": "URL"}}]}}]}}"""


def categoria_do_preco(p, cats):
    """Em que categoria entra um preço da busca focada."""
    c = p.get("categoria")
    if c in cats:
        return c
    nome = text.norm(p.get("rede") or "")
    if c == "online" or money.frete_item(p.get("frete")) is not None or any(text.norm(m) in nome for m in [*list(store_list.MARKETPLACES.values()), "shopee", "magazine"]):
        return "online" if "online" in cats else None  # um preço online, sem Online ligado: fica fora
    pistas = {"farmacias": ("drog", "farm", "raia", "pacheco", "panvel", "pague menos"),
              "petshops": ("pet", "cobasi", "petz", "agro")}
    for cat, palavras in pistas.items():
        if cat in cats and any(w in nome for w in palavras):
            return cat
    locais = [c for c in cats if c != "online"]
    return "mercados" if "mercados" in locais else (locais[0] if locais else None)


def busca_focada(cfg, itens, cats):
    """Uma pergunta só sobre os itens que ficaram sem preço. Devolve [(categoria, parcial)]."""
    itens = itens[:MAX_FOCADA]
    cats = [c for c in cats if c != "online" or search_prompts.online_pela_ia(cfg)]  # Sem loja online para a IA, só as do bairro
    if not itens or not cats:
        return []
    try:
        r = requests.chamar_ai_task(usage.tarefa_ia("itens"), instrucoes_focada(cfg, itens, cats))
    except settings.ErroCota:
        settings.log("cota da IA na busca dos itens sem preço: esperando 60 s")
        time.sleep(settings.ESPERA_COTA)
        r = requests.chamar_ai_task(usage.tarefa_ia("itens"), instrucoes_focada(cfg, itens, cats))
    if not isinstance(r, dict):
        raise settings.ErroBusca("A IA respondeu fora do formato esperado.")
    if r.get("erro") == "sem_busca":
        raise settings.ErroBusca(requests.sem_busca())
    por_cat = {}
    for it in r.get("lista") or []:
        if not isinstance(it, dict):
            continue
        for campo in ("precos", "tamanhos"):
            for p in it.get(campo) or []:
                if not isinstance(p, dict):
                    continue
                c = categoria_do_preco(p, cats)
                if not c:
                    continue
                alvo = por_cat.setdefault(c, {})
                k = it.get("item") or it.get("produto")
                ent = alvo.setdefault(str(k), dict(it, precos=[], tamanhos=[]))
                ent[campo].append(p)
    cfg_itens = dict(cfg, lista=[{"produto": n} for n in itens])
    out = []
    for c, ents in por_cat.items():
        cat, parcial = results.normalizar(c, {"lojas": [], "cupons": [], "ofertas": [], "lista": list(ents.values())}, cfg_itens)
        out.append((cat, parcial))
    achados = {p for _, parcial in out for p in parcial}
    settings.log(f"itens sem preço: {len(achados)} de {len(itens)} encontrados")
    return out


def juntar_focada(novas, parciais, resultado):
    for cat, parcial in resultado:
        cat.pop("_buscados", None)
        cat.pop("_redes_buscadas", None)
        alvo = next((c for c in novas if c.get("id") == cat["id"]), None)
        if alvo is None:
            novas.append(cat)
        else:
            store_site.juntar_categoria(alvo, cat)
        parciais.append(parcial)

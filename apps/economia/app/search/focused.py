"""A pergunta só sobre os itens que ficaram sem preço."""
import time

from ai import requests_economia as requests, search_prompts, usage
from flyers import store_site
from helpers import dates, money, text_economia as text
from search import results
from services import tastes
import settings
from stores import store_list

MAX_FOCUSED = 8


def focused_instructions(cfg, items, cats):
    on = cfg.get("online") or {}
    local_list = [settings.CATEGORIES[c]["o_que"] for c in cats if c != "online"]
    mkts = search_prompts.online_mkts(cfg) if "online" in cats else []
    delivery = "online" in cats and search_prompts.delivery_enabled(cfg)
    subscr = [store_list.SUBSCRIPTIONS.get(a, a) for a in (on.get("assinaturas") or [])]
    numbered = [f"{k}) {n}" for k, n in enumerate(items, 1)]
    disliked = tastes.search_disliked(cfg)
    return f"""Preciso do preço atual ({dates.today_br()}) destes itens de uma lista de compras, para o CEP {cfg.get('cep')}, no Brasil: {'; '.join(numbered)}.

Use a busca na web agora e procure item por item: no site e no app das lojas, em encartes, no Google Shopping e em comparadores de preço. Use só o que encontrar: não invente preços. {requests.NO_SEARCH_RULE}

Onde procurar: {', '.join(local_list) or 'nenhuma loja física'}{f' num raio de {cfg.get("raio_km") or 2} km do CEP' if local_list else ''}{('; e online em ' + ', '.join(mkts) + ' com entrega no CEP') if mkts else ''}{'; e em mercados que entregam no CEP, mesmo fora do raio (categoria "online")' if delivery else ''}.{'' if mkts else ' ' + search_prompts.NO_MARKETPLACE}
Assinaturas do morador: {', '.join(subscr) or 'nenhuma'}.{(chr(10) + 'Não traga: ' + ', '.join(disliked) + '.') if disliked else ''}
Se o item for genérico (por exemplo "pó lava louça"), procure as marcas mais vendidas e diga em "obs" qual produto e tamanho é cada preço. Traga até 4 preços por item, de lojas diferentes.
"categoria" é {', '.join(f'"{c}"' for c in cats)}. Online, informe "frete" (0 se grátis; "carrinho" se a loja só mostra no carrinho) e "prazo_dias". {search_prompts.PRODUCT_PAGE if mkts else search_prompts.SITE_PAGE}

Em "fonte", ponha o link da página do produto ({'o anúncio no Mercado Livre, a página na Amazon, ' if mkts else ''}o produto no site da loja), não a página inicial.

Responda somente com um objeto JSON, sem texto antes ou depois:
{{"lista": [{{"item": 1, "produto": "texto do item", "base": {{"quantidade": 1, "unidade": "kg", "rotulo": null}}, "precos": [{{"rede": "nome da loja", "categoria": "mercados", "preco": 12.9, "preco_clube": null, "frete": null, "prazo_dias": null, "obs": "Marca 1 kg", "fonte": "URL"}}]}}]}}"""


def price_category(p, cats):
    """Em que categoria entra um preço da busca focada."""
    c = p.get("categoria")
    if c in cats:
        return c
    name = text.norm(p.get("rede") or "")
    if c == "online" or money.item_shipping(p.get("frete")) is not None or any(text.norm(m) in name for m in [*list(store_list.MARKETPLACES.values()), "shopee", "magazine"]):
        return "online" if "online" in cats else None  # um preço online, sem Online ligado: fica fora
    kind = store_list.chain_kind(p.get("rede"))
    if kind in cats:
        return kind
    for cat, words in {"farmacias": ("drog", "farm"), "petshops": ("pet", "agro")}.items():
        if cat in cats and any(w in name for w in words):
            return cat
    local_list = [c for c in cats if c != "online"]
    return "mercados" if "mercados" in local_list else (local_list[0] if local_list else None)


def _ai_cats(cfg, cats):
    """Os tipos de loja em que a IA procura: sem loja online para ela, só os do bairro."""
    return [c for c in cats if c != "online" or search_prompts.online_via_ai(cfg)]


def left_out_notice(cfg, items, cats):
    """[a frase dos itens sem preço que não couberam na pergunta à IA], ou nada."""
    left = len(items) - MAX_FOCUSED
    if left <= 0 or not _ai_cats(cfg, cats):
        return []
    return [f"A IA procurou {MAX_FOCUSED} dos itens sem preço, e {left} {'vai' if left == 1 else 'vão'} na próxima busca. Para procurar um deles já, toque em Buscar preço, no item."]


def focused_search(cfg, items, cats):
    """Uma pergunta só sobre os itens que ficaram sem preço. Devolve [(categoria, parcial)]."""
    items, cats = items[:MAX_FOCUSED], _ai_cats(cfg, cats)
    if not items or not cats:
        return []
    try:
        r = requests.call_ai_task(usage.task_ai("itens"), focused_instructions(cfg, items, cats))
    except settings.QuotaError:
        settings.log("cota da IA na busca dos itens sem preço: esperando 60 s")
        time.sleep(settings.QUOTA_WAIT)
        r = requests.call_ai_task(usage.task_ai("itens"), focused_instructions(cfg, items, cats))
    if not isinstance(r, dict):
        raise settings.SearchError("Não deu para ler a resposta da IA. Tente de novo.")
    if r.get("erro") == "sem_busca":
        raise settings.SearchError(requests.without_search())
    by_cat = {}
    for it in r.get("lista") or []:
        if not isinstance(it, dict):
            continue
        for field in ("precos", "tamanhos"):
            for p in it.get(field) or []:
                if not isinstance(p, dict):
                    continue
                c = price_category(p, cats)
                if not c:
                    continue
                target = by_cat.setdefault(c, {})
                k = it.get("item") or it.get("produto")
                ent = target.setdefault(str(k), dict(it, precos=[], tamanhos=[]))
                ent[field].append(p)
    cfg_items = dict(cfg, lista=[{"produto": n} for n in items])
    out = []
    for c, ents in by_cat.items():
        cat, partial = results.normalize(c, {"lojas": [], "cupons": [], "ofertas": [], "lista": list(ents.values())}, cfg_items)
        out.append((cat, partial))
    findings = {p for _, partial in out for p in partial}
    settings.log(f"itens sem preço: {len(findings)} de {len(items)} encontrados")
    return out


def merge_focused(new_list, partials, result):
    for cat, partial in result:
        cat.pop("_buscados", None)
        cat.pop("_redes_buscadas", None)
        target = next((c for c in new_list if c.get("id") == cat["id"]), None)
        if target is None:
            new_list.append(cat)
        else:
            store_site.merge_category(target, cat)
        partials.append(partial)

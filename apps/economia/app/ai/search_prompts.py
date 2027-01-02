"""O que se pede à IA para procurar preços."""

from ai import requests_economia as requests
from data import config, files as data_files
from helpers import dates, text_economia as text
from integrations import aliexpress, postal_code, serpapi, shopee
from services import food_rules, tastes
import settings
from stores import find, names, region, store_list


def describe_home(cfg):
    p = cfg.get("perfil") or {}
    pets = p.get("pets") or {}
    if isinstance(pets, list):
        pets = {k: 1 for k in pets}
    parts = [f"{int(p.get('adultos') or 1)} adulto(s)"]
    kids = int(p.get("criancas") or 0) + int(p.get("bebes") or 0)
    parts.append(f"{int(p.get('criancas') or 0)} criança(s) e {int(p.get('bebes') or 0)} bebê(s)" if kids else "sem crianças")
    critters = [f"{int(n)} {k}" for k, n in pets.items() if int(n or 0) > 0]
    parts.append("pets: " + ", ".join(critters) if critters else "sem pets")
    exclude = []
    if not kids:
        exclude.append("produtos de bebê e infantis")
    if not critters:
        exclude.append("produtos para animais")
    exclude += [f"etiqueta {t}" for t in (p.get("nunca") or [])]
    exclude += tastes.search_disliked(cfg)  # As marcas e os produtos odiados (o InventarIA)
    restr = [food_rules.spoken(k) for k in food_rules.whole_house(cfg)]
    return "; ".join(parts), exclude, restr, p.get("interesses") or []


SIZES_TXT = ("Para cada item da lista: \"base\" é o tamanho do item (se a lista indicar \"base\", use essa; se o item não diz "
                "o tamanho, use o mais vendido, por exemplo 1 L) e \"precos\" traz só embalagens desse tamanho. Em \"tamanhos\", traga as outras embalagens "
                "do mesmo produto que achar (maiores, menores, kits, fardos e leve X pague Y), cada uma com a quantidade total "
                "e o preço total do pacote, sem dividir. Unidades: L, ml, kg, g, un ou m; com \"un\", diga em \"rotulo\" o que "
                "é contado, no singular (rolo, cápsula, fralda). Em \"lista\", \"item\" é o número do item na lista de compras. "
                "Se o item for genérico (por exemplo \"pó lava louça\"), use o produto mais vendido desse tipo e diga qual em \"obs\". "
                "Em \"ofertas\", informe \"tamanho\" quando souber. Em limpeza, higiene, pet, bebidas e mercearia, procure também "
                "as embalagens grandes (galão de 5 L, fardo, caixa, kit, refil) e ponha em \"tamanhos\" com a quantidade total.")


def fmt_base(b):
    q, u = float(b.get("quantidade") or 0), b.get("unidade")
    if u == "L" and q < 1:
        return f"{q * 1000:g} ml"
    if u == "kg" and q < 1:
        return f"{q * 1000:g} g"
    if u == "un":
        return f"{q:g} {b.get('rotulo') or 'un'}"
    return f"{q:g} {u}"


def items_prompt(cfg):
    of = data_files.read_json(settings.OFFERS, {}) or {}
    bases = {text.norm(i.get("produto") or ""): i["base"] for i in of.get("lista") or []
             if isinstance(i, dict) and isinstance(i.get("base"), dict) and i["base"].get("quantidade")}
    out = []
    for i in cfg.get("lista") or []:
        n = config.name_of_item(i)
        if n:
            b = bases.get(text.norm(n))
            out.append(f"{len(out) + 1}) " + (f"{n} (base: {fmt_base(b)})" if b else n))
    return out


APPS_TXT = ("No iFood e no Rappi, procure mercados, farmácias e pet shops que entregam neste CEP, inclusive lojas do bairro, "
            "e use \"rede\": \"iFood · nome da loja\" (ou \"Rappi · nome da loja\"). Nesses apps, \"frete\" é a taxa de entrega "
            "e \"prazo_dias\" é 0 para entrega no mesmo dia. Com Clube iFood, use frete 0 nas lojas participantes do Clube e diga "
            "o pedido mínimo do benefício em \"obs\". O preço no app pode ser diferente do preço no balcão: use o do app.")


def delivery_enabled(cfg):
    return (cfg.get("online") or {}).get("mercados_entrega") is not False


def marked_mkts(cfg):
    """As lojas marcadas em Mais › Lojas › Online: o Mercado Livre e a Amazon antes da primeira escolha. Com todas desmarcadas (a lista vazia),
    nenhuma; até aqui, a lista vazia valia as duas, e a busca seguia nelas."""
    m = ((cfg or {}).get("online") or {}).get("marketplaces")
    return list(m) if isinstance(m, list) else ["mercadolivre", "amazon"]


def online_mkts(cfg):
    """Marketplaces que a IA procura (Shopee, AliExpress, Amazon e Mercado Livre saem quando vêm pela API)."""
    ids = marked_mkts(cfg)
    if shopee.shopee_enabled(cfg):
        ids = [m for m in ids if m != "shopee"]
    if aliexpress.aliexpress_ready():
        ids = [m for m in ids if m != "aliexpress"]
    if serpapi.serpapi_amazon_enabled(cfg):
        ids = [m for m in ids if m != "amazon"]
    if serpapi.serpapi_ml_enabled(cfg):
        ids = [m for m in ids if m != "mercadolivre"]
    return [store_list.MARKETPLACES.get(m, m) for m in ids]


def online_via_ai(cfg):
    """Se a IA tem onde procurar no Online: uma loja marcada que não vem pela API ou os mercados que entregam."""
    return bool(online_mkts(cfg)) or delivery_enabled(cfg)


NO_ONLINE_STORE = "Nenhuma loja online está marcada. Marque as que quiser em Mais › Lojas › Online."


def no_place_to_fetch(cfg):
    """Só o Online ligado e nada nele: nenhuma loja marcada nem posta à mão, e os mercados que entregam desligados."""
    return (cfg.get("categorias") or list(settings.CATEGORIES)) == ["online"] and not marked_mkts(cfg) and not delivery_enabled(cfg) \
        and not any(isinstance(a, dict) and a.get("categoria") == "online" for a in (cfg.get("lojas") or {}).get("adicionar") or [])


def nearby_stores(cfg):
    """Lojas físicas do raio que a última busca achou, para a parte online não repetir."""
    of = data_files.read_json(settings.OFFERS, {}) or {}
    try:
        radius = float(cfg.get("raio_km") or 2)
    except (TypeError, ValueError):
        radius = 2.0
    out = []
    for c in of.get("categorias") or []:
        if not isinstance(c, dict) or c.get("id") == "online":
            continue
        name_list = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        for l in c.get("lojas") or []:
            d = l.get("distancia_km") if isinstance(l, dict) else None
            if isinstance(d, (int, float)) and d <= radius and name_list.get(l.get("rede")):
                out.append(name_list[l["rede"]])
    return sorted(set(out))[:20]


def nearby_stores_cat(cfg):
    """{nome normalizado: categoria} de todas as lojas físicas do raio, com distância (sem o limite de 20 do texto para a IA)."""
    of = data_files.read_json(settings.OFFERS, {}) or {}
    try:
        radius = float(cfg.get("raio_km") or 2)
    except (TypeError, ValueError):
        radius = 2.0
    out = {}
    for c in of.get("categorias") or []:
        if not isinstance(c, dict) or c.get("id") in (None, "online"):
            continue
        name_list = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        for l in c.get("lojas") or []:
            d = l.get("distancia_km") if isinstance(l, dict) else None
            if isinstance(d, (int, float)) and d <= radius and name_list.get(l.get("rede")):
                out.setdefault(text.norm(name_list[l["rede"]]), c["id"])
    return out  # loja sem localização (cadastrada à mão e não achada no mapa) conta como online


def store_category(name, near):
    """Loja que está entre as do bairro fica na categoria dela (mesmo que antes tenha sido vista só como "mercado que
    entrega"); a que não está é online, porque entrega."""
    k = text.norm(name)
    return near.get(k) or next((c for n, c in near.items() if names.same_store(n, name)), None) or "online"


def delivery_txt(cfg):
    if not delivery_enabled(cfg):
        return ""
    kinds = [settings.CATEGORIES[c]["o_que"].split(",")[0] for c in (cfg.get("categorias") or list(settings.CATEGORIES)) if c in settings.CATEGORIES and c != "online"]
    near = nearby_stores(cfg)
    km = region.delivery_km(cfg)
    yes = [m["nome"] for m in region.stored_region(cfg) if (m.get("entrega") or {}).get("atende") or region.delivery_confirmed(cfg, m["nome"])]
    return (f"Mercados que entregam: procure também {', '.join(kinds) or 'supermercados'} da cidade e da região, inclusive fora do raio de "
            f"{cfg.get('raio_km') or 2} km" + (f" (até {km} km do CEP)" if km else "") + ", que vendem pelo site ou app próprio com entrega neste CEP (redes regionais com loja online). "
            + (f"Estes entregam neste CEP: procure o preço dos itens da lista neles: {', '.join(yes)}. " if yes else "")
            + 
            "Em \"rede\", só o nome da loja, sem \"online\" ou \"delivery\". \"frete\" é a taxa de entrega para este CEP; se o site só mostra "
            "a taxa no carrinho, use \"frete\": \"carrinho\" e escreva em \"obs\" a regra que achar (por exemplo \"frete grátis acima de R$ 550\"). "
            "\"prazo_dias\" é 0 para entrega no mesmo dia."
            + (f" Não precisa trazer estas lojas, que ficam perto e já são buscadas: {', '.join(near)}." if near else ""))


def already_have_txt(cfg, cat_id):
    already = (cfg.get("_ja_tenho") or {}).get(cat_id) or []
    return (f"Os preços da lista destas lojas já vieram direto do site delas: {', '.join(already)}. "
            "Não traga preços da lista dessas lojas; procure as outras.") if already else ""


PRODUCT_PAGE = ("Na Amazon, no Mercado Livre e nos outros marketplaces, use o preço da página do produto (o do botão de comprar), "
                  "não o do Google Shopping, que costuma estar desatualizado.")
# Sem marketplace para a IA (todos desmarcados ou pela API), o pedido não cita nenhum como exemplo e diz para não procurar
SITE_PAGE = "Use o preço da página do produto (o do botão de comprar), não o do Google Shopping, que costuma estar desatualizado."
NO_MARKETPLACE = "Não procure no Mercado Livre, na Amazon, na Shopee nem em outro marketplace."


def online_instructions(cfg):
    home, exclude, restr, interests = describe_home(cfg)
    on = cfg.get("online") or {}
    mkts = online_mkts(cfg)
    subscr = [store_list.SUBSCRIPTIONS.get(a, a) for a in (on.get("assinaturas") or [])]
    item_list = items_prompt(cfg)
    ex = ("Mercado Livre", "Amazon") if mkts else ("nome da loja", "nome da loja")
    return f"""Encontre preços válidos hoje ({dates.today_br()}) {('em ' + ', '.join(mkts)) if mkts else 'em mercados da cidade e da região com loja online própria,'} para entrega no CEP {cfg.get('cep')}, no Brasil.

Use a busca na web agora. Use só o que encontrar nas páginas: não invente produtos, preços, fretes nem prazos. {requests.NO_SEARCH_RULE}

Assinaturas do morador: {', '.join(subscr) or 'nenhuma'}. Quando a assinatura der frete grátis no item, use frete 0.
{APPS_TXT if any(m in marked_mkts(cfg) for m in ("ifood", "rappi")) else ""}
{delivery_txt(cfg)}{"" if mkts else chr(10) + NO_MARKETPLACE}
{already_have_txt(cfg, "online")}
Casa: {home}.
Não traga: {', '.join(exclude) or 'nada a excluir'}.
O que ninguém da casa come: {', '.join(restr) or 'nada a evitar'}. Interesses, que devem vir primeiro: {', '.join(interests) or 'nenhum'}.
Lista de compras: {'; '.join(item_list) or 'vazia'}.
{SIZES_TXT} Em "tamanhos", informe também o frete e o prazo de cada opção.

Regras: em "fonte", use o link da página do produto. {PRODUCT_PAGE if mkts else SITE_PAGE} Só lojas oficiais ou vendedores bem avaliados. Marque "importado": true quando o envio for internacional. Não inclua remédios que exigem receita. Informe frete e prazo de entrega para este CEP. Só lojas que entregam neste CEP: supermercado de outra cidade ou de outro estado fica de fora. Em "rede", só o nome da loja; o vendedor vai em "vendedor". Em kits, informe "unidades". Até 15 ofertas, priorizando os itens da lista e os interesses.

Responda somente com um objeto JSON, sem texto antes ou depois, neste formato:
{{
  "cupons": [{{"rede": "{ex[0]}", "codigo": "CODIGO", "valor": 20, "beneficio": "R$ 20 de desconto", "condicao": "Acima de R$ 200", "valido_ate": "AAAA-MM-DD ou null", "oficial": true, "fonte": "URL"}}],
  "ofertas": [{{"rede": "{ex[1]}", "produto": "Nome · tamanho", "preco_normal": 10.0, "preco_oferta": 8.0, "frete": 0, "prazo_dias": 2, "vendedor": "nome do vendedor", "oficial": true, "importado": false, "unidades": 1, "tamanho": {{"quantidade": 1, "unidade": "L"}}, "tipo": "promo", "tags": ["alimentos"], "fonte": "URL"}}],
  "lista": [{{"item": 1, "produto": "texto exato do item da lista", "base": {{"quantidade": 1, "unidade": "L", "rotulo": null}}, "precos": [{{"rede": "{ex[1]}", "preco": 9.9, "frete": 0, "prazo_dias": 2, "fonte": "URL"}}], "tamanhos": [{{"rede": "{ex[0]}", "embalagem": "Kit 6 × 1 L", "quantidade": 6, "unidade": "L", "preco": 49.9, "frete": 0, "prazo_dias": 3, "fonte": "URL"}}]}}]
}}

Etiquetas permitidas em "tags": {', '.join(sorted(settings.TAGS))}."""


def instructions_for(cat_id, cfg):
    if cat_id == "online":
        return online_instructions(cfg)
    cat = settings.CATEGORIES[cat_id]
    home, exclude, restr, interests = describe_home(cfg)
    stores = cfg.get("lojas") or {}
    item_list = items_prompt(cfg)
    added = [a.get("nome") + (f" ({text.clipped_text(a['endereco'], 160)})" if text.clipped_text(a.get("endereco"), 160) else "")  # O endereço pelo CEP
                   + (f" (site: {a['site']})" if text.url_ok(a.get("site")) else "")
                   for a in (stores.get("adicionar") or []) if isinstance(a, dict) and a.get("categoria") == cat_id and a.get("nome")]
    extra = ""
    if cat_id == "farmacias":
        extra = ' Em remédios, inclua "receita": "tarja" (venda sob prescrição) ou "mip" (sem receita).'
    if cat_id == "petshops":
        extra = ' Em produtos para animais, use as etiquetas "pet" e "gato" ou "cachorro".'
    partners = set(cfg.get("clubes") or [])
    if partners:  # clube marcado em Mais › Lojas: a IA procura o preço de membro dessas lojas
        of = data_files.read_json(settings.OFFERS, {}) or {}
        names_c = [r.get("nome") for c in of.get("categorias") or [] if isinstance(c, dict) and c.get("id") == cat_id
                   for r in c.get("redes") or [] if isinstance(r, dict) and r.get("id") in partners and r.get("nome")]
        if names_c:
            extra += f' O morador é do clube de {", ".join(names_c[:8])}: traga o "preco_clube" dessas lojas sempre que a loja mostrar.'
    return f"""Encontre ofertas e cupons válidos hoje ({dates.today_br()}) de {cat['o_que']} perto do CEP {cfg.get('cep')}{postal_code._home_cep(cfg)}, num raio de {cfg.get('raio_km') or 2} km, no Brasil.

Use a busca na web agora. Use só o que encontrar nas páginas: não invente lojas, preços nem cupons. {requests.NO_SEARCH_RULE}

Casa: {home}.
Não traga: {', '.join(exclude) or 'nada a excluir'}.
O que ninguém da casa come: {', '.join(restr) or 'nada a evitar'}. Interesses, que devem vir primeiro: {', '.join(interests) or 'nenhum'}.
Lista de compras (procure o preço atual de cada item nestas lojas): {'; '.join(item_list) or 'vazia'}.
{SIZES_TXT}
Lojas para ignorar: {', '.join(stores.get('ignorar') or []) or 'nenhuma'}. Lojas para incluir mesmo mais longe: {', '.join(stores.get('manter') or []) or 'nenhuma'}. Lojas indicadas pelo morador: {', '.join(added) or 'nenhuma'}.
{already_have_txt(cfg, cat_id)}
{find.map_txt(cfg, cat_id)}

Responda somente com um objeto JSON, sem texto antes ou depois, neste formato:
{{
  "lojas": [{{"rede": "nome da rede ou da loja", "endereco": "rua e número", "distancia_km": 1.2, "site": "URL da página de ofertas ou do site da loja, ou null", "horario": "Aberta até 22h", "fontes": ["Site", "App", "Encarte", "Clube", "Instagram", "WhatsApp", "Tiendeo"]}}],
  "cupons": [{{"rede": "...", "codigo": "CODIGO", "valor": 20, "beneficio": "R$ 20 de desconto", "condicao": "Pedidos acima de R$ 200", "valido_ate": "AAAA-MM-DD ou null", "oficial": true, "fonte": "URL"}}],
  "ofertas": [{{"rede": "...", "produto": "Nome · tamanho", "preco_normal": 10.0, "preco_oferta": 8.0, "tipo": "promo", "unidade": null, "tamanho": {{"quantidade": 500, "unidade": "g"}}, "condicao": null, "tags": ["alimentos"], "fonte": "URL"}}],
  "lista": [{{"item": 1, "produto": "texto exato do item da lista", "base": {{"quantidade": 1, "unidade": "L", "rotulo": null}}, "precos": [{{"rede": "...", "preco": 9.9, "preco_clube": 8.9, "fonte": "URL"}}], "tamanhos": [{{"rede": "...", "embalagem": "Galão 5 L", "quantidade": 5, "unidade": "L", "preco": 39.9, "fonte": "URL"}}]}}]
}}

Regras: em "lojas", inclua também mercadinhos e lojas independentes do raio, mesmo sem preços encontrados, com o site ou a página de ofertas quando houver. Cada loja com o endereço e a distância de verdade; a que você não localizar no raio fica de fora. Em "fonte" das ofertas e dos preços, o link da página do produto na loja; só sem ela, a página onde viu o preço. Até 15 ofertas, priorizando os interesses e os maiores descontos. Nos preços da lista, "preco" é o preço para todo mundo; se a loja tiver preço de clube (cadastro por CPF ou app), informe também "preco_clube", senão null. "tipo" é "promo", "clube" (preço para membros) ou "atacado" (preço por quantidade). "oficial" é true só se o cupom estiver no site ou app da própria loja. Etiquetas permitidas em "tags": {', '.join(sorted(settings.TAGS))}.{extra}"""

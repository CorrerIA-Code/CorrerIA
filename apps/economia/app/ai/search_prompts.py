"""O que se pede à IA para procurar preços."""

from ai import requests_economia as requests
from data import config, files as data_files
from helpers import dates, text_economia as text
from integrations import aliexpress, postal_code, serpapi, shopee
from services import tastes
import settings
from stores import find, names, region, store_list


def descreve_casa(cfg):
    p = cfg.get("perfil") or {}
    pets = p.get("pets") or {}
    if isinstance(pets, list):
        pets = {k: 1 for k in pets}
    partes = [f"{int(p.get('adultos') or 1)} adulto(s)"]
    kids = int(p.get("criancas") or 0) + int(p.get("bebes") or 0)
    partes.append(f"{int(p.get('criancas') or 0)} criança(s) e {int(p.get('bebes') or 0)} bebê(s)" if kids else "sem crianças")
    bichos = [f"{int(n)} {k}" for k, n in pets.items() if int(n or 0) > 0]
    partes.append("pets: " + ", ".join(bichos) if bichos else "sem pets")
    excluir = []
    if not kids:
        excluir.append("produtos de bebê e infantis")
    if not bichos:
        excluir.append("produtos para animais")
    excluir += [f"etiqueta {t}" for t in (p.get("nunca") or [])]
    excluir += tastes.odiados_da_busca(cfg)  # As marcas e os produtos odiados (o InventarIA)
    restr = p.get("restricoes") or []
    return "; ".join(partes), excluir, restr, p.get("interesses") or []


TAMANHOS_TXT = ("Para cada item da lista: \"base\" é o tamanho do item (se a lista indicar \"base\", use essa; se o item não diz "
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


def itens_prompt(cfg):
    of = data_files.ler_json(settings.OFERTAS, {}) or {}
    bases = {text.norm(i.get("produto") or ""): i["base"] for i in of.get("lista") or []
             if isinstance(i, dict) and isinstance(i.get("base"), dict) and i["base"].get("quantidade")}
    out = []
    for i in cfg.get("lista") or []:
        n = config.nome_item(i)
        if n:
            b = bases.get(text.norm(n))
            out.append(f"{len(out) + 1}) " + (f"{n} (base: {fmt_base(b)})" if b else n))
    return out


APPS_TXT = ("No iFood e no Rappi, procure mercados, farmácias e pet shops que entregam neste CEP, inclusive lojas do bairro, "
            "e use \"rede\": \"iFood · nome da loja\" (ou \"Rappi · nome da loja\"). Nesses apps, \"frete\" é a taxa de entrega "
            "e \"prazo_dias\" é 0 para entrega no mesmo dia. Com Clube iFood, use frete 0 nas lojas participantes do Clube e diga "
            "o pedido mínimo do benefício em \"obs\". O preço no app pode ser diferente do preço no balcão: use o do app.")


def entrega_ligada(cfg):
    return (cfg.get("online") or {}).get("mercados_entrega") is not False


def mkts_marcados(cfg):
    """As lojas marcadas em Mais › Lojas › Online: o Mercado Livre e a Amazon antes da primeira escolha. Com todas desmarcadas (a lista vazia),
    nenhuma; até aqui, a lista vazia valia as duas, e a busca seguia nelas."""
    m = ((cfg or {}).get("online") or {}).get("marketplaces")
    return list(m) if isinstance(m, list) else ["mercadolivre", "amazon"]


def mkts_online(cfg):
    """Marketplaces que a IA procura (Shopee, AliExpress, Amazon e Mercado Livre saem quando vêm pela API)."""
    ids = mkts_marcados(cfg)
    if shopee.shopee_ligada(cfg):
        ids = [m for m in ids if m != "shopee"]
    if aliexpress.aliexpress_pronta():
        ids = [m for m in ids if m != "aliexpress"]
    if serpapi.serpapi_amazon_ligada(cfg):
        ids = [m for m in ids if m != "amazon"]
    if serpapi.serpapi_ml_ligado(cfg):
        ids = [m for m in ids if m != "mercadolivre"]
    return [store_list.MARKETPLACES.get(m, m) for m in ids]


def online_pela_ia(cfg):
    """Se a IA tem onde procurar no Online: uma loja marcada que não vem pela API ou os mercados que entregam."""
    return bool(mkts_online(cfg)) or entrega_ligada(cfg)


SEM_LOJA_ONLINE = "Nenhuma loja online está marcada. Marque as que quiser em Mais › Lojas › Online."


def sem_onde_buscar(cfg):
    """Só o Online ligado e nada nele: nenhuma loja marcada nem posta à mão, e os mercados que entregam desligados."""
    return (cfg.get("categorias") or list(settings.CATEGORIAS)) == ["online"] and not mkts_marcados(cfg) and not entrega_ligada(cfg) \
        and not any(isinstance(a, dict) and a.get("categoria") == "online" for a in (cfg.get("lojas") or {}).get("adicionar") or [])


def lojas_perto(cfg):
    """Lojas físicas do raio que a última busca achou, para a parte online não repetir."""
    of = data_files.ler_json(settings.OFERTAS, {}) or {}
    try:
        raio = float(cfg.get("raio_km") or 2)
    except (TypeError, ValueError):
        raio = 2.0
    out = []
    for c in of.get("categorias") or []:
        if not isinstance(c, dict) or c.get("id") == "online":
            continue
        nomes = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        for l in c.get("lojas") or []:
            d = l.get("distancia_km") if isinstance(l, dict) else None
            if isinstance(d, (int, float)) and d <= raio and nomes.get(l.get("rede")):
                out.append(nomes[l["rede"]])
    return sorted(set(out))[:20]


def lojas_perto_cat(cfg):
    """{nome normalizado: categoria} de todas as lojas físicas do raio, com distância (sem o limite de 20 do texto para a IA)."""
    of = data_files.ler_json(settings.OFERTAS, {}) or {}
    try:
        raio = float(cfg.get("raio_km") or 2)
    except (TypeError, ValueError):
        raio = 2.0
    out = {}
    for c in of.get("categorias") or []:
        if not isinstance(c, dict) or c.get("id") in (None, "online"):
            continue
        nomes = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        for l in c.get("lojas") or []:
            d = l.get("distancia_km") if isinstance(l, dict) else None
            if isinstance(d, (int, float)) and d <= raio and nomes.get(l.get("rede")):
                out.setdefault(text.norm(nomes[l["rede"]]), c["id"])
    return out  # loja sem localização (cadastrada à mão e não achada no mapa) conta como online


def categoria_da_loja(nome, perto):
    """Loja que está entre as do bairro fica na categoria dela (mesmo que antes tenha sido vista só como "mercado que
    entrega"); a que não está é online, porque entrega."""
    k = text.norm(nome)
    return perto.get(k) or next((c for n, c in perto.items() if names.mesma_loja(n, nome)), None) or "online"


def entrega_txt(cfg):
    if not entrega_ligada(cfg):
        return ""
    tipos = [settings.CATEGORIAS[c]["o_que"].split(",")[0] for c in (cfg.get("categorias") or list(settings.CATEGORIAS)) if c in settings.CATEGORIAS and c != "online"]
    perto = lojas_perto(cfg)
    km = region.entrega_km(cfg)
    sim = [m["nome"] for m in region.regiao_guardada(cfg) if (m.get("entrega") or {}).get("atende") or region.entrega_confirmada(cfg, m["nome"])]
    return (f"Mercados que entregam: procure também {', '.join(tipos) or 'supermercados'} da cidade e da região, inclusive fora do raio de "
            f"{cfg.get('raio_km') or 2} km" + (f" (até {km} km do CEP)" if km else "") + ", que vendem pelo site ou app próprio com entrega neste CEP (redes regionais com loja online). "
            + (f"Estes entregam neste CEP: procure o preço dos itens da lista neles: {', '.join(sim)}. " if sim else "")
            + 
            "Em \"rede\", só o nome da loja, sem \"online\" ou \"delivery\". \"frete\" é a taxa de entrega para este CEP; se o site só mostra "
            "a taxa no carrinho, use \"frete\": \"carrinho\" e escreva em \"obs\" a regra que achar (por exemplo \"frete grátis acima de R$ 550\"). "
            "\"prazo_dias\" é 0 para entrega no mesmo dia."
            + (f" Não precisa trazer estas lojas, que ficam perto e já são buscadas: {', '.join(perto)}." if perto else ""))


def ja_tenho_txt(cfg, cat_id):
    ja = (cfg.get("_ja_tenho") or {}).get(cat_id) or []
    return (f"Os preços da lista destas lojas já vieram direto do site delas: {', '.join(ja)}. "
            "Não traga preços da lista dessas lojas; procure as outras.") if ja else ""


PAGINA_PRODUTO = ("Na Amazon, no Mercado Livre e nos outros marketplaces, use o preço da página do produto (o do botão de comprar), "
                  "não o do Google Shopping, que costuma estar desatualizado.")
# Sem marketplace para a IA (todos desmarcados ou pela API), o pedido não cita nenhum como exemplo e diz para não procurar
PAGINA_DO_SITE = "Use o preço da página do produto (o do botão de comprar), não o do Google Shopping, que costuma estar desatualizado."
SEM_MARKETPLACE = "Não procure no Mercado Livre, na Amazon, na Shopee nem em outro marketplace."


def instrucoes_online(cfg):
    casa, excluir, restr, interesses = descreve_casa(cfg)
    on = cfg.get("online") or {}
    mkts = mkts_online(cfg)
    assin = [store_list.ASSINATURAS.get(a, a) for a in (on.get("assinaturas") or [])]
    lista = itens_prompt(cfg)
    ex = ("Mercado Livre", "Amazon") if mkts else ("nome da loja", "nome da loja")
    return f"""Encontre preços válidos hoje ({dates.hoje_br()}) {('em ' + ', '.join(mkts)) if mkts else 'em mercados da cidade e da região com loja online própria,'} para entrega no CEP {cfg.get('cep')}, no Brasil.

Use a busca na web agora. Use só o que encontrar nas páginas: não invente produtos, preços, fretes nem prazos. {requests.REGRA_SEM_BUSCA}

Assinaturas do morador: {', '.join(assin) or 'nenhuma'}. Quando a assinatura der frete grátis no item, use frete 0.
{APPS_TXT if any(m in mkts_marcados(cfg) for m in ("ifood", "rappi")) else ""}
{entrega_txt(cfg)}{"" if mkts else chr(10) + SEM_MARKETPLACE}
{ja_tenho_txt(cfg, "online")}
Casa: {casa}.
Não traga: {', '.join(excluir) or 'nada a excluir'}.
Restrições: {', '.join(restr) or 'nenhuma'}. Interesses, que devem vir primeiro: {', '.join(interesses) or 'nenhum'}.
Lista de compras: {'; '.join(lista) or 'vazia'}.
{TAMANHOS_TXT} Em "tamanhos", informe também o frete e o prazo de cada opção.

Regras: em "fonte", use o link da página do produto. {PAGINA_PRODUTO if mkts else PAGINA_DO_SITE} Só lojas oficiais ou vendedores bem avaliados. Marque "importado": true quando o envio for internacional. Não inclua remédios que exigem receita. Informe frete e prazo de entrega para este CEP. Só lojas que entregam neste CEP: supermercado de outra cidade ou de outro estado fica de fora. Em "rede", só o nome da loja; o vendedor vai em "vendedor". Em kits, informe "unidades". Até 15 ofertas, priorizando os itens da lista e os interesses.

Responda somente com um objeto JSON, sem texto antes ou depois, neste formato:
{{
  "cupons": [{{"rede": "{ex[0]}", "codigo": "CODIGO", "valor": 20, "beneficio": "R$ 20 de desconto", "condicao": "Acima de R$ 200", "valido_ate": "AAAA-MM-DD ou null", "oficial": true, "fonte": "URL"}}],
  "ofertas": [{{"rede": "{ex[1]}", "produto": "Nome · tamanho", "preco_normal": 10.0, "preco_oferta": 8.0, "frete": 0, "prazo_dias": 2, "vendedor": "nome do vendedor", "oficial": true, "importado": false, "unidades": 1, "tamanho": {{"quantidade": 1, "unidade": "L"}}, "tipo": "promo", "tags": ["alimentos"], "fonte": "URL"}}],
  "lista": [{{"item": 1, "produto": "texto exato do item da lista", "base": {{"quantidade": 1, "unidade": "L", "rotulo": null}}, "precos": [{{"rede": "{ex[1]}", "preco": 9.9, "frete": 0, "prazo_dias": 2, "fonte": "URL"}}], "tamanhos": [{{"rede": "{ex[0]}", "embalagem": "Kit 6 × 1 L", "quantidade": 6, "unidade": "L", "preco": 49.9, "frete": 0, "prazo_dias": 3, "fonte": "URL"}}]}}]
}}

Etiquetas permitidas em "tags": {', '.join(sorted(settings.TAGS))}."""


def instrucoes_para(cat_id, cfg):
    if cat_id == "online":
        return instrucoes_online(cfg)
    cat = settings.CATEGORIAS[cat_id]
    casa, excluir, restr, interesses = descreve_casa(cfg)
    lojas = cfg.get("lojas") or {}
    lista = itens_prompt(cfg)
    adicionadas = [a.get("nome") + (f" ({text.texto(a['endereco'], 160)})" if text.texto(a.get("endereco"), 160) else "")  # O endereço pelo CEP
                   + (f" (site: {a['site']})" if text.url_ok(a.get("site")) else "")
                   for a in (lojas.get("adicionar") or []) if isinstance(a, dict) and a.get("categoria") == cat_id and a.get("nome")]
    extra = ""
    if cat_id == "farmacias":
        extra = ' Em remédios, inclua "receita": "tarja" (venda sob prescrição) ou "mip" (sem receita).'
    if cat_id == "petshops":
        extra = ' Em produtos para animais, use as etiquetas "pet" e "gato" ou "cachorro".'
    socios = set(cfg.get("clubes") or [])
    if socios:  # clube marcado em Mais › Lojas: a IA procura o preço de membro dessas lojas
        of = data_files.ler_json(settings.OFERTAS, {}) or {}
        nomes_c = [r.get("nome") for c in of.get("categorias") or [] if isinstance(c, dict) and c.get("id") == cat_id
                   for r in c.get("redes") or [] if isinstance(r, dict) and r.get("id") in socios and r.get("nome")]
        if nomes_c:
            extra += f' O morador é do clube de {", ".join(nomes_c[:8])}: traga o "preco_clube" dessas lojas sempre que a loja mostrar.'
    return f"""Encontre ofertas e cupons válidos hoje ({dates.hoje_br()}) de {cat['o_que']} perto do CEP {cfg.get('cep')}{postal_code._cep_casa(cfg)}, num raio de {cfg.get('raio_km') or 2} km, no Brasil.

Use a busca na web agora. Use só o que encontrar nas páginas: não invente lojas, preços nem cupons. {requests.REGRA_SEM_BUSCA}

Casa: {casa}.
Não traga: {', '.join(excluir) or 'nada a excluir'}.
Restrições: {', '.join(restr) or 'nenhuma'}. Interesses, que devem vir primeiro: {', '.join(interesses) or 'nenhum'}.
Lista de compras (procure o preço atual de cada item nestas lojas): {'; '.join(lista) or 'vazia'}.
{TAMANHOS_TXT}
Lojas para ignorar: {', '.join(lojas.get('ignorar') or []) or 'nenhuma'}. Lojas para incluir mesmo mais longe: {', '.join(lojas.get('manter') or []) or 'nenhuma'}. Lojas indicadas pelo morador: {', '.join(adicionadas) or 'nenhuma'}.
{ja_tenho_txt(cfg, cat_id)}
{find.mapa_txt(cfg, cat_id)}

Responda somente com um objeto JSON, sem texto antes ou depois, neste formato:
{{
  "lojas": [{{"rede": "nome da rede ou da loja", "endereco": "rua e número", "distancia_km": 1.2, "site": "URL da página de ofertas ou do site da loja, ou null", "horario": "Aberta até 22h", "fontes": ["Site", "App", "Encarte", "Clube", "Instagram", "WhatsApp", "Tiendeo"]}}],
  "cupons": [{{"rede": "...", "codigo": "CODIGO", "valor": 20, "beneficio": "R$ 20 de desconto", "condicao": "Pedidos acima de R$ 200", "valido_ate": "AAAA-MM-DD ou null", "oficial": true, "fonte": "URL"}}],
  "ofertas": [{{"rede": "...", "produto": "Nome · tamanho", "preco_normal": 10.0, "preco_oferta": 8.0, "tipo": "promo", "unidade": null, "tamanho": {{"quantidade": 500, "unidade": "g"}}, "condicao": null, "tags": ["alimentos"], "fonte": "URL"}}],
  "lista": [{{"item": 1, "produto": "texto exato do item da lista", "base": {{"quantidade": 1, "unidade": "L", "rotulo": null}}, "precos": [{{"rede": "...", "preco": 9.9, "preco_clube": 8.9, "fonte": "URL"}}], "tamanhos": [{{"rede": "...", "embalagem": "Galão 5 L", "quantidade": 5, "unidade": "L", "preco": 39.9, "fonte": "URL"}}]}}]
}}

Regras: em "lojas", inclua também mercadinhos e lojas independentes do raio, mesmo sem preços encontrados, com o site ou a página de ofertas quando houver. Cada loja com o endereço e a distância de verdade; a que você não localizar no raio fica de fora. Em "fonte" das ofertas e dos preços, o link da página do produto na loja; só sem ela, a página onde viu o preço. Até 15 ofertas, priorizando os interesses e os maiores descontos. Nos preços da lista, "preco" é o preço para todo mundo; se a loja tiver preço de clube (cadastro por CPF ou app), informe também "preco_clube", senão null. "tipo" é "promo", "clube" (preço para membros) ou "atacado" (preço por quantidade). "oficial" é true só se o cupom estiver no site ou app da própria loja. Etiquetas permitidas em "tags": {', '.join(sorted(settings.TAGS))}.{extra}"""

"""Ferramentas: preços, ofertas e marcas."""
import json

from services import year_economia as ano
from integrations import anp
from integrations import cmed
from services import charts_economia as graficos
from ai import meaning, search_prompts
from assistant import common
from data import config, export, files as data_files
from helpers import dates, money, text_economia as text
from integrations import google_quota, quotas, serpapi, tomtom
from matching import size, vocabulary
from search import brands, compare, focused, queue, run as search_run
from services import allergy, ethanol, fair_price, fuel, generics, numbers, offers, options, popular_pharmacy, price_history, reviews, shopping_list, spending
import settings
from stores import cart, direct as stores_direct, map as map_mod, names, sites
from assistant import schema


def _ferr_preco_bom(a, cfg, of):
    """«Esse preço está bom?» pela Conversa e pelo CorrerIA."""
    r = fair_price.preco_bom(cfg, a.get("produto"), a.get("preco"), a.get("tamanho"))
    if not r["ok"]:
        return r["msg"]
    fontes = "; ".join(f'{f["titulo"]} ({f["url"]})' for f in r["fontes"][:4])
    try:  # De quanto em quanto tempo ele baixa; na dúvida entre dois itens da lista, nada
        baixa = price_history._baixa_txt(cfg, cfg["lista"][shopping_list._indice_na_lista(cfg, r["produto"])])
    except schema.ErroFerramenta:
        baixa = ""
    return f'{fair_price.PRECO_BOM_NOMES[r["veredito"]]}. {r["texto"]}' + (f"\n{baixa}" if baixa else "") + (f"\nFontes: {fontes}." if fontes else "")


MAX_PROMOCOES = 12


def _ferr_promocoes(a, cfg, of):
    """Os itens da lista em oferta agora numa loja acompanhada (o ofertas_da_lista), em JSON para o quadro Promoções do CorrerIA: {itens:
    [{produto, loja, preco, preco_normal?, ate?}]}, o maior desconto primeiro, até 12. produto é o nome da oferta; a que bate com dois
    itens vai uma vez; preco_normal só quando a loja diz um preço maior; ate só com a data da oferta."""
    achadas, _ = offers.ofertas_da_lista(cfg, of)
    out, vistos = [], set()
    for x in achadas:
        k = (text.norm(x["produto"]), text.norm(x["loja"]), x["preco"])
        if k in vistos:
            continue
        vistos.add(k)
        it = {"produto": x["produto"], "loja": x["loja"], "preco": x["preco"]}
        if x["preco_normal"] and x["preco_normal"] > x["preco"]:
            it["preco_normal"] = x["preco_normal"]
        if x["valido_ate"]:
            it["ate"] = x["valido_ate"]
        out.append(it)
        if len(out) == MAX_PROMOCOES:
            break
    return json.dumps({"itens": out}, ensure_ascii=False)


def _ferr_ofertas(a, cfg, of):
    cat = str(a.get("categoria") or "")
    if cat and cat not in schema.CATS_CORRERIA:
        raise schema.ErroFerramenta("categoria vale: " + ", ".join(schema.CATS_CORRERIA) + ".")
    ordem = str(a.get("ordem") or "desconto")
    if ordem not in schema.ORDEM_OFERTAS:
        raise schema.ErroFerramenta("ordem vale: " + ", ".join(schema.ORDEM_OFERTAS) + ".")
    if a.get("so_da_lista") is not None and not isinstance(a["so_da_lista"], bool):
        raise schema.ErroFerramenta("so_da_lista: true ou false.")
    try:
        limite = int(a.get("limite") or 15)
    except (TypeError, ValueError):
        raise schema.ErroFerramenta("limite é um número de 1 a 50.") from None
    limite = max(1, min(schema.MAX_OFERTAS_CORRERIA, limite))
    loja, busca = text.norm(a.get("loja") or ""), " ".join(str(a.get("busca") or "").split())[:80]
    todas = [o for o in offers._ofertas_vivas(cfg, of)[0] if (not cat or o["_cat"] == cat) and (not loja or loja in text.norm(o["_loja"]))]
    # As ordens e o filtro do cartão Ofertas (o Ordenar por e o Só o que está na lista)
    na_lista = offers.ofertas_na_lista(cfg, of, shopping_list.nomes_da_lista(cfg)) if a.get("so_da_lista") or ordem == "para_voce" else {}
    if a.get("so_da_lista"):
        todas = [o for o in todas if offers.id_oferta(o) in na_lista]
        if not todas:
            return "Nenhuma oferta de um item da lista" + (" com esse filtro" if cat or loja else "") + " nas lojas acompanhadas."
    if ordem == "preco":
        todas = sorted(todas, key=lambda o: money.numero(o["preco_oferta"]))
    elif ordem == "para_voce":
        todas = offers._para_voce(cfg, todas, na_lista)
    todas = sorted(todas, key=lambda o: bool(o.get("site_novo")))  # As de um site novo por último, como na tela
    achadas, outras, aviso = todas, [], ""
    if vocabulary.palavras_busca(busca):  # A regra do Buscar item (o tipo, a palavra inteira, os compostos e o tamanho)
        q = set(shopping_list._chave_nome(" ".join(vocabulary.palavras_busca(busca))))
        soltas = [o for o in todas if q <= set(shopping_list._chave_nome(compare.termo_da_oferta(o["produto"])))]  # a palavra inteira no nome
        if all(w in vocabulary.vocab()["marcas"] for w in vocabulary.palavras_busca(busca)):  # uma marca: tudo dela
            achadas = soltas
        else:
            achadas, outras = offers.ofertas_do_item(busca, todas, meaning._sentido_de(cfg), shopping_list.nomes_da_lista(cfg))
            if not achadas and not outras and soltas:  # nada do produto: as com a palavra, dizendo que podem ser outra coisa
                achadas, aviso = soltas, f" Nenhuma é «{busca}» mesmo: estas só têm a palavra no nome e podem ser outro produto."
    if not achadas and not outras:
        return "Nenhuma oferta" + (" com esse filtro" if cat or loja or busca else "") + " nas lojas acompanhadas."
    quando = dates._quando_busca(of)
    linhas = [f"Ofertas{' da lista' if a.get('so_da_lista') else ''} ({min(limite, len(achadas))} de {len(achadas)}, {schema.ORDEM_OFERTAS[ordem]}" + (f"; {quando}" if quando else "") + f"):{aviso}"
              if achadas else f"Nenhuma oferta de «{busca}» nesse tamanho" + (f" ({quando})" if quando else "") + "."]
    linhas += [offers._linha_oferta(o) for o in achadas[:limite]]
    if outras:
        linhas += ["Em outro tamanho (compare pelo preço por quilo, litro ou unidade):"] + [offers._linha_oferta(o) for o in outras[:limite]]
    return "\n".join(linhas)


def _ferr_preco(a, cfg, of):
    prod = common._texto_arg(a, "produto")
    linhas, lista = [], cfg.get("lista") or []
    try:
        itens = [lista[shopping_list._indice_na_lista(cfg, prod)]]
    except common.ErroAmbiguo as e:  # Mais de um item (os dois leites): cada um, nunca um escolhido à toa nem a média
        itens = [lista[i] for i in e.candidatos[:4]]
        linhas.append(f'"{prod}" bate com {len(e.candidatos)} itens da lista: ' + "; ".join(config.nome_item(lista[i]) for i in e.candidatos[:8])
                      + ". Diga o preço de cada um, separado, ou pergunte qual.")
    except schema.ErroFerramenta:
        itens = []
    dl = {text.norm(i["produto"]): i for i in export.dados_lista(cfg, of)[0]} if itens else {}
    gratis = popular_pharmacy.de_graca_da_casa(cfg)
    remedios = generics.genericos(allergy._alerg_itens(itens) if itens else [(prod[:120], "", "")], cfg, of)["itens"]
    if not itens and remedios.get(prod[:120]):
        linhas.append(f"{prod}: {cmed.frase(remedios[prod[:120]], money.br_preco)}.")
    for item in itens:
        dados = dl.get(text.norm(config.nome_item(item)))
        if dados and dados["precos"]:
            linhas.append(offers._linha_precos(dados, of))
        else:
            linhas.append(f"{config.nome_item(item)} está na lista, mas ficou sem preço na última busca.")
        if gratis.get(text.norm(config.nome_item(item))):
            linhas.append(f"{config.nome_item(item)}: {popular_pharmacy.de_graca_txt(gratis[text.norm(config.nome_item(item))])}.")
        if price_history._baixa_txt(cfg, item):
            linhas.append(price_history._baixa_txt(cfg, item))
        if remedios.get(config.nome_item(item)):
            linhas.append(f"{config.nome_item(item)}: {cmed.frase(remedios[config.nome_item(item)], money.br_preco)}.")
    # As ofertas pela regra do Buscar item; sem tamanho na pergunta, o do item da lista («arroz» com o «Arroz 5 kg» na lista: as de 1 kg vão
    # para o outro tamanho)
    alvo, t_item = prod, size.tamanho_nome(config.nome_item(itens[0])) if len(itens) == 1 else None
    if t_item and not size.tamanho_nome(prod):
        alvo = f"{prod} {offers.tam_txt(t_item)}"
    mesmas, outras = offers.ofertas_do_item(alvo, offers._ofertas_vivas(cfg, of)[0], meaning._sentido_de(cfg), shopping_list.nomes_da_lista(cfg))
    quando = f" ({dates._quando_busca(of)})" if dates._quando_busca(of) else ""
    if mesmas:
        linhas.append(f"Ofertas que batem{quando}:")
        linhas += [offers._linha_oferta(o) for o in mesmas[:5]]
    if outras:
        linhas.append(f"Ofertas em outro tamanho{quando}; compare pelo preço por quilo, litro ou unidade:")
        linhas += [offers._linha_oferta(o) for o in outras[:5]]
    if not linhas:
        return f'Não achei preço de "{prod}" na última busca. Com economia_por_na_lista, o preço vem na próxima busca do EconomIA.'
    return "\n".join(linhas)


def _ferr_marcas(a, cfg, of):
    """Escolher_marca: as linhas do Escolher a marca (até 12), com o amado e o odiado; sem busca fresca, começa uma."""
    prod = common._texto_arg(a, "produto")
    r = brands.marcas_do_item(prod, cfg)
    if r["estado"] in ("fila", "buscando"):
        return f"Estou buscando as marcas de {prod} nas lojas. Pergunte de novo em 1 minuto."
    if not brands.marcas_frescas(prod):
        if not cfg.get("cep"):
            raise schema.ErroFerramenta("Falta o CEP da casa: salve em Configurações › Casa, no EconomIA, antes de buscar.")
        queue.pedir_busca("marcas", prod)
        return f"Comecei a buscar as marcas de {prod} nas lojas com busca no site. Leva cerca de 1 minuto; pergunte de novo."
    if not r.get("linhas"):
        return f"Não achei {prod} nas lojas com busca no site ({', '.join(r.get('lojas') or []) or 'nenhuma respondeu'}). Tente outro nome."
    un = {"L": "litro", "kg": "quilo", "un": "unidade", "m": "metro"}
    linhas = [f"As marcas de {prod} nas lojas" + (" (parecidos: as lojas não têm com esse nome)" if r.get("parecido") else "") + ":"]
    for i, l in enumerate(r["linhas"][:12], 1):
        linhas.append(f"{i}. {l['nome']}" + (f" ({l['marca']})" if l.get("marca") and text.norm(l["marca"]) not in text.norm(l["nome"]) else "")
                      + f": {money.br_preco(l['preco'])} no {l['loja']}" + (f" (em {l['lojas']} lojas)" if l.get("lojas", 0) > 1 else "")
                      + (f", {money.br_preco(l['por_unidade'])} por {un.get(l['unidade'], l['unidade'])}" if l.get("por_unidade") else "")
                      + (" · Vocês amam" + (f" ({l['amado']['porque']})" if l["amado"].get("porque") else "") if l.get("amado") else "")
                      + (" · Vocês não gostam (odiado no InventarIA: não recomende)" if l.get("odiado") else ""))
    return "\n".join(linhas)


def _ferr_historico_precos(a, cfg, of):
    hist = data_files.ler_json(price_history.PRECOS_DIA, {}) or {}
    hist = hist if isinstance(hist, dict) else {}
    prod = " ".join(str(a.get("produto") or "").split())
    if prod:
        k = text.norm(prod)
        palavras = [w for w in k.split() if len(w) > 2 and not w.isdigit()] or k.split()
        h = hist.get(k) or next((v for kk, v in sorted(hist.items()) if all(w in kk for w in palavras)), None)
        r = price_history._resumo_precos(h) if isinstance(h, dict) else None
        if not r:
            return f'Não há preço guardado de "{prod}". O EconomIA guarda o menor preço de cada item da lista a cada busca, desde a versão 1.58.0.'
        dias, menor, maior, media = r
        ult = dias[-1]
        linhas = [f'{h["nome"]}: {money.br_preco(ult[1])}' + (f" ({ult[2]})" if ult[2] else "") + f" em {dates.br_data(ult[0])}, {price_history._contra_media(ult[1], media)}.",
                  f'{len(dias)} {"dia" if len(dias) == 1 else "dias"} com preço guardado, desde {dates.br_data(dias[0][0])}: o menor foi {money.br_preco(menor[1])} em {dates.br_data(menor[0])}'
                  + (f" ({menor[2]})" if menor[2] else "") + f", o maior {money.br_preco(maior[1])} em {dates.br_data(maior[0])}, a média {money.br_preco(media)}."]
        if len(dias) < 7:
            linhas.append("São poucos dias para dizer se é promoção de verdade.")
        item = next((i for i in cfg.get("lista") or [] if text.norm(config.nome_item(i)) == text.norm(h["nome"])), h["nome"])
        if price_history._baixa_txt(cfg, item):
            linhas.append(price_history._baixa_txt(cfg, item))
        linhas.append("Os últimos: " + "; ".join(f"{dates.br_data(d)[:5]} {money.br_preco(p)}" for d, p, _ in dias[-8:]) + ".")
        pg = spending.pagos_de(h["nome"])
        if pg:
            linhas.append("Você pagou: " + "; ".join(f"{money.br_preco(x[1])} em {dates.br_data(x[0])}" + (f" ({x[2]})" if len(x) > 2 and x[2] else "") for x in pg[-4:]) + ".")
        return "\n".join(linhas)
    na_lista = [text.norm(config.nome_item(i)) for i in cfg.get("lista") or [] if config.nome_item(i)]
    achados = []
    for k in na_lista:
        r = price_history._resumo_precos(hist[k]) if isinstance(hist.get(k), dict) else None
        if r and len(r[0]) >= 2:
            dias, menor, _, media = r
            achados.append(((dias[-1][1] - media) / media if media else 0, hist[k]["nome"], dias, menor, media))
    if not achados:
        return "Nenhum item da lista tem 2 dias de preço guardado. O EconomIA guarda o menor preço de cada item a cada busca, desde a versão 1.58.0."
    achados.sort(key=lambda x: (x[0], x[1]))
    abaixo = sum(1 for x in achados if round(x[0] * 100) < 0)
    linhas = [f"{len(achados)} {'item' if len(achados) == 1 else 'itens'} da lista com histórico de preços; {abaixo} abaixo da média hoje:"]
    for _, nome, dias, menor, media in achados[:20]:
        ult = dias[-1]
        linhas.append(f"- {nome}: {money.br_preco(ult[1])}" + (f" ({ult[2]})" if ult[2] else "") + f", {price_history._contra_media(ult[1], media)} de {len(dias)} dias ({money.br_preco(media)}); o menor foi {money.br_preco(menor[1])}.")
    return "\n".join(linhas)


def buscar_agora_correria(a):
    """Economia_buscar_agora: o Buscar da tela (ou só de alguns itens da lista), em segundo plano."""
    alvo, args, o_que = search_run.buscar, (), "a busca de ofertas e de preços"
    pedidos = a.get("itens")
    if pedidos is not None:
        nomes = {text.norm(n): n for n in shopping_list.nomes_da_lista(config.config_cru())}
        itens = list(dict.fromkeys(nomes[text.norm(i)] for i in (pedidos if isinstance(pedidos, list) else []) if isinstance(i, str) and text.norm(i) in nomes))
        if not itens:
            raise schema.ErroFerramenta("Nenhum desses itens está na lista. Veja os nomes em economia_lista.")
        alvo, args, o_que = queue.buscar_itens, (itens[:focused.MAX_FOCADA],), "a busca de " + ", ".join(itens[:focused.MAX_FOCADA])
    if not config.config_cru().get("cep"):
        raise schema.ErroFerramenta("Falta o CEP da casa: salve em Configurações › Casa, no EconomIA, antes de buscar.")
    if search_prompts.sem_onde_buscar(config.config_cru()):
        raise schema.ErroFerramenta(search_prompts.SEM_LOJA_ONLINE)
    # A mesma fila da tela (nunca recusa; com outra rodando, começa depois dela)
    if alvo is queue.buscar_itens:
        est = queue.pedir_busca("itens", args[0])
        agora_ = all(e["estado"] == "buscando" for e in est.values())
    else:
        agora_ = queue.pedir_busca("tudo") == "agora"
    if not agora_:
        return f"Pus {o_que} na fila: começa quando a busca de agora terminar. O resultado vem em economia_lista e economia_preco."
    return f"Comecei {o_que}. Leva alguns minutos; o resultado vem em economia_lista e economia_preco."


def _ferr_indicadores(a, cfg, of):
    """Os números dos Gráficos para o CorrerIA (o formato do CONTRATO.md); com graficos: true, os de cada gráfico; Com o
    ano, só o resumo dele (o ano.py), para O ano da casa."""
    if a.get("ano") is not None:
        if type(a["ano"]) is not int or not 2000 <= a["ano"] <= 2100:
            raise schema.ErroFerramenta("ano: use 4 números, como 2026.")
        pagos, precos, hoje = data_files.ler_json(spending.PAGOS, {}), data_files.ler_json(price_history.PRECOS_DIA, {}), dates.hoje_br()
        return json.dumps(ano.da_casa(spending.gastos_ler(hoje), pagos if isinstance(pagos, dict) else {}, precos if isinstance(precos, dict) else {},
                                      a["ano"], hoje, a.get("dinheiro") is True), ensure_ascii=False, separators=(",", ":"))
    return json.dumps(graficos.indicadores(numbers.dados_graficos(cfg, of), bool(a.get("graficos"))), ensure_ascii=False, separators=(",", ":"))


def _monthly(company, kinds):
    return [{"nome": f"{company} ({x['nome']})", "periodo": "mes", "usadas": x["usadas"], "limite": x["limite"], "restam": x["restam"], "real": False} for x in google_quota.for_screen(kinds)]


def _ferr_cotas(a, cfg, of):
    """Cotas das APIs gratuitas configuradas no EconomIA (sem segredos)."""
    apis = []
    if serpapi.serpapi_chave():
        try:
            c = serpapi.serpapi_conta()
        except serpapi.ErroSerpApi:  # sem resposta agora: a última conta guardada
            c = serpapi.serpapi_estado().get("cota")
        if isinstance(c, dict) and c.get("mes"):
            apis.append({"nome": "SerpApi", "periodo": "mes", "usadas": c.get("usadas", 0), "limite": c["mes"], "restam": c.get("restam", 0), "real": True})
        else:
            apis.append({"nome": "SerpApi", "periodo": "mes", "usadas": None, "limite": None, "restam": None, "real": True})
    if sites.brave_chave():
        c = quotas.cota_ler("brave") or {}
        lim = c.get("limite")
        rest = c.get("restam")
        us = c.get("usadas", 0)
        apis.append({"nome": "Brave Search", "periodo": "mes", "usadas": us, "limite": lim, "restam": rest, "real": lim is not None})
    if map_mod.google_chave():
        apis += _monthly("Google", google_quota.KINDS)
    if tomtom.key():
        apis += _monthly("TomTom", google_quota.TOMTOM)
    return json.dumps({"app": "EconomIA", "apis": apis}, ensure_ascii=False, separators=(",", ":"))


def _ferr_carrinho(a, cfg, of):
    """O simular_carrinho pela IA (a tela faz o mesmo no Roteiro)."""
    loja = " ".join(str(a.get("loja") or "").split())[:60]
    if not cart.loja_carrinho(loja):
        with_cart = ", ".join(sorted(v["nome"] for v in stores_direct.todas_diretas().values()))
        raise schema.ErroFerramenta(f"loja: uma loja com o carrinho no site. {f'As daqui: {with_cart}.' if with_cart else 'Nenhuma das lojas daqui tem.'}")
    lista = [i for i in cfg.get("lista") or [] if config.nome_item(i)]
    pedidos = [p for p in a.get("produtos") or [] if isinstance(p, str) and p.strip()] if isinstance(a.get("produtos"), list) else []
    prods = pedidos or [config.nome_item(i) for i in lista]
    qtd = {text.norm(config.nome_item(i)): config.qtd_item(i) for i in lista}
    try:
        r = cart.simular_carrinho(cfg, loja, [{"produto": p, "quantidade": qtd.get(text.norm(p)) or 1} for p in prods])
    except settings.ErroBusca as e:
        raise schema.ErroFerramenta(str(e)) from e
    except Exception as e:  # noqa: BLE001 (a página de erro do site dava o texto do programa, em inglês)
        raise schema.ErroFerramenta(settings.com_motivo(cart.CARRINHO_MUDO, e)) from e
    return json.dumps(r, ensure_ascii=False)


def _ferr_avaliar(a, cfg, of):
    """Economia_avaliar_produto: a avaliação guardada (30 dias) ou a IA com a busca na web agora, como o Avaliar."""
    prod = " ".join(str(a.get("produto") or "").split())[:160]
    if len(text.norm(prod)) < 2:
        raise schema.ErroFerramenta("Mande o produto, com a marca e o tamanho.")
    if not options.ia_ligada(cfg):
        raise schema.ErroFerramenta(options.IA_DESLIGADA)
    atual = " ".join(str(a.get("comparar_com") or "").split())[:160] or None
    atual = None if atual and text.norm(atual) == text.norm(prod) else atual
    d = None if a.get("de_novo") is True else reviews.avaliacao_guardada(prod, atual)
    if d is None:
        try:
            d = reviews.avaliar_agora(prod, atual)
        except settings.ErroBusca as e:
            raise schema.ErroFerramenta(str(e)) from e
    if d.get("nada"):
        return reviews.NAO_ACHEI_AVALIACAO
    return json.dumps({k: d[k] for k in ("produto", "atual", "media", "total", "fontes", "pros", "contras", "alertas", "veredito", "em") if d.get(k) not in (None, [], "")},
                      ensure_ascii=False)


def _ferr_combustivel(a, cfg, of):
    prod = anp.produto(a.get("produto")) if a.get("produto") not in (None, "") else ""
    if a.get("produto") not in (None, "") and not prod:
        raise schema.ErroFerramenta("produto: gasolina, gasolina aditivada, etanol, diesel, diesel s10 ou gnv.")
    e = fuel.combustivel_estado(buscar=True, mapa=False)  # O mapa que não abriu, só no Atualizar da tela
    if not e["cidade"]:
        raise schema.ErroFerramenta(e["erro"])
    sel = fuel.combustiveis_cfg(cfg)
    ps = [p for p in e["produtos"] if (p["produto"] == prod) if prod] or [p for p in e["produtos"] if not prod and p["produto"] in sel]
    if not ps:
        if e["buscando"]:
            return "Estou buscando os preços dos postos na ANP (o arquivo é grande): pergunte de novo daqui a um minuto."
        return e["erro"] or (f"A ANP não tem {anp.nome_produto(prod).lower()} pesquisado em {e['cidade']} nas últimas semanas." if prod
                             else f"A ANP não tem postos pesquisados em {e['cidade']} nas últimas semanas.")
    dm = lambda iso: f"{iso[8:10]}/{iso[5:7]}"  # noqa: E731
    perto = f"a até {names._km_txt(e['raio_km'])} km de casa" if e.get("raio_km") else f"em {e['cidade']}"
    out = [f"Preços dos postos {perto} pela pesquisa semanal da ANP (nem todo posto entra toda semana):"]
    for p in ps:
        out.append(f"{p['nome']}: média {money._reais3(p['media'])} em {p['n']} posto{'s' if p['n'] != 1 else ''} (coleta de {dm(p['data'])}). Os mais baratos:")
        for x in p["postos"][:5 if prod else 3]:
            onde = ", ".join(v for v in (x["rua"], x["bairro"], x.get("cidade"), f"a {str(x['km']).replace('.', ',')} km" if x.get("km") is not None else "") if v)
            out.append(f"- {money._reais3(x['preco'])}: {x['posto']}" + (f" ({onde})" if onde else "") + (f", {dm(x['data'])}" if x["data"] != p["data"] else ""))
    average = {p["produto"]: p["media"] for p in e["produtos"]}
    if prod in ("", "gasolina", "etanol") and average.get("gasolina") and average.get("etanol"):
        ratio, limit = average["etanol"] / average["gasolina"], ethanol.ethanol_limit(cfg)
        out.append(f"Na média, o etanol custa {round(ratio * 100)}% da gasolina. No carro desta casa, compensa até {limit}%: abasteça com {ethanol.fuel_to_buy(ratio, limit)}.")
    if e["velho"]:
        out.append(e["velho"])
    if e["buscando"]:
        out.append("Estou atualizando com o arquivo desta semana: daqui a um minuto pode ter mudado.")
    return "\n".join(out)


NUNCA_MAX = 40  # o tamanho de uma palavra de Nunca mostrar, o mesmo da tela (o #nuncaProdIn e o normaliza)


def _ferr_nunca(a, cfg, of):
    p = cfg.setdefault("perfil", {})
    lista = p.setdefault("nunca_produtos", [])
    palavra = " ".join(str(a.get("palavra") or "").split())[:NUNCA_MAX].strip()
    if not palavra:
        return ("Nunca mostrar: " + ", ".join(lista) + ".") if lista else "Nenhuma palavra em Nunca mostrar.", None
    if a.get("tirar") is True:
        antes = len(lista)
        p["nunca_produtos"] = [x for x in lista if text.norm(x) != text.norm(palavra)]
        if len(p["nunca_produtos"]) == antes:
            raise schema.ErroFerramenta(f"{palavra} não está em Nunca mostrar." + (f" Estão: {', '.join(lista)}." if lista else ""))
        return f"Volta a aparecer: {palavra}.", common._refaz("nunca_mostrar", {"palavra": palavra, "tirar": True}, palavra)
    if any(text.norm(x) == text.norm(palavra) for x in lista):
        return f"{palavra} já está em Nunca mostrar.", None
    if len(lista) >= 100:
        raise schema.ErroFerramenta("Já são 100 palavras em Nunca mostrar.")
    lista.append(palavra)
    return f"Nenhuma oferta com «{palavra}» aparece mais.", common._refaz("nunca_mostrar", {"palavra": palavra}, palavra)

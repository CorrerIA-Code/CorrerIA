# EconomIA: em Configurações › Integrações, as sete integrações de preço num cartão só, o Mais fontes de preço, fechado de início (o aparelho lembra
# que a pessoa o abriu), com uma linha por serviço e o estado em cinza; as ligadas no alto; o toque na linha abre o que era o cartão, sem o título
# sair do lugar. A busca das Configurações acha cada serviço pelo nome e abre a linha dele. O Mercado Livre com o cadastro de desenvolvedor só para
# quem já tem a chave. No SerpApi, a chave do Mercado Livre na busca de preços. 390 px escuro, 320 px claro e 1280 px claro; chaves inventadas.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_sources, open_more, check, waits, page, summary, shot

CFG = {"cep": CEP, "categorias": ["mercados", "online"], "lista": [{"produto": "Café Solar 500 g"}], "online": {"marketplaces": ["mercadolivre", "amazon"]}}
ACCOUNT = {"searches_per_month": 250, "this_month_usage": 40, "total_searches_left": 210}


def prepares(stores):
    stores.route_list["/serpapi/account"] = lambda p: ACCOUNT if (p.query.get("api_key") or [""])[0] == "chave-serp" else (401, {"error": "Invalid API key"})
    stores.route_list["/brave"] = lambda p: ({"web": {"results": [{"url": "https://www.mercado-lume.example.com", "title": "Lume"}]}}
                                       if p.header_map.get("X-subscription-token", p.header_map.get("X-Subscription-Token")) == "chave-brave" else (401, {"error": "nao"}))


def before(S):
    S.write_secrets({"serpapi": {"key": "chave-serp"}, "brave": {"key": "chave-brave"}})
    S.write_json(S.SERPAPI_CACHE, {"_conta": {"usadas": 40, "restam": 210, "mes": 250, "renova": None}})


CARD_ITEM = """() => { const s = document.getElementById('h-fontes').closest('section'), t = (e) => e.textContent.replace(/\\s+/g, ' ').trim();
  return {altura: Math.round(s.getBoundingClientRect().height), fechada: s.classList.contains('folded'), abre: document.querySelector('#h-fontes > .fold-btn').getAttribute('aria-expanded'),
    antes: s.previousElementSibling.querySelector('h2').id, depois: s.nextElementSibling.querySelector('h2').id, titulo: t(document.getElementById('h-fontes')), frase: t(s.querySelector('.set-head .sec-meta'))}; }"""
ROWS = """() => [...document.querySelectorAll('#sources > .source')].filter((l) => l.getClientRects().length).map((l) => { const b = l.firstElementChild, c = getComputedStyle(b), v = b.querySelector('.grouping-val');
  return [b.children[1].textContent, v.textContent, b.getAttribute('aria-expanded'), Math.round(b.getBoundingClientRect().height), c.fontSize, c.fontWeight]; })"""
OUT_MARK = """() => { const W = innerWidth, ruins = [];
  for (const e of document.querySelectorAll('#mp-integracoes *')) { const r = e.getBoundingClientRect(); if (r.width && (r.right > W + 1 || r.left < -1)) ruins.push(e.id || e.className || e.tagName); }
  if (document.documentElement.scrollWidth > W) ruins.push('página ' + document.documentElement.scrollWidth);
  return ruins.slice(0, 4); }"""
STORED = "() => JSON.parse(localStorage.getItem('economia.fechadas') || '[]').includes('h-fontes')"
NAMES = ["SerpApi", "Brave Search", "Shopee", "AliExpress", "TomTom", "Google Places", "Instagram"]


async def one_width(app, p, width, dark_tone):
    b, pg = await page(p, width=width, height=844, dark_tone=dark_tone, tap=width < 1000)
    await pg.goto(app.url)
    await waits(pg, "() => !!document.querySelector('#wish li.item')")
    await open_more(pg, "integracoes", width >= 1000)
    await waits(pg, "() => document.querySelector('#sources .grouping-val').textContent !== ''")
    c = await pg.evaluate(CARD_ITEM)
    check(c["altura"] == 78 or abs(c["altura"] - 80) <= 1, f"{width} px: fechado de início, na altura de todo cartão fechado ({c})")
    check(c["fechada"] and c["abre"] == "false" and [c["antes"], c["depois"], c["titulo"]] == ["h-uso", "h-ha", "Mais fontes de preço"], f"{width} px: um cartão só, depois do Uso da IA ({c})")
    check(await pg.locator("#mp-integracoes section.panel").count() == 8, f"{width} px: nenhum dos sete cartões de antes")
    # abrir: o aparelho lembra
    await pg.click("#h-fontes")
    check(await pg.evaluate(STORED) and (await pg.evaluate(CARD_ITEM))["abre"] == "true", f"{width} px: aberto, e o aparelho guarda")
    ls = await pg.evaluate(ROWS)
    check([x[0] for x in ls] == NAMES, f"{width} px: as ligadas no alto; sem o Mercado Livre, que ninguém tem ({[x[0] for x in ls]})")
    check([x[1] for x in ls] == ["· Ligado", "· Ligado"] + ["· Desligado"] * 5, f"{width} px: o estado de cada uma ({[x[1] for x in ls]})")
    check(all(x[2:] == ["false", 40, "15px", "500"] for x in ls), f"{width} px: linhas que dobram, de 40 px ({ls[0]})")
    gray = await pg.evaluate("""() => { const v = document.querySelector('#sources .grouping-val'), r = document.createElement('i'); r.style.color = 'var(--muted)'; v.append(r); const m = getComputedStyle(r).color; r.remove();
      return getComputedStyle(v).color === m; }""")
    check(gray and await pg.evaluate(OUT_MARK) == [], f"{width} px: o estado em cinza, e nada passa da tela ({await pg.evaluate(OUT_MARK)})")
    await pg.locator('section[aria-labelledby="h-fontes"]').scroll_into_view_if_needed()
    await shot(pg, f"fontes-linhas-{width}")
    # o toque na linha abre, e o nome tocado não sai do lugar
    y0 = await pg.evaluate("document.getElementById('h-serp').getBoundingClientRect().top")
    await pg.click('#sources [data-fonte="serp"] > .grouping-l')
    await pg.wait_for_timeout(120)
    y1 = await pg.evaluate("document.getElementById('h-serp').getBoundingClientRect().top")
    check(abs(y1 - y0) <= 2 and await pg.locator("#sp-key").is_visible() and not await pg.locator("#sh-app").is_visible(), f"{width} px: a linha tocada abre, no mesmo lugar ({y0} → {y1})")
    check(await pg.text_content("#spSt") == "Ligado: Amazon, Google Shopping e Mercado Livre.", f"{width} px: de onde vêm os preços ({await pg.text_content('#spSt')})")
    keys = await pg.evaluate("() => [...document.querySelectorAll('#spOpts .set-row')].map((r) => [r.querySelector('label').textContent.trim(), r.querySelector('input').checked])")
    check(keys == [["Google Shopping na busca de preços", True], ["Amazon Brasil na busca de preços", True], ["Mercado Livre na busca de preços", True]],
          f"{width} px: com a chave e as outras duas ligadas, o Mercado Livre começa ligado ({keys})")
    check(await pg.evaluate(OUT_MARK) == [], f"{width} px: aberta, nada passa da tela ({await pg.evaluate(OUT_MARK)})")
    await pg.evaluate("() => { document.getElementById('h-serp').scrollIntoView({block: 'start'}); scrollBy(0, -90); }")
    await pg.wait_for_timeout(150)
    await shot(pg, f"fontes-serpapi-{width}")
    # aberta, 18 px entre as partes e antes da linha de baixo; a chave do Mercado Livre como as outras duas
    gaps = await pg.evaluate("""() => { const c = document.querySelector('[data-fonte="serp"] > .source-c'), r = (e) => e.getBoundingClientRect();
      const ps = [...c.children].filter((e) => e.getClientRects().length); return [ps.slice(1).map((e, i) => Math.round(r(e).top - r(ps[i]).bottom)), Math.round(r(c.parentNode.nextElementSibling).top - r(ps[ps.length - 1]).bottom)]; }""")
    check(set(gaps[0]) == {18} and gaps[1] == 11, f"{width} px: 18 px entre as partes, e o mesmo até o nome da linha de baixo ({gaps})")
    await pg.locator('section[aria-labelledby="h-fontes"]').screenshot(path=f"{SHOTS}/fontes-inteiro-{width}.png")
    await pg.click('#sources [data-fonte="serp"] > .grouping-l')
    check(not await pg.locator("#sp-key").is_visible(), f"{width} px: o toque de novo fecha")
    return b, pg


async def search(pg, q):
    """Escreve no Procurar das Configurações e devolve [os cartões à vista, se o de fontes está aberto, as linhas à vista e se cada uma está aberta]."""
    await pg.fill("#cfg-search-in", q)
    await pg.wait_for_timeout(120)
    return [await pg.evaluate("() => [...document.querySelectorAll('.more-panel section.panel')].filter((s) => s.getClientRects().length).map((s) => s.querySelector('h2').id)"),
            (await pg.evaluate(CARD_ITEM))["abre"] == "true", [[x[0], x[2] == "true"] for x in await pg.evaluate(ROWS)]]


QUOTA = "() => [...document.querySelectorAll('#gr-cotas .vis-bar li')].map((l) => l.textContent.replace(/\\s+/g, ' ').trim()).filter((t) => t.startsWith('SerpApi'))"


async def in_charts(app, pg):
    """Nos Gráficos, o que resta do mês no SerpApi; sem o Testar, onde fica o botão."""
    await open_more(pg, "graficos")
    await waits(pg, "() => !!document.querySelector('#gr-cotas .vis-bar li')")
    r = await pg.evaluate(QUOTA)
    check(len(r) == 1 and "40/250" in r[0] and "restam 210 buscas no mês" in r[0], f"nos Gráficos, o que resta do mês ({r})")
    r = await pg.evaluate("() => { const h = document.querySelector('#gr-cotas'), f = h.querySelector('.g-phrase'); return [h.querySelector('h2').textContent, f.textContent, f.className, !!h.querySelector('p[style]')]; }")
    check(r[0] == "Limites das integrações" and r[1].endswith("neste mês.") and r[2:] == ["g-phrase s-neutro", False], f"1.153.0: a frase do cartão, com a letra dos outros gráficos ({r})")
    app.S.write_json(app.S.SERPAPI_CACHE, {})
    await pg.reload()
    await open_more(pg, "graficos")
    await waits(pg, "() => !!document.querySelector('#gr-cotas .vis-bar li')")
    r = await pg.evaluate(QUOTA)
    check(len(r) == 1 and "Para ver o limite, toque em Testar no SerpApi, em Configurações › Integrações › Mais fontes de preço." in r[0], f"sem o Testar, o caminho certo ({r})")
    await open_more(pg, "integracoes")
    await waits(pg, "() => document.querySelector('#sources .grouping-val').textContent !== ''")


async def toggle_on_off(app, pg):
    """A chave do Mercado Livre do SerpApi, a chave errada, o Apagar e a ordem na volta."""
    await open_sources(pg, "serp")
    await pg.click("#spMl")
    await waits(pg, "() => document.getElementById('spSt').textContent === 'Ligado: Amazon e Google Shopping.'")
    sec = app.S.read_json(app.folder + "/segredos.json", {})["serpapi"]
    check(sec == {"key": "chave-serp", "amazon": True, "shopping": True, "ml": False}, f"a chave do Mercado Livre desliga só ele ({[k for k, v in sec.items() if v is False]})")
    app.S.write_config(dict(app.S.load_config(), online={"marketplaces": ["amazon"]}))
    await pg.reload()
    await open_more(pg, "integracoes")
    await waits(pg, "() => document.querySelector('#sources .grouping-val').textContent !== ''")
    check((await pg.evaluate(CARD_ITEM))["abre"] == "true" and all(x[2] == "false" for x in await pg.evaluate(ROWS)), "recarregado: o cartão continua aberto, e as linhas, fechadas")
    await open_sources(pg, "serp")
    await pg.click("#spMl")
    await waits(pg, "() => document.getElementById('spSt').textContent === 'Ligado: Amazon, Google Shopping e Mercado Livre.'")
    for _ in range(80):
        if "mercadolivre" in app.saved_config()["online"]["marketplaces"]:
            break
        await pg.wait_for_timeout(100)
    check(app.saved_config()["online"]["marketplaces"] == ["amazon", "mercadolivre"], "ligado aqui, o Mercado Livre entra marcado em Mais › Lojas › Online")
    await open_sources(pg, "brave")
    await pg.fill("#b-key", "chave-errada")
    await pg.click("#b-save")
    await waits(pg, "() => document.getElementById('bSt').className.includes('error')")
    check(dict([x[:2] for x in await pg.evaluate(ROWS)])["Brave Search"] == "· Com erro", "a chave recusada: a linha diz Com erro")
    await pg.locator('section[aria-labelledby="h-fontes"]').scroll_into_view_if_needed()
    await pg.click("#sp-delete")
    await waits(pg, "() => document.querySelector('[data-fonte=\"serp\"] .grouping-val').textContent === '· Desligado'")
    check([x[0] for x in await pg.evaluate(ROWS)] == NAMES and await pg.locator("#spOpts").is_hidden(), "apagada com a linha aberta: nada muda de lugar")
    for f in ("serp", "brave"):
        await pg.click(f'#sources [data-fonte="{f}"] > .grouping-l')
    await pg.wait_for_timeout(3100)  # a mesma aba, de novo em menos de 3 s, não lê outra vez
    await open_more(pg, "dados")
    await pg.click("#tab-integracoes")
    await waits(pg, "() => document.querySelector('#sources > .source:not([hidden]) .grouping-l').textContent.includes('Brave')")
    check([x[0] for x in await pg.evaluate(ROWS)] == ["Brave Search", "Shopee", "AliExpress", "SerpApi", "TomTom", "Google Places", "Instagram"], "ao voltar para a aba, a desligada vai para o lugar dela")


async def searching(app, pg):
    """A busca das Configurações acha cada serviço pelo nome, abre a linha dele e devolve tudo como estava."""
    await pg.click("#h-fontes")
    check(not await pg.evaluate(STORED), "fechado: volta ao de início")
    cs, is_open, ls = await search(pg, "brave")
    check(cs == ["h-fontes"] and is_open and ls == [["Brave Search", True]] and await pg.locator("#b-key").is_visible(), f"procurando brave: o cartão aberto só com a linha dele ({cs}, {ls})")
    check(not await pg.evaluate(STORED), "e o aparelho não guarda que o cartão abriu")
    await shot(pg, "fontes-busca-390")
    cs, is_open, ls = await search(pg, "mercado livre")
    check("h-fontes" in cs and is_open and ls == [["SerpApi", True]], f"procurando mercado livre: o SerpApi ({ls})")
    cs, is_open, ls = await search(pg, "chave shopee")
    check("h-fontes" in cs and is_open and ls == [["Shopee", True]], f"palavras em qualquer ordem, também as do cartão ({ls})")
    cs, is_open, ls = await search(pg, "app")
    check(is_open and [x[1] for x in ls] == [False] * len(ls) and [x[0] for x in ls][:2] == ["Shopee", "AliExpress"], f"mais de uma achada: as linhas, fechadas ({ls})")
    await pg.click("#h-fontes")
    check((await pg.evaluate(CARD_ITEM))["abre"] == "false" and not await pg.evaluate(STORED), "o toque no título fecha, sem guardar nada")
    cs, is_open, ls = await search(pg, "fontes de preco")
    check("h-fontes" in cs and not is_open, f"procurando o nome do cartão: ele, fechado como estava ({cs})")
    await pg.click("#h-fontes")
    check(len(await pg.evaluate(ROWS)) == 7 and await pg.evaluate(STORED), "aberto, com todas as linhas")
    cs, is_open, ls = await search(pg, "zzz")
    check(cs == [] and await pg.locator("#cfg-search-nothing").is_visible(), "nada achado: a frase")
    await search(pg, "brave")
    await pg.click("#cfg-search-x")
    ls = await pg.evaluate(ROWS)
    check(len(ls) == 7 and all(x[2] == "false" for x in ls) and (await pg.evaluate(CARD_ITEM))["abre"] == "true", f"limpando a busca, tudo volta a como estava ({ls})")
    await search(pg, "brave")
    await pg.click("#h-fontes")
    check((await pg.evaluate(CARD_ITEM))["abre"] == "false" and not await pg.evaluate(STORED), "o cartão que a pessoa deixou aberto fecha no primeiro toque, também procurando")
    await pg.click("#cfg-search-x")
    # o Abrir tudo e o Fechar tudo
    bt = pg.locator("#cfg-fold-all")
    await bt.click()
    if (await bt.get_attribute("data-estado")) == "abrir":  # havia algum aberto: o primeiro toque fechou todos
        check((await pg.evaluate(CARD_ITEM))["abre"] == "false", "o Fechar tudo deixa fechado")
        await bt.click()
    check((await pg.evaluate(CARD_ITEM))["abre"] == "true" and all(x[2] == "false" for x in await pg.evaluate(ROWS)), "o Abrir tudo abre o cartão, com as linhas fechadas")


async def without_reading(app, pg):
    """Sem ler as chaves, nenhuma linha diz Desligado: o aviso e o Tentar de novo no alto do cartão."""
    await pg.route("**/api/integracoes", lambda r: r.abort())
    await pg.reload()
    await open_more(pg, "integracoes")
    await waits(pg, "() => !document.getElementById('sources-st').hidden")
    check(await pg.text_content("#sources-st") == "Sem conexão com o Home Assistant." and {x[1] for x in await pg.evaluate(ROWS)} == {""}, "sem conexão: o aviso no alto, e nenhum estado inventado")
    await pg.locator('section[aria-labelledby="h-fontes"]').scroll_into_view_if_needed()
    await shot(pg, "fontes-sem-conexao-390")
    await pg.unroute("**/api/integracoes")
    await pg.click('#sources-st + .row-form [data-tenta="integ"]')
    await waits(pg, "() => document.getElementById('sources-st').hidden")
    # a chave errada do Brave, de antes, segue com erro depois de recarregar (dizia «Ligado» de novo)
    check((await pg.evaluate(ROWS))[0][:2] == ["Brave Search", "· Com erro"] and await pg.locator("#sources-st + .row-form").count() == 0, "o Tentar de novo lê, e o aviso sai")


async def main():
    with App(CFG, fetch=False, prepare=prepares, before=before, service_list=True) as app:
        async with async_playwright() as p:
            for width, dark_tone in ((320, False), (1280, False), (390, True)):
                b, pg = await one_width(app, p, width, dark_tone)
                if width != 390:
                    check(not pg.errors, f"{width} px: sem erros na página {pg.errors}")
                    await b.close()
            await in_charts(app, pg)
            await toggle_on_off(app, pg)
            await searching(app, pg)
            check(not pg.errors, f"390 px: sem erros na página {pg.errors}")
            await without_reading(app, pg)
            await b.close()
    summary()


asyncio.run(main())

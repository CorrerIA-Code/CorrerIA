# EconomIA: o Mercado Livre pelo SerpApi, da busca à tela, sem IA: o Buscar ofertas põe o preço no Agora, com o frete grátis e o link do anúncio (a
# propaganda, o usado e o de outro produto ficam de fora); em Mais › Lojas › Online, o Preço direto da loja e o Testar agora com o exemplo; desligado no
# Mais fontes de preço, a busca não pergunta mais. 390 px escuro, 320 px claro e 1280 px claro; o SerpApi é de mentira.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_actions, open_sources, open_more, check, waits, page, summary, shot

COFFEE, SOAP = "Café Solar 500 g", "Sabão em pó Lume 800 g"
CFG = {"cep": CEP, "categorias": ["mercados", "online"], "lista": [{"produto": COFFEE}, {"produto": SOAP}], "usar_ia": False,
       "online": {"marketplaces": ["mercadolivre", "amazon"]}}
ACCOUNT = {"searches_per_month": 250, "this_month_usage": 40, "total_searches_left": 210}
LINK = "https://www.mercadolivre.com.br/cafe-solar-500-g/p/MLB19000001"
REQUESTS = []


def announcement(title, price_value, link=LINK + "#polycard_client=busca&position=2", **more):
    return dict({"title": title, "link": link, "product_id": "MLB19000001", "price": {"raw": "R$ %.2f" % price_value, "extracted": price_value, "currency": "R$"}}, **more)


def serp(p):
    eng, q = p.query["engine"][0], (p.query.get("q") or p.query.get("k") or [""])[0]
    REQUESTS.append((eng, q, (p.query.get("filters") or [""])[0]))
    if eng == "mercado_libre" and "filters" not in p.query:
        return {"organic_results": [], "filters": [{"id": "ITEM_CONDITION", "options": [{"name": "Novo", "value": "ITEM_CONDITION:2230284"}, {"name": "Usado", "value": "ITEM_CONDITION:2230581"}]}]}
    if eng != "mercado_libre" or "café" not in q.lower():
        return {"organic_results": []}
    return {"organic_results": [announcement("Café Solar Torrado e Moído 500 g", 9.9, "https://click1.mercadolivre.com.br/mclics/clicks/external/MLB/count?a=propaganda"),
                                announcement("Filtro de Papel Lume 30 unidades", 5.5, "https://www.mercadolivre.com.br/filtro/p/MLB19000002"),
                                announcement("Café Solar Torrado e Moído 500 g", 21.9, shipping="Amanhã | Grátis", rating=4.8)]}


def prepares(stores):
    stores.route_list["/serpapi/account"] = lambda p: ACCOUNT
    stores.route_list["/serpapi"] = serp


async def one_width(app, p, width, dark_tone):
    app.S.write_secrets({"serpapi": {"key": "chave-serp"}})
    for file in (app.S.OFFERS, app.S.SERPAPI_CACHE, app.S.PROBE_FILE):
        if app.S.read_json(file, None) is not None:
            app.S.write_json(file, {})
    REQUESTS.clear()
    b, pg = await page(p, width=width, height=844, dark_tone=dark_tone, tap=width < 1000)
    await pg.goto(app.url)
    await waits(pg, "() => document.querySelectorAll('#wish li.item').length === 2")
    await pg.click("#fetch-top" if width >= 1000 else "#fetch")
    await waits(pg, "() => /21,90/.test(document.querySelector('#wish').textContent)", 60000)
    check({x[0] for x in REQUESTS} == {"google_shopping", "amazon", "mercado_libre"} and {x[2] for x in REQUESTS if x[0] == "mercado_libre" and x[1] != "celular"} == {"ITEM_CONDITION:2230284"},
          f"{width} px: os três do SerpApi, e no Mercado Livre só produto novo ({sorted({(x[0], x[2]) for x in REQUESTS})})")
    t = " ".join((await pg.locator("#wish li.item", has_text="Solar").first.inner_text()).split())
    check("Mercado Livre" in t and "R$ 21,90" in t and "9,90" not in t.replace("19,90", "") and "5,50" not in t, f"{width} px: o preço do anúncio certo, sem a propaganda nem o outro produto ({t[:220]})")
    await waits(pg, "() => document.getElementById('toast').hidden", 15000)
    await pg.evaluate("() => { document.querySelector('#wish li.item').scrollIntoView({block: 'start'}); scrollBy(0, -150); }")
    await pg.wait_for_timeout(200)
    await shot(pg, f"ml-agora-{width}")
    ls = await pg.evaluate("() => [...document.querySelectorAll('#wish a[href*=\"mercadolivre\"]')].map((a) => a.href)")
    check(LINK in ls and all("#" not in x and "mclics" not in x for x in ls), f"{width} px: o link do anúncio, sem o rastro ({ls})")
    check(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{width} px: nada passa da tela no Agora")
    # Mais › Lojas › Online
    await open_more(pg, "lojas", width >= 1000)
    if await pg.locator('#stores-tabs [data-loja-aba="online"]').is_visible():
        await pg.click('#stores-tabs [data-loja-aba="online"]')
    row = pg.locator("#mp-lojas li.row", has=pg.locator(".r-nome", has_text="Mercado Livre")).first
    if not await row.count():
        row = pg.locator("#mp-lojas li.row", has_text="Mercado Livre").first
    await row.scroll_into_view_if_needed()
    check(await row.locator(".chip", has_text="Preço direto da loja").count() == 1, f"{width} px: em Lojas, o Preço direto da loja ({' '.join((await row.inner_text()).split())[:160]})")
    # a Amazon, com a chave ligada e sem achado na busca: a loja mandava ligar a IA
    t = " ".join((await pg.locator("#mp-lojas li.row", has_text="Amazon").first.inner_text()).split())
    check("Preço direto da loja" in t and "Sem fonte" not in t and "Ligue a IA" not in t, f"{width} px: a Amazon sem achado também diz de onde vem o preço ({t[:120]})")
    before = len(REQUESTS)
    await open_actions(row)
    await row.locator("[data-testar]").first.click()
    await waits(pg, "() => /SerpApi: \"café/.test(document.querySelector('#mp-lojas').textContent)", 60000)
    t = " ".join((await row.text_content()).split(" "))
    check("Café Solar Torrado e Moído 500 g por R$\u00a021,90" in t, f"{width} px: o Testar agora traz o exemplo pelo SerpApi, sem separar o R$ do número ({t[-260:]!r})")
    check([x[0] for x in REQUESTS[before:]] == ["mercado_libre"], f"{width} px: com uma busca do plano ({REQUESTS[before:]})")
    await row.locator("details").last.evaluate("(d) => { d.open = true; }")
    await waits(pg, "() => document.getElementById('toast').hidden", 15000)
    await row.evaluate("(e) => { e.scrollIntoView({block: 'start'}); scrollBy(0, -110); }")
    await pg.wait_for_timeout(250)
    await shot(pg, f"ml-lojas-{width}")
    return b, pg


async def main():
    with App(CFG, fetch=False, prepare=prepares, service_list=True) as app:
        async with async_playwright() as p:
            for width, dark_tone in ((320, False), (1280, False), (390, True)):
                b, pg = await one_width(app, p, width, dark_tone)
                if width != 390:
                    check(not pg.errors, f"{width} px: sem erros na página {pg.errors}")
                    await b.close()
            # desligado no cartão, a busca não pergunta mais ao Mercado Livre
            await open_more(pg, "integracoes")
            await open_sources(pg, "serp")
            await pg.click("#spMl")
            await waits(pg, "() => document.getElementById('spSt').textContent === 'Ligado: Amazon e Google Shopping.'")
            await open_more(pg, "lojas")
            if await pg.locator('#stores-tabs [data-loja-aba="online"]').is_visible():
                await pg.click('#stores-tabs [data-loja-aba="online"]')
            t = [" ".join((await pg.locator("#mp-lojas li.row", has_text=n).first.inner_text()).split()) for n in ("Mercado Livre", "Amazon")]
            check("Preço direto da loja" in t[1] and "Preço direto da loja" not in t[0] and "Sem fonte de preço" in t[0] and "Ligue a IA" not in t[0], f"e as Lojas mudam na hora ({t})")
            app.S.write_json(app.S.SERPAPI_CACHE, {})
            REQUESTS.clear()
            await pg.click('.tabbar [data-view="lista"]')
            await pg.click("#fetch")
            await waits(pg, "() => !document.getElementById('fetch').matches('.spinning, [aria-busy=\"true\"], :disabled')", 60000)
            for _ in range(200):
                if len({x[0] for x in REQUESTS}) >= 2 and not (app.api("GET", "/api/busca") or {}).get("rodando"):
                    break
                await pg.wait_for_timeout(100)
            check({x[0] for x in REQUESTS} == {"google_shopping", "amazon"}, f"desligado: só as outras duas ({sorted({x[0] for x in REQUESTS})})")
            check(not pg.errors, f"390 px: sem erros na página {pg.errors}")
            await b.close()
    summary()


asyncio.run(main())

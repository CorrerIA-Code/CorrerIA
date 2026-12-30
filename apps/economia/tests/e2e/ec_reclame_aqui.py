# EconomIA: no Comparar preço, a loja da internet é um botão com o escudo: abre a janela da loja com a nota do Reclame Aqui (a reputação, a nota de 0
# a 10, quantas reclamações, quanto resolve e a empresa) e o Abrir na loja. A do bairro continua um link. Sem certeza da empresa, «Não achei essa
# loja»; com erro, o Tentar de novo; sem a chave do SerpApi, a janela diz só desde quando o site existe (ec_new_site). 390 px escuro, 320 px claro e
# 1280 px claro. O SerpApi é de mentira.
import asyncio
import time

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_more, category, check, waits, close_dialog, page, summary, shot

OFFERS = {"versao": 2, "gerado_em": "2026-12-20T10:00:00-03:00", "lista": [], "categorias": [
    category("mercados", [("merc-solaris", "Mercado Solaris", 1.1)], offers=[
        {"id": "o-cafe", "rede": "merc-solaris", "produto": "Café Solar Tradicional 500 g", "preco_oferta": 21.9, "preco_normal": 26.9, "tipo": "promo", "tags": []}])]}
COMPARED = {"o-cafe": {"em": "2026-12-20T13:00:00+00:00", "produto": "Café Solar Tradicional 500 g", "preco": 21.9, "precos": [
    {"loja": "Loja Lume", "preco": 17.9, "equivale": 17.9, "online": True, "carrinho": True, "fonte": "https://www.lojalume.com.br/cafe/p"},
    {"loja": "Mercado Livre", "preco": 19.9, "equivale": 19.9, "online": True, "fonte": "https://www.mercadolivre.com.br/p/MLB19000001"},
    {"loja": "Loja Neblina", "preco": 21.0, "equivale": 10.5, "quantidade": 1.0, "unidade": "kg", "online": True},
    {"loja": "Mercado Aurora", "preco": 23.5, "equivale": 23.5, "fonte": "https://mercadoaurora.com.br/cafe/p"}]}}


def company(name, site, **more):
    return dict({"name": name, "shortname": "x", "website": site, "link": "https://www.reclameaqui.com.br/empresa/" + name.lower().replace(" ", "-") + "/",
                 "reputation": "Ótima", "reputation_status": "great", "reputation_score": 8.4, "solved_rate": 90.2, "complaints": 1234}, **more)


REQUESTS, ERROR = [], {"v": True}


def serpapi(p):
    q = p.query["q"][0]
    REQUESTS.append(q)
    time.sleep(0.5)  # a pessoa vê o «Procurando…»
    if q == "lojalume.com.br":
        return {"companies": [company("Loja Lume Online", "www.lojalume.com.br"), company("Lume Pneus", "lumepneus.com.br", reputation_score=2.0)]}
    if q == "mercadolivre.com.br":
        if ERROR["v"]:
            return {"error": "Your account has run out of searches."}
        return {"companies": [company("Mercado Livre", "mercadolivre.com.br", reputation="Não recomendada", reputation_status="not_recommended", reputation_score=3.9,
                                      solved_rate=0, complaints=1)]}
    return {"companies": [company("Neblina Turismo", "neblinaturismo.com.br")]}


def prepares(stores):
    stores.route_list["/serpapi"] = serpapi
    stores.sites.update({"lojalume.com.br": "2012-05-10", "mercadolivre.com.br": "1999-08-02"})


def before(S):
    S.write_json(S.OFFERS, OFFERS)
    S.write_json(S.COMPARISONS, COMPARED)
    S.write_secrets({"serpapi": {"key": "chave-serpapi"}})


OUT_MARK = """() => { const W = innerWidth, ruins = [];
  for (const e of document.querySelectorAll('#deals .cmp *, #window .window, #window-body *')) { const r = e.getBoundingClientRect();
    if (r.width && (r.right > W + 1 || r.left < -1)) ruins.push(e.className || e.tagName); }
  if (document.documentElement.scrollWidth > W) ruins.push('página ' + document.documentElement.scrollWidth);
  return ruins.slice(0, 4); }"""


async def txt(loc):
    return " ".join((await loc.inner_text()).replace("\xa0", " ").split())


async def open_offers(app, p, width, dark_tone):
    b, pg = await page(p, width=width, height=844, dark_tone=dark_tone, tap=width < 1000)
    await pg.goto(app.url)
    target = '.tabbar [data-view="ofertas"]' if width < 1000 else '#sidebar [data-lado="ofertas"]'
    await pg.locator(target).wait_for()
    await pg.click(target)
    await waits(pg, "() => document.querySelector('#deals .cmp')")
    await pg.locator("#deals .cmp-t").click()
    return b, pg


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "online"], "lista": [], "usar_ia": False}
    with App(cfg, fetch=False, prepare=prepares, before=before, service_list=True) as app:
        async with async_playwright() as p:
            for width, dark_tone in ((390, True), (320, False), (1280, False)):
                tag = f"{width} px {'escuro' if dark_tone else 'claro'}"
                app.S.write_json(app.S.RECLAME_AQUI, {})  # cada tamanho pergunta de novo
                REQUESTS.clear()
                ERROR["v"] = True
                b, pg = await open_offers(app, p, width, dark_tone)
                stores = pg.locator("#deals .cmp li")
                check([await txt(x) for x in await stores.all()] == ["Loja Lume R$ 17,90 + frete", "Mercado Livre R$ 19,90", "Loja Neblina R$ 21,00 1 kg", "Mercado Aurora R$ 23,50"],
                      f"{tag}: as lojas de sempre ({[await txt(x) for x in await stores.all()]})")
                which_ones = await stores.evaluate_all("ls => ls.map(l => l.firstElementChild.tagName + (l.querySelector('svg') ? '+escudo' : ''))")
                check(which_ones == ["BUTTON+escudo", "BUTTON+escudo", "BUTTON+escudo", "A"], f"{tag}: as da internet são botões com o escudo; a do bairro, o link ({which_ones})")
                heights = await stores.evaluate_all("ls => ls.map(l => Math.round(l.firstElementChild.getBoundingClientRect().height))")
                check(max(heights) - min(heights) <= 1 and await pg.evaluate(OUT_MARK) == [], f"{tag}: todas da mesma altura e dentro da tela ({heights}, {await pg.evaluate(OUT_MARK)})")
                await stores.last.evaluate("(l) => l.scrollIntoView({block: 'center'})")
                await pg.wait_for_timeout(200)
                await shot(pg, f"ra-lojas-{width}")

                await stores.nth(0).locator("button").click()
                await waits(pg, "() => /Procurando a loja no Reclame Aqui/.test(document.getElementById('window-body').textContent)")
                check(await txt(pg.locator("#window-heading-txt")) == "Loja Lume" and await txt(pg.locator("#window-body .notice-prod").first) == "Café Solar Tradicional 500 g R$ 17,90 + frete",
                      f"{tag}: a janela da loja, com o produto e o preço")
                check([await txt(x) for x in await pg.locator("#window-body .window-actions > *").all()] == ["Abrir na loja"], f"{tag}: enquanto procura, já dá para abrir a loja")
                await pg.locator("#window-body a.btn").focus()
                await waits(pg, "() => document.querySelector('#window-body .notice-average')")
                check(await pg.evaluate("() => document.activeElement.matches('#window-body a.btn')"), f"{tag}: a resposta que chega não tira o foco do botão")
                body = await txt(pg.locator("#window-body .window-field", has_text="Reclame Aqui"))
                check(body == "Reclame Aqui 8,4 de 10 Ótima 1.234 reclamações · resolve 90,2% Loja Lume Online · lojalume.com.br", f"{tag}: a nota, a reputação, as reclamações e a empresa ({body})")
                check(await pg.locator("#window-body .chip.seal").count() == 1, f"{tag}: a boa na cor do app")
                links = await pg.locator("#window-body .window-actions a").evaluate_all("as => as.map(a => [a.textContent, a.href, a.target, Math.round(a.getBoundingClientRect().height)])")
                check(links == [["Ver reclamações", "https://www.reclameaqui.com.br/empresa/loja-lume-online/", "_blank", 50],
                                ["Abrir na loja", "https://www.lojalume.com.br/cafe/p", "_blank", 50]], f"{tag}: os dois botões ({links})")
                check(await pg.evaluate(OUT_MARK) == [], f"{tag}: nada fora da tela {await pg.evaluate(OUT_MARK)}")
                await pg.wait_for_timeout(200)
                await shot(pg, f"ra-nota-{width}")
                await close_dialog(pg)
                await stores.nth(0).locator("button").click()
                await waits(pg, "() => document.querySelector('#window-body .notice-average')")
                check(REQUESTS == ["lojalume.com.br"], f"{tag}: a mesma loja de novo não gasta outra busca ({REQUESTS})")
                await close_dialog(pg)

                # o limite do SerpApi acabou: diz o que houve, e o Tentar de novo tenta de verdade
                await stores.nth(1).locator("button").click()
                await waits(pg, "() => document.querySelector('#window-body .hint.err')")
                error = await txt(pg.locator("#window-body .hint.err"))
                check("limite" in error and [await txt(x) for x in await pg.locator("#window-body .window-actions > *").all()] == ["Tentar de novo", "Abrir na loja"], f"{tag}: o erro diz o que houve ({error})")
                await shot(pg, f"ra-erro-{width}")
                ERROR["v"] = False
                await pg.click('#window-body [data-ra="de-novo"]')
                await waits(pg, "() => document.querySelector('#window-body .notice-average')")
                body = await txt(pg.locator("#window-body .window-field", has_text="Reclame Aqui"))
                check(body == "Reclame Aqui 3,9 de 10 Não recomendada 1 reclamação · resolve 0% Mercado Livre · mercadolivre.com.br" and await pg.locator("#window-body .chip.warn").count() == 1,
                      f"{tag}: a não recomendada em destaque ({body})")
                await shot(pg, f"ra-ruim-{width}")
                await close_dialog(pg)

                # sem certeza, nenhuma nota; e sem o endereço da loja, nenhum botão
                await stores.nth(2).locator("button").click()
                await waits(pg, "() => /Não achei essa loja no Reclame Aqui/.test(document.getElementById('window-body').textContent)")
                check(await pg.locator("#window-body .notice-average, #window-body .window-actions").count() == 0 and "Neblina Turismo" not in await txt(pg.locator("#window-body")),
                      f"{tag}: a empresa de nome parecido não aparece")
                check(await txt(pg.locator("#window-body .notice-prod")) == "Café Solar Tradicional 500 g R$ 21,00 · 1 kg", f"{tag}: o preço no tamanho da loja")
                await close_dialog(pg)
                check(not pg.errors, f"{tag}: sem erros na página {pg.errors}")

                if width == 390:  # as notas de antes: a guardada há dias diz quando foi vista, e as sem nota não inventam uma
                    g = app.S.read_json(app.S.RECLAME_AQUI, {})
                    g["lojalume.com.br"].update(em="2026-12-02T15:00:00+00:00", hora=int(time.time()) - 86400)
                    g["lojalume.com.br"]["empresa"].update(reputacao="Sem reputação", selo="no_index", nota=None, resolve=None, reclamacoes=0, site="")
                    g["mercadolivre.com.br"]["empresa"].update(reputacao="Suspensa", selo="suspended", nota=None, resolve=None, reclamacoes=None)
                    app.S.write_json(app.S.RECLAME_AQUI, g)
                    for i, wants in ((0, "Reclame Aqui Sem reputação Nenhuma reclamação · visto em 02/12 Loja Lume Online"), (1, "Reclame Aqui Suspensa Mercado Livre · mercadolivre.com.br")):
                        await stores.nth(i).locator("button").click()
                        await waits(pg, "() => document.querySelector('#window-body .notice-average')")
                        body = await txt(pg.locator("#window-body .window-field", has_text="Reclame Aqui"))
                        check(body == wants, f"{tag}: sem nota, só o que o Reclame Aqui diz ({body})")
                        await close_dialog(pg)
                    # o app fora do ar
                    await pg.route("**/api/reclame-aqui", lambda r: r.abort())
                    await stores.nth(0).locator("button").click()
                    await waits(pg, "() => document.querySelector('#window-body .hint.err')")
                    check(bool(await txt(pg.locator("#window-body .hint.err"))), f"{tag}: sem conexão, diz ({await txt(pg.locator('#window-body .hint.err'))})")
                    await close_dialog(pg)
                    # fechar antes da resposta: a janela não volta
                    await pg.unroute("**/api/reclame-aqui")
                    app.S.write_json(app.S.RECLAME_AQUI, {})
                    await stores.nth(0).locator("button").click()
                    await waits(pg, "() => /Procurando a loja/.test(document.getElementById('window-body').textContent)")
                    await close_dialog(pg)
                    await pg.wait_for_timeout(900)
                    check(await pg.locator("#window").is_hidden() and not pg.errors, f"{tag}: fechada antes da resposta, fica fechada {pg.errors}")
                    # a chave do SerpApi apagada: a janela diz só desde quando o site existe, sem falar do Reclame Aqui
                    await open_more(pg, "integracoes")
                    await waits(pg, "() => !document.getElementById('sp-delete').hidden")
                    app.api("PUT", "/api/integracoes", {"serpapi": None})
                    await pg.reload()
                    await waits(pg, "() => document.querySelector('.tabbar [data-view=\"ofertas\"]')")
                    await pg.click('.tabbar [data-view="ofertas"]')
                    await waits(pg, "() => document.querySelector('#deals .cmp')")
                    await pg.locator("#deals .cmp-t").click()
                    which_ones = await stores.evaluate_all("ls => ls.map(l => l.firstElementChild.tagName)")
                    check(which_ones == ["BUTTON", "BUTTON", "BUTTON", "A"], f"{tag}: sem a chave do SerpApi, a janela da loja continua ({which_ones})")
                    await stores.nth(0).locator("button").click()
                    await waits(pg, "() => document.querySelector('#window-body .window-field')")
                    body = await txt(pg.locator("#window-body"))
                    check(body == "Café Solar Tradicional 500 g R$ 17,90 + frete Site da loja Existe desde 10/05/2012 lojalume.com.br Abrir na loja", f"{tag}: só o site ({body})")
                    await close_dialog(pg)
                    app.api("PUT", "/api/integracoes", {"serpapi": {"key": "chave-serpapi"}})
                await b.close()


async def long_name():
    """O nome comprido de uma loja da internet não alarga a oferta: o selo do desconto ia para cima do preço, e o cartão passava da tela."""
    names = ["Mercado Livre", "Supermercado Boa Vista", "Distribuidora Boa Vista Alimentos"]
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "online"], "lista": [], "usar_ia": False}
    compared = {"o-cafe": dict(COMPARED["o-cafe"], precos=[{"loja": n, "preco": 17.9 + i, "equivale": 17.9 + i, "online": True, "carrinho": True, "quantidade": 1.0, "unidade": "kg",
                                                              "fonte": f"https://www.loja{i}.com.br/cafe"} for i, n in enumerate(names)])}

    def put(S):
        before(S)
        S.write_json(S.COMPARISONS, compared)
    with App(cfg, fetch=False, prepare=prepares, before=put, service_list=True) as app:
        async with async_playwright() as p:
            for width in (320, 390, 1280):
                b, pg = await open_offers(app, p, width, False)
                m = await pg.evaluate("""() => { const li = document.querySelector('#deals li.deal'), r = (e) => e.getBoundingClientRect(), L = r(li);
                  const p = document.createRange(); p.selectNodeContents(li.querySelector('.via')); const preco = p.getBoundingClientRect(), selo = r(li.querySelector('.off'));
                  return {sobre: !(selo.left >= preco.right || selo.top >= preco.bottom || preco.top >= selo.bottom), fora: [...li.querySelectorAll('*')].filter((e) => r(e).width && r(e).right > L.right + 1).length,
                          cortado: [...li.querySelectorAll('.i-others .i-chip')].filter((e) => e.scrollWidth > e.clientWidth + 1).length, n: li.querySelectorAll('.i-others .i-chip').length}; }""")
                check(m == {"sobre": False, "fora": 0, "cortado": 0, "n": 3} and await pg.evaluate(OUT_MARK) == [], f"{width} px, nome comprido: o selo não cobre o preço, e tudo cabe ({m})")
                await pg.evaluate("() => document.querySelector('#deals .cmp').scrollIntoView({block: 'center'})")
                await pg.wait_for_timeout(200)
                await shot(pg, f"ra-comprido-{width}")
                await b.close()


asyncio.run(main())
asyncio.run(long_name())
summary()

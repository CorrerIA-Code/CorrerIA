# EconomIA 1.13.0: Minha lista › Completa ou Resumida (fica guardada no aparelho). Na resumida, cada item é uma linha: o
# nome, o preço escolhido (a sua escolha, a melhor compra ou o mais barato) e onde comprar; um toque abre o cartão inteiro
# ali mesmo, e tocar no nome dele fecha. E, no pé de cada cartão com preço, Buscar de novo procura só aquele item.
import asyncio
import json

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, waits, page, summary, shot

OFFERS = {"versao": 2, "gerado_em": "2026-11-01T10:00:00-03:00",
           "categorias": [category("mercados", [("merc-mercado-sol", "Mercado Sol", 1.0), ("merc-atacado-norte", "Atacado Norte", 2.0)])],
           "lista": [{"produto": "Arroz 5 kg", "precos": {"merc-mercado-sol": 24.9, "merc-atacado-norte": 22.9}},
                     {"produto": "Café torrado em grãos", "precos": {"merc-mercado-sol": 81.9, "merc-atacado-norte": 95.8}}]}


async def rows(pg):
    return await pg.evaluate("""() => [...document.querySelectorAll('#wish li.item')].map(li => li.classList.contains('mini')
      ? ['mini', li.querySelector('.i-prod').textContent, (li.querySelector('.i-mini-v b') || {}).textContent || '', (li.querySelector('.i-mini-v small') || {}).textContent || '']
      : ['cartao', li.querySelector('.i-prod').textContent]).map(x => x.map(s => s.replace(/\\u00a0/g, ' ')))""")


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"],
           "lista": [{"produto": "Arroz 5 kg"}, {"produto": "Café torrado em grãos", "escolha": {"rede": "merc-atacado-norte", "q": None, "obs": ""}},
                     {"produto": "Bolacha recheada"}]}
    with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, open_items=True)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(300)
            # O Ver como (Completa ou Resumida) num cartão como o Agrupar por, com o ícone e o nome
            vis = [(await x.inner_text()).strip() for x in await pg.locator("#vis-list [data-vis]").all()]
            check(vis == ["Completa", "Resumida"], f"a escolha: Completa ou Resumida ({vis})")
            check(await pg.get_attribute('#vis-list [data-vis="completa"]', "aria-pressed") == "true", "começa na completa")
            check([x[0] for x in await rows(pg)] == ["cartao"] * 3, "completa: os cartões de sempre")
            # Buscar de novo, no pé do cartão com preço; o sem preço tem o Buscar item
            rice = pg.locator("#wish li.item", has_text="Arroz 5 kg")
            check((await rice.locator(".i-buttons .i-search-again").inner_text()).strip() == "Buscar de novo", "Buscar de novo nos botões do cartão")
            check(await pg.locator("#wish li.item", has_text="Bolacha").locator(".i-search-again").count() == 0, "o item sem preço tem o Buscar item")
            # O Buscar de novo busca só o preço daquele item, direto (o Escolher a marca é o Buscar item do sem preço)
            async with pg.expect_request(lambda r: "api/buscar-itens" in r.url and r.method == "POST") as rq:
                await rice.locator(".i-search-again").click()
            check(json.loads((await rq.value).post_data) == {"itens": ["Arroz 5 kg"]}, "procura só aquele item")
            check(await pg.locator("#window").is_hidden(), "sem abrir o Escolher a marca")
            await waits(pg, "() => !document.getElementById('fetch').disabled", 30000)
            await pg.wait_for_timeout(500)
            # a resumida
            await pg.click('#vis-list [data-vis="resumida"]')
            await pg.wait_for_timeout(300)
            ls = await rows(pg)
            check(ls == [["mini", "Arroz 5 kg", "R$ 22,90", "Atacado Norte"], ["mini", "Café torrado em grãos", "R$ 95,80", "Atacado Norte"], ["mini", "Bolacha recheada", "Sem preço", ""]],
                  f"resumida: o item, o preço (a sua escolha, no café) e onde comprar ({ls})")
            alt = await pg.evaluate("[...document.querySelectorAll('#wish li.mini')].map(li => li.getBoundingClientRect().height)")
            check(all(h <= 62 for h in alt), f"cada linha baixa ({alt})")
            check(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "nada passa da largura")
            await shot(pg, "lista-resumida")
            # um toque abre o cartão ali mesmo; tocar no nome fecha
            await pg.locator("#wish .i-mini", has_text="Café").click()
            await pg.wait_for_timeout(300)
            check([x[0] for x in await rows(pg)] == ["mini", "cartao", "mini"], "o café abre, os outros ficam resumidos")
            coffee = pg.locator("#wish li.item:not(.mini)")
            check("SUA ESCOLHA" in (await coffee.inner_text()).upper() and await coffee.locator(".i-search-again").count() == 1, "o cartão inteiro, com o Buscar de novo")
            await shot(pg, "lista-resumida-aberta")
            await coffee.locator(".i-actions [data-d=\"1\"]").click()  # um botão do cartão não fecha
            await pg.wait_for_timeout(300)
            check([x[0] for x in await rows(pg)] == ["mini", "cartao", "mini"], "os botões do cartão não fecham")
            await coffee.locator(".i-head .i-prod").click()
            await pg.wait_for_timeout(300)
            check([x[0] for x in await rows(pg)] == ["mini"] * 3, "tocar no nome fecha")
            # fica guardada no aparelho
            await pg.reload()
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(300)
            check(await pg.get_attribute('#vis-list [data-vis="resumida"]', "aria-pressed") == "true" and [x[0] for x in await rows(pg)] == ["mini"] * 3,
                  "depois de recarregar, continua resumida")
            await b.close()
            b, pg = await page(p, 320, 700, dark_tone=False)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.click('#vis-list [data-vis="resumida"]')
            await pg.wait_for_timeout(300)
            check(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "320 px: nada passa da largura")
            cutoff = await pg.evaluate("[...document.querySelectorAll('#wish .i-mini-v b')].filter(e => e.scrollWidth > e.clientWidth + 1).length")
            check(cutoff == 0, "320 px: os preços inteiros")
            await shot(pg, "lista-resumida-320")
            await b.close()
    summary()


asyncio.run(main())

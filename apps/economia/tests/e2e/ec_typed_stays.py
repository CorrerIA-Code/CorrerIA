# O que a pessoa está escrevendo numa loja ou numa oferta fica quando a tela é pintada de novo (a busca acabou, outro aparelho gravou). Com a API de
# mentira (o fake_api.py): cada novidade é uma revisão nova, que a página lê ao voltar a ela.
import asyncio

from playwright.async_api import async_playwright

from fake_api import open_addon
from base_e2e import check, open_actions, open_more, summary, waits


async def newer(pg, api, rev):
    """Outro aparelho gravou: a página volta a ficar à vista e pinta tudo com o que chegou."""
    api.state["config"] = dict(api.state["config"], rev=rev, mudou_por="CorrerIA")
    api.responses["api/rev"] = (200, {"rev": rev})
    await pg.evaluate("() => { document.getElementById('toast').textContent = ''; document.dispatchEvent(new Event('visibilitychange')); }")
    await waits(pg, "() => /Sua lista foi atualizada/.test(document.getElementById('toast').textContent)")


async def main():
    async with async_playwright() as p:
        b, pg, api = await open_addon(p, "vazio")
        await pg.click('.tabbar [data-view="ofertas"]')
        offer = pg.locator("#deals .deal").first
        await open_actions(offer)
        await offer.locator('[data-act="menu"]').click()
        await pg.click('#deals [data-act="termo"]')
        await pg.fill("#term-in", "palavra da Ana")
        await newer(pg, api, 1001)
        check(await pg.input_value("#term-in") == "palavra da Ana", f"a palavra do Nunca mostrar fica ({await pg.input_value('#term-in')})")
        await open_more(pg, "lojas")
        button = pg.locator("#stores-cats [data-site]")
        for tab in await pg.locator("#stores-tabs button").all():
            if await button.count():
                break
            await tab.click()
        await button.first.click()
        field = "#stores-cats form[data-site-form] input"
        await pg.fill(field, "www.loja.exemplo/ofertas")
        await newer(pg, api, 1002)
        check(await pg.input_value(field) == "www.loja.exemplo/ofertas", f"o site da loja fica ({await pg.input_value(field)})")
        check(not pg.errors, f"sem erro na página ({pg.errors})")
        await b.close()
    summary()


asyncio.run(main())

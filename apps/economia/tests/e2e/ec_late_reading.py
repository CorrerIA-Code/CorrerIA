# A leitura da IA que demora, com a API de mentira (o fake_api.py). Quem fecha a janela do encarte no meio dela acha a caixa pronta para outra, com o que
# foi lido, e as fotos escolhidas nesse meio tempo ficam.
import asyncio

from playwright.async_api import async_playwright

from fake_api import open_addon, in_order
from base_e2e import check, close_dialog, code_png, summary, waits

IS_READING = (200, {"status": "lendo"})


def photo(n):
    return {"name": f"foto{n}.png", "mimeType": "image/png", "buffer": code_png("7891000100103", module=2, background=(300, 220 + n))}


async def text(pg, sel):
    return (await pg.text_content(sel) or "").strip()


async def flyer(pg, api):
    api.responses["POST api/ler-encarte"] = (200, {"id": "E1"})
    api.responses["GET api/ler-lista"] = in_order(IS_READING, (200, {"status": "pronto", "ofertas": 3, "loja": "Mercado Vale", "precos": []}))
    await pg.click('.tabbar [data-view="ofertas"]')
    await pg.click("#tabAdd")
    await waits(pg, "() => !!document.querySelector('#window-body #flyer-btn')")
    await pg.set_input_files("#flyer-file", photo(1))
    await waits(pg, "() => document.querySelectorAll('#flyer-prev img').length === 1")
    await pg.fill("#flyer-store", "Mercado Vale")
    await pg.click("#flyer-read")
    await pg.set_input_files("#flyer-file", photo(2))
    await waits(pg, "() => document.querySelectorAll('#flyer-prev img').length === 2")
    await close_dialog(pg)
    await pg.wait_for_timeout(4500)
    check(await text(pg, "#flyer-msg") == "Li 3 ofertas do Mercado Vale.", f"o encarte lido com a janela fechada diz o que achou ({await text(pg, '#flyer-msg')})")
    check(await pg.locator("#flyer-prev img").count() == 1, f"a foto escolhida durante a leitura fica ({await pg.locator('#flyer-prev img').count()})")
    check(await pg.locator("#flyer-read").is_enabled(), "e o Ler com IA fica livre para ela")


async def main():
    async with async_playwright() as p:
        b, pg, api = await open_addon(p, "vazio")
        await flyer(pg, api)
        check(not pg.errors, f"sem erro na página ({pg.errors})")
        await b.close()
    summary()


asyncio.run(main())

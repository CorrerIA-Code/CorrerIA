# EconomIA: as fotos lidas pela IA (a lista de compras, os prints dos cupons e o encarte). Escolhidas várias de uma vez, todas chegam no tamanho em que
# dá para ler, e não só a primeira. Imagens geradas aqui.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, code_png, new_entry, open_more, page, summary, waits

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "lista": [], "categorias": [category("mercados", [("merc-solaris", "Mercado Solaris", 0.8)])]}
CONFIG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Café 500 g"}]}
SIZES = "(id) => [...document.querySelectorAll('#' + id + ' .photo-th img')].map((i) => [i.naturalWidth, i.naturalHeight])"


def photos(n):
    return [{"name": f"foto{i}.png", "mimeType": "image/png", "buffer": code_png("7891234567895", background=(300, 200), height=60, module=2, seed=i)} for i in range(1, n + 1)]


async def chosen(pg, field, preview):
    await pg.set_input_files(field, photos(3))
    await waits(pg, f"() => {{ const l = [...document.querySelectorAll('#{preview} .photo-th img')]; return l.length === 3 && l.every((i) => i.complete); }}")
    return await pg.evaluate(SIZES, preview)


async def main():
    with App(CONFIG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await waits(pg, "() => document.querySelectorAll('#wish .item').length === 1")
            await new_entry(pg)
            sizes = await chosen(pg, "#photo-file", "photo-prev")
            check(sizes == [[300, 200]] * 3, f"a lista de compras: as três fotos inteiras ({sizes})")
            await pg.keyboard.press("Escape")
            await open_more(pg, "lojas")
            sizes = await chosen(pg, "#coupon-file", "coupon-prev")
            check(sizes == [[300, 200]] * 3, f"os cupons: os três prints inteiros ({sizes})")
            await pg.evaluate("() => document.querySelector('.tabbar [data-view=\"ofertas\"]').click()")
            sizes = await chosen(pg, "#flyer-file", "flyer-prev")
            check(sizes == [[300, 200]] * 3, f"o encarte: as três fotos inteiras ({sizes})")
            await b.close()
    summary()


asyncio.run(main())

"""O telefone, o horário, a carteirinha e o vale de uma loja, na tela: escrever, mostrar no caixa e ficar só onde passa o vale."""
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_have, open_more, category, check, close_dialog, page, summary, waits

CFG = {"rev": 1, "cep": CEP, "categorias": ["mercados"], "raio_km": 5, "lista": [{"produto": "Café Aurora 500 g", "compras": []}], "roteiro": {"paradas": 1}}
OFFERS = {"versao": 2, "gerado_em": "2026-10-20T10:00:00-03:00", "categorias": [category("mercados", [("merc-sol", "Mercado Sol", 0.8), ("merc-lua", "Mercado Lua", 1.1)])],
          "lista": [{"produto": "Café Aurora 500 g", "precos": {"merc-sol": 18, "merc-lua": 15}}]}


async def main():
    with App(CFG, fetch=False, before=lambda s: s.write_json(s.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await open_more(pg, "lojas")
            row = pg.locator("#stores-cats li.row", has_text="Mercado Sol")
            await row.locator(".opener-actions").click()
            await row.locator("[data-contact]").click()
            await pg.fill("#contact-phone", "11 5555-0101")
            await pg.fill("#contact-week", "de tarde")
            await pg.click("#contact-form .btn")
            check("Não entendi esse horário" in await pg.inner_text("#toast") and await pg.is_visible("#contact-form"), "o horário que não se entende não é guardado")
            for day in ("week", "sab", "dom", "fer"):
                await pg.fill(f"#contact-{day}", "24 horas")
            await pg.click("#contact-form .btn")
            await waits(pg, "() => document.getElementById('window').hidden")
            check("Aberta 24 horas" in await row.inner_text() and await row.locator('a[href="tel:+551155550101"]').count() == 1, "a loja diz que está aberta, com o telefone")
            # o vale e a carteirinha, na mesma janela
            await open_have(pg, "merc-sol")
            await pg.click('[data-have-part="voucher"]')
            await pg.click('#voucher-names [data-name="Alimentação"]')
            await pg.click("#voucher-form .btn")
            await pg.wait_for_selector("#window .have-form")
            await pg.click('[data-have-part="card"]')
            await pg.fill("#card-number", "7891000315507")
            await pg.click("#card-form .btn[type=submit]")
            await pg.wait_for_selector("#window .have-form .card-code rect")
            await close_dialog(pg)
            await pg.wait_for_timeout(600)
            kept = app.saved_config()["lojas"]
            check(kept["cartoes"] == {"merc-sol": {"numero": "7891000315507"}} and kept["vales"] == {"merc-sol": ["Alimentação"]}, f"gravados ({kept})")
            check("Carteirinha, vale Alimentação" in await row.locator(".store-have").inner_text(), "a linha da loja junta os dois")
            # no Roteiro, a mais barata; só onde passa o vale, a outra, com a carteirinha
            await pg.click('.tabbar [data-view="roteiro"]')
            check("Mercado Lua" in await pg.inner_text("#route-result"), "sem o vale, a mais barata")
            await pg.click("#h-rotprep button")
            await pg.click('#route-voucher [data-voucher="Alimentação"]')
            check("Mercado Sol" in await pg.inner_text("#route-result .stops"), "só onde passa o vale")
            await pg.click("#route-result [data-card]")
            box = await pg.locator("#window .card-code svg").bounding_box()
            check(box["width"] > 280 and box["height"] >= 140, f"o código bem grande ({box})")
            await close_dialog(pg)
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()
    summary()


asyncio.run(main())

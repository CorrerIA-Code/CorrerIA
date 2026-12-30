# EconomIA 1.14.0: a quantidade de cada item (o − e o + no começo dos botões do cartão, de 1 a 99): o preço mostra o total
# e "2 × R$ …", a economia e o roteiro contam a quantidade, a lista resumida também, e fica guardada. Lojas e preços inventados.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary, shot

OFFERS = {"versao": 2, "gerado_em": "2026-11-01T10:00:00-03:00",
           "categorias": [category("mercados", [("merc-mercado-sol", "Mercado Sol", 1.0), ("merc-atacado-norte", "Atacado Norte", 2.0)])],
           "lista": [{"produto": "Café torrado em grãos", "precos": {"merc-mercado-sol": 81.9, "merc-atacado-norte": 95.8}},
                     {"produto": "Arroz 5 kg", "precos": {"merc-mercado-sol": 24.9, "merc-atacado-norte": 22.9}}]}


def cleaned(s):
    return " ".join(s.replace("\xa0", " ").split())


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Café torrado em grãos"}, {"produto": "Arroz 5 kg"}]}
    with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, open_items=True)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(300)
            coffee = pg.locator("#wish li.item", has_text="Café torrado")
            check(cleaned(await coffee.locator(".quantity").inner_text()) == "− 1 +" and await coffee.locator('.quantity [data-d="-1"]').is_disabled(), "começa em 1, sem o −")
            hs = await coffee.evaluate("li => ['.quantity', '[data-comprei]'].map(s => li.querySelector(s).getBoundingClientRect()).map(r => [Math.round(r.width), Math.round(r.height)])")
            check(len({tuple(x) for x in hs}) == 1, f"o − e o + do mesmo tamanho do Comprei hoje ({hs})")
            check(await coffee.locator(".i-save").count() == 0, "1.130.0: sem o «economia de …» ao lado do nome")
            await coffee.locator('.quantity [data-d="1"]').click()
            await pg.wait_for_timeout(400)
            coffee = pg.locator("#wish li.item", has_text="Café torrado")
            check(cleaned(await coffee.locator(".quantity b").inner_text()) == "2", "o + soma um")
            check([i.get("qtd") for i in app.saved_config()["lista"]] == [2, None], f"fica guardada ({app.saved_config()['lista']})")
            await pg.reload()  # A quantidade continua depois de abrir de novo (a 1.14.0 perdia)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(300)
            coffee = pg.locator("#wish li.item", has_text="Café torrado")
            check(cleaned(await coffee.locator(".quantity b").inner_text()) == "2", "depois de abrir de novo, continua 2")
            box = cleaned(await coffee.locator(".i-best .via").inner_text())
            check(box == "R$ 163,80 2 × R$ 81,90", f"o preço: o total e 2 × o de um ({box})")
            await coffee.locator(".i-actions").scroll_into_view_if_needed()
            await coffee.screenshot(path=__import__("os").path.join(__import__("base_e2e").SHOTS, "quantidade.png"))
            # o roteiro conta a quantidade: 2 cafés e 1 arroz no Mercado Sol (a parada no Atacado Norte economizaria só R$ 2,00)
            await pg.click('.tabbar [data-view="roteiro"]')
            await pg.wait_for_timeout(400)
            await pg.click('#route-stops [data-v="2"]')
            await pg.wait_for_timeout(400)
            total = cleaned(await pg.locator("#route-result .route-total .via").inner_text())
            check(total == "R$ 188,70", f"o total do roteiro com 2 cafés: 2 × 81,90 + 24,90 ({total})")
            rows = [cleaned(x) for x in await pg.locator("#route-result .stop li").all_inner_texts()]
            check("2 × Café torrado em grãos R$ 163,80" in rows, f"a linha do café no roteiro ({rows})")
            # a resumida: o total e onde
            await pg.click('.tabbar [data-view="lista"]')
            await pg.click('#vis-list [data-vis="resumida"]')
            await pg.wait_for_timeout(300)
            mini = cleaned(await pg.locator("#wish li.mini", has_text="Café").inner_text())
            check(mini.endswith("R$ 163,80 2 × · Mercado Sol"), f"a resumida: o total, a quantidade e onde ({mini})")
            await pg.click('#vis-list [data-vis="completa"]')
            await pg.wait_for_timeout(300)
            # o − volta para 1 e tira a quantidade dos dados
            await pg.locator("#wish li.item", has_text="Café torrado").locator('.quantity [data-d="-1"]').click()
            await pg.wait_for_timeout(400)
            check("qtd" not in app.saved_config()["lista"][0], "de volta a 1: sem a quantidade guardada")
            check(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "nada passa da largura")
            await b.close()
            b, pg = await page(p, 320, 700, dark_tone=False)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(300)
            check(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "320 px: nada passa da largura")
            await shot(pg, "quantidade-320")
            await b.close()
    summary()


asyncio.run(main())

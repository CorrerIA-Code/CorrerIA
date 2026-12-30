# Opções › quantas páginas, folhetos e encartes a IA lê: os prontos, o Sem limite e o Outro; o que fica guardado; com a opção ou a IA desligada, somem.
# E, em Lojas, quantas páginas do folheto foram lidas. Tudo inventado.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, open_more, page, shot, summary, waits, was_saved

CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Café Sol 500 g"}]}
OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "lista": [], "categorias": [category("mercados", [
    ("merc-solaris", "Supermercado Solaris", 1.2, {"fontes": ["Encarte"], "folheto": "https://folhetos.exemplo/1", "folheto_ate": "2099-12-12", "folheto_lidas": [12, 30]})])]}
SEEN = "(id) => { const e = document.getElementById(id); return !!e && e.getClientRects().length > 0; }"
PICKED = "(id) => document.querySelector('#' + id + ' [aria-pressed=\"true\"]').textContent.trim()"


async def main():
    with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            for width in (390, 320, 1280):
                app.S.write_config(dict(CFG))
                b, pg = await page(p, width, 900, tap=width < 1000)
                await pg.goto(app.url)
                await open_more(pg, "opcoes", computer=width > 1000)
                await waits(pg, "() => document.querySelectorAll('#option-flyer-pages .pick').length === 4")
                check([await pg.evaluate(PICKED, i) for i in ("option-flyer-pages", "option-flyers-each", "option-site-flyers")] == ["12 páginas", "3 lojas", "2 lojas"], f"[{width}] o de sempre vem marcado")
                await shot(pg, f"read-limits-{width}")
                await pg.locator("#option-flyer-pages .pick", has_text="Sem limite").click()
                check(await was_saved(app, lambda c: c["opcoes"].get("folheto_paginas") == 0), f"[{width}] Sem limite fica guardado")
                await pg.locator("#option-flyers-each .pick", has_text="Outro").click()
                await pg.fill("#option-flyers-each-n", "7")
                await pg.keyboard.press("Enter")
                check(await was_saved(app, lambda c: c["opcoes"].get("folhetos_busca") == 7), f"[{width}] Outro: 7 lojas")
                await pg.fill("#option-flyers-each-n", "999")
                await pg.keyboard.press("Enter")
                check(await pg.inner_text("#option-flyers-each-strip") == "De 1 a 200 lojas.", f"[{width}] fora da faixa, a tela diz qual é")
                await pg.reload()
                await open_more(pg, "opcoes", computer=width > 1000)
                await waits(pg, "() => document.querySelectorAll('#option-flyer-pages .pick').length === 4")
                check([await pg.evaluate(PICKED, "option-flyer-pages"), await pg.input_value("#option-flyers-each-n")] == ["Sem limite", "7"], f"[{width}] ao abrir de novo, o escolhido")
                await pg.locator("#option-flyer-pages .pick", has_text="12 páginas").click()
                check(await was_saved(app, lambda c: "folheto_paginas" not in c["opcoes"]), f"[{width}] o de início não fica guardado")
                for sw, box in (("#option-leaflets", "leaflets-op"), ("#option-flyers", "flyers-op")):
                    await pg.locator(sw).click()
                    check(not await pg.evaluate(SEEN, box), f"[{width}] {sw} desligado: os campos dele somem")
                    await pg.locator(sw).click()
                    check(await pg.evaluate(SEEN, box), f"[{width}] {sw} ligado: voltam")
                check(await pg.evaluate("() => document.documentElement.scrollWidth <= innerWidth"), f"[{width}] nada passa da largura")
                await open_more(pg, "lojas", computer=width > 1000)
                await waits(pg, "() => document.body.innerText.includes('12 de 30 páginas lidas')")
                check(True, f"[{width}] a loja diz quantas páginas foram lidas")
                await b.close()
    summary()

asyncio.run(main())

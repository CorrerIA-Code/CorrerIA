# Os campos de texto que aumentam puxando o canto (o page/text-areas.js, igual nos 8 apps), além do ec_example: dentro
# do Shadow DOM (as telas em Lit), o campo que cresce sozinho (data-size="off") fica de fora, e sem como guardar (a
# navegação privada) ou sem o ResizeObserver a página segue sem erro. Na página sozinha (o modo exemplo do ec_example):
# nenhum servidor nem porta.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import check, waits, new_entry, page, summary
from ec_example import PAGE, URL, open_

async def pull(pg, target, dy=60):
    """Puxa o canto do campo com o mouse."""
    bx = await target.bounding_box()
    await pg.mouse.move(bx["x"] + bx["width"] - 3, bx["y"] + bx["height"] - 3)
    await pg.mouse.down()
    await pg.mouse.move(bx["x"] + bx["width"] - 3, bx["y"] + bx["height"] - 3 + dy, steps=5)
    await pg.mouse.up()
    return bx["height"]


async def main():
    async with async_playwright() as p:
        b, pg = await open_(p)
        # ----- dentro do Shadow DOM: o campo também aumenta e o tamanho fica guardado -----
        await pg.evaluate("""() => { const h = document.createElement('div'); h.id = 'tHost'; h.style.cssText = 'position:fixed;top:120px;left:20px;z-index:99;background:#fff';
            document.body.appendChild(h); const r = h.attachShadow({mode: 'open'});
            r.innerHTML = '<textarea id="tObs" rows="2" style="width:300px">Ana</textarea><textarea data-size="off" id="tSo" rows="2"></textarea>'; }""")
        await pg.wait_for_timeout(200)
        styles = await pg.evaluate("() => { const r = document.getElementById('tHost').shadowRoot; return [r.getElementById('tObs').style.resize, r.getElementById('tSo').style.resize]; }")
        check(styles == ["vertical", ""], f"no Shadow DOM, o campo aumenta pelo canto; o que cresce sozinho fica de fora ({styles})")
        before = await pull(pg, pg.locator("#tHost >> #tObs"))
        await waits(pg, "() => Object.keys(localStorage).some((k) => k.startsWith('textareas:') && k.endsWith(':tObs'))")
        after = (await pg.locator("#tHost >> #tObs").bounding_box())["height"]
        check(after > before + 40, f"puxar o canto aumenta o campo do Shadow DOM, e o tamanho fica guardado ({round(before)} → {round(after)})")
        check(pg.errors == [], f"sem erros na página ({pg.errors})")
        await b.close()

        # ----- sem como guardar (navegação privada) e sem o ResizeObserver: a página segue -----
        b, pg = await page(p)
        await pg.context.add_init_script(script="""Storage.prototype.getItem = function (k) { if (String(k).startsWith('textareas:')) throw new Error('privada'); return null; };
            Storage.prototype.setItem = function (k) { if (String(k).startsWith('textareas:')) throw new Error('privada'); };""")
        with open(PAGE, "rb") as f:
            html = f.read()
        await pg.context.route(URL + "**", lambda r: r.fulfill(body=html, content_type="text/html") if r.request.url.rstrip("/") == URL.rstrip("/") else r.fulfill(status=404, body=""))
        await pg.goto(URL)
        await waits(pg, "() => !document.getElementById('banner').hidden")
        await new_entry(pg)
        await pg.click("#text-btn")
        await pg.locator("#fotoTxt").evaluate("(t) => t.scrollIntoView({block: 'center'})")
        before = await pull(pg, pg.locator("#fotoTxt"))
        await pg.wait_for_timeout(700)
        after = (await pg.locator("#fotoTxt").bounding_box())["height"]
        check(after > before + 40 and pg.errors == [], f"sem como guardar, o campo aumenta e nada quebra ({round(before)} → {round(after)}, {pg.errors})")
        await b.close()

        b, pg = await page(p)
        await pg.context.add_init_script(script="delete window.ResizeObserver;")
        await pg.context.route(URL + "**", lambda r: r.fulfill(body=html, content_type="text/html") if r.request.url.rstrip("/") == URL.rstrip("/") else r.fulfill(status=404, body=""))
        await pg.goto(URL)
        await waits(pg, "() => !document.getElementById('banner').hidden")
        await new_entry(pg)
        await pg.click("#text-btn")
        check(await pg.locator("#fotoTxt").evaluate("(t) => t.style.resize") == "vertical" and pg.errors == [],
              f"sem o ResizeObserver (um navegador antigo), o campo ainda aumenta pelo canto ({pg.errors})")
        await b.close()
    summary()


if __name__ == "__main__":
    asyncio.run(main())

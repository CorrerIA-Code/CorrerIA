"""Na tela Itens (#/itens), a linha de cada item tem o Pôr à venda, como nos Bens e no cômodo; à venda, o ⋯ no celular (Vendido, Alterar venda, Tirar
da venda, com o Desfazer) e os três com o nome no computador. O Buscar continua só com os links. A casa de teste, inventada."""
from e2e_lib import OVERFLOW, main

VISIBLE_ONES = "(sel) => [...document.querySelectorAll(sel + ' .iacts .ai-b')].filter(b => b.offsetParent).map(b => b.dataset.act)"


def txt(s):
    return " ".join((s or "").split())


async def body(r, p):
    r.start()
    living_room = [i for i in r.data()["items"] if i["room"] == "sala"]
    one, two = living_room[0]["id"], living_room[1]["id"]

    def item(k):
        return next((i for i in r.data()["items"] if i["id"] == k), None)

    def row(k):
        return f'#results li.ai-li:has(> a.irow[href="#/i/{k}"])'

    b = await r.browser(p)
    ctx, pg = await r.page(b, "cel", "light")
    await r.open(pg, "#/itens", "#results .ai-li")
    r.eq(await pg.evaluate(VISIBLE_ONES, row(one)), ["venda-por"], "no celular, o Pôr à venda na linha (só o ícone)")
    r.eq(await pg.get_attribute(f'{row(one)} [data-act="venda-por"]', "aria-label"), "Pôr à venda", "com o nome para o leitor de tela")
    r.eq(await pg.locator(f'{row(one)} > a.irow').get_attribute("href"), f"#/i/{one}", "o toque no nome continua abrindo a ficha")
    r.check(await pg.evaluate(OVERFLOW), "a tela Itens cabe na largura")
    await pg.click(f'{row(one)} [data-act="venda-por"]')
    await pg.wait_for_selector("dialog.modal [data-vp]")
    r.eq(txt(await pg.text_content("dialog.modal .dlg-h h2")), "Pôr à venda", "a janela de sempre")
    await pg.fill("#sale-price-value", "123")
    await pg.click("dialog.modal [data-ok]")
    await pg.locator(".toast", has_text="À venda").wait_for(timeout=6000)
    r.eq(item(one)["sale"].get("price"), 123, "à venda, com o preço de venda")
    await pg.wait_for_selector(f'{row(one)} [data-act="venda-vendido"]')
    r.eq(await pg.evaluate(VISIBLE_ONES, row(one)), ["venda-vendido", "venda-por", "venda-tirar"], "à venda, os três embaixo do item (1.211.0: sem o ⋯)")
    r.eq(await pg.locator(f'{row(one)} .sale-tag').count(), 1, "e a etiqueta À venda")
    await r.shot(pg, "itens-venda-384")
    # o Tirar da venda, com o Desfazer
    writes = []
    pg.on("request", lambda q: writes.append(q.url) if q.method == "PUT" else None)
    await pg.evaluate("(sel) => { const b = document.querySelector(sel); b.click(); b.click(); }", f'{row(one)} [data-act="venda-tirar"]')
    await pg.locator(".toast", has_text="Fora da venda").wait_for(timeout=6000)
    await pg.wait_for_timeout(300)
    r.eq(len(writes), 1, "dois toques em Tirar da venda: um pedido só (o segundo era recusado, como se fosse de outro aparelho)")
    r.check("sale" not in item(one), "Tirar da venda")
    await pg.wait_for_selector(f'{row(one)} [data-act="venda-por"]')
    await pg.locator(".toast button", has_text="Desfazer").click()
    await pg.wait_for_timeout(700)
    r.eq(item(one)["sale"].get("price"), 123, "o Desfazer põe à venda de novo")
    # o Buscar sem os botões da venda: só o lápis, escondido no celular estreito (a ficha tem o Editar)
    await r.open(pg, "#/buscar", "#results .irow")
    r.eq(await pg.locator("#results [data-act^='venda']").count(), 0, "o Buscar sem os botões da venda")
    r.eq(await pg.evaluate(VISIBLE_ONES, "#results li.ai-li:first-child"), [], "no celular, a linha do Buscar sem o lápis")
    await ctx.close()

    # no computador largo (a lista em duas colunas): os três com o nome num item à venda, o Pôr à venda só com o ícone nos outros, e o lápis no fim
    r.api("PUT", f"api/items/{two}", {"sale": True})
    ctx, pg = await r.page(b, "largo", "dark")
    await r.open(pg, "#/itens", "#results .ai-li")
    r.eq(await pg.evaluate(VISIBLE_ONES, row(two)), ["venda-vendido", "venda-por", "venda-tirar", "item-edit"], "no computador largo, os três na linha (sem o ⋯) e o lápis")
    r.eq(await pg.evaluate(f"[...document.querySelectorAll('{row(two)} .ai-b.ai-lg')].map(b => [b.getAttribute('aria-label'), getComputedStyle(b.querySelector('.ai-t')).display, Math.round(b.getBoundingClientRect().width)])"),
         [["Vendido", "none", 40], ["Alterar venda", "none", 40], ["Tirar da venda", "none", 40]], "só com o ícone, com o nome para o leitor de tela")
    another = living_room[2]["id"]
    pv = f'{row(another)} [data-act="venda-por"]'
    r.eq(await pg.evaluate(f"(b => [getComputedStyle(b.querySelector('.ai-t')).display, Math.round(b.getBoundingClientRect().width), b.getAttribute('aria-label')])(document.querySelector('{pv}'))"),
         ["none", 40, "Pôr à venda"], "o Pôr à venda só com o ícone, redondo, com o nome para o leitor de tela")
    await r.shot(pg, "itens-venda-pc")
    await ctx.close()
    # num computador comum (1280 px, a lista também em duas colunas): os três direto na linha, sem o ⋯
    ctx, pg = await r.page(b, "pc", "light")
    await r.open(pg, "#/itens", "#results .ai-li")
    r.eq(await pg.evaluate(VISIBLE_ONES, row(two)), ["venda-vendido", "venda-por", "venda-tirar", "item-edit"], "[1280] os três na linha, sem o ⋯")
    r.check(await pg.evaluate(OVERFLOW), "[1280] nada passa da largura")
    await r.shot(pg, "itens-venda-1280")
    await ctx.close()
    await b.close()


main("itens_venda", body)

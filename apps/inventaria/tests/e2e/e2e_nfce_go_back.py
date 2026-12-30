"""A janela que o Adicionar abre (a Nota fiscal, o Adicionar consumível) fica com a entrada do Adicionar no histórico, posta no toque, em vez de uma
nova posta depois do voltar, que o Chrome pula (aí o Voltar saía do app). O Voltar fecha a janela e fica no app; o seguinte não sai para trás do
app."""
from e2e_lib import INV_FAKE, main


async def body(r, p):
    r.start(search=False)
    r.app.request("PUT", "api/settings", {"consumiveis": True})
    b = await r.browser(p)
    ctx, pg = await r.page(b, "cel", "dark", without_csp=True)
    await r.on_the_inside(pg, "#/", "#view")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")
    await pg.evaluate("""() => window.F('GET', '^api/nfce/estado$', { chrome: { disponivel: false }, gerencia: { ligado: false }, pendentes: [], ia_on: false })""")
    for go, sel in (("cupom", "dialog[open] .nfce-modal, dialog[open].nfce-modal"), ("cons", "dialog[open] #f-name, dialog[open] [name=name]")):
        before = await pg.evaluate("history.length")
        await pg.click(".tabbar .plus")
        await pg.wait_for_selector("[data-go]", timeout=4000)
        with_menu = await pg.evaluate("history.length")
        await pg.click(f'dialog[open] [data-go="{go}"]')
        await pg.wait_for_selector(sel, state="attached", timeout=5000)
        await pg.wait_for_timeout(800)
        st = await pg.evaluate("[history.length, history.state && history.state.invModal, document.querySelectorAll('dialog[open]').length]")
        r.eq(st, [with_menu, 1, 1], f"{go}: a janela no lugar do Adicionar, com a entrada dele (o histórico {before} → {with_menu} → {st[0]})")
        await pg.go_back()
        await pg.wait_for_timeout(900)
        r.eq(await pg.evaluate("document.querySelectorAll('dialog[open]').length"), 0, f"{go}: o Voltar fecha a janela")
        r.check("#/" in pg.url and await pg.locator("#view").count() == 1, f"{go}: e fica no app ({pg.url})")
        r.eq(await pg.evaluate("history.state && history.state.invModal"), None, f"{go}: sem entrada sobrando")
    await ctx.close()
    await b.close()


main("nfce_voltar", body)

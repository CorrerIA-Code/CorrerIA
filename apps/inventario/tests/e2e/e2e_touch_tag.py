"""A etiqueta de encostar (NFC) de um cômodo e de uma zona: fora do aplicativo do Android, o que falta; nele (de mentira), o Ler agora, o Gravar por
cima, o NFC desligado, o Tirar com o Desfazer e a que era de outro lugar. A casa de teste (inventada)."""
import urllib.parse

from e2e_lib import OVERFLOW, SIZES, main

SIZES.setdefault("c390", (390, 844, True))
D = "dialog.modal"
A, B = "etiqueta-de-teste-000a", "etiqueta-de-teste-000b"
# o que o aplicativo põe em cada página (android/phone, pagina.js): answer(r) responde o pedido mais novo
PHONE = """window.asked = []; window.CorreriaNfc = {
  read: (d) => (window.asked.push(d), new Promise((ok) => (window.answer = ok))),
  cancel: () => window.asked.push('cancel'), openSettings: () => window.asked.push('settings') };"""
BUTTONS = f"[...document.querySelectorAll('{D} .dlg-f .btn')].map((b) => b.textContent.trim())"


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"zones": True})
    b = await r.browser(p)
    hint = lambda pg: pg.text_content(f"{D} [data-tag-hint]")  # noqa: E731
    tags = lambda room: next(x for x in r.data()["rooms"] if x["id"] == room).get("etiquetas", [])  # noqa: E731

    async def opens(pg, hash_="#/c/cozinha"):
        await r.open(pg, hash_, ".rhead-acts")
        await pg.click('.rhead-acts [data-act="touch-tag"]')
        await pg.wait_for_selector(f"{D} [data-tag-f] .btn")

    async def says(pg, text, what):
        await pg.wait_for_function("(t) => [...document.querySelectorAll('.toast .tmsg')].some((x) => x.textContent === t)", arg=text)
        r.check(True, what)

    # -- num navegador: diz que precisa do aplicativo, e cabe em qualquer largura
    for size, scheme in (("c390", "light"), ("estreito", "dark"), ("pc", "light")):
        ctx, pg = await r.page(b, size, scheme)
        await r.open(pg, "#/c/cozinha", ".rhead-acts")
        r.check(await pg.evaluate("[...document.querySelectorAll('.rhead-acts .btn')].every((x) => x.offsetHeight >= 50 && x.scrollWidth <= x.clientWidth + 1)"), f"[{size}] os três botões inteiros")
        r.check(await pg.evaluate(OVERFLOW), f"[{size}] o cômodo cabe")
        await r.shot(pg, f"comodo-{size}")
        await opens(pg)
        r.eq(await hint(pg), "Encostar o celular numa etiqueta NFC abre a lista deste lugar, como o QR Code. Para usar, abra no aplicativo CorrerIA do Android.", f"[{size}] o que falta")
        r.eq(await pg.evaluate(BUTTONS), ["Entendi"], f"[{size}] só o Entendi")
        r.check(await pg.evaluate(OVERFLOW), f"[{size}] a janela cabe")
        await r.shot(pg, f"fora-{size}")
        await pg.click(f"{D} .dlg-f [data-x]")
        await pg.wait_for_selector(D, state="detached")
        await ctx.close()

    # -- no aplicativo: a zona, a etiqueta que já tem outra coisa e a gravada
    ctx, pg = await r.page(b, "c390", "light", init=PHONE)
    await opens(pg)
    r.eq([await hint(pg), await pg.evaluate(BUTTONS)], ["Encoste o celular numa etiqueta NFC para ela abrir a lista deste lugar.", ["Ler agora"]], "pronto para ler")
    await pg.click(f'{D} [data-tag-place="Geladeira"]')
    await pg.click(f'{D} [data-tag-act="read"]')
    r.eq([await hint(pg), await pg.evaluate(BUTTONS)], ["Encoste o celular na etiqueta e segure um instante.", ["Cancelar"]], "à espera da etiqueta")
    await r.shot(pg, "lendo")
    await pg.evaluate("window.answer({ estado: 'outra' })")
    await pg.wait_for_selector(f'{D} [data-tag-act="press"]')
    r.eq(await pg.evaluate(BUTTONS), ["Cancelar", "Gravar por cima"], "pergunta antes de gravar por cima")
    await r.shot(pg, "outra-coisa")
    await pg.click(f'{D} [data-tag-act="press"]')
    r.eq(await pg.evaluate("window.asked"), [{"known": [], "replace": False}, {"known": [], "replace": True}], "o que a tela pediu ao aplicativo")
    await pg.evaluate("(c) => window.answer({ codigo: c })", A)
    await says(pg, "Etiqueta ligada", "ligada")
    r.eq([await hint(pg), await pg.evaluate(BUTTONS), tags("cozinha")], ["Encostar o celular na etiqueta abre a lista deste lugar.", ["Tirar"], [{"codigo": A, "zona": "Geladeira"}]], "a etiqueta é da zona")

    # -- a mesma etiqueta em outro lugar diz de onde ela era
    await pg.keyboard.press("Escape")
    await pg.wait_for_selector(D, state="detached")
    await opens(pg, "#/c/sala")
    await pg.click(f'{D} [data-tag-act="read"]')
    r.eq((await pg.evaluate("window.asked"))[-1], {"known": [A], "replace": False}, "o aplicativo sabe quais já são daqui")
    await pg.evaluate("(c) => window.answer({ codigo: c })", A)
    await says(pg, "Etiqueta ligada; antes era de Geladeira, em Cozinha", "de quem ela era")
    r.eq([tags("cozinha"), tags("sala")], [[], [{"codigo": A, "zona": ""}]], "um lugar só")
    await pg.click(f'{D} [data-tag-act="remove"]')
    await says(pg, "Etiqueta tirada", "tirada")
    r.eq(tags("sala"), [], "saiu do cômodo")
    await pg.click(".toast button")
    await pg.wait_for_selector(f'{D} [data-tag-act="remove"]')
    r.eq(tags("sala"), [{"codigo": A, "zona": ""}], "o Desfazer liga de novo")

    # -- o NFC desligado, o erro, ninguém encostou, e a leitura que para
    await pg.click(f'{D} [data-tag-act="remove"]')
    await pg.wait_for_selector(f'{D} [data-tag-act="read"]')
    await pg.click(f'{D} [data-tag-act="read"]')
    await pg.evaluate("window.answer({ estado: 'desligado' })")
    await pg.wait_for_selector(f'{D} [data-tag-act="press"]')
    r.eq([await hint(pg), await pg.evaluate(BUTTONS)], ["O NFC deste celular está desligado.", ["Cancelar", "Ligar o NFC"]], "leva ao ajuste")
    await pg.click(f'{D} [data-tag-act="press"]')
    await pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    r.eq((await pg.evaluate("window.asked"))[-2:], ["settings", {"known": [], "replace": False}], "de volta do ajuste, já pode encostar")
    await pg.evaluate("window.answer({ erro: 'A etiqueta saiu antes da hora.' })")
    await says(pg, "A etiqueta saiu antes da hora.", "o erro do aplicativo")
    await pg.click(f'{D} [data-tag-act="read"]')
    await pg.evaluate("window.answer({})")
    await says(pg, "Nenhuma etiqueta encostada em 1 minuto", "ninguém encostou")
    await pg.click(f'{D} [data-tag-act="read"]')
    await pg.click(f'{D} [data-tag-act="cancel"]')
    r.eq([(await pg.evaluate("window.asked"))[-1], await pg.evaluate(BUTTONS)], ["cancel", ["Ler agora"]], "o Cancelar para a leitura")
    await pg.click(f'{D} [data-tag-act="read"]')
    zone = await pg.get_attribute(f"{D} [data-tag-place]:nth-child(2)", "data-tag-place")
    await pg.click(f"{D} [data-tag-place]:nth-child(2)")
    r.eq((await pg.evaluate("window.asked"))[-1], "cancel", "trocar de lugar para a leitura")
    await pg.click(f'{D} [data-tag-act="read"]')
    await pg.keyboard.press("Escape")
    await pg.wait_for_selector(D, state="detached")
    r.eq((await pg.evaluate("window.asked"))[-1], "cancel", "fechar a janela também")

    # -- pela tela da zona, a escolha já vem nela; e a etiqueta que o servidor recusa
    await opens(pg, f"#/c/sala?zona={urllib.parse.quote(zone)}")
    r.eq(await pg.get_attribute(f"{D} [data-tag-place].on", "data-tag-place"), zone, "a zona já escolhida")
    await pg.route("**/api/rooms/*/etiqueta", lambda route: route.fulfill(status=404, json={"error": "Esta zona não existe mais neste cômodo."}))
    await pg.click(f'{D} [data-tag-act="read"]')
    await pg.evaluate("(c) => window.answer({ codigo: c })", B)
    await says(pg, "Esta zona não existe mais neste cômodo.", "o que o servidor disse")
    r.eq(await pg.evaluate(BUTTONS), ["Ler agora"], "nada ligado")
    await ctx.close()


if __name__ == "__main__":
    main("touch-tag", body)

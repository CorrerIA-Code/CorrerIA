"""Mais › Configurações › Dados › Apagados: o que saiu nos últimos 30 dias, com o Trazer de volta. O item pela ficha (e o Desfazer, que o tira da
lista), o vendido e o cômodo; a lista vazia, a que não veio e o Trazer de volta que falhou; o botão embaixo, na largura toda, no celular, e ao
lado no computador. Casa inventada."""
import copy

from e2e_lib import OVERFLOW, main

ITEM_LIST = """() => [...document.querySelectorAll('dialog[open] .apagados > li')].map(li => {
  const b = li.querySelector('.ot > b'), s = li.querySelector('.ot > span'), n = b.querySelector('span:last-child'), i = b.querySelector('.ot-ic').getBoundingClientRect(), bt = li.querySelector('.btn').getBoundingClientRect();
  const tx = (el) => { const g = document.createRange(); g.selectNodeContents(el); return g.getClientRects()[0]; };
  return { nome: n.textContent.trim(), de: s.textContent.trim(), icone: b.querySelector('use').getAttribute('href').replace('#i-', ''), alinhado: Math.round(tx(s).left - tx(n).left),
    meio: Math.round((i.top + i.bottom) / 2 - (tx(n).top + tx(n).bottom) / 2), embaixo: bt.top >= s.getBoundingClientRect().bottom, largo: Math.round(bt.width - li.getBoundingClientRect().width), alto: Math.round(bt.height) };
})"""


async def body(r, p):
    r.start(search=False, mock_ai=False)
    b = await r.browser(p)
    ctx, pg = await r.page(b, "cel", "light", accent="ouro")

    async def open_():
        await r.open(pg, "#/config/dados", "#p-apagados")
        await pg.click('[data-act="apagados"]')
        await pg.wait_for_function("() => (e => e && !e.textContent.includes('Carregando'))(document.querySelector('dialog[open] [data-slot=apagados]')) && document.getAnimations().every(a => a.playState !== 'running')", timeout=8000)

    async def body():
        return " ".join((await pg.inner_text('dialog[open] [data-slot="apagados"]')).split())

    async def notice(text):
        await pg.locator(".toast", has_text=text).last.wait_for(timeout=8000)

    def when(x):  # o dia de quem apagou, como a tela escreve (sem o ano, no ano de agora)
        d = x["em"][:10].split("-")
        return f"{d[2]}/{d[1]}"

    # -- sem nada
    await open_()
    r.eq(await body(), "Nada apagado nos últimos 30 dias.", "sem nada, a janela diz")
    await pg.click("dialog[open] [data-x]")

    # -- pela ficha: o texto diz onde fica; o Desfazer tira da lista
    for undoes in (True, False):
        was = copy.deepcopy(next(i for i in r.data()["items"] if i["id"] == "sal-007"))
        await r.open(pg, "#/i/sal-007", "dialog.sheet h1")
        await pg.click('dialog.sheet [data-act="item-edit"].primary')
        await pg.click('[data-ed="delete"]')
        await pg.wait_for_selector('[data-r="1"]')
        t = " ".join((await pg.locator("dialog[open]").last.inner_text()).split())
        r.check("sai do inventário. Dá para trazer de volta por 30 dias, em Configurações › Dados." in t, f"o Apagar diz onde ele fica ({t[:140]})")
        await pg.click('[data-r="1"]')
        await notice("Item apagado")
        r.eq([x["item"] for x in r.api("GET", "api/apagados")["apagados"]], ["sal-007"], "foi para os Apagados")
        if undoes:
            await pg.locator(".toast", has_text="Item apagado").locator("button").click()
            await notice("Item restaurado")
            r.eq(r.api("GET", "api/apagados")["apagados"], [], "o Desfazer tira da lista")

    # -- os outros tipos: um vendido e um cômodo vazio
    r.api("POST", "api/items/sal-009/sell", {"value": 100, "date": "2026-11-01"})
    await r.open(pg, "#/vendas", ".vendas .vendidos")
    await pg.click(".vendas .vendidos summary")
    await pg.click('.vendas [data-act="vendido-apagar"]')
    await pg.wait_for_selector('[data-r="1"]')
    t = " ".join((await pg.locator("dialog[open]").last.inner_text()).split())
    r.check("sai dos vendidos. Dá para trazer de volta por 30 dias, em Configurações › Dados." in t, f"o Apagar dos vendidos também diz ({t[:140]})")
    await pg.click('[data-r="1"]')
    await notice("Apagado dos vendidos")
    r.api("POST", "api/rooms", {"name": "Garagem dos fundos, ao lado da churrasqueira"})
    war = next(x for x in r.data()["rooms"] if x["name"].startswith("Garagem"))
    r.api("DELETE", f"api/rooms/{war['id']}")
    ap = r.api("GET", "api/apagados")["apagados"]
    day = when(ap[0])
    vend = ap[1]["nome"]
    for size, wid, left in (("cel", 390, "light"), ("estreito", 320, "dark"), ("pc", 1280, "light")):
        await ctx.close()
        ctx, pg = await r.page(b, size, left, accent="ouro")
        if wid == 390:
            await pg.set_viewport_size({"width": 390, "height": 844})
        await open_()
        its = await pg.evaluate(ITEM_LIST)
        r.eq([(x["nome"], x["de"], x["icone"]) for x in its],
             [(war["name"], f"Cômodo · apagado em {day}", "rooms"), (vend, f"Vendidos · apagado em {day}", "tag"), (was["name"], f"Sala de estar · apagado em {day}", "package")], f"{wid}: as linhas")
        r.eq({(x["alinhado"], abs(x["meio"]) <= 1) for x in its}, {(0, True)}, f"{wid}: a segunda linha alinhada ao nome, e o ícone no meio da primeira")
        r.eq({(x["embaixo"], x["alto"]) for x in its}, {(wid < 600, 50)}, f"{wid}: o botão {'embaixo' if wid < 600 else 'ao lado'}")
        if wid < 600:
            r.eq({x["largo"] for x in its}, {0}, f"{wid}: na largura toda")
        r.check(await pg.evaluate(OVERFLOW), f"{wid}: nada passa da largura")
        await r.shot(pg, f"lista-{wid}")

    # -- o Trazer de volta: falhou (continua na lista) e depois volta como era
    await pg.route("**/api/apagados/volta", lambda rt: rt.fulfill(status=500, json={"error": "Não consegui gravar no disco do Home Assistant. Nada foi salvo. Tente de novo."}))
    await pg.click(f'[aria-label="Trazer de volta: {was["name"]}"]')
    await notice("Nada foi salvo")
    await pg.wait_for_function("() => [...document.querySelectorAll('dialog[open] [data-volta]')].length === 3 && [...document.querySelectorAll('dialog[open] [data-volta]')].every(b => !b.disabled)", timeout=8000)
    r.check(True, "não gravou: o erro aparece, e os três continuam na lista")
    await pg.unroute("**/api/apagados/volta")
    await pg.click(f'[aria-label="Trazer de volta: {was["name"]}"]')
    await notice("De volta em Sala de estar")
    r.eq(next(i for i in r.data()["items"] if i["id"] == "sal-007"), was, "volta igual: o código, o cômodo, as fotos e as datas")
    await pg.wait_for_function("() => document.querySelectorAll('dialog[open] .apagados > li').length === 2", timeout=8000)
    await pg.click(f'[aria-label="Trazer de volta: {vend}"]')
    await notice("De volta em Vendidos")
    await pg.click(f'[aria-label="Trazer de volta: {war["name"]}"]')
    await notice("De volta em Cômodos")
    await pg.wait_for_selector("dialog[open] >> text=Nada apagado nos últimos 30 dias.")
    d = r.data()
    r.eq(([v["id"] for v in d["sold"]], [x["name"] for x in d["rooms"]].count(war["name"])), (["sal-009"], 1), "o vendido e o cômodo também")
    await pg.click("dialog[open] [data-x]")
    await r.open(pg, "#/c/sala", ".rhead")
    r.eq(await pg.locator("#view .irow", has_text=was["name"]).count(), 1, "e a tela já mostra o item no cômodo, sem recarregar")

    # -- um consumível com os consumíveis desligados: volta e liga, e o aviso diz
    r.api("PUT", "api/settings", {"consumiveis": True})
    r.api("POST", "api/rooms", {"kind": "consumiveis"})
    folder = r.api("POST", "api/items", {"room": "consumiveis", "name": "Pasta de dente"})["item"]
    r.api("DELETE", f"api/items/{folder['id']}")
    r.api("PUT", "api/settings", {"consumiveis": False})
    await open_()
    await pg.click('[aria-label="Trazer de volta: Pasta de dente"]')
    await notice("De volta em Consumíveis. Liguei os consumíveis.")
    r.check(r.data()["settings"]["consumiveis"], "os Consumíveis ficaram ligados")
    await pg.click("dialog[open] [data-x]")

    # -- a lista que não veio: o porquê e o Tentar de novo
    await pg.route("**/api/apagados", lambda rt: rt.fulfill(status=500, json={"error": "O servidor demorou. Tente de novo."}))
    await open_()
    r.eq(await body(), "O servidor demorou. Tente de novo. Tentar de novo", "não veio: o porquê e o Tentar de novo, nunca «nada apagado»")
    await pg.unroute("**/api/apagados")
    await pg.click("dialog[open] [data-de-novo]")
    await pg.wait_for_selector("dialog[open] >> text=Nada apagado nos últimos 30 dias.")
    r.check(True, "o Tentar de novo carrega")
    await ctx.close()
    await b.close()


main("apagados", body)

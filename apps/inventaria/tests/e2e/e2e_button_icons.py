"""Nenhum botão perde o ícone por causa de um CSS. Quem decide, medindo, é o
no-clipping.js: o texto em duas linhas, a letra até 80% e, só se ainda não coube, a fileira sem os ícones. No Relatório, no Tema, no Agrupar por, nos
Filtros e na Nota fiscal, em 320, 360 e 390 px, no claro e no escuro: o ícone à vista quando cabe, nada cortado, e o botão com o nome em duas
linhas com os mesmos 50 px. A nota é trocada por dentro (o window.F): loja, itens e valores inventados. Nenhuma palavra partida no meio
(«Lavander-ia») nesses botões, na duração e no cômodo de um item da nota (com o overflow-wrap: anywhere, o no-clipping.js não via que o nome não
cabia)."""
import os
import tempfile

from e2e_lib import INV_FAKE, OVERFLOW, SIZES, main

SIZES.update(c360=(360, 780, True), c390=(390, 844, True), t1000=(1000, 800, False))
NOTE = {"emitente": "Mercado Exemplo", "data": "21/12/2026", "cnpj": "", "total": 30, "itens": [
    {"nome": n, "qtd": 1, "un": "UN", "preco_total": 10, "destino": d} for n, d in (("Sabão Exemplo", "consumivel"), ("Panela Exemplo", "item"), ("Vela Exemplo", "consumivel"))]}
# de cada botão com texto da raiz: [o nome, o ícone à vista, foi o no-clipping.js que tirou, cortado (também o que encosta na
# borda por fora do scrollWidth), a altura, a letra]
BUTTONS = """(raiz) => [...document.querySelectorAll(raiz)].filter((b) => b.offsetParent && b.innerText.trim()).map((b) => {
  const i = b.querySelector('svg, [class*="dot"]'), r = i && i.getBoundingClientRect();
  const c = b.getBoundingClientRect(), g = document.createRange(); g.selectNodeContents(b); const t = g.getBoundingClientRect();
  return [b.innerText.trim().replace(/\\s+/g, ' '), !!r && r.width > 0, b.classList.contains('choice-no-ic'),
    t.left < c.left + 1 || t.right > c.right - 1 || b.scrollWidth > b.clientWidth + 1 || [...b.querySelectorAll('span')].some((e) => e.clientWidth && e.scrollWidth > e.clientWidth + 1),
    Math.round(b.getBoundingClientRect().height), parseFloat(getComputedStyle(b).fontSize)]; })"""
MATCHES = """(raiz) => { const out = [];
  for (const b of document.querySelectorAll(raiz)) { if (!b.offsetParent) continue;
    const w = document.createTreeWalker(b, NodeFilter.SHOW_TEXT); let n;
    while ((n = w.nextNode())) for (const m of n.data.matchAll(/[\\p{L}\\p{N}]{2,}/gu)) {
      const g = document.createRange(); g.setStart(n, m.index); g.setEnd(n, m.index + m[0].length);
      if (new Set([...g.getClientRects()].filter((q) => q.width > 0.5).map((q) => Math.round(q.top))).size > 1) out.push(m[0]); } }
  return out; }"""
# a letra do Linux (e a maior de um celular de verdade) sai mais larga do que a do Windows: o mesmo aperto aqui
WIDE = "() => { const s = document.createElement('style'); s.textContent = '* { letter-spacing: 0.3px !important }'; document.head.append(s); window.semCorte.conferir(document); }"
ROWS = """() => { const m = new Map();
  for (const b of document.querySelector('dialog[open] .nfce-li').querySelectorAll('.nfce-dest')) { const r = b.getBoundingClientRect(), y = Math.round(r.top); m.set(y, [...(m.get(y) || []), [b.innerText.trim(), Math.round(r.left), Math.round(r.right)]]); }
  return [...m.entries()].sort((a, b) => a[0] - b[0]).map((x) => x[1].sort((a, b) => a[1] - b[1])); }"""
WHERE = {"o Agrupar por": ".grouping:not(.sort) .grouping-seg > button", "os Filtros": ".sfilters .pk", "o Tema": ".seg.themes > button",
        "as chaves do Relatório": ".rep-filter > .btn", "o Consumível, o Item e o Ignorar": "dialog[open] .nfce-dest", "os da nota inteira": "dialog[open] .nfce-bar > .btn",
        "os Filtros dos Consumíveis": ".consumable-expires > button", "o Agrupar por dos Consumíveis": ".mscreen.cons .grouping-seg:not(.consumable-expires) > button",
        "a duração": "dialog[open] .chip", "o cômodo do item da nota": "dialog[open] .pick-grid .pk"}


async def body(r, p):
    r.start(search=False)
    r.app.request("PUT", "api/settings", {"consumiveis": True, "nfce_ignorar": []})
    r.api("POST", "api/rooms", {"kind": "consumiveis"})
    r.api("POST", "api/items", {"room": "consumiveis", "name": "Sabão em pó", "dur": 30})
    r.api("POST", "api/rooms", {"name": "Lavanderia"})
    b = await r.browser(p)
    file = os.path.join(tempfile.mkdtemp(), "nota.xml")
    with open(file, "w", encoding="utf-8") as f:
        f.write("<nfeProc>exemplo</nfeProc>")

    async def checks(pg, where, screen, with_icon):
        bs = await pg.evaluate(BUTTONS, WHERE[where])
        r.check(len(bs) >= 2 and not [x for x in bs if not x[1] and not x[2]], f"{screen}, {where}: nenhum ícone some por causa do CSS {[x[0] for x in bs if not x[1] and not x[2]]}")
        if with_icon:
            r.check(all(x[1] for x in bs), f"{screen}, {where}: todos com o ícone {[x[0] for x in bs if not x[1]]}")
        r.check(not [x for x in bs if x[3]], f"{screen}, {where}: nenhum nome cortado {[x[0] for x in bs if x[3]]}")
        r.eq({x[4] for x in bs}, {50}, f"{screen}, {where}: todos com 50 px, também os de duas linhas")
        r.check(all(x[5] >= 11.1 for x in bs), f"{screen}, {where}: a letra a 80% ou mais")
        await whole_list(pg, where, screen)

    async def whole_list(pg, where, screen):
        r.check(await pg.locator(WHERE[where]).locator("visible=true").count() > 1, f"{screen}, {where}: à vista")
        r.eq(await pg.evaluate(MATCHES, WHERE[where]), [], f"{screen}, {where}: nenhuma palavra partida no meio")

    async def note(ctx_pg):
        await r.on_the_inside(ctx_pg, "#/", "#view")
        await ctx_pg.evaluate(INV_FAKE)
        await ctx_pg.evaluate("""(nota) => { window.F('POST', '^api/nfce/ler$', { nota });
          window.F('GET', '^api/nfce/estado$', { chrome: { disponivel: false }, gerencia: { ligado: false }, pendentes: [], ia_on: false }); }""", NOTE)
        await ctx_pg.evaluate("() => window.INV_T.openFiscalReceipt()")
        await ctx_pg.wait_for_selector("dialog[open] #nfce-file", state="attached")
        await ctx_pg.set_input_files("dialog[open] #nfce-file", file)
        await ctx_pg.wait_for_selector("dialog[open] .nfce-li")
        await ctx_pg.wait_for_timeout(400)

    for size, wid in (("estreito", 320), ("c360", 360), ("c390", 390)):
        for theme_name in ("light", "dark"):
            t = f"{wid} {theme_name}"
            ctx, pg = await r.page(b, size, theme_name)
            await r.open(pg, "#/relatorio", ".rep-tools")
            # No celular, o Filtros do Relatório começa fechado; o Baixar PDF, fora dele, na largura toda
            r.eq([await pg.get_attribute("#rep-filters-h", "aria-expanded"), await pg.is_visible(".rep-itens"), await pg.is_visible(".rep-pdf")], ["false", False, True], f"{t}: o Filtros começa fechado")
            await r.shot(pg, f"relatorio-{wid}-{theme_name}-fechado")
            await pg.click("#rep-filters-h")
            cx = await pg.evaluate("() => ['.rep-tools > .upper-list', '.rep-tools > .btn'].map((s) => { const q = document.querySelector(s).getBoundingClientRect(); return [Math.round(q.left), Math.round(q.width)]; })")
            r.eq(cx[0], cx[1], f"{t}: o Baixar PDF na largura do cartão")
            await checks(pg, "as chaves do Relatório", t, True)
            await r.shot(pg, f"relatorio-{wid}-{theme_name}")
            await r.open(pg, "#/config/aparencia", ".seg.themes")
            await pg.wait_for_timeout(200)
            await checks(pg, "o Tema", t, True)
            await r.open(pg, "#/itens", ".sbar")
            for d in await pg.locator('.grouping.is-closed [data-act="agrupar-dobra"]').all():
                await d.click()
            if not await pg.locator(".sfilters").is_visible():
                await pg.click(".filters-h")
            await pg.wait_for_timeout(300)
            # em 320 px, «Categoria» não cabe com o ícone nem a 80%: a fileira toda fica sem (o no-clipping.js)
            await checks(pg, "o Agrupar por", t, wid >= 360)
            await checks(pg, "os Filtros", t, True)
            r.check(await pg.evaluate(OVERFLOW), f"{t}: sem rolagem para o lado")
            await r.shot(pg, f"itens-{wid}-{theme_name}")
            await r.open(pg, "#/consumiveis", '[data-act="linha-dur"]')
            for broad in (False, True):
                if broad:
                    await pg.evaluate(WIDE)
                    await pg.wait_for_timeout(200)
                for where in ("os Filtros dos Consumíveis", "o Agrupar por dos Consumíveis"):
                    await checks(pg, where, t + (", com a letra mais larga" if broad else ""), wid >= 360 and not broad)
            r.check("Vencimento" in [x[0] for x in await pg.evaluate(BUTTONS, WHERE["o Agrupar por dos Consumíveis"])], f"{t}: o Vencimento por extenso")
            await r.shot(pg, f"consumiveis-{wid}-{theme_name}")
            await r.open(pg, "#/consumiveis", '[data-act="linha-dur"]')
            await pg.locator('[data-act="linha-dur"]').locator("visible=true").first.click()
            await pg.wait_for_selector("dialog[open] .chip")
            await pg.wait_for_timeout(400)
            await whole_list(pg, "a duração", t)
            await ctx.close()

            ctx, pg = await r.page(b, size, theme_name, without_csp=True)
            await note(pg)
            await checks(pg, "o Consumível, o Item e o Ignorar", t, True)
            await checks(pg, "os da nota inteira", t, True)
            await pg.locator("dialog[open] .nfce-li").first.scroll_into_view_if_needed()
            await r.shot(pg, f"nota-{wid}-{theme_name}")
            # num celular estreito, dois em cima e o Ignorar na linha toda; nos outros, os três lado a lado, sempre nesta ordem (os botões começam
            # onde começa o nome, e quem decide é a largura da lista)
            ls = await pg.evaluate(ROWS)
            item_list = await pg.evaluate("() => document.querySelector('dialog[open] .nfce-list').clientWidth")
            r.eq([[x[0] for x in li] for li in ls], [["Consumível", "Item"], ["Ignorar"]] if item_list <= 369 else [["Consumível", "Item", "Ignorar"]], f"{t}: o Consumível, o Item e o Ignorar, nesta ordem")
            r.eq((ls[-1][0][1], ls[-1][-1][2]), (ls[0][0][1], ls[0][-1][2]), f"{t}: a linha de baixo na largura da de cima")
            await pg.evaluate(WIDE)
            await pg.wait_for_timeout(200)
            for where in ("o Consumível, o Item e o Ignorar", "os da nota inteira"):
                await checks(pg, where, f"{t}, com a letra mais larga", True)
            await ctx.close()

    ctx, pg = await r.page(b, "t1000", "light", without_csp=True)
    await note(pg)
    await whole_list(pg, "o cômodo do item da nota", "1000 light")
    await r.shot(pg, "nota-comodo-1000")
    await ctx.close()

    # computador: as três numa linha só (o Baixar PDF saiu de perto delas)
    for size, wid, rows in (("pc", 1280, 1), ("largo", 1920, 1)):
        ctx, pg = await r.page(b, size, "dark")
        await r.open(pg, "#/relatorio", ".rep-tools")
        await pg.wait_for_timeout(200)
        bb = await pg.evaluate("() => [...document.querySelectorAll('.rep-filter > .btn')].map((x) => { const q = x.getBoundingClientRect(); return [Math.round(q.top), Math.round(q.width), Math.round(q.height)]; })")
        r.check(len(bb) == 3 and len({x[0] for x in bb}) == rows and max(x[1] for x in bb) - min(x[1] for x in bb) <= 1 and {x[2] for x in bb} == {50},
                f"{wid}: as três chaves da mesma altura, em {rows} linha(s) ({bb})")
        await checks(pg, "as chaves do Relatório", f"{wid}", True)
        r.eq(await pg.evaluate("() => { const s = document.querySelector('.rep-sw .switch').getBoundingClientRect(); return [s.width, s.height]; }"), [50, 30], f"{wid}: a chave com 50 × 30")
        await r.shot(pg, f"relatorio-{wid}")
        await ctx.close()
    await b.close()


main("icones_botoes", body)

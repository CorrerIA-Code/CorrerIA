"""As caixas de seleção: web/select-sheet.js, o mesmo arquivo dos outros apps da família. Uma caixa não abre a janela padrão do celular: abre uma
janela no visual do app, de baixo para cima, com as opções em linhas e a atual marcada na cor do app, no claro e no escuro. Escolher entra na
própria caixa (o app ouve como sempre); o Voltar do celular, o X e tocar fora fecham só ela, e o Voltar seguinte é o do app. No computador, no
meio; o teclado também. A caixa fechada é igual aos outros campos: 50 px de altura (a da família; 38 nas linhas do Catalogar, como os campos de
lá), os mesmos cantos, a seta na cor do texto apagado do tema (claro e escuro) e o texto inteiro, em 384 e 320 px."""
from e2e_lib import CONTRAST, main

HEX = "(h) => { h = h.trim().replace('#', ''); return `rgb(${parseInt(h.slice(0, 2), 16)}, ${parseInt(h.slice(2, 4), 16)}, ${parseInt(h.slice(4, 6), 16)})`; }"


# cada caixa visível: altura, cantos (os do campo de texto), a seta (cor do --muted do tema), o texto inteiro e o toque barrado
CLOSED = """() => { const bad = [], muted = getComputedStyle(document.documentElement).getPropertyValue('--muted').trim().replace('#', '').toLowerCase();
  const inp = document.createElement('input'); inp.className = 'input'; document.body.append(inp); const rad = getComputedStyle(inp).borderRadius; inp.remove();
  const c = document.createElement('canvas').getContext('2d'); let n = 0;
  for (const s of document.querySelectorAll('select')) {
    if (!s.offsetParent || s.classList.contains('outside')) continue; n++;  // 1.97.0: o Cômodo e a Categoria do item são botões; a caixa fica fora da vista
    const cs = getComputedStyle(s), r = s.getBoundingClientRect(), name = s.getAttribute('aria-label') || s.id || s.dataset.input;
    const want = s.closest('.found') ? 38 : 50;
    if (Math.round(r.height) !== want) bad.push(name + ': altura ' + r.height);
    if (cs.borderRadius !== rad) bad.push(name + ': cantos ' + cs.borderRadius + ' (campo ' + rad + ')');
    if (!cs.backgroundImage.toLowerCase().includes('%23' + muted)) bad.push(name + ': seta fora da cor do tema');
    if (cs.pointerEvents !== 'none') bad.push(name + ': a caixa recebe o toque');
    c.font = cs.fontSize + ' ' + cs.fontFamily;
    const t = (s.options[s.selectedIndex] || {}).text || '';
    if (c.measureText(t).width > r.width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) + 1) bad.push(name + ': texto cortado');
    if (r.right > innerWidth + 1 || r.left < -1) bad.push(name + ': passa da tela');
  }
  return n ? bad : ['nenhuma caixa']; }"""

PICKS = """() => { const bad = [], bs = [...document.querySelectorAll('[data-ct-pick], [data-escolha]')];
  if (!bs.length) return ['nenhum botão'];
  for (const k of bs) { const r = k.getBoundingClientRect();
    if (Math.round(r.height) !== 50) bad.push(k.textContent.trim() + ': altura ' + r.height);
    if (r.right > innerWidth + 1 || r.left < -1) bad.push(k.textContent.trim() + ': passa da tela'); }
  return bad; }"""


async def tap(pg, sel):
    loc = pg.locator(sel).first
    await loc.evaluate("e => e.scrollIntoView({ block: 'center' })")  # longe da barra de baixo, que fica por cima
    await pg.wait_for_timeout(100)
    bx = await loc.bounding_box()
    await pg.touchscreen.tap(bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2)
    await pg.wait_for_timeout(450)


async def body(r, p):
    r.start()
    r.api("PUT", "api/settings", {"consumiveis": True})
    area = r.api("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"]
    r.api("POST", "api/items", {"room": area, "name": "Detergente Exemplo", "dur": 45})
    b = await r.browser(p)
    READY = ('[data-slot="voice-panel"] .opts, [data-slot="voice-panel"] .status')
    for scheme in ("light", "dark"):
        ctx, pg = await r.page(b, "cel", scheme, accent="lilas")
        await r.open(pg, "#/")
        # No Buscar, o Cômodo é botões; a caixa fica fora da vista, nunca recebe o toque, e o botão entra nela (o app ouve como sempre)
        await r.open(pg, "#/buscar", ".ssum")
        room = '[data-input="search-room"]'
        r.eq(await pg.locator(room).evaluate("(s) => getComputedStyle(s).pointerEvents"), "none", f"{scheme}: a caixa do Cômodo nunca recebe o toque")
        n0 = await pg.locator("#view .irow").count()
        v = await pg.locator(f".sf-group:has({room}) [data-sf]").nth(1).get_attribute("data-sf")
        await tap(pg, f'.sf-group:has({room}) [data-sf="{v}"]')
        r.eq(await pg.locator(".ss-wrap").count(), 0, f"{scheme}: o botão não abre janela")
        r.eq(await pg.input_value(room), v, f"{scheme}: o botão entra na caixa")
        n1 = await pg.locator("#view .irow").count()
        r.check(0 < n1 < n0, f"{scheme}: e a busca filtra pelo cômodo ({n0} → {n1})")
        # a janela das caixas, em Integrações › a IA para ler fotos e PDFs
        await r.open(pg, "#/config/integracoes", ".more-tabs")
        sel = '[data-input="ai-entity"]'
        await pg.wait_for_selector(sel)
        await pg.wait_for_selector(READY, timeout=8000)
        await pg.wait_for_timeout(600)  # os painéis de baixo terminam de carregar: a caixa não muda de lugar
        r.eq(await pg.locator(sel).evaluate("(s) => getComputedStyle(s).pointerEvents"), "none", f"{scheme}: a caixa nunca recebe o toque (a janela do celular não abre)")
        opts = [o.strip() for o in await pg.locator(f"{sel} option").all_inner_texts()]
        current = await pg.locator(sel).evaluate("(s) => s.selectedIndex")
        await tap(pg, sel)
        sheet = pg.locator(".ss-wrap.in .ss-sheet")
        r.eq(await sheet.count(), 1, f"{scheme}: tocar abre a janela")
        r.eq((await sheet.locator(".ss-head b").inner_text()).strip(), "Para ler fotos e PDFs", f"{scheme}: o título é o nome da caixa")
        # O título com o ícone, como as seções
        r.eq(await sheet.locator(".ss-head .ss-ic use").get_attribute("href"), "#i-camera", f"{scheme}: o título com o ícone do que se escolhe")
        r.eq([t.strip() for t in await sheet.locator(".ss-opt").all_inner_texts()], opts, f"{scheme}: as opções em linhas")
        r.eq([t.strip() for t in await sheet.locator(".ss-opt.on").all_inner_texts()], [opts[current]], f"{scheme}: a atual marcada")
        # O select-sheet.js é igual nos apps: o mais novo pinta a marca e o ícone com a cor de ler do tema (--rv-accent-ink); o de antes, com a cor do
        # app, que no claro quase não se lê
        new_one = "--rv-accent-ink" in await pg.evaluate("fetch('select-sheet.js').then((x) => x.text())")
        colors = await pg.evaluate(f"""(() => {{ const hex = {HEX}, c = getComputedStyle(document.documentElement), s = document.querySelector('.ss-sheet');
          return [getComputedStyle(s).backgroundColor, hex(c.getPropertyValue('--surface')), getComputedStyle(s.querySelector('.ss-opt.on svg')).color,
                  hex(c.getPropertyValue('{"--rv-accent-ink" if new_one else "--a"}')), getComputedStyle(s).color, hex(c.getPropertyValue('--ink'))]; }})()""")
        r.eq(colors[0], colors[1], f"{scheme}: o fundo das janelas do app")
        r.eq(colors[2], colors[3], f"{scheme}: a marca na cor do app")
        if new_one or scheme == "dark":
            c = await pg.evaluate(CONTRAST, [".ss-wrap.in .ss-opt.on svg", ".ss-wrap.in .ss-ic svg"])
            r.check(min(c) >= 4.5, f"{scheme}: a marca e o ícone dão para ver ({c})")
        r.eq(colors[4], colors[5], f"{scheme}: o texto do app")
        bx = await sheet.bounding_box()
        r.check(abs(bx["y"] + bx["height"] - 854) < 2 and bx["width"] >= 383, f"{scheme}: de baixo para cima, na largura do celular ({bx})")
        await r.shot(pg, f"selecao-{scheme}")
        # escolher: entra na caixa e o app grava
        other = 1 if current != 1 else 0
        want = await pg.locator(f"{sel} option").nth(other).get_attribute("value")
        await tap(pg, f".ss-opt >> nth={other}")
        await pg.wait_for_timeout(700)
        r.eq(await pg.locator(".ss-wrap").count(), 0, f"{scheme}: escolher fecha")
        r.eq(await pg.input_value(sel), want, f"{scheme}: a escolha entra na caixa")
        r.eq(r.data()["settings"]["ai_entity"], want, f"{scheme}: e o app grava (ouve como sempre)")
        # Voltar, X e tocar fora: só a janela
        h = pg.url
        for how in ("Voltar", "X", "fora"):
            await tap(pg, sel)
            r.eq(await pg.locator(".ss-wrap.in").count(), 1, f"{scheme} {how}: abre de novo")
            if how == "Voltar":
                await pg.go_back()
                await pg.wait_for_timeout(500)
            elif how == "X":
                await tap(pg, ".ss-x")
            else:
                await pg.touchscreen.tap(192, 40)
                await pg.wait_for_timeout(450)
            r.check(await pg.locator(".ss-wrap").count() == 0 and pg.url == h and await pg.input_value(sel) == want, f"{scheme} {how}: fecha só ela, nada muda ({pg.url})")
        r.check(not [l for l in r.logs if "pageerror" in l], f"{scheme}: sem erros na página")
        await ctx.close()
    # numa janela do app: o Voltar fecha a caixa, o seguinte, a janela (Integrações › IA para ler fotos fica na tela)
    ctx, pg = await r.page(b, "cel", "dark")
    await r.open(pg, "#/")
    await r.open(pg, "#/config/integracoes", ".more-tabs")
    ai = '[data-input="ai-entity"]'
    await pg.wait_for_selector(ai)
    await pg.wait_for_selector('[data-slot="voice-panel"] .opts, [data-slot="voice-panel"] .status', timeout=8000)
    await pg.wait_for_timeout(600)  # os painéis de baixo (Falar, Uso da IA) terminam de carregar: a caixa não muda de lugar
    await tap(pg, ai)
    r.eq((await pg.locator(".ss-wrap.in .ss-head b").inner_text()).strip(), "Para ler fotos e PDFs", "Integrações: o título")
    r.eq(await pg.locator(".ss-wrap.in .ss-head .ss-ic use").get_attribute("href"), "#i-camera", "Integrações: com o ícone")
    want = await pg.locator(f"{ai} option").nth(1).get_attribute("value")
    await tap(pg, ".ss-opt >> nth=1")
    await pg.wait_for_timeout(700)
    r.eq(r.data()["settings"]["ai_entity"], want, "a escolha fica gravada (o app ouve como sempre)")
    await tap(pg, ai)
    await pg.go_back()
    await pg.wait_for_timeout(500)
    r.check(await pg.locator(".ss-wrap").count() == 0 and pg.url.endswith("#/config"), f"Voltar fecha só a caixa ({pg.url})")
    await pg.go_back()
    await pg.wait_for_timeout(600)
    r.check("#/config" not in pg.url, f"o Voltar seguinte é o do app ({pg.url})")
    await ctx.close()
    # computador: no meio da tela; o teclado
    ctx, pg = await r.page(b, "pc", "light")
    await r.open(pg, "#/config/integracoes", ".more-tabs")
    sel = '[data-input="ai-entity"]'
    await pg.wait_for_selector(sel)
    await pg.wait_for_selector(READY, timeout=8000)
    await pg.wait_for_timeout(600)
    loc = pg.locator(sel)
    i0, n = await loc.evaluate("(s) => [s.selectedIndex, s.options.length]")
    await loc.evaluate("e => e.scrollIntoView({ block: 'center' })")  # a Integrações é comprida: a caixa à vista
    await pg.wait_for_timeout(200)
    bx = await loc.bounding_box()
    await pg.mouse.click(bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2)
    await pg.wait_for_timeout(400)
    sb = await pg.locator(".ss-wrap.in .ss-sheet").bounding_box()
    wb = await pg.locator(".ss-wrap").bounding_box()  # a tela toda, sem a faixa da barra de rolagem
    r.check(sb and abs(sb["x"] + sb["width"] / 2 - (wb["x"] + wb["width"] / 2)) < 2 and abs(sb["y"] + sb["height"] / 2 - 450) < 2 and sb["width"] <= 440 and wb["width"] > 1200, f"computador: no meio da tela ({sb}, {wb})")
    await r.shot(pg, "selecao-pc")
    await pg.keyboard.press("Escape")
    await pg.wait_for_timeout(400)
    r.check(await pg.locator(".ss-wrap").count() == 0 and await loc.evaluate("(s) => document.activeElement === s"), "computador: Esc fecha e o foco volta para a caixa")
    await pg.keyboard.press("Enter")
    await pg.wait_for_timeout(300)
    await pg.keyboard.press("ArrowDown")
    await pg.keyboard.press("Enter")
    await pg.wait_for_timeout(600)
    r.eq(await loc.evaluate("(s) => s.selectedIndex"), min(i0 + 1, n - 1), "computador: Enter abre, as setas e o Enter escolhem")
    await ctx.close()
    # a caixa fechada, igual aos outros campos: nas telas e nas janelas, claro e escuro, 384 e 320 px (em Opções, o Horário
    # e o A cada do Conferir sozinho)
    r.api("PUT", "api/settings", {"news_every": 7})
    for size in ("cel", "estreito"):
        for scheme in ("light", "dark"):
            ctx, pg = await r.page(b, size, scheme, accent="verde")
            for h in ("#/config/integracoes", "#/config/opcoes"):  # No Buscar, os filtros são botões
                await r.open(pg, h)
                await pg.wait_for_timeout(500)
                bad = await pg.evaluate(CLOSED)
                r.check(not bad, f"[{size} {scheme}] {h}: as caixas fechadas iguais aos campos" + (f": {bad[:3]}" if bad else ""))
            for h, opener, wait in (("#/consumiveis", '[data-act="linha-dur"]', "#ld-unit"), ("#/i/sal-002", 'dialog.sheet [data-act="item-move"]', "#mv-room"),
                                    ("#/c/quarto", "catalog", "#c-room")):
                await r.open(pg, h, "dialog.sheet h1, .rhead, .mscreen.cons .irow")
                if opener == "catalog":  # O Catalogar do alto no computador; no celular, o + da barra
                    await r.add(pg, "catalog")
                else:
                    await pg.locator(opener).locator("visible=true").first.click()
                await pg.wait_for_selector(wait, state="attached")
                await pg.wait_for_timeout(400)
                if wait in ("#c-room", "#mv-room"):  # O Cômodo do Catalogar e o do Mover são botões; a caixa fica fora da vista
                    bad = await pg.evaluate(PICKS)
                    r.check(not bad, f"[{size} {scheme}] {wait}: os botões do cômodo com 50 px, dentro da tela" + (f": {bad[:3]}" if bad else ""))
                    continue
                bad = await pg.evaluate(CLOSED)
                r.check(not bad, f"[{size} {scheme}] {wait}: as caixas fechadas iguais aos campos" + (f": {bad[:3]}" if bad else ""))
                if size == "cel":
                    await r.shot(pg, f"fechada-{scheme}")
            await ctx.close()
    await b.close()


main("selecao", body)

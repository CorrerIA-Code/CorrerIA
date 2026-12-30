"""Os padrões da família no InventarIA:

- o contorno do foco só com o teclado: depois de um
  clique, nem o foco que o app põe de volta mostra o contorno; com o Tab, o contorno de 2 px na cor do app;
- passar o mouse não pinta nada: as linhas do Mais, os botões e os campos;
- no cômodo: a busca e o Abrir tudo, o Agrupar por e as fotos, nesta ordem; o
  Adicionar item e o Catalogar só no alto, o Catalogar na cor do app;
- a janela do item sem o Conversar;
- no Catalogar itens com IA, a Zona embaixo do Cômodo e fechando pelo título;
- no Agora, o Abrir tudo e o Fechar tudo dos cartões."""
from e2e_lib import OVERFLOW, add, main

ACTIVE = """(() => { let a = document.activeElement; while (a && a.shadowRoot && a.shadowRoot.activeElement) a = a.shadowRoot.activeElement;
  if (!a || a === document.body) return null; const s = getComputedStyle(a);
  return { el: a.tagName + '.' + a.className + ' ' + (a.getAttribute('data-v') || ''), estilo: s.outlineStyle, largura: s.outlineWidth, cor: s.outlineColor, foco: document.documentElement.dataset.focus || '' }; })()"""
APP_COLOR = "getComputedStyle(document.documentElement).getPropertyValue('--a-text').trim()"
RENDERS = """(sel) => { const e = document.querySelector(sel); if (!e) return null; const s = getComputedStyle(e);
  return [s.backgroundColor, s.borderTopColor, s.outlineStyle, s.boxShadow, s.filter, s.color].join(' | '); }"""
ORDER = """(() => { const v = document.querySelector('#view'); const at = (sel) => { const e = v.querySelector(sel); return e ? [...v.querySelectorAll('*')].indexOf(e) : -1; };
  return [at('[data-input="room-filter"]'), at('.upper-list .grouping'), at('.strip'), at('#zones')]; })()"""


def rgb(hexa):
    h = hexa.lstrip("#")
    return "rgb(%d, %d, %d)" % (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"zones": True})
    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "light", accent="azul")

    # -- o foco: o clique não mostra o contorno, nem o foco que o app põe de volta; o Tab mostra
    await r.open(pg, "#/c/sala", ".rhead")
    await pg.click('.grouping-seg button[data-v="cat"]')
    await pg.wait_for_timeout(200)
    await pg.click('.grouping-seg button[data-v="cat"]')
    await pg.evaluate("document.querySelector('.grouping-seg button[data-v=\"cat\"]').focus()")  # como o app faz depois de desenhar
    a = await pg.evaluate(ACTIVE)
    r.eq([a["estilo"], a["foco"]], ["none", "ponteiro"], "depois do clique, o foco posto de volta não mostra o contorno")
    if await pg.locator('[data-input="room-filter"]').count():
        await pg.click('[data-input="room-filter"]')
    a = await pg.evaluate(ACTIVE)
    r.check(a is None or a["estilo"] == "none", "o campo de texto clicado sem o contorno (fica a borda)")
    await pg.keyboard.press("Tab")
    await pg.wait_for_timeout(500)  # o botão anima o contorno
    a = await pg.evaluate(ACTIVE)
    color = rgb(await pg.evaluate(APP_COLOR))
    r.eq([a["estilo"], a["largura"], a["cor"], a["foco"]], ["solid", "2px", color, "teclado"], "com o Tab, o contorno de 2 px na cor do app (" + a["el"] + ")")
    await pg.mouse.click(5, 5)

    # -- passar o mouse não pinta nada
    await r.open(pg, "#/mais", ".menu-list")
    before = await pg.evaluate(RENDERS, ".menu-list li:not(.in-side) .menu-row")
    await pg.hover(".menu-list li:not(.in-side) .menu-row")
    r.eq(await pg.evaluate(RENDERS, ".menu-list li:not(.in-side) .menu-row"), before, "a linha do Mais não muda ao passar o mouse")
    await r.open(pg, "#/", ".tag")
    for sel in ('.top-actions [data-act="add-menu"]', ".chat-top", ".home-search .search-quick .input"):
        before = await pg.evaluate(RENDERS, sel)
        await pg.hover(sel)
        await pg.wait_for_timeout(200)
        r.eq(await pg.evaluate(RENDERS, sel), before, f"{sel}: nada muda ao passar o mouse")
    await pg.mouse.move(5, 5)

    # -- o Agora: o Abrir tudo e o Fechar tudo dos cartões
    dt = pg.locator(".home-search .fold-all-button")  # Ao lado do Procurar
    r.check(await dt.is_visible(), "no Agora, o Fechar tudo dos cartões, ao lado do Procurar")
    r.eq((await dt.inner_text()).strip(), "Fechar tudo", "com algum aberto, Fechar tudo")
    await dt.click()
    await pg.wait_for_timeout(200)
    r.eq(await pg.evaluate("[...new Set([...document.querySelectorAll('#view section.sec[id] > .sec-h .fold-btn')].map(h => h.getAttribute('aria-expanded')))]"), ["false"], "todos os cartões fechados")
    r.eq((await dt.inner_text()).strip(), "Abrir tudo", "com todos fechados, Abrir tudo")
    await r.shot(pg, "agora-fechado")
    await dt.click()

    # -- o cômodo: a busca e o Abrir tudo, o Agrupar por, as fotos e os grupos
    await r.open(pg, "#/c/sala", ".rhead")
    o = await pg.evaluate(ORDER)
    # O Abrir tudo e o Fechar tudo foram para a linha da contagem, ao lado do Selecionar; a busca só com mais de 6
    o = [x for x in o[:1] if x != -1] + o[1:]
    r.check(-1 not in o and o == sorted(o), f"a busca, o Agrupar por, as fotos e os grupos, nesta ordem ({o})")
    # Com a busca (mais de 6 itens), o Fechar tudo ao lado dela; sem ela, logo antes do Selecionar
    if await pg.locator('[data-input="room-filter"]').count():
        r.eq(await pg.locator(".rhead + .search-line .fold-all-button").count(), 1, "o Fechar tudo ao lado do Procurar")
    else:
        r.eq(await pg.locator("#zones .ssum .fold-all-button + .sel-go").count(), 1, "o Fechar tudo logo antes do Selecionar")
    # embaixo do nome há o Conferir e o Imprimir etiqueta
    r.eq(await pg.locator(".rhead .btn", has_text="Editar").count(), 0, "embaixo do nome, sem o Editar cômodo (é o lápis da lista de Cômodos)")
    r.eq(await pg.get_attribute('.top-actions [data-act="add-menu"]', "data-room"), "sala", "no alto, o Adicionar item com o cômodo")
    dt = pg.locator("#view .fold-all-button")
    if await pg.locator("#view section.zone > .zone-h").count():
        r.check(await dt.is_visible(), "o Abrir tudo e o Fechar tudo dos grupos")
        await dt.click()
        await pg.wait_for_timeout(200)
        r.eq(await pg.evaluate("[...new Set([...document.querySelectorAll('#zones section.zone > .zone-h')].map(h => h.getAttribute('aria-expanded')))]"), ["false"], "o Fechar tudo fecha os grupos do cômodo")
        await dt.click()
    r.check(await pg.evaluate(OVERFLOW), "sem rolagem para o lado")
    await r.shot(pg, "comodo")

    # -- a janela do item sem o Conversar
    await r.open(pg, "#/i/sal-001", "dialog.sheet h1")
    r.eq(await pg.locator('dialog.sheet .dlg-h [data-act="chat"]').count(), 0, "a janela do item sem o Conversar no alto")
    await pg.keyboard.press("Escape")

    # -- o Catalogar: a Zona embaixo do Cômodo, fechando pelo título (dentro do menu Adicionar)
    await r.open(pg, "#/c/quarto", ".rhead")
    await add(pg, "catalog")
    await pg.wait_for_selector("#c-zone")
    pos = await pg.evaluate("(() => { const c = document.querySelector('#c-room').closest('.field').getBoundingClientRect(), z = document.querySelector('#c-zone').closest('.field'); return [z.getBoundingClientRect().top >= c.bottom - 1, z.classList.contains('foldable')]; })()")
    r.eq(pos, [True, True], "a Zona embaixo do Cômodo, e ela fecha")
    await pg.click("#c-zone >> xpath=../label")
    r.eq(await pg.evaluate("document.querySelector('#c-zone').closest('.field').classList.contains('shut')"), True, "a Zona fecha pelo título")
    await pg.click("#c-zone >> xpath=../label")
    await r.shot(pg, "catalogar")
    await ctx.close()

    # -- no celular, o tema escuro e a cor de outro app
    ctx, pg = await r.page(b, "cel", "dark", accent="vermelho")
    await r.open(pg, "#/c/sala", ".rhead")
    r.check(await pg.evaluate(OVERFLOW), "celular: sem rolagem para o lado")
    r.eq(await pg.locator(".top-actions").is_visible(), False, "celular: o Adicionar e o Catalogar são o + da barra")
    await r.shot(pg, "comodo-cel")
    await ctx.close()


main("e2e_standards_family", body)

"""O que muda com a tela em Lit, em que a pintura não faz tudo de novo: o campo de toda busca é o mesmo enquanto se escreve (o teclado do celular não
fecha), com o foco e o cursor; o que se ligou à mão (o grupo fechado, o filtro marcado) não passa para a linha que tomou o lugar; o botão «Criando…»
volta ao que dizia; e o nome que uma pessoa escreveu, com cara de HTML, aparece como foi escrito e não vira marcação em tela nem janela nenhuma."""
from e2e_lib import INV_FAKE, main

UNSAFE_NAME = '<img src=x onerror="window.ENTROU=1"><b>Vaso</b> & "Cia"'


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "zones": True, "anexos": True})
    cons = r.api("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"]
    assets = r.api("POST", "api/rooms", {"kind": "bens"})["room"]["id"]
    for i in range(8):
        r.api("POST", "api/items", {"room": cons, "name": f"Consumível {i + 1}", "cat": "c-limpeza" if i % 2 else "c-higiene", "dur": 30})
        r.api("POST", "api/items", {"room": assets, "name": f"Bem {i + 1}", "cat": "imoveis" if i % 2 else "outros", "value": 1000})
    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "light", user="Ana")

    # -- escrever em cada busca, letra por letra: o campo é o mesmo, com o foco, o cursor e o que se escreveu
    for route, field in (("#/buscar", "search-q"), ("#/itens", "search-q"), ("#/comodos", "busca-comodos"), ("#/categorias", "busca-cats"), ("#/bens", "busca-bens"),
                        ("#/consumiveis", "busca-cons"), ("#/config", "busca-config"), ("#/pesquisas", "busca-pesq"), ("#/c/sala", "room-filter")):
        sel = f'#view [data-input="{field}"]'
        await r.open(pg, route, sel)
        await pg.wait_for_timeout(250)
        await pg.click(sel)
        await pg.evaluate("(s) => { document.querySelector(s).__eu = 1; }", sel)
        for letter in "caro":
            await pg.keyboard.type(letter)
            await pg.wait_for_timeout(160)
        await pg.keyboard.press("Backspace")
        await pg.wait_for_timeout(200)
        r.eq(await pg.evaluate("(s) => { const c = document.querySelector(s); return [c.__eu === 1, document.activeElement === c, c.value, c.selectionStart]; }", sel),
             [True, True, "car", 3], f"{route}: o campo da busca é o mesmo enquanto se escreve")

    # -- o que se ligou à mão não passa para outro: o grupo fechado e o filtro que muda de lista
    await r.open(pg, "#/consumiveis", ".mscreen.cons .zone")
    closed_groups = "[...document.querySelectorAll('.mscreen.cons .zone')].map((z) => [z.dataset.zk, z.classList.contains('folded'), z.querySelector('.zone-h').getAttribute('aria-expanded')])"
    before = await pg.evaluate(closed_groups)
    await pg.click(".mscreen.cons .zone .zone-h")
    await pg.click('[data-act="cons-agrupar"][data-v="vence"]')
    r.check(all(z[1:] == [False, "true"] for z in await pg.evaluate(closed_groups)), "por Vencimento, nenhum grupo nasce fechado pelo da Categoria")
    await pg.click('[data-act="cons-agrupar"][data-v="cat"]')
    r.eq(await pg.evaluate(closed_groups), [[before[0][0], True, "false"], *before[1:]], "de volta à Categoria, só o que se fechou")
    await r.open(pg, "#/itens", "#results")
    await pg.click('[data-act="search-falta"][data-v="foto"]')
    r.eq(await pg.evaluate("[...document.querySelectorAll('[data-act=\"search-falta\"]')].map((x) => [x.classList.contains('on'), x.getAttribute('aria-pressed')])"),
         [[True, "true"], [False, "false"], [False, "false"]], "o filtro marcado")
    await pg.fill('#view [data-input="search-q"]', "nada com esse nome")
    await pg.click('#results [data-act="search-reset"]')
    r.eq(await pg.evaluate("[...document.querySelectorAll('[data-act=\"search-falta\"]')].map((x) => [x.classList.contains('on'), x.getAttribute('aria-pressed')])"),
         [[False, "false"]] * 3, "Limpar filtros desmarca o que o toque marcou")
    await ctx.close()

    # -- por dentro: o botão ocupado, a tela pintada no meio do pedido e a foto da linha
    ctx, pg = await r.page(b, "pc", "light", user="Ana", without_csp=True)
    await r.on_the_inside(pg, "#/config/dados", '[data-act="backup-create"]')
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")
    r.eq(await pg.evaluate("""async () => { const T = window.INV_T, bt = () => document.querySelector('[data-act="backup-create"]'), diz = () => [bt().textContent.trim(), bt().disabled, !!bt().querySelector('svg')], res = [diz()];
        let solta; F('POST', '^api/backups$', () => new Promise((ok, erro) => { solta = () => erro(new Error('A pasta sumiu.')); }));
        const eu = bt(); eu.click(); await dorme(40); res.push(diz());
        T.draw('x', document.createElement('div')); res.push(diz());            // outra pintura, noutro lugar, não solta
        solta(); await ate(() => !bt().disabled); res.push(diz(), bt() === eu);
        eu.click(); await dorme(40); T.renderView(false); await dorme(200); res.push(diz()); solta(); return res; }"""),
         [["Criar backup", False, True], ["Criando", True, False], ["Criando", True, False], ["Criar backup", False, True], True, ["Criar backup", False, True]], "o botão ocupado volta ao que dizia")
    r.eq(await pg.evaluate("""() => { const T = window.INV_T, d = document.createElement('div'), it = T.S.items[0], A = { file: 'f1', nome: 'Nota', tipo: 'application/pdf', tam: 2048 }; document.body.append(d);
        const res = [], n = () => d.querySelectorAll('li.attachment-row').length;
        T.draw(T.attachmentsHtml(it), d); res.push(n()); T.draw(T.attachmentsBody({ ...it, anexos: [A] }), d.querySelector('[data-anexos]')); res.push(n());  // só o miolo
        T.draw(T.attachmentsHtml({ ...it, anexos: [A, A] }), d); res.push(n(), d.querySelector('h3').textContent.trim());                                    // e tudo outra vez, por cima
        T.draw(T.searchFor({ id: 'zz' }, 'Procurar', 'a'), d); const c = d.querySelector('input'); res.push([c.value, c.defaultValue]); c.value = 'b'; res.push(c.defaultValue);
        res.push(T.buildElement(T.oti('tag')).className); d.remove(); return res; }"""),
         [0, 1, 2, "Anexos (2)", ["a", "a"], "a", "ot-ic"], "o lugar desenhado pelos dois, o valor de início do campo e o pedaço solto")
    await ctx.close()

    # -- o texto de uma pessoa, com cara de HTML: nas telas, na ficha, nas janelas e nas perguntas
    item = r.api("POST", "api/items", {"room": "sala", "name": UNSAFE_NAME, "details": UNSAFE_NAME, "zone": UNSAFE_NAME, "cat": "decoracao", "value": 900000, "lentTo": UNSAFE_NAME, "sale": {"price": 10, "note": UNSAFE_NAME}})["item"]
    r.api("POST", "api/items", {"room": cons, "name": UNSAFE_NAME, "details": UNSAFE_NAME, "cat": "c-limpeza", "dur": 3})
    ctx, pg = await r.page(b, "pc", "light", user=UNSAFE_NAME)
    no_markup = "() => [window.ENTROU || 0, document.querySelectorAll('img[src=\"x\"], [onerror]').length, /&lt;|&amp;|\\[object/.test(document.body.innerText)]"
    for route in ("#/", "#/itens?q=vaso", "#/buscar?q=img", "#/c/sala", "#/c/sala/conferir", "#/consumiveis", "#/vendas", "#/graficos", "#/relatorio", "#/pesquisas"):
        await r.open(pg, route)
        await pg.wait_for_timeout(250)
        r.eq(await pg.evaluate(no_markup), [0, 0, False], f"{route}: o nome com cara de HTML é só texto")
    await r.open(pg, f"#/i/{item['id']}", "dialog.sheet")
    r.check(UNSAFE_NAME in " ".join((await pg.text_content("dialog.sheet .ihead h1")).split()), "a ficha mostra o nome como foi escrito")
    r.eq(await pg.evaluate(no_markup), [0, 0, False], "a ficha")
    for opener in ('dialog.sheet [data-act="item-edit"]', 'dialog.sheet [data-act="item-move"]', 'dialog.sheet [data-act="item-dup"]', 'dialog.sheet [data-act="venda-vendido"]', 'dialog.sheet [data-act="conserto"]'):
        await pg.click(opener)
        await pg.wait_for_selector("dialog.modal")
        await pg.wait_for_timeout(200)
        r.eq(await pg.evaluate(no_markup), [0, 0, False], f"a janela de {opener.split(chr(34))[1]}")
        await pg.keyboard.press("Escape")
        await pg.wait_for_timeout(150)
        if await pg.locator('dialog.leave [data-r="descartar"]').count():  # o Duplicar pergunta antes de fechar
            await pg.click('dialog.leave [data-r="descartar"]')
        await pg.wait_for_selector("dialog.modal", state="detached")
    # a pergunta de apagar e o aviso levam o nome
    await pg.click('dialog.sheet [data-act="item-edit"]')
    await pg.click('dialog.modal [data-ed="delete"]')
    await pg.wait_for_selector("dialog.narrow [data-r]")
    r.check(UNSAFE_NAME in " ".join((await pg.text_content("dialog.narrow .dlg-b")).split()), "a pergunta de apagar diz o nome como foi escrito")
    r.eq(await pg.evaluate(no_markup), [0, 0, False], "a pergunta de apagar")
    await b.close()


main("e2e_render", body)

# EconomIA 1.122.0, Mais › Gráficos › Ordem dos cartões.. O botão no fim da própria tela e nada em Configurações; a janela do ResolvIA (o ícone, a
# frase, uma linha por cartão com o ícone, o nome, a alça e a chave Mostrar; o Voltar à ordem de sempre no fim); arrastar pela alça, recarregar e a
# ordem continua (o config.json, para todos os aparelhos); desligar: sai da tela e fica apagado na janela; o Voltar desativado na ordem de sempre e,
# depois de arrastar, volta sem ligar o escondido; todos escondidos; o erro ao gravar volta e avisa; sem os Postos, o Combustível fica fora da tela e
# da janela; no computador, a janela no meio. O Relatório com a ordem dele (o Resumo, cada gráfico e, com o Mostrar itens, os Itens), sem mexer na
# dos Gráficos; o cabeçalho e a marca não mudam de lugar. Perto da borda, a janela rola sozinha; os vizinhos abrem o espaço da altura da linha
# levada; o cartão que não aparece agora guarda o lugar. O servidor de verdade, com gastos inventados.
import asyncio
import os
import shutil
from datetime import date, timedelta

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_more, check, waits, close_dialog, page, summary

ALWAYS = ["pago_acima", "economia", "gasto", "reposicao", "combustivel"]
NAMES = ["Pago acima do menor preço", "Economia de verdade", "Gasto por mês e por loja", "Reposição: real × planejada", "Combustível"]
PRINTS = os.environ.get("PRINTS_REVISAO")  # a pasta _revisao/prints, para os prints da janela (só quando pedido)


def before(S):
    h = date.today()
    days = {(h - timedelta(days=d)).isoformat(): [{"loja": store, "total": v, "fonte": "nota"}]
            for d, store, v in ((95, "Mercado Sol", 210.5), (63, "Mercado Lua", 180.0), (33, "Mercado Sol", 150.0), (2, "Mercado Lua", 95.2))}
    S.write_json(S.EXPENSES, {"dias": days})


async def on_screen(pg):
    return await pg.evaluate("[...document.querySelectorAll('#gr-body .g-block')].map(b => b.dataset.g)")


async def in_report(pg):
    """O que o Relatório mostra, de cima para baixo."""
    return await pg.evaluate("""() => [...document.querySelectorAll('#report-body > *')].map((e) => e.dataset.g || e.id || (e.matches('.panel') ? 'itens' : e.classList[0]))""")


async def in_dialog(pg):
    return await pg.evaluate("""() => [...document.querySelectorAll('#window-body .ord-line')].map(li => ({id: li.dataset.cartao,
      nome: li.querySelector('.ord-name').textContent, off: li.classList.contains('ord-off'), on: li.querySelector('[data-mostrar]').checked}))""")


async def back_off(pg):
    return await pg.evaluate("document.getElementById('ord-back').disabled")


async def open_order(pg, button="#grOrdem"):
    await waits(pg, "() => !document.getElementById('gr-body').hasAttribute('aria-busy')")  # os gráficos chegaram
    await pg.click(button)
    await waits(pg, "() => !document.getElementById('window').hidden && document.querySelectorAll('#window-body .ord-line').length > 0")


async def drag(pg, src, to):
    """Segura a alça da linha de e solta no meio da linha para (de cima para baixo, um pouco além do meio)."""
    a = await pg.locator(f'#window-body [data-cartao="{src}"] .grip').bounding_box()
    b = await pg.locator(f'#window-body [data-cartao="{to}"]').bounding_box()
    x, y = a["x"] + a["width"] / 2, a["y"] + a["height"] / 2
    target = b["y"] + b["height"] / 2 + (8 if b["y"] > a["y"] else -8)
    await pg.mouse.move(x, y)
    await pg.mouse.down()
    for k in range(1, 11):
        await pg.mouse.move(x, y + (target - y) * k / 10)
        await pg.wait_for_timeout(20)
    await pg.mouse.up()


async def config_has(app, pg, key, value):
    """O guardado é o valor. A inflação da casa não aparece nesta casa, sem histórico de preços: a ordem guarda o lugar dela."""
    for _ in range(50):
        v = app.saved_config().get(key)
        if v == value or value and key.endswith("_ordem") and "inflacao" in (v or []) and [x for x in v if x != "inflacao"] == value:
            return True
        await pg.wait_for_timeout(100)
    return False


async def report(app, pg):
    """O Relatório, com a ordem e os escondidos dele."""
    HDR, END = ["report-header"], ["report-brand", "relOrdem"]
    await open_more(pg, "relatorio")
    await waits(pg, "() => document.querySelectorAll('#report-body .g-block').length === 5 && !!document.getElementById('relOrdem')")
    check(await in_report(pg) == HDR + ["g-nums"] + ALWAYS + END, f"o Relatório na ordem de sempre, com o botão embaixo da marca ({await in_report(pg)})")
    b = await pg.evaluate("""() => { const o = document.getElementById('relOrdem'), g = document.getElementById('grOrdem'); return [o.textContent, o.className === g.className, !!o.querySelector('svg'), Math.round(o.getBoundingClientRect().height)]; }""")
    check(b == ["Ordem dos cartões", True, True, 50], f"o mesmo botão dos Gráficos ({b})")
    await open_order(pg, "#relOrdem")
    hdr = await pg.evaluate("[document.getElementById('window-heading-txt').textContent, document.querySelector('#window-body .ord-note').textContent]")
    check(hdr == ["Ordem dos cartões", "A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa."], f"a mesma janela, com a frase do Relatório ({hdr})")
    js = await in_dialog(pg)
    check([x["id"] for x in js] == ["numeros"] + ALWAYS and [x["nome"] for x in js] == ["Resumo"] + NAMES and await back_off(pg), f"uma linha por cartão que ele tem agora, sem os Itens ({js})")
    await pg.screenshot(path=os.path.join(SHOTS, "ecord-relatorio-390.png"))

    # arrastar: só a do Relatório muda
    graph = [app.saved_config().get(k) for k in ("graficos_ordem", "graficos_ocultos")]
    await drag(pg, "numeros", "economia")
    new_one = ["pago_acima", "economia", "numeros", "gasto", "reposicao", "combustivel", "itens"]
    check(await config_has(app, pg, "relatorio_ordem", new_one), f"arrastar grava a ordem do Relatório ({app.saved_config().get('relatorio_ordem')})")
    check(await in_report(pg) == HDR + ["pago_acima", "economia", "g-nums", "gasto", "reposicao", "combustivel"] + END, f"a tela na ordem nova, com o cabeçalho e a marca no lugar ({await in_report(pg)})")
    await pg.click('#window-body [data-mostrar="economia"]')
    check(await config_has(app, pg, "relatorio_ocultos", ["economia"]), "desligar grava o escondido do Relatório")
    check("economia" not in await in_report(pg), "e ele sai do Relatório")
    check([app.saved_config().get(k) for k in ("graficos_ordem", "graficos_ocultos")] == graph and await on_screen(pg) == ALWAYS, f"os Gráficos continuam como estavam ({await on_screen(pg)})")
    await close_dialog(pg)

    # com o Mostrar itens, os Itens entram na tela e na janela
    if await pg.get_attribute("#report-filters-l", "aria-expanded") == "false":
        await pg.click("#report-filters-l")
    await pg.click("#report-filters .report-items")
    check(await in_report(pg) == HDR + ["pago_acima", "g-nums", "gasto", "reposicao", "combustivel", "itens"] + END, f"com o Mostrar itens, os Itens no fim ({await in_report(pg)})")
    await open_order(pg, "#relOrdem")
    check([(x["id"], x["nome"]) for x in await in_dialog(pg)][-1] == ("itens", "Itens"), "e na janela também")
    await drag(pg, "itens", "pago_acima")
    check(await config_has(app, pg, "relatorio_ordem", ["itens"] + new_one[:-1]), f"os Itens no alto ({app.saved_config().get('relatorio_ordem')})")
    await close_dialog(pg)
    await pg.reload()
    await waits(pg, "() => document.querySelectorAll('#report-body .g-block').length === 4")
    check(await in_report(pg) == HDR + ["itens", "pago_acima", "g-nums", "gasto", "reposicao", "combustivel"] + END, f"depois de recarregar, a mesma ordem ({await in_report(pg)})")

    # o Voltar à ordem de sempre volta só a ordem; com tudo escondido, a frase dos Gráficos
    await open_order(pg, "#relOrdem")
    await pg.click("#ord-back")
    check(await config_has(app, pg, "relatorio_ordem", []) and app.saved_config().get("relatorio_ocultos") == ["economia"] and await back_off(pg), "o Voltar à ordem de sempre volta só a ordem")
    for i in ["numeros", "pago_acima", "gasto", "reposicao", "combustivel", "itens"]:
        await pg.click(f'#window-body [data-mostrar="{i}"]')
    check(await config_has(app, pg, "relatorio_ocultos", ["economia", "numeros", "pago_acima", "gasto", "reposicao", "combustivel", "itens"]), f"todos desligados ({app.saved_config().get('relatorio_ocultos')})")
    pdf = "() => { const x = document.getElementById('report-pdf'); return [x.tagName, x.disabled === true, x.hasAttribute('href'), x.getClientRects().length, x.textContent.trim()]; }"
    v = [await pg.evaluate("document.querySelector('#report-body .order-empty').textContent"), await pg.evaluate(pdf)]
    # Nada para baixar com tudo escondido: o Baixar PDF fica no lugar, desligado (como no ResolvIA e no OdisseIA)
    check(v == ["Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.", ["BUTTON", True, False, 1, "Baixar PDF"]] and await in_report(pg) == HDR + ["hint"] + END, f"todos escondidos: a mesma frase, com o Baixar PDF desligado ({v}, {await in_report(pg)})")
    await pg.click('#window-body [data-mostrar="gasto"]')
    await waits(pg, "() => document.querySelectorAll('#report-body .g-block').length === 1")
    v = await pg.evaluate(pdf)
    check(v == ["A", False, True, 1, "Baixar PDF"] and "api/" in await pg.get_attribute("#report-pdf", "href"), f"um cartão de volta, o Baixar PDF também ({v})")
    await pg.click('#window-body [data-mostrar="gasto"]')
    await close_dialog(pg)
    app.S.write_config(dict(app.saved_config(), relatorio_ordem=[], relatorio_ocultos=[]))
    await pg.reload()
    await open_more(pg, "graficos")
    await waits(pg, "() => document.querySelectorAll('#gr-body .g-block').length === 5")


async def scrolls_alone(app, pg):
    """Numa tela baixa, com a lista maior que a janela, a última linha vai ao alto num gesto só."""
    app.S.write_config(dict(app.saved_config(), relatorio_ordem=[], relatorio_ocultos=[]))
    await pg.set_viewport_size({"width": 390, "height": 520})
    await pg.reload()
    await open_more(pg, "relatorio")
    await waits(pg, "() => document.querySelectorAll('#report-body .g-block').length === 5 && !!document.querySelector('#report-body .report-list')")
    await open_order(pg, "#relOrdem")
    await waits(pg, "() => document.querySelector('#window .window').getAnimations().length === 0")
    top = lambda: pg.evaluate("Math.round(document.getElementById('window-body').scrollTop)")  # noqa: E731
    background = await pg.evaluate("() => { const c = document.getElementById('window-body'); c.scrollTop = 9999; return Math.round(c.scrollTop); }")
    check(background > 60, f"a lista é maior que a janela ({background})")
    before, title = [x["id"] for x in await in_dialog(pg)], await pg.locator("#window .window-header").bounding_box()
    g = await pg.locator("#window-body .ord-line .grip").last.bounding_box()
    x, y, top_edge = g["x"] + g["width"] / 2, g["y"] + g["height"] / 2, title["y"] + title["height"] + 4
    await pg.mouse.move(x, y)
    await pg.mouse.down()
    await pg.wait_for_timeout(200)
    check(await top() == background, "pegar a de baixo não rola nada")
    await pg.mouse.move(x, top_edge, steps=6)
    await waits(pg, "() => document.getElementById('window-body').scrollTop === 0")
    # e até o fim de novo, sem a janela crescer com a linha levada
    await pg.mouse.move(x, 516, steps=6)
    await waits(pg, f"() => Math.round(document.getElementById('window-body').scrollTop) >= {background}")
    await pg.wait_for_timeout(200)
    check(await top() == background, f"a janela para no fim dela ({await top()} de {background})")
    await pg.mouse.move(x, top_edge, steps=6)
    await waits(pg, "() => document.getElementById('window-body').scrollTop === 0")
    await pg.screenshot(path=os.path.join(SHOTS, "ecord-rola-390.png"))
    await pg.mouse.up()
    check(await config_has(app, pg, "relatorio_ordem", ["itens"] + before[:-1]), f"a última linha no alto, num gesto só ({app.saved_config().get('relatorio_ordem')})")
    await pg.set_viewport_size({"width": 390, "height": 844})

    # os vizinhos abrem o espaço da altura da linha levada (com o nome em duas linhas, encostava)
    await pg.evaluate("document.querySelector('#window-body [data-cartao=\"gasto\"] .ord-name').textContent = 'Gasto por mês e por loja, com um nome de duas linhas'")
    a = await pg.locator('#window-body [data-cartao="gasto"] .grip').bounding_box()
    alt = await pg.evaluate("[...document.querySelectorAll('#window-body .ord-line')].map(l => [l.dataset.cartao, l.getBoundingClientRect().height])")
    alt = dict(alt)
    await pg.mouse.move(a["x"] + 20, a["y"] + 20)
    await pg.mouse.down()
    await pg.mouse.move(a["x"] + 20, a["y"] + 20 - alt["gasto"] - 20, steps=8)
    await waits(pg, "() => document.querySelector('#window-body [data-cartao=\"economia\"]').getAnimations().length === 0")
    dy = await pg.evaluate("new DOMMatrix(getComputedStyle(document.querySelector('#window-body [data-cartao=\"economia\"]')).transform).m42")
    check(alt["gasto"] > alt["economia"] + 10 and abs(dy - alt["gasto"]) < 0.6, f"o vizinho abre o espaço da altura da linha levada ({dy} de {alt['gasto']}; a do vizinho tem {alt['economia']})")
    await pg.mouse.move(a["x"] + 20, a["y"] + 20, steps=4)
    await pg.mouse.up()
    await close_dialog(pg)

    # com o Mostrar itens desligado, os Itens guardam o lugar quando outro é arrastado
    app.S.write_config(dict(app.saved_config(), relatorio_ordem=["pago_acima", "itens", "numeros", "economia", "gasto", "reposicao", "combustivel"]))
    await pg.reload()
    await waits(pg, "() => document.querySelectorAll('#report-body .g-block').length === 5")
    if await pg.get_attribute("#report-filters-l", "aria-expanded") == "false":
        await pg.click("#report-filters-l")
    await pg.click("#report-filters .report-items")
    await waits(pg, "() => !document.querySelector('#report-body .report-list')")
    await open_order(pg, "#relOrdem")
    await drag(pg, "combustivel", "numeros")
    new_one = ["pago_acima", "itens", "combustivel", "numeros", "economia", "gasto", "reposicao"]
    check(await config_has(app, pg, "relatorio_ordem", new_one), f"o que não aparece agora guarda o lugar ({app.saved_config().get('relatorio_ordem')})")
    await close_dialog(pg)
    app.S.write_config(dict(app.saved_config(), relatorio_ordem=[]))
    await pg.reload()
    await open_more(pg, "graficos")
    await waits(pg, "() => document.querySelectorAll('#gr-body .g-block').length === 5")


async def main():
    with App({"cep": CEP, "raio_km": 2, "categorias": ["mercados"], "lista": [{"produto": "Café Serra Azul"}]}, fetch=False, before=before) as app:
        async with async_playwright() as p:
            b, pg = await page(p, dark_tone=False)
            await pg.goto(app.url)
            await waits(pg, "() => !!document.querySelector('.tabbar [data-view=\"mais\"]')")
            await open_more(pg, "graficos")
            await waits(pg, "() => document.querySelectorAll('#gr-body .g-block').length === 5 && !!document.getElementById('grOrdem')")
            check(await on_screen(pg) == ALWAYS, "de início, a ordem de sempre, com todos")
            end = await pg.evaluate("""() => { const o = document.getElementById('grOrdem'), c = document.getElementById('gr-body');
              return [o === c.lastElementChild, o.previousElementSibling.dataset.g, o.textContent, !!o.querySelector('svg'),
                      Math.round(o.getBoundingClientRect().height), Math.round(o.getBoundingClientRect().width) === Math.round(c.getBoundingClientRect().width)]; }""")
            check(end == [True, "combustivel", "Ordem dos cartões", True, 50, True], f"o botão Ordem dos cartões no fim da própria tela, com o ícone, na largura toda ({end})")
            gaps = await pg.evaluate("() => { const b = [...document.querySelectorAll('#gr-body > *')]; return b.slice(1).map((x, i) => Math.round(x.getBoundingClientRect().top - b[i].getBoundingClientRect().bottom)); }")
            check(set(gaps) == {18}, f"18 px entre os cartões e antes do botão ({gaps})")
            # nada em Configurações
            for tab in ("integracoes", "casa", "dados", "aparencia", "opcoes"):
                await open_more(pg, tab)
            cfg = await pg.evaluate("[...document.querySelectorAll('.more-panel:not(#mp-graficos,#mp-relatorio)')].map(x => x.textContent).join(' ')")
            check("Ordem dos cartões" not in cfg and "ordem dos cart" not in cfg.lower(), "nada da Ordem dos cartões em Configurações nem nas outras telas de Mais")
            await open_more(pg, "graficos")
            await waits(pg, "() => document.querySelectorAll('#gr-body .g-block').length === 5")

            # a janela
            await open_order(pg)
            hdr = await pg.evaluate("[document.getElementById('window-heading-txt').textContent, document.querySelector('#window-ic svg').innerHTML === document.querySelector('.order-end svg').innerHTML, document.querySelector('#window-body .ord-note').textContent]")
            check(hdr == ["Ordem dos cartões", True, "A ordem dos Gráficos e quais cartões aparecem, para todos da casa."], f"o título com o ícone do botão e a frase do ResolvIA ({hdr})")
            js = await in_dialog(pg)
            check([x["id"] for x in js] == ALWAYS and [x["nome"] for x in js] == NAMES and all(x["on"] and not x["off"] for x in js), f"uma linha por cartão, na ordem, todas ligadas ({js})")
            row = await pg.evaluate("""() => { const li = document.querySelector('#window-body .ord-line'), g = li.querySelector('.grip'), s = li.querySelector('[data-mostrar]');
              return [[...li.children].map(x => x.className), g.tabIndex, g.getAttribute('aria-label'), g.title, s.getAttribute('role'), s.getAttribute('aria-label'),
                      !!li.querySelector('.h-ic svg'), getComputedStyle(g).touchAction]; }""")
            check(row == [["h-ic", "ord-name", "grip", "switch"], -1, "Arrastar Pago acima do menor preço", "Arrastar para mudar a ordem", "switch",
                            "Mostrar Pago acima do menor preço", True, "none"], f"o ícone, o nome, a alça e a chave Mostrar ({row})")
            vt = await pg.evaluate("""() => { const v = document.getElementById('ord-back'), c = document.getElementById('window-body'), cs = getComputedStyle(c);
              return [v.parentElement === c.lastElementChild && getComputedStyle(v.parentElement).position === 'sticky', v.textContent, !!v.querySelector('svg'), v.classList.contains('ghost'), v.disabled, getComputedStyle(v).opacity,
                      Math.round(v.getBoundingClientRect().width) === Math.round(c.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight))]; }""")
            check(vt == [True, "Voltar à ordem de sempre", True, True, True, "0.45", True], f"o Voltar à ordem de sempre no pé da janela, preso, de contorno, na largura toda, desativado e apagado na ordem de sempre ({vt})")
            await pg.screenshot(path=os.path.join(SHOTS, "ecord-390.png"))
            if PRINTS:
                shutil.copy(os.path.join(SHOTS, "ecord-390.png"), os.path.join(PRINTS, "economia-ordem-390.png"))

            # arrastar pela alça: a ordem muda na janela e na tela, e fica gravada
            await drag(pg, "pago_acima", "gasto")
            new_one = ["economia", "gasto", "pago_acima", "reposicao", "combustivel"]
            check(await config_has(app, pg, "graficos_ordem", new_one), f"arrastar grava a ordem nova ({app.saved_config().get('graficos_ordem')})")
            check([x["id"] for x in await in_dialog(pg)] == new_one, "a janela na ordem nova")
            check(await on_screen(pg) == new_one, "a tela na ordem nova")
            check(not await back_off(pg), "fora da ordem de sempre, o Voltar liga")
            await drag(pg, "combustivel", "economia")
            new_one = ["combustivel", "economia", "gasto", "pago_acima", "reposicao"]
            check(await config_has(app, pg, "graficos_ordem", new_one), f"de baixo para cima também ({app.saved_config().get('graficos_ordem')})")

            # desligar: sai da tela e fica apagado na janela
            await pg.click('#window-body [data-mostrar="gasto"]')
            check(await config_has(app, pg, "graficos_ocultos", ["gasto"]), "desligar grava o escondido")
            js = await in_dialog(pg)
            check([x["id"] for x in js] == new_one and [x["off"] for x in js] == [False, False, True, False, False] and not js[2]["on"], f"o desligado fica no lugar, apagado ({js})")
            colors = await pg.evaluate("""() => [getComputedStyle(document.querySelector('#window-body [data-cartao="gasto"] .ord-name')).color,
              getComputedStyle(document.querySelector('#window-body [data-cartao="economia"] .ord-name')).color, getComputedStyle(document.documentElement).getPropertyValue('--muted').trim()]""")
            check(colors[0] != colors[1], f"o nome do desligado na cor apagada ({colors})")
            # o desligado tem o mesmo desenho dos outros (o .off da página é o selo do desconto, de 4,4em: o nome ficava
            # uma letra por linha)
            alt = await pg.evaluate("""() => [...document.querySelectorAll('#window-body .ord-line')].map(li => [Math.round(li.getBoundingClientRect().height),
              Math.round(li.querySelector('.ord-name').getBoundingClientRect().width), Math.round(li.getBoundingClientRect().width)])""")
            check(alt[2][0] <= max(a[0] for i, a in enumerate(alt) if i != 2) and alt[2][1] > 100 and alt[2][2] == alt[0][2], f"a linha desligada do tamanho das outras ({alt})")
            check(await on_screen(pg) == ["combustivel", "economia", "pago_acima", "reposicao"], "o desligado sai da tela")
            await close_dialog(pg)

            # recarregar: a ordem e o escondido continuam
            await pg.reload()
            await waits(pg, "() => document.querySelectorAll('#gr-body .g-block').length === 4")
            check(await on_screen(pg) == ["combustivel", "economia", "pago_acima", "reposicao"], "depois de recarregar, a mesma ordem, sem o escondido")
            await open_order(pg)
            js = await in_dialog(pg)
            check([x["id"] for x in js] == new_one and [x["off"] for x in js] == [False, False, True, False, False], "a janela também")

            # Voltar à ordem de sempre: volta só a ordem (o escondido continua escondido)
            await pg.click("#ord-back")
            check(await config_has(app, pg, "graficos_ordem", []), "o Voltar grava a ordem de sempre (vazia)")
            check(app.saved_config().get("graficos_ocultos") == ["gasto"], "o escondido continua escondido")
            js = await in_dialog(pg)
            check([x["id"] for x in js] == ALWAYS and [x["off"] for x in js] == [False, False, True, False, False], f"a janela na ordem de sempre, o Gasto apagado ({js})")
            check(await back_off(pg), "de volta à ordem de sempre, o Voltar desativa")
            check(await on_screen(pg) == ["pago_acima", "economia", "reposicao", "combustivel"], "a tela na ordem de sempre, sem o escondido")
            await pg.focus('#window-body [data-mostrar="gasto"]')
            await pg.keyboard.press("Space")
            check(await config_has(app, pg, "graficos_ocultos", []), "pelo teclado, a chave liga de novo")
            check(await pg.evaluate("document.activeElement.dataset.mostrar") == "gasto", "o foco fica na mesma chave")
            check(await on_screen(pg) == ALWAYS, "ligado, volta para a tela no lugar dele")

            # todos escondidos
            for i in ALWAYS:
                await pg.click(f'#window-body [data-mostrar="{i}"]')
            check(await config_has(app, pg, "graficos_ocultos", ALWAYS), "todos desligados")
            empty = await pg.evaluate("[document.querySelectorAll('#gr-body .g-block').length, (document.querySelector('#gr-body .order-empty') || {}).textContent, !!document.getElementById('grOrdem')]")
            check(empty == [0, "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.", True], f"todos escondidos: a frase e o botão ficam ({empty})")
            for i in ALWAYS:
                await pg.click(f'#window-body [data-mostrar="{i}"]')
            check(await config_has(app, pg, "graficos_ocultos", []), "todos ligados de novo")

            # o erro ao gravar: volta e avisa
            await pg.route("**/api/graficos/ordem", lambda r: r.abort())
            await pg.click('#window-body [data-mostrar="economia"]')
            await waits(pg, "() => !document.getElementById('toast').hidden && /Sem conexão/.test(document.getElementById('toast').textContent)")
            check(await pg.is_checked('#window-body [data-mostrar="economia"]') and await on_screen(pg) == ALWAYS, "sem conexão: a chave volta e o cartão também")
            check(app.saved_config().get("graficos_ocultos") == [], "nada gravado")
            await pg.unroute("**/api/graficos/ordem")
            await close_dialog(pg)

            await report(app, pg)
            await scrolls_alone(app, pg)

            # sem os Postos, o Combustível fica fora da tela e da janela (a regra dele)
            app.S.write_config(dict(app.saved_config(), postos=False))
            await pg.reload()
            await waits(pg, "() => document.querySelectorAll('#gr-body .g-block').length === 4")
            await open_order(pg)
            check([x["id"] for x in await in_dialog(pg)] == ALWAYS[:4], "sem os Postos, o Combustível nem aparece na janela")
            await drag(pg, "reposicao", "pago_acima")
            check(await config_has(app, pg, "graficos_ordem", ["reposicao", "pago_acima", "economia", "gasto", "combustivel"]), "arrastar com ele fora: ele fica no lugar")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()

            # no computador: a janela no meio, com 560 px
            app.S.write_config(dict(app.saved_config(), postos=True, graficos_ordem=[], graficos_ocultos=["reposicao"]))
            b, pg = await page(p, width=1280, height=900, dark_tone=False)
            await pg.goto(app.url)
            await waits(pg, "() => !!document.querySelector('#sidebar [data-lado=\"mais\"]')")
            await open_more(pg, "graficos", computer=True)
            await waits(pg, "() => document.querySelectorAll('#gr-body .g-block').length === 4 && !!document.getElementById('grOrdem')")
            await pg.evaluate("document.getElementById('grOrdem').scrollIntoView({block: 'end'})")
            await open_order(pg)
            wid = await pg.evaluate("Math.round(document.querySelector('#window .window').getBoundingClientRect().width)")
            check(wid == 560, f"no computador, a janela de 560 px ({wid})")
            check([x["off"] for x in await in_dialog(pg)] == [False, False, False, True, False], "o escondido de outro aparelho chega apagado")
            await pg.screenshot(path=os.path.join(SHOTS, "ecord-1280.png"))
            if PRINTS:
                shutil.copy(os.path.join(SHOTS, "ecord-1280.png"), os.path.join(PRINTS, "economia-ordem-1280.png"))
            await drag(pg, "gasto", "pago_acima")
            check(await config_has(app, pg, "graficos_ordem", ["gasto", "pago_acima", "economia", "reposicao", "combustivel"]), "no computador, arrastar com o mouse")
            await close_dialog(pg)
            # o Relatório: os gráficos dois a dois; o que sobra sozinho antes do Resumo (ou no fim) ocupa a linha
            app.S.write_config(dict(app.saved_config(), relatorio_ordem=["pago_acima", "numeros", "economia", "gasto", "reposicao", "combustivel", "itens"], relatorio_ocultos=["combustivel"]))
            await pg.reload()
            await open_more(pg, "relatorio", computer=True)
            await waits(pg, "() => document.querySelectorAll('#report-body .g-block').length === 4")
            wid = await pg.evaluate("""() => { const c = document.getElementById('report-body').getBoundingClientRect().width; return [...document.querySelectorAll('#report-body > :is(.g-block, .g-nums)')].map((e) => [e.dataset.g || 'numeros', Math.round(e.getBoundingClientRect().width / c * 100)]); }""")
            check(wid == [["pago_acima", 100], ["numeros", 100], ["economia", 49], ["gasto", 49], ["reposicao", 100]], f"no computador, o que sobra sozinho ocupa a linha ({wid})")
            await pg.screenshot(path=os.path.join(SHOTS, "ecord-relatorio-1280.png"), full_page=True)
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()
    summary()


if __name__ == "__main__":
    asyncio.run(main())

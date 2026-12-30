# O cartão Itens da lista só com a lista; o + de baixo abre a janela Novo item, como a do ResolvIA: o título com o ícone e o Fechar tudo no alto, os
# botões de trazer (numa grade, com o mesmo vão; O ícone ao lado, 50 px, dois por linha), o Item, o Onde comprar que fecha, e embaixo o Adicionar e
# abrir outro e o Adicionar, do mesmo tamanho. 18 px entre os blocos e 7 px do título de cada campo ao campo; o Histórico só com itens. O X, o toque
# fora e o Voltar fecham. O pé da Nova lista também. Casa inventada.
import asyncio
import datetime
import zoneinfo

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_more, add, check, waits, close_dialog, new_entry, page, summary

TODAY = datetime.datetime.now(zoneinfo.ZoneInfo("America/Sao_Paulo")).date()
DAY = lambda n: (TODAY + datetime.timedelta(days=n)).isoformat()  # noqa: E731
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias"], "lista": [{"produto": "Café Sol 500 g"}, {"produto": "Sabão Coral"}],
       "historico": [{"produto": "Ração Rex", "compras": [DAY(-30)], "saiu": DAY(-3)}]}
MEASURE_JS = """() => { const c = document.getElementById('window-body'), vis = (e) => e.getClientRects().length > 0, R = (e) => e.getBoundingClientRect();
  const blocos = [...document.querySelectorAll('#addArea > *, #addForm > *')].filter((e) => vis(e) && e.id !== 'addForm');
  const vaos = blocos.slice(1).map((e, i) => Math.round(R(e).top - (blocos[i].id === 'addForm' ? 0 : R(blocos[i]).bottom)));
  const tits = [...document.querySelectorAll('#addArea .window-heading')].filter(vis).map((t) => Math.round(R(t.nextElementSibling).top - R(t).bottom));
  const ts = [...document.querySelectorAll('.read-tiles > .read-tile')].filter(vis).map(R);
  const lin = [...new Set(ts.map((r) => Math.round(r.top)))].sort((a, b) => a - b);
  const hv = ts.filter((r, i) => i && Math.round(r.top) === Math.round(ts[i - 1].top)).map((r, i) => Math.round(r.left - ts[ts.indexOf(r) - 1].right));
  const vv = lin.slice(1).map((t, i) => Math.round(t - Math.max(...ts.filter((r) => Math.round(r.top) === lin[i]).map((r) => r.bottom))));
  const pe = [...document.querySelectorAll('#addForm .window-actions > *')].map((b) => [b.id, Math.round(R(b).width), Math.round(R(b).height), Math.round(R(b).top), b.scrollWidth <= b.clientWidth + 1]);
  return {tit: document.getElementById('window-heading-txt').textContent, ic: document.querySelectorAll('#window-ic svg').length, cab: [...document.querySelectorAll('.window-header .fold-all-button')].filter(vis).length,
    blocos: blocos.map((e) => e.id || e.className.split(' ').slice(0, 2).join('.')), vaos, tits, tiles: ts.length, deitado: [...document.querySelectorAll('.read-tiles > .read-tile')].filter(vis).every((e) => { const i = R(e.querySelector('svg')), r = R(e); return getComputedStyle(e).flexDirection === 'row' && Math.abs((i.top + i.bottom) / 2 - (r.top + r.bottom) / 2) < 2; }), alturas: [...new Set(ts.map((r) => Math.round(r.height)))], hv: [...new Set(hv)], vv: [...new Set(vv)], pe,
    dobra: [...document.querySelectorAll('#addArea .window-field.foldable')].filter(vis).map((c) => c.dataset.addField), item: !document.querySelector('[data-add-field] #new-item')}; }"""


async def main():
    with App(CFG, fetch=False) as app:
        async with async_playwright() as p:
            for width in (390, 320):
                tag = f"[{width}]"
                b, pg = await page(p, width)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                # o cartão Itens da lista só com a lista
                card = pg.locator("#v-lista section.panel", has=pg.locator("#h-lista"))
                check(await card.locator("#new-item, #new-aisle, #addOk, .read-tile, .hint").count() == 0 and await pg.locator("#addArea").is_hidden(),
                      f"{tag} o cartão Itens da lista sem o campo, a loja, o Adicionar, os quadrinhos e a frase")
                await pg.click("#tabAdd")
                await waits(pg, "() => !document.getElementById('window').hidden")
                m = await pg.evaluate(MEASURE_JS)
                check(m["tit"] == "Novo item" and m["ic"] == 1 and m["cab"] == 1, f"{tag} o título com o ícone e o Fechar tudo no alto ({m['tit']}, {m['ic']}, {m['cab']})")
                check(m["blocos"][0].startswith("window-field") and m["dobra"] == ["trazer", "onde"] and m["item"], f"{tag} o Item (não fecha), os quadrinhos e o Onde comprar (fecham) ({m['blocos']}, {m['dobra']})")
                # O Item é o primeiro da tela e do Tab, e o Enter nele ainda adiciona
                pri = await pg.evaluate("() => { const f = [...document.querySelectorAll('#window-body :is(input, button, select, textarea)')].filter((e) => e.getClientRects().length); return [f[0].id, !!f[1].closest('.read-tile') || f[1].id, document.querySelector('#addArea > .window-field #new-item') !== null, f[0].form.id]; }")
                check(pri == ["new-item", True, True, "addForm"], f"{tag} o Item é o primeiro campo, antes do Trazer ({pri})")
                check(set(m["vaos"]) == {18}, f"{tag} 18 px entre os blocos ({m['vaos']})")
                check(set(m["tits"]) == {7}, f"{tag} 7 px do título ao campo ({m['tits']})")
                check(m["tiles"] == 4 and m["alturas"] == [50] and m["hv"] == [8] and m["vv"] == [8] and m["deitado"], f"{tag} os botões de trazer numa grade, 50 px, o ícone ao lado, com 8 px entre eles ({m})")
                foot = m["pe"]
                check([x[0] for x in foot] == ["add-other", "addOk"] and foot[0][1] == foot[1][1] and foot[0][3] == foot[1][3] and foot[0][2] == 50 and foot[0][4] and foot[1][4],
                      f"{tag} o Adicionar e abrir outro e o Adicionar lado a lado, do mesmo tamanho, sem cortar ({foot})")
                # no celular, o teclado não abre sozinho (o phone-keyboard.js, igual em todos os apps): o foco no Item só vem do toque
                check(await pg.evaluate("document.activeElement.id") != "new-item", f"{tag} o teclado não abre sozinho")
                await pg.screenshot(path=SHOTS + f"/ecj-novo-item-{width}.png")
                # o Histórico: só com itens, sem a frase de explicação
                await pg.click("#histBtn")
                check(await pg.locator("#window-body #histBox").is_visible() and "ficam aqui" not in await pg.inner_text("#histBox"), f"{tag} o Histórico, sem a explicação")
                await pg.click("#histBtn")
                # o X, o toque fora e o Voltar fecham, sem sobrar entrada no histórico
                await pg.click("#window-x")
                await waits(pg, "() => document.getElementById('window').hidden && !(history.state && history.state.janela)")
                await new_entry(pg)
                await pg.mouse.click(width // 2, 20)
                await waits(pg, "() => document.getElementById('window').hidden && !(history.state && history.state.janela)")
                await new_entry(pg)
                await pg.go_back()
                await waits(pg, "() => document.getElementById('window').hidden")
                check(await pg.locator("#add-house #addArea").count() == 1 and await pg.text_content("#screenTitle") == "Agora", f"{tag} o X, o toque fora e o Voltar fecham")
                # Aberta sem um toque (o atalho, o aviso), a janela não põe a entrada no histórico, que o Chrome pularia no Voltar (e o Voltar
                # seguinte sairia do app); ela entra no toque seguinte, se a janela ainda está aberta
                await pg.evaluate("() => { window.__toque = false; Object.defineProperty(navigator, 'userActivation', {configurable: true, get: () => ({isActive: window.__toque})}); }")
                await pg.evaluate("() => document.getElementById('tabAdd').click()")
                await waits(pg, "() => !document.getElementById('window').hidden")
                r = await pg.evaluate("() => !!(history.state && history.state.janela)")
                check(r is False, f"{tag} aberta sem um toque, a janela não põe a entrada no histórico")
                await pg.evaluate("() => { window.__toque = true; }")
                await pg.click("#window-heading-txt")
                r = await pg.evaluate("() => !!(history.state && history.state.janela)")
                check(r is True, f"{tag} a entrada entra no toque seguinte")
                await pg.go_back()
                await waits(pg, "() => document.getElementById('window').hidden")
                await pg.evaluate("() => { window.__toque = false; document.getElementById('tabAdd').click(); }")
                await waits(pg, "() => !document.getElementById('window').hidden")
                await pg.evaluate("() => document.getElementById('window-x').click()")
                await waits(pg, "() => document.getElementById('window').hidden")
                await pg.evaluate("() => { window.__toque = true; }")
                await pg.click("#screenTitle")
                r = await pg.evaluate("() => [history.state && history.state.janela || null, document.getElementById('screenTitle').textContent]")
                check(r == [None, "Agora"], f"{tag} fechada antes do toque, a entrada não entra ({r})")
                await pg.evaluate("() => { delete navigator.userActivation; }")
                await b.close()

            # adicionar: a janela fecha; o Adicionar e abrir outro deixa aberta, limpa; o Histórico some sem itens
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            # O Descartar descarta; o texto voltava na próxima vez, e a janela nem perguntava mais
            for leave in ("x", "voltar"):
                await new_entry(pg)
                await pg.fill("#new-item", "leite")
                await pg.click('#new-aisle-choice [data-v="farmacias"]')
                await (pg.click("#window-x") if leave == "x" else pg.go_back())
                await waits(pg, "() => !document.getElementById('leave-window').hidden")
                await (pg.click("#leave-discard-button") if leave == "x" else pg.go_back())
                await waits(pg, "() => document.getElementById('window').hidden && !(history.state && history.state.janela)")
                await new_entry(pg)
                v = await pg.evaluate("() => [document.getElementById('new-item').value, document.getElementById('new-aisle').value, (document.querySelector('#new-aisle-choice [aria-pressed=\"true\"]') || {dataset: {}}).dataset.v]")
                check(v[:2] == ["", ""] and v[2] != "farmacias", f"descartado ({leave}): o Novo item volta limpo ({v})")
                await pg.click("#window-x")
                await waits(pg, "() => document.getElementById('window').hidden")
                check(await pg.is_hidden("#leave-window"), f"sem mudança, fecha sem perguntar ({leave})")
            for screen, field in (("reposicao", "#restock-name"), ("lojas", "#new-store")):
                await open_more(pg, screen)
                await pg.click("#tabAdd")
                await waits(pg, "() => !document.getElementById('window').hidden")
                await pg.fill(field, "leite")
                await pg.click("#window-x")
                await pg.click("#leave-discard-button")
                await waits(pg, "() => document.getElementById('window').hidden")
                await pg.click("#tabAdd")
                await waits(pg, "() => !document.getElementById('window').hidden")
                check(await pg.input_value(field) == "", f"e a janela de {screen} também")
                await pg.click("#window-x")
                await waits(pg, "() => document.getElementById('window').hidden")
            await pg.click('.tabbar [data-view="lista"]')
            await add(pg, "Vela Brisa", other=True)
            await pg.wait_for_timeout(600)
            check(await pg.locator("#window").is_visible() and await pg.input_value("#new-item") == "" and "Adicionado. Pode adicionar o próximo." in await pg.text_content("#toast"),
                  "o Adicionar e abrir outro: a janela fica, limpa, e o aviso aparece por cima")
            await add(pg, "Fósforo Lume")
            await waits(pg, "() => document.getElementById('window').hidden")
            await pg.wait_for_timeout(600)
            names = [i["produto"] for i in app.saved_config()["lista"]]
            check("Vela Brisa" in names and "Fósforo Lume" in names and await pg.locator("#wish li.item", has_text="Fósforo Lume").count() == 1, f"o Adicionar põe e fecha ({names})")
            await new_entry(pg)
            await pg.click("#histBtn")
            await pg.locator("#hist-list .hist-row", has_text="Ração Rex").locator(".hist-add").click()
            await pg.wait_for_timeout(700)
            await close_dialog(pg)
            await new_entry(pg)
            check(await pg.locator("#histBtn").is_hidden() and await pg.locator("#barcode-btn").is_visible(), "o Histórico vazio: o quadrinho some")
            g = await pg.evaluate("() => [...document.querySelectorAll('.read-tiles > .read-tile')].filter((e) => e.getClientRects().length).map((e) => Math.round(e.getBoundingClientRect().width))")
            check(len(g) == 3 and g[0] == g[1] and g[2] == g[0] * 2 + 8, f"com 3, dois na linha e o último na largura toda ({g})")
            await close_dialog(pg)
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()

    # o pé da Nova lista: os dois do mesmo tamanho, lado a lado, sem passar um por cima do outro
    with App(dict(CFG, opcoes={"listas": True}, listas=[{"id": "semana", "nome": "Compra semanal"}, {"id": "mes", "nome": "Compra mensal"}]), fetch=False) as app:
        async with async_playwright() as p:
            for width in (320, 390):
                b, pg = await page(p, width)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                await pg.click("#lists-bar [data-lnova]")
                await waits(pg, "() => !document.getElementById('window').hidden")
                foot = await pg.evaluate("""() => [...document.querySelectorAll('#window-body .window-actions > *')].map((b) => { const r = b.getBoundingClientRect();
                  return [b.textContent.trim(), Math.round(r.left), Math.round(r.right), Math.round(r.width), Math.round(r.top), b.scrollWidth <= b.clientWidth + 1]; })""")
                check(len(foot) == 2 and foot[0][3] == foot[1][3] and foot[0][4] == foot[1][4] and foot[1][1] - foot[0][2] == 10 and foot[0][5] and foot[1][5],
                      f"[{width}] Nova lista: o Adicionar e abrir outro e o Adicionar do mesmo tamanho, com 10 px entre eles, sem cortar ({foot})")
                await pg.screenshot(path=SHOTS + f"/ecj-nova-lista-{width}.png")
                await close_dialog(pg)
                # o Novo item com mais de uma lista: o campo Lista, na lista que o Agora mostra
                await pg.click('#lists-bar [data-la="mes"]')
                await new_entry(pg)
                check(await pg.locator("#add-list").is_visible() and await pg.input_value("#new-list") == "mes", f"[{width}] o Novo item abre na lista do Agora, com o campo Lista")
                await close_dialog(pg)
                await b.close()
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('#lists-bar [data-la="semana"]')
            await new_entry(pg)
            await pg.click('#new-list-choice [data-v="mes"]')  # A Lista em botões
            await add(pg, "Fita Crepe Tuim")
            await pg.wait_for_timeout(700)
            it = next(i for i in app.saved_config()["lista"] if i["produto"] == "Fita Crepe Tuim")
            check(it.get("listas") == ["mes"] and "Adicionado a Compra mensal" in await pg.text_content("#toast"), f"escolhida outra lista, o item entra nela ({it})")
            await pg.click('#lists-bar [data-la="semana"]')
            t = " ".join((await pg.inner_text("#wish")).split())
            check(t.startswith("Nada em Compra semanal. Adicione o que falta comprar.") and "aqui" not in t, f"a lista vazia sem o «aqui» ({t[:80]})")
            await b.close()
    summary()


asyncio.run(main())

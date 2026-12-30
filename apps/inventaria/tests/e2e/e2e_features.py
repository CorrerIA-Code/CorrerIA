"""Recursos. Na ficha de um eletrônico, de uma utilidade ou de um veículo, a seção Recursos (com título e ícone, como Tarefas no ResolvIA e
Novidades) e o botão Ver recursos (na largura toda, como o Buscar novidades e o Nova tarefa) pede à IA o que o equipamento tem; a lista fica na
ficha, com a fonte e Buscar de novo. Um móvel não tem o botão; com a IA desligada, some. Em Mais › Categorias, Utilidades e Veículos ficam fixas,
como Eletrônicos. Novidades › Eletrônicos, os recursos de todos os eletrônicos: a lista e a janela de um; Conferir novidades › Só eletrônicos
busca os que faltam. A aba Recursos das Pesquisas da IA (Buscar recursos) e o Apagar. Em Buscar recursos, o Todos (manda os ids de todos os
eletrônicos e busca de novo) e o Os que faltam, do mesmo tamanho, lado a lado e inativos enquanto a busca anda; o Escolher quais saiu."""
import json

from e2e_lib import OVERFLOW, SIZES, main

SIZES.setdefault("cel390", (390, 844, True))


async def body(r, p):
    r.start(search=False)
    b = await r.browser(p)
    ctx, pg = await r.page(b, "cel390", "dark")
    await r.open(pg, "#/i/sal-007", ".ihead")
    btn = pg.locator('dialog.sheet [data-act="item-rec"]')
    r.eq((await btn.inner_text()).strip(), "Ver recursos", "um eletrônico: o botão Ver recursos")
    # Uma seção com título e ícone, como Tarefas no ResolvIA e Novidades (antes, só o botão)
    sec = pg.locator('dialog.sheet [data-slot="item-rec"]')
    r.eq((await sec.locator(".inews-h").inner_text()).strip(), "Recursos", "a seção Recursos, com título")
    r.eq(await sec.locator('.inews-h use[href="#i-sliders"]').count(), 1, "com o ícone dela")
    r.eq((await sec.locator("> .muted").inner_text()).strip(), "Funções, modos e conexões deste modelo.", "e diz o que vem ali")
    w = await pg.evaluate("() => { const b = document.querySelector('dialog.sheet [data-act=\"item-rec\"]'), s = b.parentElement; return [Math.round(b.getBoundingClientRect().width), Math.round(s.getBoundingClientRect().width)]; }")
    r.check(abs(w[0] - w[1]) <= 2, f"na largura toda ({w})")
    await btn.click()
    await pg.wait_for_selector("dialog.sheet .rec-list li", timeout=8000)
    r.eq(await sec.locator(".inews-h").count(), 1, "o título não repete")
    items = [t.split("\n")[0] for t in await pg.locator("dialog.sheet .rec-list li").all_inner_texts()]
    r.eq(items, ["Wi-Fi", "Modo econômico", "Timer"], "os recursos que a IA disse")
    r.eq([await pg.locator("dialog.sheet .manual-sources-h").inner_text(), [t.strip() for t in await pg.locator("dialog.sheet .manual-sources a").all_inner_texts()]], ["Fonte", ["exemplo.com.br"]],
         "1.216.0: a fonte embaixo, na lista, como em toda pesquisa")
    r.eq((await pg.locator('dialog.sheet [data-act="item-rec"]').inner_text()).strip(), "Buscar de novo", "e Buscar de novo")
    # E o Apagar, ao lado, do mesmo tamanho (como nas Novidades)
    b2 = await pg.evaluate("""[...document.querySelectorAll('dialog.sheet [data-slot="item-rec"] .inews-acts .btn')].map(b => { const q = b.getBoundingClientRect(); return [b.textContent.trim(), Math.round(q.width), Math.round(q.top)]; })""")
    r.check([x[0] for x in b2] == ["Buscar de novo", "Apagar"] and b2[0][1:] == b2[1][1:], f"Buscar de novo e Apagar lado a lado, do mesmo tamanho ({b2})")
    r.check(await pg.evaluate(OVERFLOW), "nada passa da largura")
    await r.shot(pg, "recursos")
    # fechada e aberta de novo: os recursos continuam lá
    await pg.keyboard.press("Escape")
    await pg.wait_for_timeout(300)
    await r.open(pg, "#/i/sal-007", ".ihead")
    await pg.wait_for_selector("dialog.sheet .rec-list li", timeout=4000)
    r.check(True, "aberta de novo: guardados")
    await pg.keyboard.press("Escape")
    await pg.wait_for_timeout(300)
    # um móvel: sem o botão
    await r.open(pg, "#/i/sal-001", ".ihead")
    r.eq(await pg.locator('dialog.sheet [data-act="item-rec"]').count(), 0, "um móvel: sem Recursos")
    await pg.keyboard.press("Escape")
    await pg.wait_for_timeout(300)
    # Categorias: Utilidades e Veículos fixas
    await r.open(pg, "#/categorias", "#p-cats")
    for cid in ("eletronicos", "utilidades", "veiculos"):
        if await pg.locator(f'#p-cats .catrow[data-cat="{cid}"]').count():
            await pg.click(f'#p-cats .catrow[data-cat="{cid}"]')
            await pg.wait_for_selector("dialog[open] .news-of")
            r.eq(await pg.locator("dialog[open] #cn-name, dialog[open] [data-del]").count(), 0, f"{cid}: fixa, sem mudar o nome nem apagar")
            await pg.click("dialog[open] [data-x]")
            await pg.wait_for_timeout(250)
    # Novidades › Eletrônicos; A aba Recursos das Pesquisas da IA, com os eletrônicos e Buscar recursos
    await r.open(pg, "#/pesquisas/recursos", "#p-news-rec")
    await pg.wait_for_selector("#p-news-rec .nlist .nrow", timeout=8000)
    r.eq(await pg.get_attribute("#pt-recursos", "aria-selected"), "true", "a aba Recursos aberta")
    secs = await pg.evaluate("() => [...document.querySelectorAll('#view section.panel')].map(s => s.id)")
    r.eq(secs, ["p-news-rec", "p-rec", "p-rec-clear"], "os eletrônicos, Buscar recursos e Limpar (1.109.0)")
    r.eq((await pg.text_content("#p-news-rec h2")).strip(), "Eletrônicos", "a seção Eletrônicos")
    r.eq(await pg.locator('#p-news-rec h2 use[href="#i-sliders"]').count(), 1, "com o ícone dos recursos")
    ROWS = "() => [...document.querySelectorAll('#p-news-rec .nrow')].map(b => [b.querySelector('b').textContent, b.querySelector('.nm').textContent, [...b.querySelectorAll('.pill')].map(p => p.textContent)])"
    rows = await pg.evaluate(ROWS)
    tv = next(x for x in rows if x[0].startswith("Smart TV"))
    r.check(" · 3 recursos · hoje" in tv[1] and tv[2] == ["3"] and rows[0] == tv, f"a TV, já vista na ficha, com 3 recursos, no alto ({tv})")
    r.check(len(rows) > 1 and all(x[1].endswith("Ainda não buscado") and x[2] == [] for x in rows[1:]), f"os outros ainda não buscados, embaixo ({rows[1:3]})")
    r.eq(await pg.locator('#p-news-rec .btn').count(), 0, "sem botão na lista: a busca fica em Buscar recursos")
    await r.shot(pg, "eletronicos")
    # A busca do cartão saiu; o Procurar do alto das Pesquisas da IA acha os eletrônicos
    search = "#search-pesq"
    r.api("POST", "api/items", {"room": "sala", "name": "Caixa de som Bluetooth", "cat": "eletronicos", "value": 120})
    await r.open(pg, "#/pesquisas/recursos", "#p-news-rec")
    await pg.wait_for_selector("#p-news-rec .nlist .nrow", timeout=8000)
    r.eq(await pg.locator("#p-news-rec [data-busca-de]").count(), 0, "sem a busca dentro do cartão")
    await pg.fill(search, "smart tv")
    await pg.wait_for_selector("#pp.research-everything #p-news-rec .nlist", timeout=8000)
    r.eq(await pg.evaluate("[...document.querySelectorAll('#p-news-rec .nlist > li:not([hidden]) .nb b')].map(b => b.textContent)"), [tv[0]], "pelo nome")
    living_room = await pg.evaluate("[...document.querySelectorAll('#p-news-rec .nlist > li')].filter(li => /Sala/.test(li.dataset.busca)).length")
    await pg.fill(search, "sala")
    r.eq(await pg.locator("#p-news-rec .nlist > li:not([hidden])").count(), living_room, "pelo cômodo")
    await pg.fill(search, "zzz")
    r.check(await pg.locator('[data-busca-nada="pesq"]').is_visible(), "nada: o aviso")
    await pg.fill(search, "")
    await pg.wait_for_selector("#p-rec", timeout=8000)
    # Buscar recursos › Vários de uma vez, o Todos e o Os que faltam, do mesmo tamanho, lado a lado (o Escolher quais saiu)
    bts = await pg.evaluate("""[...document.querySelectorAll('#p-rec .oa .btn')].map((b) => { const q = b.getBoundingClientRect();
      return [b.textContent.trim(), Math.round(q.width), Math.round(q.height), Math.round(q.top), !!b.querySelector('svg'), b.classList.contains('primary')]; })""")
    r.eq([x[0] for x in bts], ["Todos", "Os que faltam"], "Buscar recursos: o Todos e o Os que faltam, nessa ordem")
    r.check(len(bts) == 2 and bts[0][1:4] == bts[1][1:4] and all(x[4] for x in bts), f"do mesmo tamanho, na mesma linha, com o ícone ({bts})")
    # Os dois de contorno, na cor normal
    r.eq([x[5] for x in bts], [False, False], "o Todos e o Os que faltam de contorno, sem o verde")
    r.eq(await pg.locator("#p-rec [data-act='rec-escolher']").count(), 0, "sem o Escolher quais")
    STILL_MISSING, ALL = '#p-rec [data-act="news-all"][data-so="recursos"]:not([data-todos])', '#p-rec [data-act="news-all"][data-so="recursos"][data-todos]'
    # Os que faltam (Só eletrônicos): os recursos dos que ainda não têm; o Conferido das novidades fica
    bodies = []
    pg.on("request", lambda q: bodies.append(q.post_data) if q.url.endswith("/api/news/all") else None)
    await pg.click(STILL_MISSING)
    await pg.wait_for_selector('#p-rec [data-act="news-cancel"]', timeout=6000)
    r.check(await pg.is_disabled(STILL_MISSING) and await pg.is_disabled(ALL), "buscando, o Todos e o Os que faltam ficam inativos")
    await pg.locator(".toast", has_text="Recursos de").wait_for(timeout=20000)
    await pg.wait_for_timeout(400)
    r.eq(bodies, ['{"so":"recursos"}'], "Os que faltam: pede só os recursos")
    r.check(not await pg.is_disabled(STILL_MISSING) and not await pg.is_disabled(ALL), "acabada a busca, os dois voltam")
    rows = await pg.evaluate(ROWS)
    r.check(all(" recursos · hoje" in x[1] and x[2] == ["3"] for x in rows), f"Os que faltam: cada eletrônico com os recursos ({rows[:2]})")
    r.eq(r.api("GET", "api/news")["ultima"], None, "e não conta como conferência das novidades")
    await pg.click(STILL_MISSING)
    await pg.locator(".toast", has_text="Todos os eletrônicos já têm os recursos").wait_for(timeout=10000)
    r.check(True, "de novo: nada a buscar")
    # o Todos: busca de novo todos os eletrônicos, também os que já têm (os ids de todos, um por linha da lista)
    bodies.clear()
    await pg.click(ALL)
    await pg.wait_for_selector('#p-rec [data-act="news-cancel"]', timeout=6000)
    r.check(await pg.is_disabled(STILL_MISSING) and await pg.is_disabled(ALL), "no Todos também")
    await pg.wait_for_selector('#p-rec [data-act="news-cancel"]', state="detached", timeout=30000)
    request = json.loads(bodies[0]) if len(bodies) == 1 else {}
    r.eq((request.get("so"), len(request.get("itens") or []), "todos" in request), ("recursos", len(rows), False),
         f"Todos: manda os ids de todos os eletrônicos ({bodies})")
    r.eq((await pg.locator("#toasts .tmsg").last.inner_text()).strip(), f"Recursos de {len(rows)} eletrônicos.", "e busca de novo todos, mesmo os que já tinham")
    await r.shot(pg, "buscar-recursos")
    # um toque abre os recursos, guardados, com Buscar de novo, Apagar e Ver item
    await pg.locator("#p-news-rec .nrow").first.click()
    await pg.wait_for_selector("dialog.modal .rec-list li", timeout=6000)
    r.eq((await pg.text_content("dialog.modal .dlg-h h2")).strip(), "Recursos", "a janela dos recursos")
    r.eq([t.split("\n")[0] for t in await pg.locator("dialog.modal .rec-list li").all_inner_texts()], ["Wi-Fi", "Modo econômico", "Timer"], "os guardados")
    r.eq([t.strip() for t in await pg.locator("dialog.modal .dlg-f .btn:visible").all_inner_texts()], ["Buscar de novo", "Apagar", "Ver item"], "Buscar de novo, Apagar e Ver item")
    await r.shot(pg, "eletronicos-janela")
    # Apagar, com a confirmação; a lista diz Ainda não buscado
    name = (await pg.text_content("dialog.modal .news-of")).strip()
    await pg.click("dialog.modal [data-delete]")
    await pg.locator("dialog[open] [data-r=\"1\"]").last.click()
    await pg.locator(".toast", has_text="Recursos apagados").wait_for(timeout=6000)
    r.check("Recursos apagados" in await pg.text_content("dialog.modal [data-slot=rec]") and await pg.locator("dialog.modal [data-delete]").is_hidden(), "a janela diz que apagou")
    await pg.wait_for_timeout(500)
    r.check(any(x[0] == name and x[1].endswith("Ainda não buscado") for x in await pg.evaluate(ROWS)), "e a lista também")
    # O X da janela dos recursos fecha
    await pg.click("dialog.modal .dlg-h [data-x]")
    await pg.wait_for_timeout(300)
    r.eq(await pg.locator("dialog[open] [data-slot=rec]").count(), 0, "o X da janela dos recursos fecha")
    await pg.locator("#p-news-rec .nrow", has_text=name).first.click()
    await pg.wait_for_selector("dialog.modal [data-slot=rec]", timeout=6000)
    await pg.click("dialog.modal [data-item]")
    await pg.wait_for_selector("dialog.sheet .ihead", timeout=6000)
    r.check(True, "Ver item abre a ficha")
    # na ficha: Apagar os recursos
    await pg.keyboard.press("Escape")
    await pg.wait_for_timeout(300)
    await r.open(pg, "#/i/sal-007", ".ihead")
    await pg.wait_for_selector('dialog.sheet [data-act="item-rec-del"]', timeout=6000)
    await pg.click('dialog.sheet [data-act="item-rec-del"]')
    await pg.locator("dialog[open] [data-r=\"1\"]").last.click()
    await pg.locator(".toast", has_text="Recursos apagados").wait_for(timeout=6000)
    r.eq((await pg.locator('dialog.sheet [data-act="item-rec"]').inner_text()).strip(), "Ver recursos", "na ficha: apagados, volta o Ver recursos")
    # Pesquisas da IA › Recursos › Apagar pesquisas › Apagar recursos, com a confirmação
    await pg.keyboard.press("Escape")
    await pg.wait_for_timeout(300)
    await r.open(pg, "#/pesquisas/recursos", "#p-news-rec")
    await pg.wait_for_selector("#p-news-rec .nlist .nrow", timeout=8000)
    await pg.click('#p-rec-clear [data-act="rec-clear"]')
    await pg.locator('dialog[open] [data-r="1"]').last.click()
    await pg.wait_for_function("() => [...document.querySelectorAll('#p-news-rec .nrow')].every((x) => x.textContent.includes('Ainda não buscado'))", timeout=6000)
    r.eq((await pg.locator("#toasts .tmsg").last.inner_text()).strip(), "Recursos apagados.", "e o aviso")
    r.check(all(x[1].endswith("Ainda não buscado") for x in await pg.evaluate(ROWS)), "Apagar recursos: nenhum eletrônico com recursos")
    await pg.keyboard.press("Escape")
    await pg.wait_for_timeout(300)
    r.check(await pg.evaluate(OVERFLOW), "nada passa da largura")
    # IA desligada: sem o botão
    await pg.evaluate("() => fetch('api/settings', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ai: false})})")
    await pg.reload()
    await pg.wait_for_timeout(800)
    await r.open(pg, "#/i/sal-007", ".ihead")
    r.eq(await pg.locator('dialog.sheet [data-act="item-rec"]').count(), 0, "IA desligada: sem Recursos")
    await pg.keyboard.press("Escape")
    await pg.evaluate("() => { location.hash = '#/pesquisas/recursos'; }")
    await pg.wait_for_timeout(800)
    r.eq(await pg.locator("#p-news-rec").count(), 0, "IA desligada: sem as Pesquisas da IA")
    await ctx.close()
    await b.close()


if __name__ == "__main__":
    main("e2e_features", body)

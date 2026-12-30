# EconomIA 1.54.0: Selecionar na Minha lista, como nos outros apps da família. O botão Selecionar (ou segurar o dedo num
# item) troca a lista por uma linha por item, com a marca; Todos/Nenhum; o X e o Voltar do celular saem. A barra de baixo:
# Comprei hoje (todos de uma vez) e Alterar (onde comprar e, com as listas prontas, para qual lista; Manter de início) e,
# no Alterar, Tirar da lista (vão para o histórico) ou Tirar desta lista. Depois, o aviso com Desfazer. Itens e lojas inventados.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, waits, page, summary, shot

OFFERS = {"versao": 2, "gerado_em": "2026-11-01T10:00:00-03:00",
           "categorias": [category("mercados", [("merc-mercado-sol", "Mercado Sol", 1.0), ("merc-atacado-norte", "Atacado Norte", 2.0)]),
                          category("farmacias", [("farm-sc", "Farmácia Exemplo", 1.5)])],
           "lista": [{"produto": "Café torrado em grãos", "precos": {"merc-mercado-sol": 81.9, "merc-atacado-norte": 95.8}},
                     {"produto": "Arroz 5 kg", "precos": {"merc-mercado-sol": 24.9, "merc-atacado-norte": 22.9}},
                     {"produto": "Pão de forma", "precos": {"merc-mercado-sol": 9.9, "merc-atacado-norte": 8.5}}]}

OUT_MARK = """() => { const W = innerWidth, ruins = [];
  for (const e of document.querySelectorAll('#wish *, #selBar *')) { const r = e.getBoundingClientRect();
    if (r.width && !e.closest('[hidden]') && (r.right > W + 1 || r.left < -1)) ruins.push(e.className || e.tagName); }
  if (document.documentElement.scrollWidth > W) ruins.push('página ' + document.documentElement.scrollWidth);
  return ruins.slice(0, 4); }"""


def cleaned(s):
    return " ".join(s.replace("\xa0", " ").split())


def item(app, name):
    return next((i for i in app.saved_config()["lista"] if i["produto"] == name), None)


async def mark(pg, name):
    await pg.locator("#wish li.sel", has_text=name).locator("button").click()
    await pg.wait_for_timeout(120)


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias"],
           "lista": [{"produto": "Café torrado em grãos"}, {"produto": "Arroz 5 kg"}, {"produto": "Pão de forma"}]}
    with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            for width, dark_tone in ((390, False), (320, True)):
                tag = f"{width} px {'escuro' if dark_tone else 'claro'}"
                b, pg = await page(p, width=width, height=844, dark_tone=dark_tone)
                await pg.goto(app.url)
                await waits(pg, "() => document.querySelectorAll('#wish li.item').length >= 2")
                check(await pg.locator("#selBtn").is_visible(), f"{tag}: o Selecionar na barra da lista")
                await pg.click("#selBtn")
                await waits(pg, "() => document.documentElement.classList.contains('selection-on')")
                rows = pg.locator("#wish li.sel")
                check(await rows.count() == len(app.saved_config()["lista"]), f"{tag}: uma linha por item")
                check(cleaned(await pg.inner_text("#selN")) == "Selecionar", f"{tag}: nada marcado ainda")
                # O X, quantos e o Todos na linha de cima da lista, no lugar da contagem; embaixo da lista, só os dois botões, do mesmo tamanho, sem
                # o cartão em volta
                lay = await pg.evaluate("""() => { const t = document.getElementById('sel-top'), w = document.getElementById('wish'), bar = document.getElementById('selBar');
                  const bs = [...bar.querySelectorAll('#sel-actions > button')].map((b) => b.getBoundingClientRect());
                  return [t.nextElementSibling === w, w.nextElementSibling === bar, getComputedStyle(document.getElementById('list-bar')).display, getComputedStyle(bar).position,
                    getComputedStyle(bar).borderLeftWidth, bs.length, new Set(bs.map((r) => Math.round(r.width))).size, Math.round(bs[0].left) === Math.round(w.getBoundingClientRect().left)]; }""")
                check(lay == [True, True, "none", "sticky", "0px", 2, 1, True], f"{tag}: a seleção no padrão dos outros apps ({lay})")
                # A marca é o círculo de 26 px na ponta esquerda; a barra tem fundo e encosta na de baixo (a lista aparecia através dos botões
                # apagados)
                await pg.set_viewport_size({"width": width, "height": 380})
                m = await pg.evaluate("""() => { window.scrollTo(0, document.getElementById('wish').getBoundingClientRect().top + scrollY - 60);
                  const R = (e) => e.getBoundingClientRect(), bar = document.getElementById('selBar'), li = document.querySelector('#wish li.sel'), mk = li.querySelector('.sel-brand'), c = getComputedStyle(mk);
                  return {marca: [R(mk).width, R(mk).height, c.borderTopLeftRadius, c.borderTopWidth, R(mk).left < R(li.querySelector('.i-prod')).left],
                    fundo: getComputedStyle(bar).backgroundColor === getComputedStyle(bar.parentElement).backgroundColor, encosta: Math.abs(R(bar).bottom - R(document.querySelector('.tabbar')).top) <= 1,
                    borda: Math.round(R(bar).width) === bar.parentElement.clientWidth}; }""")
                await pg.set_viewport_size({"width": width, "height": 844})
                check(m == {"marca": [26, 26, "50%", "2px", True], "fundo": True, "encosta": True, "borda": True}, f"{tag}: a marca redonda e a barra com fundo, encostada na de baixo ({m})")
                check(await pg.locator("#sel-bought").is_disabled() and await pg.locator("#sel-edit").is_disabled(), f"{tag}: sem marcar, os botões ficam inativos")
                check(await pg.evaluate("history.state && history.state.sell") is True, f"{tag}: a seleção é uma entrada do histórico")
                # Todos e Nenhum
                await pg.click("#sel-all")
                n = await rows.count()
                check(cleaned(await pg.inner_text("#selN")) == f"{n} selecionados" and cleaned(await pg.inner_text("#sel-all")) == "Nenhum", f"{tag}: Todos marca todos")
                await pg.click("#sel-all")
                check(await pg.locator("#wish li.sel.on").count() == 0, f"{tag}: Nenhum desmarca")
                bad = await pg.evaluate(OUT_MARK)
                check(not bad, f"{tag}: nada para fora da tela {bad}")
                names = await pg.evaluate("[...document.querySelectorAll('#wish li.sel .i-prod')].map((e) => [e.textContent, e.scrollHeight <= e.clientHeight + 1, Math.round(e.getBoundingClientRect().width)])")
                check(all(n[1] and n[2] >= 80 for n in names), f"{tag}: para escolher, o nome inteiro em até duas linhas ({names})")
                if width == 390:
                    await mark(pg, "Café torrado")
                    await mark(pg, "Arroz 5 kg")
                    check(cleaned(await pg.inner_text("#selN")) == "2 selecionados", "dois marcados")
                    check(cleaned(await pg.inner_text("#sel-edit")) == "Alterar 2 itens", "o Alterar diz quantos")
                    f = await pg.evaluate("""() => { const [on, off] = [document.querySelector('#wish li.sel.on'), document.querySelector('#wish li.sel:not(.on)')].map((e) => getComputedStyle(e));
                      return [on.backgroundColor !== off.backgroundColor, on.borderTopLeftRadius, on.outlineStyle, Math.round(document.getElementById('sel-edit').getBoundingClientRect().height)]; }""")
                    check(f == [True, "12px", "none", 50], f"a linha marcada com o fundo suave de cantos redondos; o Alterar numa linha só ({f})")
                    await shot(pg, "selecionar-390")
                    # Comprei hoje nos dois
                    await pg.click("#sel-bought")
                    await waits(pg, "() => !document.documentElement.classList.contains('selection-on')")
                    await pg.wait_for_timeout(500)
                    check("comprados hoje" in cleaned(await pg.inner_text("#toast")), "o aviso diz quantos foram comprados")
                    check(await pg.locator("#toast #sel-undo").is_visible(), "com o Desfazer")
                    coffee, rice, bread = item(app, "Café torrado em grãos"), item(app, "Arroz 5 kg"), item(app, "Pão de forma")
                    check(len(coffee.get("compras") or []) == 1 and len(rice.get("compras") or []) == 1 and not bread.get("compras"), "a compra de hoje nos dois, não no terceiro")
                    check(await pg.evaluate("!(history.state && history.state.sell)"), "saiu da entrada da seleção")
                    # Desfazer
                    await pg.click("#toast #sel-undo")
                    await pg.wait_for_timeout(500)
                    check(not (item(app, "Café torrado em grãos").get("compras") or []), "o Desfazer tira a compra")
                    # Alterar: onde comprar
                    await pg.click("#selBtn")
                    await mark(pg, "Pão de forma")
                    await pg.click("#sel-edit")
                    # O Alterar é uma janela; as escolhas, botões do mesmo tamanho numa grade até a borda, sem cortar a palavra; o Salvar só com uma
                    # mudança
                    await waits(pg, "() => !document.getElementById('window').hidden")
                    check(cleaned(await pg.inner_text("#window-heading-txt")) == "Alterar 1 item", "a janela Alterar 1 item")
                    chips = [cleaned(x) for x in await pg.locator("#window-body [data-selcampo='setor']").all_inner_texts()]
                    check(chips == ["Manter", "Automático", "Mercado", "Farmácia", "Pet shop"], f"onde comprar, com Manter {chips}")
                    check(await pg.locator("#window-body [data-selcampo='lista']").count() == 0, "sem as listas prontas, nada de lista")
                    check(await pg.locator("#window-body [data-v='']").first.get_attribute("aria-pressed") == "true", "começa em Manter")
                    gr = await pg.evaluate("""() => { const g = document.querySelector('#window-body .seg.choices'), bs = [...g.children].map((b) => b.getBoundingClientRect());
                      const pe = [...document.querySelectorAll('#window-body .window-actions > button')].map((b) => Math.round(b.getBoundingClientRect().width));
                      const so = bs.length % 2 && bs[bs.length - 1].top > bs[bs.length - 2].top + 9 ? bs[bs.length - 1] : null;  // 1.144.0: o último, sozinho, ocupa a linha
                      return [new Set(bs.filter((r) => r !== so).map((r) => Math.round(r.width))).size, new Set(bs.map((r) => Math.round(r.height))).size, Math.round(bs[0].left - g.getBoundingClientRect().left),
                        Math.round(g.getBoundingClientRect().right - Math.min(so ? so.right : 1e9, Math.max(...bs.map((r) => r.right)))) <= 1, [...g.querySelectorAll('span')].every((s) => s.getClientRects().length === 1), pe.length === 2 && pe[0] === pe[1],
                        document.getElementById('sel-save').disabled]; }""")
                    check(gr == [1, 1, 0, True, True, True, True], f"a grade do mesmo tamanho até a borda, cada nome numa linha, o pé igual ({gr})")
                    await shot(pg, "selecionar-alterar-390")
                    # o Voltar fecha só a janela; a seleção fica
                    await pg.go_back()
                    await waits(pg, "() => document.getElementById('window').hidden")
                    check(await pg.evaluate("[document.documentElement.classList.contains('selection-on'), !!(history.state && history.state.sell)]") == [True, True], "o Voltar fecha o Alterar e a seleção fica")
                    await pg.click("#sel-edit")
                    await waits(pg, "() => !document.getElementById('window').hidden")
                    await pg.click("#window-body [data-selcampo='setor'][data-v='farmacias']")
                    check(await pg.locator("#sel-save").is_enabled(), "com uma mudança, o Salvar")
                    await pg.click("#sel-save")
                    await waits(pg, "() => document.getElementById('window').hidden && !document.documentElement.classList.contains('selection-on')")
                    await pg.wait_for_timeout(500)
                    check(await pg.evaluate("!(history.state && (history.state.sell || history.state.janela))"), "sem sobrar entrada no histórico")
                    check(item(app, "Pão de forma").get("setor") == "farmacias", "o Pão de forma vai para a farmácia")
                    check(item(app, "Arroz 5 kg").get("setor") is None, "o resto fica como estava")
                    check("1 item alterado" in cleaned(await pg.inner_text("#toast")), "o aviso do alterado")
                    # Tirar da lista leva para o histórico, o Desfazer volta
                    await pg.click("#selBtn")
                    await mark(pg, "Arroz 5 kg")
                    await pg.click("#sel-edit")
                    check(cleaned(await pg.inner_text("#window-body #sel-remove")) == "Tirar da lista", "no Alterar, o Tirar da lista (1.144.0: era Remover)")
                    await pg.click("#sel-remove")
                    await waits(pg, "() => document.getElementById('window').hidden && !document.documentElement.classList.contains('selection-on')")
                    await pg.wait_for_timeout(500)
                    was_saved = app.saved_config()
                    check(item(app, "Arroz 5 kg") is None and any(h["produto"] == "Arroz 5 kg" for h in was_saved.get("historico") or []), "o Arroz sai e fica no histórico")
                    await pg.click("#toast #sel-undo")
                    await pg.wait_for_timeout(500)
                    check(item(app, "Arroz 5 kg") is not None, "o Desfazer devolve o Arroz")
                    # segurar o dedo começa com o item marcado; o Voltar do celular sai
                    await pg.locator("#wish li.item", has_text="Café torrado").first.dispatch_event("contextmenu")
                    await waits(pg, "() => document.documentElement.classList.contains('selection-on')")
                    check(cleaned(await pg.inner_text("#selN")) == "1 selecionado", "segurar o dedo marca o item")
                    await pg.go_back()
                    await waits(pg, "() => !document.documentElement.classList.contains('selection-on')")
                    check(await pg.locator("#selBar").is_hidden(), "o Voltar do celular sai da seleção")
                    # o X também
                    await pg.click("#selBtn")
                    await pg.click("#sel-end")
                    await waits(pg, "() => !document.documentElement.classList.contains('selection-on')")
                    check(await pg.evaluate("!(history.state && history.state.sell)"), "o X sai e tira a entrada")
                else:
                    await pg.click("#sel-end")
                await b.close()

            # com as listas prontas: mover para outra lista
            c = app.saved_config()
            c.setdefault("opcoes", {})["listas"] = True
            c["listas"] = [{"id": "semanal", "nome": "Semanal"}, {"id": "mensal", "nome": "Mensal"}]
            for it in c["lista"]:
                it["listas"] = ["semanal"]
            app.api("PUT", "api/config", c)
            b, pg = await page(p, width=390, height=844)
            await pg.goto(app.url)
            await waits(pg, "() => document.querySelectorAll('#lists-bar .pick').length >= 2")
            await pg.locator("#lists-bar .pick", has_text="Semanal").click()
            await waits(pg, "() => document.querySelectorAll('#wish li.item').length === 3")
            await pg.click("#selBtn")
            await mark(pg, "Café torrado")
            await pg.click("#sel-edit")
            all_lists = [cleaned(x) for x in await pg.locator("#window-body [data-selcampo='lista']").all_inner_texts()]
            check(all_lists == ["Manter", "Mensal"], f"Mover para a lista: Manter e as outras {all_lists}")
            check(cleaned(await pg.inner_text("#sel-remove")) == "Tirar desta lista", "numa lista pronta, Tirar desta lista")
            await pg.click("#window-body [data-selcampo='lista'][data-v='mensal']")
            await pg.click("#sel-save")
            await waits(pg, "() => document.getElementById('window').hidden && !document.documentElement.classList.contains('selection-on')")
            await pg.wait_for_timeout(500)
            check(item(app, "Café torrado em grãos").get("listas") == ["mensal"], "o Café vai para a Mensal")
            check(await pg.locator("#wish li.item").count() == 2, "e sai da Semanal")
            # Comprei hoje numa lista pronta marca como comprado nela
            await pg.click("#selBtn")
            await mark(pg, "Arroz 5 kg")
            await pg.click("#sel-bought")
            await pg.wait_for_timeout(500)
            without = next(l for l in app.saved_config()["listas"] if l["id"] == "semanal")
            check("arroz 5 kg" in (without.get("comprados") or []), "o Arroz fica em Comprados da Semanal")
            await b.close()
    summary()


asyncio.run(main())

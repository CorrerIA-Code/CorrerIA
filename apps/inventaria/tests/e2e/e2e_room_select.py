"""Selecionar dentro do cômodo: a linha da contagem (quantos e a soma) com o Fechar tudo e o Selecionar; marcados, o Pôr à venda e o Alterar do
Buscar (o cômodo, a categoria, a zona e o À venda, cada um em Manter), com o Desfazer; o Todos; segurar o dedo numa linha começa; o Voltar sai da
seleção; outro cômodo não leva a seleção. Os itens inventados."""
from e2e_lib import OVERFLOW, main


def txt(s):
    return " ".join((s or "").replace("\xa0", " ").split())


async def body(r, p):
    r.start(search=False)
    living_room = r.api("POST", "api/rooms", {"name": "Oficina", "code": "OFI"})["room"]
    ids = {}
    for name, value in (("Furadeira Exemplo", 100), ("Serra Exemplo", 200), ("Lixadeira Exemplo", 300)):
        ids[name] = r.api("POST", "api/items", {"room": living_room["id"], "name": name, "value": value})["item"]["id"]
    another = next(x for x in r.data()["rooms"] if x["id"] != living_room["id"] and not x.get("kind"))
    datum = lambda name: next(i for i in r.data()["items"] if i["id"] == ids[name])  # noqa: E731
    b = await r.browser(p)
    ctx, pg = await r.page(b, "cel", "dark")
    await r.open(pg, f"#/c/{living_room['id']}", "#zones .irow")

    # -- a linha da contagem: quantos e a soma, o Fechar tudo e o Selecionar à direita
    r.eq(txt(await pg.inner_text("#zones .ssum .ssum-n")), "3 itens · R$ 600", "a contagem e a soma do cômodo")
    r.eq(await pg.locator(".search-line .fold-all-button, .fold-all-line .fold-all-button").count(), 0, "o Fechar tudo saiu da linha da busca")
    speakers = await pg.evaluate("""() => ['#zones .ssum .fold-all-button', '#zones .ssum .sel-go'].map(s => { const q = document.querySelector(s); if (!q) return null; const c = q.getBoundingClientRect(); return [c.left, c.top + c.height / 2]; })""")
    r.check(speakers[1] is not None and (speakers[0] is None or (speakers[0][0] < speakers[1][0] and abs(speakers[0][1] - speakers[1][1]) < 3)), f"o Fechar tudo logo antes do Selecionar ({speakers})")

    # -- Selecionar: o X, quantos e o Todos; embaixo o Pôr à venda e o Alterar
    await pg.click('#zones [data-act="sel-start"]')
    await pg.wait_for_selector("#zones .ssum.sel")
    r.eq(txt(await pg.inner_text("#zones .ssum.sel")), "Selecionar Todos", "em cima, o X, Selecionar e o Todos")
    r.check(await pg.is_disabled('#zones .selbar [data-act="sel-change"]') and await pg.is_disabled('#zones .selbar [data-act="sel-venda"]'), "sem nenhum marcado, os dois inativos")
    r.eq(await pg.locator("#zones [data-act='venda-por'], #zones .iacts").count(), 0, "selecionando, sem os botões da linha")
    for name in ("Furadeira Exemplo", "Lixadeira Exemplo"):
        await pg.click(f'[data-act="sel-toggle"][data-id="{ids[name]}"]')
    r.eq(txt(await pg.inner_text("#zones .sel-n")), "2 selecionados", "dois marcados")
    r.eq(txt(await pg.inner_text('#zones .selbar [data-act="sel-change"]')), "Alterar 2 itens", "o Alterar diz quantos")
    await r.shot(pg, "selecionar")

    # -- o Alterar é o do Buscar
    await pg.click('#zones .selbar [data-act="sel-change"]')
    dlg = pg.locator("dialog.modal[open]")
    await dlg.wait_for()
    labels = [txt(t) for t in await dlg.locator(".field .lbl").all_inner_texts()]
    r.check(labels[:2] == ["Cômodo", "Categoria"] and labels[-1] == "À venda", f"o Alterar do Buscar ({labels})")
    await dlg.locator('[data-f="venda"] .chip', has_text="Sim").click()
    await dlg.locator("[data-ok]").click()
    await pg.locator(".toast", has_text="2 itens alterados").wait_for(timeout=6000)
    r.check(bool(datum("Furadeira Exemplo").get("sale")) and bool(datum("Lixadeira Exemplo").get("sale")), "os dois à venda")
    r.check(not datum("Serra Exemplo").get("sale"), "o outro fica como estava")
    r.eq(await pg.locator("#zones .ssum.sel .sel-n").inner_text(), "Selecionar", "depois do Alterar, nenhum marcado")
    await pg.locator(".toast button", has_text="Desfazer").click()
    await pg.wait_for_timeout(500)
    r.check(not datum("Furadeira Exemplo").get("sale") and not datum("Lixadeira Exemplo").get("sale"), "o Desfazer tira da venda")

    # -- o Todos marca os do cômodo e, de novo, nenhum
    await pg.click('#zones [data-act="sel-all"]')
    r.eq(txt(await pg.inner_text("#zones .sel-n")), "3 selecionados", "o Todos marca os três")
    r.eq(txt(await pg.inner_text('#zones [data-act="sel-all"]')), "Nenhum", "todos marcados: Nenhum")
    await pg.click('#zones [data-act="sel-all"]')
    r.eq(txt(await pg.inner_text("#zones .sel-n")), "Selecionar", "o Nenhum desmarca")
    await pg.click('#zones [data-act="sel-end"]')
    await pg.wait_for_selector("#zones .ssum:not(.sel)")

    # -- segurar o dedo numa linha começa com ela marcada; o Voltar sai da seleção e fica no cômodo
    await pg.dispatch_event(f'#zones a.irow[href$="{ids["Serra Exemplo"]}"]', "contextmenu")
    await pg.wait_for_selector("#zones .ssum.sel")
    r.eq(txt(await pg.inner_text("#zones .sel-n")), "1 selecionado", "segurar o dedo marca o item")
    await pg.go_back()
    await pg.wait_for_selector("#zones .ssum:not(.sel)")
    r.check(pg.url.endswith(f"#/c/{living_room['id']}"), "o Voltar sai da seleção e fica no cômodo")
    r.check(await pg.evaluate(OVERFLOW), "sem rolagem para o lado")

    # -- outro cômodo não leva a seleção
    await pg.click('#zones [data-act="sel-start"]')
    await pg.wait_for_selector("#zones .ssum.sel")
    await pg.evaluate(f"location.hash = '#/c/{another['id']}'")
    await pg.wait_for_function("() => !document.querySelector('#zones .ssum.sel')")
    r.eq(await pg.locator("#zones .ssum.sel").count(), 0, "no outro cômodo, sem a seleção")
    await ctx.close()

    # -- 320 px: a linha da contagem cabe
    ctx, pg = await r.page(b, "estreito", "light")
    await r.open(pg, f"#/c/{living_room['id']}", "#zones .irow")
    r.check(await pg.evaluate(OVERFLOW), "320 px: sem rolagem para o lado")
    clipped = await pg.evaluate("() => { const s = document.querySelector('#zones .ssum'); return s.scrollWidth > s.clientWidth + 1; }")
    r.check(not clipped, "320 px: a linha da contagem cabe")
    # o grupo é um cartão: a borda fina e os cantos dos cartões
    z = await pg.evaluate("(() => { const s = getComputedStyle(document.querySelector('#zones .zone')); return [s.borderTopWidth, s.borderTopStyle, s.borderTopLeftRadius]; })()")
    r.eq(z, ["1px", "solid", "20px"], "o grupo com a borda e os cantos de cartão")
    # a borda no foco: no clique, a cor do app
    await r.open(pg, "#/buscar", ".sbar")
    field = '[data-input="search-q"]'
    await pg.click(field)
    await pg.wait_for_timeout(500)  # a borda muda de cor com a transição
    color =await pg.evaluate(f"(() => {{ const e = document.querySelector('{field}'); const s = getComputedStyle(e); return [document.activeElement === e, s.borderTopColor, s.borderTopWidth]; }})()")
    focus = await pg.evaluate("(() => { const d = document.createElement('i'); d.style.color = 'var(--focus)'; document.body.append(d); const c = getComputedStyle(d).color; d.remove(); return c; })()")
    r.eq(color, [True, focus, "1px"], "o Procurar clicado com a borda na cor do app")
    await ctx.close()
    await b.close()


if __name__ == "__main__":
    main("e2e_room_select", body)

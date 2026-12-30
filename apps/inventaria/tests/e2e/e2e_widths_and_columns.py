"""As larguras e as colunas (o Agora está no e2e_now; o Outro, no teste de cada escolha de tempo):
- Configurações › Nota fiscal: em telas grandes, os itens em 2 colunas;
- Mais › Gostos: o Editar ao lado do Apagar, num produto amado ou odiado;
- Buscar › Filtros: o Cômodo numa coluna só, e a Categoria logo abaixo;
- os botões do Tipo do bem, do Tema e da Cor do app na largura toda;
- cada janela que cria ou edita: o nome em primeiro e sempre aberto, e as chaves soltas em Opções, no fim.
A 390, 320, 1000 e 1280 px, no claro e no escuro. Casa, marcas e produtos inventados."""
import os

from e2e_lib import OVERFLOW, SIZES, add, helpers, main

SIZES.update(c390=(390, 844, True), t1000=(1000, 800, False))
ALL = [(s, t) for s in ("c390", "estreito", "t1000", "pc") for t in ("dark", "light")]

# as caixas do que está à vista: [esquerda, alto, direita, baixo]
SPEAKERS = """(s) => [...document.querySelectorAll(s)].filter((e) => e.getClientRects().length).map((e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map((v) => Math.round(v)); })"""
# a grade de botões g dentro do campo c: quantas linhas, quanto falta para as duas pontas do campo em cada linha, e o que ficou cortado
GRID = """([g, c]) => { const gr = [...document.querySelectorAll(g)].find((e) => e.getClientRects().length), f = gr.closest(c).getBoundingClientRect(), cs = getComputedStyle(gr.closest(c));
  const esq = f.left + parseFloat(cs.paddingLeft) + parseFloat(cs.borderLeftWidth), dir = f.right - parseFloat(cs.paddingRight) - parseFloat(cs.borderRightWidth), linhas = new Map();
  for (const b of gr.children) { const r = b.getBoundingClientRect(); if (!r.width) continue; const k = Math.round(r.top); linhas.set(k, [Math.min(r.left, (linhas.get(k) || [1e9])[0]), Math.max(r.right, (linhas.get(k) || [0, 0])[1])]); }
  return { linhas: linhas.size, pontas: [...linhas.values()].flatMap(([a, b]) => [a - esq, dir - b]).map((v) => Math.round(Math.abs(v))), cortados: [...gr.children].filter((b) => b.scrollWidth > b.clientWidth + 1).map((b) => b.textContent.trim()) }; }"""
# a janela de cima: o nome dos campos à vista, na ordem, e onde está o cursor
DIALOG = """() => { const d = [...document.querySelectorAll('dialog[open]')].at(-1), cs = [...d.querySelectorAll('.field')].filter((f) => f.getClientRects().length && !f.parentElement.closest('.field'));
  const nome = (f) => { const l = f.querySelector(':scope > .lbl, :scope > label, :scope > .lbl-h label'); return (l ? l.textContent : '?').trim().split('\\n')[0]; }, a = document.activeElement;
  const um = cs[0].querySelector('input:not([type=radio]):not([type=checkbox]), textarea');
  return { titulo: d.querySelector('.dlg-h h2').textContent.trim(), campos: cs.map(nome), dobra: cs[0].classList.contains('foldable') || cs[0].classList.contains('shut'), visivel: !!um && um.getClientRects().length > 0,
    foco: a === um ? 'nome' : /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) ? a.id || a.name : '', sobra: d.scrollWidth - d.clientWidth }; }"""

LONG = "Fermento biológico seco instantâneo para massas doces e salgadas"
MILK = "Leite condensado em lata da Fazenda Exemplo 395 g"


def txt(s):
    return " ".join((s or "").replace("\xa0", " ").split())


async def invoice_in_columns(r, b):
    """O Nunca controlar: duas colunas no cartão largo do computador, uma no celular e no estreito; o X sempre inteiro no fim."""
    for size, scheme in ALL:
        tag = f"[{size} {scheme}] Nunca controlar"
        ctx, pg = await r.page(b, size, scheme)
        for item_list in (["alface"], ["alface", "pão francês", LONG, "070519", "7891000100103"]):
            r.api("PUT", "api/settings", {"nfce_ignorar": item_list})
            await r.open(pg, "#/config/opcoes", "#p-nfce .nfce-ign-l > li")
            li, (list_c,) = await pg.evaluate(SPEAKERS, "#p-nfce .nfce-ign-l > li"), await pg.evaluate(SPEAKERS, "#p-nfce .nfce-ign-l")
            if len(item_list) == 1:
                r.eq((li[0][0], li[0][2]), (list_c[0], list_c[2]), f"{tag}: um só ocupa a largura toda")
                continue
            if size == "pc":
                r.check(li[0][1] == li[1][1] and li[1][0] - li[0][2] == 8 and abs((li[0][2] - li[0][0]) - (li[1][2] - li[1][0])) <= 1 and li[1][2] == list_c[2],
                        f"{tag}: os dois primeiros lado a lado, iguais, com 8 px entre eles ({li[:2]})")
                r.check(li[2][1] == max(li[0][3], li[1][3]) + 8 and li[2][0] == li[0][0] and li[4][1] > li[2][1], f"{tag}: a leitura é por linha, e o ímpar fica na esquerda ({li})")
            else:
                r.check(all(x[0] == list_c[0] and x[2] == list_c[2] for x in li) and all(b_[1] - a[3] == 8 for a, b_ in zip(li, li[1:])), f"{tag}: um embaixo do outro, na largura toda ({li})")
            xs = await pg.evaluate("""() => [...document.querySelectorAll('#p-nfce .nfce-ign-l > li')].map((l) => { const r = l.getBoundingClientRect(), x = l.querySelector('button').getBoundingClientRect(), t = l.querySelector('.nfce-ign-t > span');
              return x.width >= 40 && x.right <= r.right && x.left >= t.getBoundingClientRect().right - 1 && t.scrollWidth <= t.clientWidth + 1 && t.getBoundingClientRect().bottom <= r.bottom; })""")
            r.check(all(xs), f"{tag}: o nome comprido quebra a linha, e o X fica inteiro no fim ({xs})")
            await pg.focus("#p-nfce .nfce-ign-l button >> nth=0")
            await pg.keyboard.press("Tab")
            r.eq(await pg.evaluate("document.activeElement.getAttribute('aria-label')"), "Tirar pão francês", f"{tag}: o Tab vai para o do lado (ou o de baixo), na ordem da leitura")
            r.check(await pg.evaluate(OVERFLOW), f"{tag}: sem rolagem para o lado")
            await pg.locator("#p-nfce").screenshot(path=r.shot_path(f"nota-{size}-{scheme}"))
        await ctx.close()
    r.api("PUT", "api/settings", {"nfce_ignorar": []})


async def tastes(r, b):
    """O lápis ao lado da lixeira nas três linhas (marca, produto e consumível), nas duas abas, e a janela que ele abre."""
    sab = r.api("POST", "api/items", {"room": "consumiveis", "name": "Sabonete Aurora", "cat": "c-higiene"})["item"]
    pill_el = r.api("POST", "api/items", {"room": "consumiveis", "name": "Pilhas Rex"})["item"]
    r.api("POST", f"api/items/{sab['id']}/gosto", {"gosto": "amei", "porque": "Rende muito"})
    r.api("POST", f"api/items/{pill_el['id']}/gosto", {"gosto": "odiei"})
    aurora = r.api("POST", "api/amados", {"tipo": "marca", "nome": "Aurora", "porque": "Cheiro suave"})["amado"]
    milk = r.api("POST", "api/amados", {"tipo": "produto", "nome": MILK, "by": "EconomIA"})["amado"]
    r.api("POST", "api/odiados", {"tipo": "marca", "nome": "Rex", "porque": "Acabam rápido"})
    r.api("POST", "api/odiados", {"tipo": "produto", "nome": "Areia Mimi Fina"})
    for size, scheme in ALL:
        ctx, pg = await r.page(b, size, scheme)
        await r.open(pg, "#/amados", ".mscreen.amados .hated-li")
        for tab, of_them, names in (("amei", "amados", ["Sabonete Aurora", "Aurora", MILK]), ("odiei", "odiados", ["Pilhas Rex", "Rex", "Areia Mimi Fina"])):
            tag = f"[{size} {scheme}] {of_them}"
            await pg.click(f"#taste-tab-{tab}")
            await pg.wait_for_selector(f'[data-act="amados-ver"][data-v="{tab}"][aria-selected="true"]')
            rows = await pg.evaluate("""() => [...document.querySelectorAll('.mscreen.amados .hated-li, .mscreen.amados .taste-li')].map((l) => { const n = l.querySelector('.hated-n, .nm'), c = (e) => e.getBoundingClientRect(), [a, z] = [...l.querySelectorAll('.iacts button')];
              const r = c(l), e = c(a), t = c(z), q = c(n); return { nome: n.textContent, rotulos: [a, z].map((x) => x.getAttribute('aria-label')), ordem: e.right <= t.left && Math.abs(e.top - t.top) <= 1, iguais: Math.round(e.width) === Math.round(t.width) && e.width >= 36 && e.height >= 36,
                dentro: t.right <= r.right + 1, nomeInteiro: n.scrollWidth <= n.clientWidth + 1 && n.scrollHeight <= n.clientHeight + 1 && q.width >= 90, tab: [a.tabIndex, z.tabIndex] }; })""")
            r.eq([x["nome"] for x in rows], names, f"{tag}: o consumível, a marca e o produto")
            r.eq([x["rotulos"] for x in rows], [[f"Editar {n}", f"Tirar {n} dos {of_them}"] for n in names], f"{tag}: o lápis, e a lixeira ao lado, com o nome")
            r.check(all(x["ordem"] and x["iguais"] and x["dentro"] and x["nomeInteiro"] for x in rows), f"{tag}: os dois botões inteiros e iguais, e o nome inteiro ({rows})")
            r.check(all(x["tab"] == [0, -1] for x in rows), f"{tag}: o Tab para no lápis, nunca na lixeira")
            r.check(await pg.evaluate(OVERFLOW), f"{tag}: sem rolagem para o lado")
            await r.shot(pg, f"gostos-{of_them}-{size}-{scheme}", full_page=True)
        await ctx.close()

    # a janela do lápis: a mesma do Adicionar, já preenchida, com o Salvar; o mesmo registro
    ctx, pg = await r.page(b, "pc", "light")
    tabs = lambda: pg.locator('[data-act="amados-ver"]').all_inner_texts()  # noqa: E731
    pencil = lambda i: pg.click(f'[data-act="odiado-editar"][data-id="{i}"]')  # noqa: E731
    toast = lambda t: pg.locator(".toast", has_text=t)  # noqa: E731

    async def did_close():
        await pg.wait_for_selector("dialog[open]", state="detached", timeout=6000)
    await r.open(pg, "#/amados", ".mscreen.amados .hated-li")
    await pg.click("#taste-tab-amei")
    await pencil(aurora["id"])
    await pg.wait_for_function("() => document.activeElement && document.activeElement.id === 'hated-name'")
    r.eq([txt(await pg.inner_text("dialog[open] .dlg-h h2")), await pg.input_value("#hated-name"), await pg.input_value("#od-por"),
          await pg.evaluate("[...document.querySelectorAll('dialog[open] .seg button[aria-pressed=\"true\"]')].map((b) => b.textContent.trim())"),
          [txt(t) for t in await pg.locator("dialog[open] .dlg-f button").all_inner_texts()]],
         ["Editar gosto", "Aurora", "Cheiro suave", ["Amei", "Marca"], ["Salvar"]], "o lápis abre a janela preenchida, só com o Salvar, e o cursor no nome")
    await r.shot(pg, "gosto-janela")
    await pg.click("dialog[open] [data-ok]")
    await did_close()
    r.eq([o.get("at") for o in r.data()["amados"] if o["id"] == aurora["id"]], [aurora.get("at")], "sem mudar nada, o Salvar só fecha")
    await pencil(aurora["id"])
    await pg.fill("#hated-name", "Aurora Boreal")
    await pg.press("#hated-name", "Enter")
    await did_close()
    await toast("Marca salva").wait_for(timeout=5000)
    r.eq([(o["id"], o["nome"], o.get("por")) for o in r.data()["amados"] if o["tipo"] == "marca"], [(aurora["id"], "Aurora Boreal", "Cheiro suave")], "o mesmo registro, com o nome novo, sem outro em dobro")
    await toast("Marca salva").get_by_text("Desfazer").click()
    await pg.wait_for_function("() => [...document.querySelectorAll('.hated-n')].some((e) => e.textContent === 'Aurora')")
    r.eq([o["nome"] for o in r.data()["amados"] if o["tipo"] == "marca"], ["Aurora"], "o Desfazer volta o nome de antes")
    # o Amei que vira Odiei passa para a outra aba, com o mesmo id e o «pelo EconomIA»
    await pencil(milk["id"])
    await pg.click('[data-od-gosto="odiados"]')
    r.eq([txt(await pg.inner_text("dialog[open] .dlg-h h2")), txt(await pg.inner_text("[data-od-help]"))], ["Editar gosto", "O EconomIA nunca sugere uma oferta com ela, e a IA também não."], "o título fica, e a frase do gosto muda")
    await pg.click("dialog[open] [data-ok]")
    await did_close()
    await toast(f"{MILK}: odiado. O EconomIA não sugere mais.").wait_for(timeout=5000)
    await pg.wait_for_selector('[data-act="amados-ver"][data-v="odiei"][aria-selected="true"]')
    r.eq([[txt(t) for t in await tabs()], [(o["id"], o["by"]) for o in r.data()["odiados"] if o["nome"] == MILK], [o["nome"] for o in r.data()["amados"]]],
         [["Amados (2)", "Odiados (4)"], [(milk["id"], "EconomIA")], ["Aurora"]], "passa para os Odiados, na aba deles, o mesmo registro")
    await toast(MILK).get_by_text("Desfazer").click()
    await pg.wait_for_selector('[data-act="amados-ver"][data-v="amei"][aria-selected="true"]')
    r.eq([txt(t) for t in await tabs()], ["Amados (3)", "Odiados (3)"], "o Desfazer traz de volta")
    # um nome que já existe: a janela diz e continua aberta
    await pencil(milk["id"])
    await pg.click('[data-od-tipo="marca"]')
    await pg.fill("#hated-name", "aurora")
    await pg.click("dialog[open] [data-ok]")
    await pg.wait_for_selector("dialog[open] [data-err]:not([hidden])")
    r.eq(txt(await pg.inner_text("dialog[open] [data-err]")), "Aurora já está nos amados.", "um nome repetido: diz o que houve, e nada se perde")
    # fechar com mudança pergunta
    await pg.keyboard.press("Escape")
    await pg.wait_for_selector("dialog.leave[open]")
    r.eq(txt(await pg.inner_text("dialog.leave h2, dialog.leave b >> nth=0")), "Salvar as mudanças?", "sair com mudança: a pergunta")
    await pg.click('dialog.leave [data-r="descartar"]')
    await did_close()
    r.eq(sorted(o["nome"] for o in r.data()["amados"]), ["Aurora", MILK], "sem salvar, nada mudou")
    # o lápis de um consumível abre a ficha dele, no Vocês gostaram?
    await pg.click(f'[data-act="gosto-editar"][data-id="{sab["id"]}"]')
    await pg.wait_for_selector("dialog.sheet .item-taste")
    await pg.wait_for_timeout(700)
    r.check(await pg.evaluate("(() => { const p = document.querySelector('dialog.sheet .item-taste').getBoundingClientRect(); return p.top >= 0 && p.top < innerHeight - 80; })()"), "o lápis do consumível abre a ficha no Vocês gostaram?")
    await ctx.close()


async def widths(r, b):
    """O Cômodo na largura toda e a Categoria embaixo; o Tema e a Cor do app até a borda do cartão."""
    for size, scheme in ALL:
        tag = f"[{size} {scheme}]"
        ctx, pg = await r.page(b, size, scheme)
        await r.open(pg, "#/itens", ".sbar")
        if not await pg.locator(".sfilters").is_visible():
            await pg.click(".sbar .filters-h")
        with_, cat = [await pg.evaluate(SPEAKERS, f'.sfilters .sf-group:has([data-input="search-{k}"])') for k in ("room", "cat")]
        r.check(cat[0][1] >= with_[0][3] and with_[0][0] == cat[0][0] and with_[0][2] == cat[0][2], f"{tag} Filtros: a Categoria embaixo do Cômodo, da mesma largura ({with_}, {cat})")
        for k in ("room", "cat"):
            g = await pg.evaluate(GRID, [f'.sfilters .sf-group:has([data-input="search-{k}"]) .sf-pick', ".sf-group"])
            r.check(max(g["pontas"][:2]) <= 1 and not g["cortados"], f"{tag} Filtros: os botões de ponta a ponta, sem nome cortado ({k}: {g})")
        r.check(await pg.evaluate(OVERFLOW), f"{tag} Filtros: sem rolagem para o lado")
        await r.shot(pg, f"filtros-{size}-{scheme}")
        await r.open(pg, "#/config/aparencia", ".seg.themes")
        for sel in (".seg.themes", "#p-accent .swatches"):
            g = await pg.evaluate(GRID, [sel, ".panel"])
            r.check(max(g["pontas"]) <= 5 and not g["cortados"], f"{tag} {sel}: até a borda do cartão ({g})")
        await r.shot(pg, f"aparencia-{size}-{scheme}", full_page=True)
        await ctx.close()


async def dialogs(r, b):
    """Cada janela que cria ou edita: o nome é o primeiro campo, sempre aberto (também ao editar); o cursor vai para ele no
    computador e para nenhum campo no celular; as chaves soltas ficam no Opções, o último campo."""
    car = r.api("POST", "api/items", {"room": r.api("POST", "api/rooms", {"kind": "bens"})["room"]["id"], "name": "Carro do Beto", "cat": "veiculos", "value": 41000})["item"]
    det = r.api("POST", "api/items", {"room": "consumiveis", "name": "Detergente neutro", "dur": 30})["item"]
    r.app.stash("apps_pc", {"apps": {"pc.editor": {"nome": "Editor Sol"}}})
    r.api("PUT", "api/settings", {"news_pc": True, "bens": True})
    brand = r.data()["amados"][0]["id"]
    photo = os.path.join(helpers.FIXTURE, "photos", "sala-1.jpg")

    def plays(*sels):
        async def f(pg):
            for s in sels:
                await pg.locator(s).locator("visible=true").first.click()
                await pg.wait_for_timeout(150)
        return f

    async def catalog(pg):
        await add(pg, "catalog")
        await pg.wait_for_selector('[data-ct="upload"]')
        async with pg.expect_file_chooser() as fc:
            await pg.click('[data-ct="upload"]')
        await (await fc.value).set_files(photo)
        await pg.wait_for_selector(".cat-photo img")
        await pg.click('[data-ct="read"]')
        await pg.wait_for_selector(".found li", timeout=15000)

    async def more(pg):
        """O Adicionar do que a tela mostra: o do alto no computador, o + da barra no celular."""
        top = pg.locator('.top-actions .btn.new-button, .top-actions [data-act="add-menu"], .top-actions [data-act="item-new"]').locator("visible=true")
        await (top.first if await top.count() else pg.locator(".tabbar .plus")).click()
    edit = plays('dialog.sheet [data-act="item-edit"].primary')
    async def identify(pg):  # os campos chegam com a resposta da IA
        await plays('dialog.sheet [data-act="item-identificar"]')(pg)
        await pg.wait_for_selector("[data-id-form] .field", timeout=15000)
    ITEM_LIST = [  # a janela, a tela, os toques, o primeiro campo, o segundo (quando importa) e se o cursor vai para o nome no computador
        ("item novo", "#/c/escritorio", add, "Nome", "Fotos", True), ("item", "#/i/sal-007", edit, "Nome", "Fotos", True),
        ("bem novo", "#/bens", more, "Nome", "Fotos", True), ("bem", f"#/i/{car['id']}", edit, "Nome", "Fotos", True),
        ("consumível novo", "#/consumiveis", more, "Nome", "Fotos", True), ("consumível", f"#/i/{det['id']}", edit, "Nome", "Fotos", True),
        ("cômodo novo", "#/comodos", more, "Nome", "", True), ("cômodo", "#/comodos", plays('[data-act="room-edit"][data-room="sala"]'), "Nome", "", True),
        ("categoria nova", "#/categorias", more, "Nome", "", True), ("categoria", "#/categorias", plays('#p-cats .catrow[data-cat="livros"]'), "Nome", "", True),
        ("gosto novo", "#/amados", more, "Nome", "Gosto", True), ("gosto", "#/amados", plays("#taste-tab-amei", f'[data-act="odiado-editar"][data-id="{brand}"]'), "Nome", "Gosto", True),
        ("substituir", f"#/i/{det['id']}", plays('dialog.sheet [data-act="item-substituir"]'), "Nome do novo", "", True),
        ("app novo", "#/pesquisas/novidades", plays('[data-act="pc-novo"]'), "Nome", "", True), ("app", "#/config/opcoes", plays('.part-detail [data-act="app-rename"]'), "Nome", "", True),
        ("identificar", "#/i/sal-002", identify, None, "", False), ("catalogar", "#/c/quarto", catalog, None, "", False),
    ]
    for size, scheme in (("c390", "dark"), ("estreito", "light"), ("t1000", "light"), ("pc", "dark")):
        phone = SIZES[size][2]
        ctx, pg = await r.page(b, size, scheme)
        for name, hash_, opens, first, second, cursor in ITEM_LIST:
            tag = f"[{size}] {name}"
            await r.open(pg, hash_, *(["dialog.sheet h1"] if hash_.startswith("#/i/") else []))
            before = await pg.locator("dialog[open]").count()
            await opens(pg)
            await pg.wait_for_function("(n) => document.querySelectorAll('dialog[open]').length > n && [...document.querySelectorAll('dialog[open]')].at(-1).querySelector('.field')", arg=before, timeout=8000)
            await pg.wait_for_timeout(450)
            j = await pg.evaluate(DIALOG)
            if first:
                r.check(j["campos"][0] == first and not j["dobra"] and j["visivel"], f"{tag}: o nome por primeiro, sempre aberto ({j})")
                r.check(j["campos"][1].startswith(second) if second else True, f"{tag}: o segundo é {second or 'o de sempre'} ({j['campos'][:3]})")
                r.eq(j["foco"], "nome" if cursor and not phone else "", f"{tag}: o cursor {'no nome' if cursor and not phone else 'em nenhum campo'}")
            else:
                r.eq([j["campos"][-1], j["campos"].count("Opções")], ["Opções", 1], f"{tag}: as chaves no Opções, o último campo ({j['campos']})")
                last = 'dialog[open]:last-of-type .field[data-f="opcoes"]'
                loose_items = await pg.evaluate("""() => { const d = [...document.querySelectorAll('dialog[open]')].at(-1); return [...d.querySelectorAll('.dlg-b .switch')].filter((s) => !s.closest('.field')).length; }""")
                r.eq(loose_items, 0, f"{tag}: nenhuma chave solta")
                await pg.locator(last).last.scroll_into_view_if_needed()
                await r.shot(pg, f"janela-{name}-{size}")
                await pg.locator(f"{last} > .lbl").last.click()
                await pg.wait_for_timeout(150)
                r.eq(await pg.locator(f"{last} .switch").last.is_visible(), False, f"{tag}: o Opções fecha")
                await pg.locator(f"{last} > .lbl").last.click()  # aberto de novo: o aparelho lembra, e a outra janela também o tem
            r.eq(j["sobra"], 0, f"{tag}: nada passa da largura")
            if name == "bem novo":
                g = await pg.evaluate(GRID, ["dialog[open] .seg.kind", ".field"])
                r.check(max(g["pontas"]) <= 1 and not g["cortados"], f"{tag}: os botões do Tipo ocupam a largura toda ({g})")
                await r.shot(pg, f"bem-novo-{size}")
            if name == "item novo" and not phone:
                await pg.keyboard.press("Tab")
                r.check(await pg.evaluate("document.activeElement.closest('.field') && /^Fotos/.test(document.activeElement.closest('.field').textContent.trim())"), f"{tag}: o Tab sai do nome para as fotos, na ordem da tela")
        await ctx.close()


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True})
    r.api("POST", "api/rooms", {"kind": "consumiveis"})
    b = await r.browser(p)
    await invoice_in_columns(r, b)
    await tastes(r, b)
    await widths(r, b)
    await dialogs(r, b)
    await b.close()


main("pedidos_1215", body)

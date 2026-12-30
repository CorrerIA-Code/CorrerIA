"""A busca igual em toda tela: o mesmo campo (a altura, a letra, a lupa e o Procurar) no Agora, no Buscar, nos Itens, no cômodo, nos Bens, nos
Consumíveis, nas Vendas, nos Gostos, nos Cômodos, nas Categorias, nas Configurações, nas Pesquisas da IA e na janela Pôr à venda; sem nada com o
nome, uma frase só e o Limpar embaixo; o X e o Limpar trazem a lista de volta; nos Itens, o Limpar filtros não traz bens nem consumíveis; com dois
filtros, nada passa da largura do celular. Tudo com dados inventados."""
from e2e_lib import OVERFLOW, SIZES, main

SIZES.update(c390=(390, 844, True), t1000=(1000, 800, False))
SENTENCE = "Nada com esse nome. Tente outra palavra."
# cada busca: o nome, a tela e o campo; as linhas da lista que ela filtra
SCREEN_LIST = [
    ("Buscar", "#/buscar", '[data-input="search-q"]', "#results .irow"),
    ("Itens", "#/itens", '[data-input="search-q"]', "#results .irow"),
    ("cômodo", "#/c/sala", '[data-input="room-filter"]', "#zones .irow"),
    ("Bens", "#/bens", "#search-bens", ".mscreen.bens .irow"),
    ("Consumíveis", "#/consumiveis", "#search-cons", ".mscreen.cons .irow"),
    ("Vendas", "#/vendas", "#search-vendas", ".mscreen.vendas .irow"),
    ("Gostos", "#/amados", "#search-amados", ".mscreen.amados :is(.irow, .hated-li)"),
    ("Cômodos", "#/comodos", "#search-comodos", ".ilist.rooms > li"),
    ("Categorias", "#/categorias", "#search-cats", ".catrow"),
    ("Configurações", "#/config/dados", "#search-config", "#mp section.panel"),
    ("Pesquisas da IA", "#/pesquisas/novidades", "#search-pesq", "#pp > section.panel"),
]
FIELD = """(sel) => { const i = document.querySelector(sel), q = i.getBoundingClientRect(), s = getComputedStyle(i), l = i.parentNode.querySelector(':scope > svg').getBoundingClientRect();
  return [Math.round(q.height), s.fontSize, s.paddingLeft, s.borderTopLeftRadius, s.backgroundColor, Math.round(l.left - q.left), Math.round(l.width), Math.round(l.top + l.height / 2 - q.top - q.height / 2), i.placeholder, i.type]; }"""
CASH_PRICE = "(sel) => [...document.querySelectorAll(sel)].filter((e) => e.getClientRects().length).length"
# a frase à vista: o texto, a letra, os botões (o nome, a largura, a altura) e a largura do lugar; os cartões e as listas que sobraram
NOTHING = """(raiz) => { const e = [...document.querySelectorAll(raiz + ' .search-nothing')].filter((x) => x.getClientRects().length), v = (x) => x.getClientRects().length;
  return { n: e.length, p: e.map((x) => [x.querySelector('p').textContent, getComputedStyle(x.querySelector('p')).fontSize])[0], botoes: e.flatMap((x) => [...x.querySelectorAll('.btn')].filter(v).map((b) => { const q = b.getBoundingClientRect();
      return [b.textContent.trim(), Math.round(q.width), Math.round(q.height), !!b.querySelector('svg')]; })), lugar: e.length ? Math.round(e[0].getBoundingClientRect().width) : 0,
    sobra: [...document.querySelectorAll(raiz + ' :is(.zone, .ilist, .upper-list ~ .ssum)')].filter(v).length }; }"""


async def nothing_and_back(r, pg, tag, root, field, rows, cel):
    """Escreve o que não existe: a frase e o Limpar; o Limpar (e depois o X) trazem a lista de volta."""
    before = await pg.evaluate(CASH_PRICE, rows)
    r.check(before > 0 and await pg.locator(f"{root} .search-nothing:visible").count() == 0, f"{tag}: a lista inteira, sem a frase ({before} linhas)")
    for how in ("Limpar", "X"):
        await pg.fill(field, "zzqx")
        await pg.wait_for_selector(f"{root} .search-nothing:visible", timeout=8000)
        await pg.wait_for_timeout(250)
        m = await pg.evaluate(NOTHING, root)
        r.eq([m["n"], m["p"], [x[0] for x in m["botoes"]], m["sobra"]], [1, [SENTENCE, "16px"], ["Limpar"], 0], f"{tag}: a frase uma vez, com o Limpar, e nenhum cartão vazio")
        b = m["botoes"][0]
        r.check(b[2] == 50 and b[3] and (abs(b[1] - m["lugar"]) <= 1 if cel else 200 <= b[1] <= 280), f"{tag}: o Limpar com o ícone, de 50 px{', na largura toda' if cel else ''} ({b}, {m['lugar']})")
        r.check(await pg.evaluate(OVERFLOW), f"{tag}: nada passa da largura")
        await pg.click(f"{root} .search-nothing:visible [data-act='busca-x']" if how == "Limpar" else f".search-quick:has({field.replace(root + ' ', '')}) .search-x")
        await pg.wait_for_function("([c, n, s]) => document.querySelector(c).value === '' && [...document.querySelectorAll(s)].filter((e) => e.getClientRects().length).length === n", arg=[field, before, rows], timeout=8000)
        r.eq([await pg.locator(f"{root} .search-nothing:visible").count(), await pg.locator(f".search-quick:has({field.replace(root + ' ', '')}) .search-x:visible").count(), await pg.evaluate("(c) => document.activeElement === document.querySelector(c)", field)],
             [0, 0, True], f"{tag}: o {how} traz tudo de volta, some e deixa o cursor no campo")


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "zones": True})
    assets = r.api("POST", "api/rooms", {"kind": "bens"})["room"]["id"]
    cons = r.api("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"]
    for name, cat, value in (("Casa de praia", "imoveis", 300000), ("Carro de passeio", "veiculos", 40000)):
        r.api("POST", "api/items", {"room": assets, "name": name, "cat": cat, "value": value})
    sab = [r.api("POST", "api/items", {"room": cons, "name": n, "cat": "c-higiene", "dur": 30})["item"]["id"] for n in ("Sabonete Aurora", "Creme Mimi")]
    r.api("POST", f"api/items/{sab[0]}/gosto", {"gosto": "amei", "porque": "Cheiro bom"})
    r.api("POST", "api/amados", {"tipo": "marca", "nome": "Aurora", "porque": "Rende muito"})
    for i in ("sal-001", "sal-003"):
        r.api("PUT", f"api/items/{i}", {"sale": True})
    home = sum(1 for i in r.data()["items"] if i["room"] not in (assets, cons))
    b = await r.browser(p)

    for size, theme_name in (("estreito", "light"), ("c390", "dark"), ("t1000", "light"), ("pc", "dark")):
        cel = size in ("estreito", "c390")
        ctx, pg = await r.page(b, size, theme_name)
        await r.open(pg, "#/", ".tag")
        wants = await pg.evaluate(FIELD, '[data-input="home-q"]')
        r.eq(wants[:4] + wants[5:], [50, "16px", "42px", wants[3], 14, 16, 0, "Procurar", "search"], f"[{size}] o Procurar do Agora na medida de toda busca")
        for name, screen, field, rows in SCREEN_LIST:
            tag = f"[{size}] {name}"
            await r.open(pg, screen, rows)
            r.eq(await pg.evaluate(FIELD, field), wants, f"{tag}: o mesmo campo do Agora")
            await nothing_and_back(r, pg, tag, "#view", field, rows, cel)
        # a janela Pôr à venda
        await r.open(pg, "#/vendas", ".mscreen.vendas .irow")
        await pg.click(".tabbar .tab-add" if cel else '.top-actions [data-act="venda-escolher"], .top-actions .new-button')
        await pg.wait_for_selector("dialog.modal .sale-choice")
        await pg.wait_for_timeout(500) # a janela termina de abrir
        r.eq(await pg.evaluate(FIELD, "dialog.modal [data-vq]"), wants, f"[{size}] Pôr à venda: o mesmo campo")
        await nothing_and_back(r, pg, f"[{size}] Pôr à venda", "dialog.modal", "dialog.modal [data-vq]", "dialog.modal .sale-choice > li", cel)
        await r.shot(pg, f"busca-{size}")
        await ctx.close()

    # -- com filtros: o Limpar tira o texto e o Limpar filtros tira os filtros; nos Itens, sem trazer os bens nem os consumíveis
    ctx, pg = await r.page(b, "c390", "light")
    await r.open(pg, "#/itens?room=sala&q=zzqx", "#results > .search-nothing")
    r.eq([x[0] for x in (await pg.evaluate(NOTHING, "#results"))["botoes"]], ["Limpar", "Limpar filtros"], "Itens, com um cômodo e sem nada com o nome: o Limpar e o Limpar filtros")
    await pg.click('#results [data-act="search-reset"]')
    await pg.wait_for_function("() => !document.querySelector('#results [data-act=\"search-reset\"]')")
    r.eq([[x[0] for x in (await pg.evaluate(NOTHING, "#results"))["botoes"]], await pg.input_value('[data-input="search-q"]')], [["Limpar"], "zzqx"], "o Limpar filtros tira o cômodo e deixa o que está escrito")
    await pg.click('#results [data-act="busca-x"]')
    await pg.wait_for_selector("#results .irow")
    r.eq([" ".join((await pg.text_content(".ssum-n")).replace("\xa0", " ").split()).split(" ·")[0], await pg.locator("#results .irow", has_text="Casa de praia").count(), await pg.locator("#results .irow", has_text="Sabonete Aurora").count()],
         [f"{home} itens", 0, 0], "e o Limpar mostra os itens da casa, sem os bens e os consumíveis")
    await r.open(pg, "#/buscar?room=lavanderia&cat=livros", "#view .empty")
    r.eq([(await pg.text_content("#view .empty h2")).strip(), await pg.locator("#view .search-nothing").count()], ["Nenhum item com esses filtros", 0], "só com os filtros, a frase é a dos filtros")
    await r.open(pg, "#/itens?room=lavanderia&cat=livros", "#view .empty")
    await pg.click('#view .empty [data-act="search-reset"]')
    await pg.wait_for_selector("#results .irow")
    r.eq([" ".join((await pg.text_content(".ssum-n")).replace("\xa0", " ").split()).split(" ·")[0], await pg.evaluate("location.hash.split('?')[0]")], [f"{home} itens", "#/itens"],
         "nos Itens, o Limpar filtros continua só com os itens da casa")
    for size in ("estreito", "c390"):
        await pg.set_viewport_size({"width": SIZES[size][0], "height": 800})
        await r.open(pg, "#/buscar?room=sala&cat=eletronicos", ".sbar")
        m = await pg.evaluate("[document.documentElement.scrollWidth - document.documentElement.clientWidth, document.querySelector('.sbar').getBoundingClientRect().right, innerWidth]")
        r.check(m[0] <= 0 and m[1] <= m[2], f"[{size}] com o cômodo e a categoria escolhidos, nada passa da largura ({m})")
    await ctx.close()

    # -- os apps detectados e a barra lateral: a mesma frase
    ctx, pg = await r.page(b, "pc", "light")
    await r.open(pg, "#/", ".side-rooms")
    await pg.fill("#side-search", "zzqx")
    r.eq([await pg.is_visible(".side-empty"), (await pg.text_content(".side-empty")).strip(), await pg.locator(".side-rooms a.side-room:visible").count()], [True, SENTENCE, 0], "a barra lateral: só a frase (o X do campo está logo acima)")
    await ctx.close()
    await b.close()


main("busca_1216", body)

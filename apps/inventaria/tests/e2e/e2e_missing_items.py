"""IN-R03 (o que falta preencher): na tela Itens, dentro dos Filtros, o grupo **Falta** com Sem foto, Sem valor e Sem nota. Pode marcar mais de um:
aparece quem tem qualquer uma das faltas marcadas. A contagem segue o filtro, o Filtros fechado diz o que está marcado, o endereço guarda, o
Limpar filtros tira, o Selecionar altera vários como sempre, e o item preenchido sai da lista. O Buscar não tem o grupo. A tela e a ferramenta do
CorrerIA (o has_note do ferramentas.py) dizem o mesmo de cada item: a lista NOTAS é a do tests/unit/test_u_missing.py. Casa e nomes inventados."""
import ast
import os

from e2e_lib import CONTRAST, OVERFLOW, SIZES, TESTS, main

SIZES.update(c390=(390, 844, True), t1000=(1000, 800, False))
PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF"
BUTTONS = """[...document.querySelectorAll('[data-act="search-falta"]')].map((b) => [b.dataset.v, b.textContent.trim(), b.querySelector('use').getAttribute('href'),
  b.getAttribute('aria-pressed'), b.classList.contains('on')])"""
NAMES = "[...document.querySelectorAll('#results .irow')].map((a) => a.dataset.id || (a.getAttribute('href') || '').split('/').pop())"
CLOSED = "document.querySelector('.filters-h .filters-val')?.textContent.trim() || ''"
MEASUREMENTS = """(() => { const g = document.querySelector('#sf-missing-l').parentElement, c = g.getBoundingClientRect(), bs = [...g.querySelectorAll('.pk')].map((b) => b.getBoundingClientRect());
  const outro = document.querySelector('.sf-pick .pk').getBoundingClientRect();
  return { linhas: new Set(bs.map((b) => Math.round(b.top))).size, alto: [...new Set(bs.map((b) => Math.round(b.height)))], altoOutro: Math.round(outro.height),
    esq: Math.round(bs[0].left - c.left), dir: Math.round(c.right - Math.max(...bs.map((b) => b.right))), cortado: [...g.querySelectorAll('.pk span')].some((s) => s.scrollWidth > s.clientWidth + 1),
    icone: !!g.querySelector('.lbl svg'), letra: getComputedStyle(g.querySelector('.pk')).fontSize }; })()"""


def notes_list():
    """A lista do teste de unidade, lida do arquivo (importar o teste ligaria o servidor dele)."""
    with open(os.path.join(TESTS, "unit", "test_u_missing.py"), encoding="utf-8") as f:
        no = next(n for n in ast.parse(f.read()).body if isinstance(n, ast.Assign) and n.targets[0].id == "NOTES")
    return ast.literal_eval(no.value)


def brl(v):
    return "R$ " + f"{v:,.0f}".replace(",", ".")


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"anexos": True, "bens": True})
    # a Varanda toda preenchida: a nota nos detalhes, num anexo e nos dois
    for i, details, attachment in (("var-001", "Nota fiscal de Loja Exemplo", ""), ("var-002", None, "Nota%20da%20bicicleta.pdf"), ("var-003", "NF-e 123", "Cupom%20fiscal.pdf")):
        if details:
            r.api("PUT", f"api/items/{i}", {"details": details})
        if attachment:
            st, _, _out = r.app.request("POST", f"api/items/{i}/anexos?nome={attachment}", raw=PDF, headers={"Content-Type": "application/octet-stream"})
            r.check(st in (200, 201), f"o anexo de {i} ({st})")
    for i in ("sal-002", "sal-012"):
        r.api("PUT", f"api/items/{i}", {"value": 0})
    its = r.data()["items"]
    photo = {i["id"] for i in its if not i.get("photos")}
    value, with_note = {"sal-002", "sal-012"}, {"var-001", "var-002", "var-003"}
    note = {i["id"] for i in its} - with_note
    r.check(0 < len(photo) < len(its) and not photo & value, f"a casa tem de tudo ({len(photo)} sem foto, 2 sem valor, {len(note)} sem nota, de {len(its)})")
    vals = {i["id"]: i.get("value") or 0 for i in its}

    b = await r.browser(p)

    async def checks(pg, wants, marked_items, label):
        r.eq(set(await pg.evaluate(NAMES)), wants, label)
        n = " ".join((await pg.text_content(".ssum .ssum-n")).replace("\xa0", " ").split())
        r.eq(n, f"{len(wants)} {'item' if len(wants) == 1 else 'itens'} · {brl(sum(vals[i] for i in wants))}", f"{label}: a contagem e a soma seguem o filtro")
        r.eq([x[0] for x in await pg.evaluate(BUTTONS) if x[3] == "true" and x[4]], marked_items, f"{label}: os marcados")

    # o aparelho novo, no celular: os Filtros fechados; abertos, o Falta com os três botões, na largura toda
    ctx, pg = await r.page(b, "c390", "light", top_edge=False)
    await r.open(pg, "#/itens", "#results .irow")
    r.eq(await pg.is_visible('[data-act="search-falta"]'), False, "os Filtros fechados não mostram o Falta")
    await pg.click('[data-act="search-filtros"]')
    r.eq(await pg.evaluate("[...document.querySelectorAll('.sfilters .sf-t')].map((e) => e.textContent.trim())"), ["Cômodo", "Categoria", "Falta"], "o Falta é o último grupo dos Filtros")
    r.eq(await pg.evaluate(BUTTONS), [["foto", "Sem foto", "#i-image", "false", False], ["valor", "Sem valor", "#i-wallet", "false", False], ["nota", "Sem nota", "#i-receipt", "false", False]],
         "três botões, cada um com o ícone dele, nada marcado")
    m = await pg.evaluate(MEASUREMENTS)
    r.eq([m["alto"], m["esq"], m["dir"], m["cortado"], m["icone"], m["letra"]], [[m["altoOutro"]], 0, 0, False, True, "14px"], f"do tamanho dos outros filtros, na largura toda ({m})")
    await pg.click('[data-act="search-falta"][data-v="foto"]')
    await pg.wait_for_timeout(250)
    await checks(pg, photo, ["foto"], "Sem foto")
    r.check("falta=foto" in pg.url, f"o endereço guarda ({pg.url.split('#')[1]})")
    r.eq(await pg.evaluate("document.activeElement.dataset.v || ''"), "foto", "o foco fica no botão")
    await pg.click('[data-act="search-falta"][data-v="valor"]')
    await pg.wait_for_timeout(250)
    await checks(pg, photo | value, ["foto", "valor"], "Sem foto e Sem valor: quem tem qualquer uma das duas")
    await r.shot(pg, "falta-390")
    r.eq([x for x in await pg.evaluate(CONTRAST, ['[data-act="search-falta"].on', '[data-act="search-falta"]:not(.on)', "#sf-missing-l"]) if x is None or x < 4.5], [], "o texto se lê no claro")
    await pg.click('[data-act="search-falta"][data-v="nota"]')
    await pg.wait_for_timeout(250)
    await checks(pg, photo | value | note, ["foto", "valor", "nota"], "as três")
    await pg.click('[data-act="search-falta"][data-v="foto"]')
    await pg.wait_for_timeout(250)
    await checks(pg, value | note, ["valor", "nota"], "desmarcar tira só aquela")
    r.eq(await pg.get_attribute('[data-act="search-falta"][data-v="foto"]', "aria-pressed"), "false", "e o botão diz que saiu")
    # fechado, o Filtros diz o que está marcado; e o endereço abre igual
    await pg.click('[data-act="search-filtros"]')
    r.eq(await pg.evaluate(CLOSED), "· Sem valor, Sem nota", "fechado, o que está marcado ao lado do nome")
    await r.open(pg, pg.url[pg.url.index("#"):], "#results .irow")
    await checks(pg, value | note, ["valor", "nota"], "abrir pelo endereço")
    r.eq(await pg.evaluate(CLOSED), "· Sem valor, Sem nota", "e o Filtros continua fechado, com o escolhido")
    r.check(await pg.evaluate(OVERFLOW), "nada passa da largura")
    # só a nota: a dos detalhes, a do anexo e a dos dois ficam de fora
    await r.open(pg, "#/itens?falta=nota", "#results .irow")
    await checks(pg, note, ["nota"], "Sem nota: com a nota nos detalhes ou num anexo, não aparece")
    # um pedido que não existe no endereço não filtra nada
    await r.open(pg, "#/itens?falta=marca", "#results .irow")
    await checks(pg, set(vals), [], "uma falta que não existe é como nenhuma")
    # junto do cômodo: a Varanda está toda preenchida
    await r.open(pg, "#/itens?room=varanda&falta=foto%2Cvalor%2Cnota", "#results .empty")
    r.eq((await pg.text_content("#results .empty h2")).strip(), "Nenhum item com esses filtros", "a Varanda toda preenchida: nada falta")
    await pg.click('#results [data-act="search-reset"]')
    await pg.wait_for_selector("#results .irow")
    await checks(pg, set(vals), [], "Limpar filtros tira o Falta também")
    r.check("falta" not in pg.url, f"e o endereço fica limpo ({pg.url.split('#')[1]})")
    # só com o Falta, sem nenhum item: também dá para limpar
    for i in value:
        r.api("PUT", f"api/items/{i}", {"value": 55})
    await r.open(pg, "#/itens?falta=valor", "#results .empty")
    r.eq((await pg.text_content('#results [data-act="search-reset"]')).strip(), "Limpar filtros", "nada sem valor: o Limpar filtros")
    for i in value:
        r.api("PUT", f"api/items/{i}", {"value": 0})

    # a ficha, o Editar, o valor preenchido e salvo: o item sai da lista, que continua no filtro
    await r.open(pg, "#/itens?falta=valor", "#results .irow")
    await checks(pg, value, ["valor"], "Sem valor")
    await pg.click('#results a.irow[href="#/i/sal-002"]')
    await pg.click('dialog.sheet [data-act="item-edit"].primary')
    await pg.fill("#f-value", "75")
    await pg.click('dialog[open] [data-ed="save"]')
    await pg.wait_for_selector("dialog.modal", state="detached", timeout=8000)
    await pg.keyboard.press("Escape")
    await pg.wait_for_selector("dialog.sheet[open]", state="detached")
    await pg.wait_for_timeout(300)
    vals["sal-002"] = 75
    await checks(pg, {"sal-012"}, ["valor"], "com o valor preenchido, o item sai da lista")
    r.api("PUT", "api/items/sal-002", {"value": 0})
    vals["sal-002"] = 0
    await ctx.close()

    # o Selecionar altera vários, só os da lista filtrada; o Desfazer volta
    ctx, pg = await r.page(b, "estreito", "dark")
    await r.open(pg, "#/itens?falta=valor", "#results .irow")
    m = await pg.evaluate(MEASUREMENTS)
    r.eq([m["esq"], m["dir"], m["cortado"]], [0, 0, False], f"[320] na largura toda, sem cortar ({m})")
    r.eq([x for x in await pg.evaluate(CONTRAST, ['[data-act="search-falta"].on', '[data-act="search-falta"]:not(.on)', "#sf-missing-l"]) if x is None or x < 4.5], [], "[320] o texto se lê no escuro")
    r.check(await pg.evaluate(OVERFLOW), "[320] nada passa da largura")
    before = {i["id"]: i["cat"] for i in r.data()["items"]}
    await pg.click('[data-act="sel-start"]')
    await pg.click('[data-act="sel-all"]')
    await pg.wait_for_timeout(250)
    r.eq((await pg.text_content('.selbar [data-act="sel-change"]')).strip(), "Alterar 2 itens", "Selecionar › Todos: só os dois da lista")
    await pg.click('.selbar [data-act="sel-change"]')
    await pg.wait_for_selector("dialog.modal [data-bk]")
    await pg.locator("dialog.modal .chip", has=pg.locator('input[name="bk-cat"][value="outros"]')).click()
    await pg.click("dialog.modal [data-ok]")
    t = pg.locator(".toast", has_text="2 itens alterados")
    await t.wait_for(timeout=6000)
    r.eq({i["id"]: i["cat"] for i in r.data()["items"]}, {**before, "sal-002": "outros", "sal-012": "outros"}, "alterou os dois, e só eles")
    r.eq(set(await pg.evaluate(NAMES)), value, "os dois continuam na lista: ainda sem valor")
    await t.locator("button").click()
    await pg.wait_for_timeout(700)
    r.eq({i["id"]: i["cat"] for i in r.data()["items"]}, before, "Desfazer volta a categoria de antes")
    await ctx.close()

    # no computador, numa linha só; e o Buscar não tem o grupo, nem com o endereço da tela Itens
    for size in ("t1000", "pc"):
        ctx, pg = await r.page(b, size, "light")
        await r.open(pg, "#/itens?falta=foto%2Cvalor", "#results .irow")
        m = await pg.evaluate(MEASUREMENTS)
        r.eq([m["linhas"], m["esq"], m["dir"], m["cortado"]], [1, 0, 0, False], f"[{size}] os três numa linha, na largura toda ({m})")
        await r.shot(pg, f"falta-{size}")
        await r.open(pg, "#/buscar?falta=foto", "#results .irow")
        r.eq(await pg.locator('[data-act="search-falta"]').count(), 0, f"[{size}] o Buscar não tem o Falta")
        r.eq(len(await pg.evaluate(NAMES)), len(its), f"[{size}] nem filtra por ele")
        await ctx.close()

    # a tela e a ferramenta do CorrerIA dizem o mesmo de cada item, e a Conversa sabe do filtro
    ctx, pg = await r.page(b, "cel", "light", without_csp=True)
    await r.on_the_inside(pg, "#/itens?falta=foto%2Cnota", "#results .irow")
    item_list = notes_list()
    r.check(len(item_list) > 25, f"a lista do teste de unidade ({len(item_list)})")
    said = await pg.evaluate("(l) => l.map(([d, ns]) => INV_T.hasNote({ details: d, anexos: ns.map((n, k) => ({ id: 'a' + k, nome: n })) }))", [[d, ns] for d, ns, _ in item_list])
    r.eq([(d, ns, v) for (d, ns, _), v in zip(item_list, said)], [(d, ns, t) for d, ns, t in item_list], "a tela diz de cada nota o mesmo que o ferramentas.py")
    r.eq(await pg.evaluate("[INV_T.hasNote({}), INV_T.hasNote({ anexos: [{ id: 'a' }, null] })]"), [False, True], "sem nada, não tem; um anexo sem nome vale")
    screen = await pg.evaluate("INV_T.chatScreen()")
    r.eq([screen["view"], screen["filtros"], screen["total"]], ["itens", "Sem foto · Sem nota", len(photo | note)], "a Conversa recebe o filtro e o total")
    await ctx.close()
    await b.close()


main("itens-falta", body)

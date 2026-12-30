"""Os botões na linha. Nos Consumíveis, o − e o + de um dia em volta da duração (o Dura até anda junto; grava uma vez depois dos toques, com o
Desfazer); com menos de 380 px, o ⋯ com o − e o + numa janela. Num cômodo e nos Bens, o Pôr à venda; num item à venda (e em Vendas), o Vendido, o
Alterar venda e o Tirar da venda: no celular, no ⋯; no computador, na linha. As janelas são as de sempre. Dados inventados."""
import datetime
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "unit"))
from e2e_lib import OVERFLOW, main  # noqa: E402

# A data de início anda com o dia de hoje (com 20/11 fixo, a partir de 21/12 o consumível já tinha acabado e a linha não dizia mais «até 20/12»):
# começou há 10 dias, dura 30, acaba daqui a 20
_START = datetime.date.today() - datetime.timedelta(days=10)
SINCE = _START.isoformat() + "T09:00:00-03:00"
UNTIL_30, UNTIL_32 = [(_START + datetime.timedelta(days=d)).strftime("%d/%m") for d in (30, 32)]
# A data na linha do nome, o quanto dura na linha do código e os botões embaixo dos dois
ROWS = """(sel) => { const li = document.querySelector(sel), r = (s) => li.querySelector(s).getBoundingClientRect();
  const nm = r('.nm'), val = r('.val'), meta = r('.meta'), qty = r('.qty'), bt = r('.iacts');
  return [Math.abs(val.top - nm.top) < 6, qty.top < meta.bottom && qty.bottom > meta.top, bt.top >= meta.bottom - 1]; }"""
VISIBLE_ONES = "(sel) => [...document.querySelectorAll(sel + ' .iacts .ai-b, ' + sel + ' > .iv-btn')].filter(b => b.offsetParent).map(b => b.dataset.act)"


def txt(s):
    return " ".join((s or "").split())


async def body(r, p):
    r.start()
    r.api("PUT", "api/settings", {"consumiveis": True})
    area = r.api("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"]
    det = r.api("POST", "api/items", {"room": area, "name": "Detergente Exemplo", "dur": 30})["item"]["id"]
    r.api("POST", "api/items/bulk", {"items": [{"id": det, "dur": 30, "durAt": SINCE}]})
    r.api("POST", "api/items", {"room": area, "name": "Sabão Exemplo"})  # sem duração: sem botões
    ben = r.api("POST", "api/rooms", {"kind": "bens"})["room"]["id"]
    home = r.api("POST", "api/items", {"room": ben, "name": "Casa de praia Exemplo", "cat": "imoveis", "value": 300000})["item"]["id"]
    living_room = [i for i in r.data()["items"] if i["room"] == "sala"]
    one, two = living_room[0]["id"], living_room[1]["id"]

    def item(k):
        return next((i for i in r.data()["items"] if i["id"] == k), None)

    def row(k):
        return f'li.ai-li:has(> a.irow[href="#/i/{k}"])'

    b = await r.browser(p)
    # -- A: o − e o + nos Consumíveis (celular de 384 px)
    ctx, pg = await r.page(b, "cel", "light")
    await r.open(pg, "#/consumiveis", ".mscreen.cons .ai-li")
    r.eq(await pg.evaluate(VISIBLE_ONES, row(det)), ["linha-dur", "dur-menos", "dur-mais", "linha-comprei", "item-substituir", "linha-amei", "item-edit"], "A: o período clicável, o −, o +, o Comprei hoje (1.223.0), o Substituir, o Amei e o lápis (sem o ⋯, que é do celular estreito)")
    r.eq(await pg.locator('.mscreen.cons li:has(> a.irow) .iacts').count(), 2, "o sem duração também tem o Substituir")
    r.eq(await pg.get_attribute(f'{row(det)} [data-act="dur-mais"]', "aria-label"), "Um dia a mais", "o nome do + para o leitor de tela")
    await pg.click(f'{row(det)} [data-act="dur-mais"]')
    await pg.click(f'{row(det)} [data-act="dur-mais"]')
    r.check("32 dias" in txt(await pg.text_content(f"{row(det)} .iv")), "a linha muda na hora, a cada toque")
    r.eq(item(det)["dur"], 30, "e grava só depois do último toque")
    await pg.locator(".toast", has_text=f"Detergente Exemplo: 32 dias, até {UNTIL_32}").wait_for(timeout=6000)
    r.eq((item(det)["dur"], item(det)["durAt"]), (32, SINCE), "gravou uma vez, +2 dias; o Dura até anda junto (conta do mesmo dia)")
    await pg.locator(".toast button", has_text="Desfazer").click()
    await pg.wait_for_timeout(700)
    r.eq((item(det)["dur"], item(det)["durAt"]), (30, SINCE), "o Desfazer volta como era")
    r.check(f"até {UNTIL_30}" in txt(await pg.text_content(f"{row(det)} .iv")), "e a linha também")
    alt = await pg.evaluate(f"Math.round(document.querySelector('{row(det)}').getBoundingClientRect().height)")
    r.check(alt < 150, f"duas linhas limpas no celular ({alt} px)")
    r.eq(await pg.evaluate(ROWS, row(det)), [True, True, True], "A: a data na linha do nome, o quanto dura na do código e os botões embaixo")
    await r.shot(pg, "A-consumiveis-384")
    # o Selecionar: sem os botões
    await pg.click('.mscreen.cons [data-act="sel-start"]')
    await pg.wait_for_selector(".mscreen.cons .selbar")
    r.eq(await pg.locator(".mscreen.cons .iacts").count(), 0, "selecionando, a linha é só para marcar")
    await pg.click('.mscreen.cons [data-act="sel-end"]')
    await ctx.close()

    # -- A no celular estreito: em duas linhas, todos os botões cabem sem cortar nem passar da largura
    ctx, pg = await r.page(b, "estreito", "dark")
    await r.open(pg, "#/consumiveis", ".mscreen.cons .ai-li")
    r.eq(await pg.evaluate(VISIBLE_ONES, row(det)), ["linha-dur", "dur-menos", "dur-mais", "linha-comprei", "item-substituir", "linha-amei", "item-edit"], "320 px: todos os botões na segunda linha")
    alt = await pg.evaluate(f"Math.round(document.querySelector('{row(det)}').getBoundingClientRect().height)")
    r.check(alt < 150 and await pg.evaluate(OVERFLOW), f"duas linhas limpas e nada passa da largura ({alt} px)")
    await pg.click(f'{row(det)} .iv-btn')
    await pg.wait_for_selector("dialog[open] .line-dur")
    r.eq(txt(await pg.text_content("dialog[open] .dlg-h h2")), "Detergente Exemplo", "a janela com o nome do consumível")
    await pg.click('dialog[open] [data-dur="1"]')
    await pg.click('dialog[open] [data-dur="1"]')
    await pg.click('dialog[open] [data-dur="-1"]')
    r.check("31 dias" in txt(await pg.text_content("dialog[open] [data-slot=dur]")), "na janela, a duração muda a cada toque")
    # A Duração estimada dentro do Como ajustar, que fecha com ela e, fechado, diz o modo e até quando
    r.eq(await pg.evaluate("!!document.querySelector('dialog[open] [data-dur-campo] > .duration-hero [data-slot=dur]')"), True, "1.169.0: a Duração estimada dentro do Como ajustar")
    await pg.click("dialog[open] [data-dur-campo] > .lbl")
    r.check(not await pg.locator("dialog[open] .duration-hero").is_visible(), "1.169.0: o Como ajustar fecha com a Duração estimada")
    val = await pg.get_attribute("dialog[open] [data-dur-campo] > .lbl", "data-val") or ""
    r.check(val.startswith("Total · até ") or val.startswith("Total · acabou em "), f"1.169.0: fechado, o modo e até quando ({val})")
    await pg.click("dialog[open] [data-dur-campo] > .lbl")
    r.check(await pg.locator("dialog[open] .duration-hero").is_visible(), "1.169.0: e abre de novo")
    await r.shot(pg, "A-consumiveis-320-janela")
    await pg.click("dialog[open] [data-dur-ok]")
    await pg.locator(".toast", has_text="31 dias").wait_for(timeout=6000)
    r.eq(item(det)["dur"], 31, "ao salvar na janela, gravou +1")
    r.api("POST", "api/items/bulk", {"items": [{"id": det, "dur": 30, "durAt": SINCE}]})
    # o B e o C no estreito: só o ícone (Pôr à venda) e o ⋯, sem passar da largura
    await r.open(pg, "#/c/sala", "#zones .ai-li")
    r.check(await pg.evaluate(OVERFLOW), "320 px: o cômodo cabe na largura")
    await ctx.close()

    # -- B: Pôr à venda na linha de um item da casa e de um bem (celular)
    ctx, pg = await r.page(b, "cel", "light")
    await r.open(pg, "#/c/sala", "#zones .ai-li")
    r.eq(await pg.evaluate(VISIBLE_ONES, row(one)), ["venda-por"], "B: no celular, o Pôr à venda (só o ícone)")
    r.eq(await pg.get_attribute(f'{row(one)} [data-act="venda-por"]', "aria-label"), "Pôr à venda", "com o nome para o leitor de tela")
    await pg.click(f'{row(one)} [data-act="venda-por"]')
    await pg.wait_for_selector("dialog.modal [data-vp]")
    r.eq(txt(await pg.text_content("dialog.modal .dlg-h h2")), "Pôr à venda", "a janela de sempre")
    await pg.fill("#sale-price-value", "123")
    await pg.click("dialog.modal [data-ok]")
    await pg.locator(".toast", has_text="À venda").wait_for(timeout=6000)
    r.eq(item(one)["sale"].get("price"), 123, "à venda, com o preço pedido")
    await pg.wait_for_selector(f'{row(one)} [data-act="venda-vendido"]')
    r.eq(await pg.evaluate(VISIBLE_ONES, row(one)), ["venda-vendido", "venda-por", "venda-tirar"], "à venda, os três embaixo do item, sem o ⋯")
    speakers = await pg.evaluate("""(sel) => { const li = document.querySelector(sel), n = li.querySelector('.irow').getBoundingClientRect();
        return [...li.querySelectorAll('.iacts .ai-b')].filter((b) => b.offsetParent).map((b) => { const r = b.getBoundingClientRect();
          return [Math.round(r.top - n.bottom), Math.round(r.width), b.querySelector('.ai-t').offsetWidth > 0, b.scrollWidth <= b.clientWidth + 1]; }); }""", row(one))
    r.check(len(speakers) == 3 and all(c[0] >= -1 and c[2] and c[3] for c in speakers) and max(c[1] for c in speakers) - min(c[1] for c in speakers) <= 1,
            f"embaixo do item, da mesma largura, com o nome inteiro ({speakers})")
    r.check(await pg.evaluate(OVERFLOW), "o cômodo cabe na largura")
    await r.shot(pg, "B-comodo-384")
    await r.open(pg, "#/bens", ".mscreen.bens .ai-li")
    r.eq(await pg.evaluate(VISIBLE_ONES, row(home)), ["venda-por"], "B: o bem também tem o Pôr à venda")

    # -- C: em Vendas, o Vendido, o Alterar venda e o Tirar da venda embaixo do item (sem o ⋯)
    await r.open(pg, "#/vendas", ".mscreen.vendas .ai-li")
    r.eq([txt(x) for x in await pg.locator(f'{row(one)} .iacts .ai-b.ai-lg .ai-t').all_inner_texts()], ["Vendido", "Alterar venda", "Tirar da venda"], "C: as três ações, com o nome (e o lápis do Editar, como antes)")
    await r.shot(pg, "C-vendas-384")
    await pg.click(f'{row(one)} [data-act="venda-por"]')
    await pg.wait_for_selector("dialog.modal [data-vp] #sale-price-value")
    r.eq(await pg.input_value("#sale-price-value"), "123", "Alterar venda abre a janela de sempre, com o preço pedido")
    await pg.fill("#sale-price-value", "150")
    await pg.click("dialog.modal [data-ok]")
    await pg.locator(".toast", has_text="Venda salva").wait_for(timeout=6000)
    r.eq(item(one)["sale"].get("price"), 150, "o preço novo")
    await pg.click(f'{row(one)} [data-act="venda-tirar"]')
    await pg.locator(".toast", has_text="Fora da venda").wait_for(timeout=6000)
    r.check("sale" not in item(one), "Tirar da venda")
    await pg.locator(".toast button", has_text="Desfazer").click()
    await pg.wait_for_timeout(700)
    r.eq(item(one)["sale"].get("price"), 150, "o Desfazer põe à venda de novo")
    await r.open(pg, "#/vendas", ".mscreen.vendas .ai-li")
    await pg.click(f'{row(one)} [data-act="venda-vendido"]')
    await pg.wait_for_selector("dialog.modal [data-vd]")
    r.eq(await pg.input_value("#sale-form-value"), "150", "o Vendido de sempre, com o preço pedido")
    await pg.click("dialog.modal [data-ok]")
    await pg.locator(".toast", has_text="Vendido").wait_for(timeout=6000)
    r.check(item(one) is None and any(v["id"] == one for v in r.data().get("sold", [])), "vendido: sai dos itens e vai para os Vendidos")
    await ctx.close()

    # -- no computador: os botões com o nome na linha, os valores alinhados
    r.api("PUT", f"api/items/{two}", {"sale": True})
    ctx, pg = await r.page(b, "pc", "light")
    await r.open(pg, "#/c/sala", "#zones .ai-li")
    # Com 1280 px, a lista em duas colunas; na coluna, o Vendido, o Alterar venda e o Tirar da venda redondos, e o lápis
    r.eq(await pg.evaluate(VISIBLE_ONES, row(two)), ["venda-vendido", "venda-por", "venda-tirar", "item-edit"], "C: com 1280 px, numa coluna da lista, os botões da venda e o lápis")
    another = next(i["id"] for i in living_room[2:] if i["room"] == "sala")
    r.eq(txt(await pg.text_content(f'{row(another)} [data-act="venda-por"]')), "Pôr à venda", "B: o Pôr à venda com o nome")
    cols = await pg.evaluate("[...document.querySelectorAll('#zones .zone .ilist > li:not(:only-child)')].map(e => [Math.round(e.getBoundingClientRect().left), Math.round(e.getBoundingClientRect().width)])")
    r.eq(len({x for x, _ in cols}), 2 if len(cols) > 1 else 1, f"duas colunas: as linhas começam em dois lugares ({sorted({x for x, _ in cols})})")
    r.eq(len({w for _, w in cols}), 1, "as duas colunas com a mesma largura")
    # O item sozinho no grupo usa a largura toda (com meia largura, o nome dele ficava com duas palavras)
    r.check(await pg.evaluate("[...document.querySelectorAll('#zones .zone .ilist > li:only-child')].every(e => Math.abs(e.getBoundingClientRect().width - e.parentElement.clientWidth) <= 1)"), "o item sozinho no grupo, na largura toda")
    await r.shot(pg, "B-C-comodo-pc")
    await ctx.close()
    ctx, pg = await r.page(b, "largo", "light")
    await r.open(pg, "#/c/sala", "#zones .ai-li")
    r.eq(await pg.evaluate(VISIBLE_ONES, row(two)), ["venda-vendido", "venda-por", "venda-tirar", "item-edit"], "C: com 1920 px, os três na linha (sem o ⋯) e o lápis")
    r.eq([txt(x) for x in await pg.locator(f"{row(two)} .ai-b.ai-lg").all_text_contents()], ["Vendido", "Alterar venda", "Tirar da venda"], "com os nomes")
    await r.shot(pg, "C-comodo-largo")
    await r.open(pg, "#/consumiveis", ".mscreen.cons .ai-li")
    r.eq(await pg.evaluate(VISIBLE_ONES, row(det)), ["linha-dur", "dur-menos", "dur-mais", "linha-comprei", "item-substituir", "linha-amei", "item-edit"], "A: no computador, o período clicável, o −, o +, o Substituir, o Amei e o lápis")
    r.eq((await pg.evaluate(ROWS, row(det)))[:2], [True, True], "A: no computador, a data na linha do nome e o quanto dura na do código")
    await r.shot(pg, "A-consumiveis-pc")
    await ctx.close()
    await b.close()


main("linha", body)

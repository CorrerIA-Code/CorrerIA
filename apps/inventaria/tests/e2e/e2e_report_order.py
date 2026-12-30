"""Relatório › Ordem dos cartões, a mesma janela dos Gráficos e do Agora: o botão no fim da tela (fora do papel), uma linha por cartão que o
Relatório tem, arrastar (e as setas na alça), a chave que esconde, o Voltar à ordem de sempre no pé da janela, os gráficos seguidos no mesmo
quadro, os três filtros de cima (o Mostrar consumíveis tira o cartão da janela, sem mexer na ordem guardada), o PDF na mesma ordem, todos
escondidos, o espelho do graficos.py e o erro ao gravar. O Agora e os Gráficos não mudam. Casa e nomes inventados."""
import re
import sys
import time
import zlib
from datetime import date, timedelta

from e2e_lib import INV_FAKE, OVERFLOW, main
import support as helpers

sys.path.insert(0, helpers.APP)
from services import charts_inventaria as G  # noqa: E402
import contextlib

IDS = list(G.REL_CARDS)
NAMES = {"kpis": "Resumo", "acaba": "O que acaba e quando", "garantias": "Garantias vencendo", "valiosos": "Valiosos sem foto",
         "deprec": "Valor dos bens daqui a um ano", "valor": "Onde está o valor", "comodos": "Itens por cômodo", "bens": "Bens",
         "cons": "Consumíveis"}
GRAPHS = ("acaba", "garantias", "valiosos", "deprec")
# o Relatório por blocos: um quadro de gráficos (a lista deles) ou um cartão; as tabelas dos cômodos, um só
BLOCKS = """(() => { const out = []; for (const e of document.querySelectorAll('.report > *')) { if (e.matches('.rcab, .marca, .ordem-vazio')) continue;
  if (e.matches('.rep-graf')) { out.push([...e.children].map(c => c.id.slice(3))); continue; }
  const id = e.matches('.rtotal') ? 'kpis' : e.matches('.rep-bens') ? 'bens' : e.matches('.rep-cons-sec') ? 'cons' : e.matches('.rep-room') ? 'comodos' : e.id.slice(3);
  if (out[out.length - 1] !== id) out.push(id); } return out; })()"""
ROWS = "[...document.querySelectorAll('dialog[open] .ord-linha')].map(l => l.dataset.id)"
# o Voltar à ordem de sempre: no pé da janela, na largura toda, de contorno e à vista mesmo com a lista comprida
GO_BACK = """(b => { const r = b.getBoundingClientRect(), l = document.querySelector('dialog[open] .ord-lista').getBoundingClientRect(); return [b.disabled, b.textContent.trim(),
  b.parentElement.className, b.parentElement === document.querySelector('dialog[open] > .dlg').lastElementChild, Math.abs(r.width - l.width) < 1,
  parseFloat(getComputedStyle(b).borderTopWidth) > 0, r.bottom <= innerHeight]; })(document.querySelector('dialog[open] .ord-voltar'))"""


def move(order, src, to):
    """O move_chart do app.js: o cartão solto no lugar do outro."""
    o = list(order)
    j = o.index(to)
    o.remove(src)
    o.insert(j, src)
    return o


def boards(ids):
    """A tela que esta ordem dá: os gráficos seguidos juntos num quadro."""
    out = []
    for i in ids:
        if i not in GRAPHS:
            out.append(i)
        elif out and isinstance(out[-1], list):
            out[-1].append(i)
        else:
            out.append([i])
    return out


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "garantia": True, "depreciacao": True})
    assets = r.api("POST", "api/rooms", {"kind": "bens"})["room"]["id"]
    r.api("POST", "api/items", {"room": assets, "name": "Carro da Ana", "cat": "b-veiculos", "value": 60000})
    cons = r.api("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"]
    pill_el = r.api("POST", "api/items", {"room": cons, "name": "Pilhas da Ana", "cat": "c-limpeza", "dur": 7})["item"]
    r.app.request("POST", f"api/items/{pill_el['id']}/gosto", {"gosto": "amei"})
    r.api("POST", "api/items", {"room": cons, "name": "Sabão do Beto", "cat": "c-limpeza", "dur": 60})
    tv = next(i for i in r.data()["items"] if i["id"] == "sal-001")
    r.api("PUT", "api/items/sal-001", {"warranty": (date.today() + timedelta(days=40)).isoformat(), "_base": tv["updatedAt"]})

    def server():
        s = r.data()["settings"]
        return s["relatorio_ordem"], s["relatorio_ocultos"]

    def wait_server(wants, label):
        end = time.time() + 5
        while server() != wants and time.time() < end:
            time.sleep(0.1)
        r.eq(server(), wants, label)

    async def dialog(pg):
        await pg.click(".ordem-fim[data-act='rel-ordem']")
        await pg.wait_for_selector("dialog[open] .ord-lista li")
        await pg.wait_for_timeout(300)

    b = await r.browser(p)
    ctx, pg = await r.page(b, "cel", "light")
    await pg.set_viewport_size({"width": 390, "height": 844})
    await r.open(pg, "#/relatorio", ".report")
    blocks = await pg.evaluate(BLOCKS)
    CARDS = [x for x in IDS if x in str(blocks)]
    r.check({"kpis", "acaba", "garantias", "valor", "comodos", "bens"} <= set(CARDS), f"a casa com seis cartões ou mais ({blocks})")
    r.eq(blocks, boards(CARDS), "de início, a ordem de sempre, com os gráficos seguidos num quadro só")
    r.eq(await pg.evaluate("""(b => [b.tagName, b.textContent.trim(), b.querySelector('use').getAttribute('href'), b.classList.contains('no-print'), !b.closest('.report'),
      !b.nextElementSibling, getComputedStyle(b).minHeight])(document.querySelector(".ordem-fim[data-act='rel-ordem']"))"""),
         ["BUTTON", "Ordem dos cartões", "#i-sliders-horizontal", True, True, True, "50px"], "o botão no fim da tela, fora do papel, e que não sai na impressão")

    # a janela
    await dialog(pg)
    r.eq((await pg.text_content("dialog[open] .ord-nota")).strip(), "A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa.", "a frase da janela")
    r.eq(await pg.evaluate(ROWS), CARDS, "uma linha por cartão que o Relatório tem, na ordem dele")
    r.eq(await pg.locator("dialog[open] .ord-nome").all_inner_texts(), [NAMES[c] for c in CARDS], "os nomes")
    r.eq(await pg.evaluate(GO_BACK), [True, "Voltar à ordem de sempre", "dlg-f", True, True, True, True], "o Voltar à ordem de sempre no pé, na largura toda; na ordem de sempre, desativado")
    r.check(await pg.evaluate(OVERFLOW), "nada passa da largura")
    await r.shot(pg, "390")

    # arrastar: os Itens por cômodo no lugar do Resumo; a tela atrás muda junto
    await r.drag(pg, 'dialog[open] .ord-linha[data-id="comodos"] .grip', 'dialog[open] .ord-linha[data-id="kpis"]')
    order = move(IDS, "comodos", "kpis")
    seen_items = [x for x in order if x in CARDS]
    r.eq(await pg.evaluate(ROWS), seen_items, "arrastar e soltar: a linha vai para o lugar da outra")
    r.eq(await pg.evaluate(BLOCKS), boards(seen_items), "o Relatório atrás já na ordem nova")
    wait_server((order, []), "a ordem inteira no servidor; os cartões que a tela não tem ficam no lugar deles")
    r.eq((await pg.evaluate(GO_BACK))[0], False, "fora da ordem de sempre, o Voltar vale")
    # a seta para baixo na alça: o Onde está o valor desce uma linha
    await pg.focus('dialog[open] .ord-linha[data-id="valor"] .grip')
    await pg.keyboard.press("ArrowDown")
    await pg.wait_for_timeout(200)
    order = move(order, "valor", "bens")
    seen_items = [x for x in order if x in CARDS]
    r.eq(await pg.evaluate(ROWS), seen_items, "a seta para baixo na alça desce o cartão uma linha")
    r.eq(await pg.evaluate("document.activeElement.closest('.ord-linha').dataset.id"), "valor", "o foco continua na alça do cartão que andou")
    wait_server((order, []), "a ordem do teclado no servidor")

    # esconder: sai do Relatório e do PDF, e fica apagado na janela
    await pg.click('dialog[open] input[data-mostrar="valor"]')
    await pg.wait_for_timeout(200)
    r.eq(await pg.locator("#rg-valor").count(), 0, "o Onde está o valor saiu do Relatório")
    r.eq(await pg.evaluate(ROWS), seen_items, "e continua na janela, no lugar dele")
    r.eq(await pg.evaluate("(l => [l.classList.contains('off'), l.querySelector('input').checked])(document.querySelector('dialog[open] .ord-linha[data-id=\"valor\"]'))"), [True, False], "desligado")
    wait_server((order, ["valor"]), "o escondido no servidor")
    await pg.keyboard.press("Escape")
    await pg.wait_for_selector("dialog[open]", state="detached")
    href = await pg.get_attribute(".rep-pdf", "href")
    raw = r.app.request("GET", href)[2]
    raw = raw if isinstance(raw, bytes) else str(raw).encode("latin-1")
    text = ""
    for m in re.finditer(rb"stream\n(.*?)\nendstream", raw, re.S):
        with contextlib.suppress(zlib.error):
            text += zlib.decompress(m.group(1)).decode("latin-1")
    r.check(0 < text.find("(SAL-001) Tj") < text.find("(Patrim\xf4nio) Tj" if "(Patrim\xf4nio) Tj" in text else "(Na casa) Tj"), "o PDF na mesma ordem: os itens antes dos números")
    r.check("(Onde est\xe1 o valor) Tj" not in text, "e sem o escondido")

    # abrir de novo (como em outro aparelho): a mesma ordem; o Agora e os Gráficos como estavam
    await r.open(pg, "#/relatorio", ".report")
    r.eq(await pg.evaluate(BLOCKS), boards([x for x in seen_items if x != "valor"]), "ao abrir de novo, o Relatório na ordem guardada")
    s = r.data()["settings"]
    r.eq((s["graficos_ordem"], s["graficos_ocultos"], s["agora_ordem"], s["agora_ocultos"]), ([], [], [], []), "o Agora e os Gráficos não mudam")

    # os filtros de cima (no celular, dentro do Filtros): sem os consumíveis, o cartão sai da janela, e a ordem guardada é a mesma
    if not await pg.is_visible(".rep-fil"):
        await pg.click("#rep-filtros-h")
    if "cons" not in CARDS:
        await pg.check('[data-input="rep-cons"]')
        await pg.wait_for_timeout(200)
        await dialog(pg)
        r.eq(await pg.evaluate(ROWS), [x for x in order if x in CARDS or x == "cons"], "com o Mostrar consumíveis, o cartão deles entra na janela")
        await pg.keyboard.press("Escape")
        await pg.wait_for_selector("dialog[open]", state="detached")
    await pg.uncheck('[data-input="rep-items"]')
    await pg.wait_for_timeout(200)
    await dialog(pg)
    rows = await pg.evaluate(ROWS)
    r.check("comodos" not in rows and "kpis" in rows, f"sem o Mostrar itens, os Itens por cômodo saem da janela ({rows})")
    r.eq(server(), (order, ["valor"]), "e a ordem guardada não muda")
    # mexer com um cartão fora da tela: ele fica no lugar dele
    await pg.click("dialog[open] .ord-voltar")
    await pg.wait_for_timeout(200)
    wait_server(([], ["valor"]), "o Voltar à ordem de sempre: a ordem de sempre, e o escondido continua escondido")
    r.eq((await pg.evaluate(GO_BACK))[0], True, "de novo desativado")
    await pg.click('dialog[open] input[data-mostrar="valor"]')
    wait_server(([], []), "ligado de novo")
    await pg.keyboard.press("Escape")
    await pg.wait_for_selector("dialog[open]", state="detached")
    await pg.check('[data-input="rep-items"]')
    await ctx.close()

    # no computador: os gráficos seguidos lado a lado; um cartão entre eles separa em dois quadros
    ctx, pg = await r.page(b, "pc", "dark")
    await r.open(pg, "#/relatorio", ".report")
    graphs = [x for x in CARDS if x in GRAPHS]
    r.eq(await pg.evaluate("[...document.querySelectorAll('.rep-graf')].map(g => new Set([...g.children].map(c => Math.round(c.getBoundingClientRect().left))).size)"), [2], "[1280] os gráficos em duas colunas")
    await dialog(pg)
    await r.drag(pg, 'dialog[open] .ord-linha[data-id="valor"] .grip', f'dialog[open] .ord-linha[data-id="{graphs[1]}"]')
    order = move(IDS, "valor", graphs[1])
    wait_server((order, []), "[1280] a ordem no servidor")
    r.eq(await pg.evaluate(BLOCKS), boards([x for x in order if x in CARDS or x in await pg.evaluate(ROWS)]), "[1280] o Onde está o valor entre dois quadros de gráficos")
    r.eq(await pg.locator(".rep-graf").count(), 2, "[1280] dois quadros")
    r.eq((await pg.evaluate(GO_BACK))[:5], [False, "Voltar à ordem de sempre", "dlg-f", True, True], "[1280] o Voltar no pé")
    r.check(await pg.evaluate(OVERFLOW), "[1280] nada passa da largura")
    await r.shot(pg, "1280")
    await ctx.close()

    # no celular mais estreito, com a lista maior que a janela: a alça levada até os botões de baixo rola a lista
    r.api("PUT", "api/settings", {"relatorio_ordem": []})
    ctx, pg = await r.page(b, "estreito", "light")
    await pg.set_viewport_size({"width": 320, "height": 480})
    await r.open(pg, "#/relatorio", ".report")
    await dialog(pg)
    scrolls = "(e => Math.round(e.scrollHeight - e.clientHeight - e.scrollTop))(document.querySelector('dialog[open] .dlg-b'))"
    r.check(await pg.evaluate(scrolls) > 40, "[320] a lista não cabe inteira")
    r.eq(await pg.evaluate(GO_BACK), [True, "Voltar à ordem de sempre", "dlg-f", True, True, True, True], "[320] e o Voltar à ordem de sempre está à vista")
    # pegar a linha que já está na borda (a última à vista) não rola nada
    last = """() => { const fim = document.querySelector('dialog[open] .dlg-b').getBoundingClientRect().bottom;
      const g = [...document.querySelectorAll('dialog[open] .ord-linha .grip')].map((e) => e.getBoundingClientRect()).filter((q) => q.bottom < fim).pop(); return [g.left + g.width / 2, g.top + g.height / 2, fim - g.top - g.height / 2]; }"""
    for alt in (480, 500, 520):  # a altura em que a última fica a menos de 70 px do fim
        await pg.set_viewport_size({"width": 320, "height": alt})
        x, y, missing = await pg.evaluate(last)
        if missing < 70:
            break
    await pg.mouse.move(x, y)
    await pg.mouse.down()
    await pg.wait_for_timeout(400)
    r.eq([missing < 70, await pg.evaluate("document.querySelector('dialog[open] .dlg-b').scrollTop")], [True, 0], f"[320] pegar a linha da borda não rola a lista ({missing:.0f} px)")
    await pg.mouse.up()
    await pg.set_viewport_size({"width": 320, "height": 480})
    foot = await pg.locator("dialog[open] .dlg-f").bounding_box()
    top_edge = "document.querySelector('dialog[open] .dlg-b').scrollHeight"
    top0 = await pg.evaluate(top_edge)
    handle = await pg.locator('dialog[open] .ord-linha[data-id="kpis"] .grip').bounding_box()
    x = handle["x"] + handle["width"] / 2
    await pg.mouse.move(x, handle["y"] + handle["height"] / 2)
    await pg.mouse.down()
    await pg.mouse.move(x, foot["y"] - 6, steps=8)
    await pg.wait_for_function(f"() => {scrolls} <= 1", timeout=8000)
    await pg.wait_for_timeout(500)
    r.eq([await pg.evaluate(top_edge), await pg.evaluate("(() => { const b = document.querySelector('dialog[open] .dlg-b').getBoundingClientRect(); return [...document.querySelectorAll('dialog[open] .ord-linha')].filter((l) => l.getBoundingClientRect().bottom > b.top).length >= 3; })()")],
         [top0, True], "[320] com o dedo parado na borda, a rolagem para no fim e a lista continua à vista")
    gaps = await pg.evaluate("""() => { const q = [...document.querySelectorAll('dialog[open] .ord-linha')].map((l) => l.getBoundingClientRect()).sort((a, z) => a.top - z.top); return q.slice(1).map((x, i) => Math.round(x.top - q[i].bottom)); }""")
    r.check(all(abs(v) <= 1 for v in gaps), f"[320] os outros abrem o espaço da linha levada, sem um por cima do outro ({gaps})")
    await pg.mouse.up()
    rows = await pg.evaluate(ROWS)
    r.check(rows[0] != "kpis" and rows.index("kpis") >= len(rows) - 2, f"[320] o Resumo foi para o fim, rolando a lista ({rows})")
    r.check(await pg.evaluate(OVERFLOW), "[320] nada passa da largura")
    await ctx.close()

    # No celular de 390 px, com a lista maior que a janela, a última linha vai ao alto num gesto só
    r.api("PUT", "api/settings", {"relatorio_ordem": []})
    ctx, pg = await r.page(b, "cel", "light")
    await pg.set_viewport_size({"width": 390, "height": 520})
    await r.open(pg, "#/relatorio", ".report")
    await dialog(pg)
    r.check(await pg.evaluate(scrolls) > 40, "[390] a lista não cabe inteira")
    before = await pg.evaluate(ROWS)
    await pg.evaluate("(e => { e.scrollTop = e.scrollHeight; })(document.querySelector('dialog[open] .dlg-b'))")
    await pg.wait_for_timeout(200)
    handle = await pg.locator(f'dialog[open] .ord-linha[data-id="{before[-1]}"] .grip').bounding_box()
    body = await pg.locator("dialog[open] .dlg-b").bounding_box()
    x = handle["x"] + handle["width"] / 2
    await pg.mouse.move(x, handle["y"] + handle["height"] / 2)
    await pg.mouse.down()
    await pg.mouse.move(x, body["y"] + 8, steps=8)
    await pg.wait_for_function("() => document.querySelector('dialog[open] .dlg-b').scrollTop <= 0", timeout=8000)
    await pg.wait_for_timeout(400)
    await pg.mouse.up()
    await pg.wait_for_timeout(200)
    r.eq(await pg.evaluate(ROWS), [before[-1], *before[:-1]], "[390] a última foi para o alto num gesto só, e as outras desceram uma")
    r.check(server()[0][0] == before[-1], "[390] e o servidor guarda")
    await ctx.close()

    # todos escondidos: a frase e o botão para mostrar algum
    r.api("PUT", "api/settings", {"relatorio_ordem": [], "relatorio_ocultos": IDS})
    ctx, pg = await r.page(b, "cel", "light")
    await r.open(pg, "#/relatorio", ".report")
    r.eq(await pg.evaluate(BLOCKS), [], "todos escondidos: nenhum cartão")
    r.eq((await pg.text_content(".report .ordem-vazio")).strip(), "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.", "a frase diz o que fazer")
    r.eq(await pg.locator(".ordem-fim[data-act='rel-ordem']").count(), 1, "e o botão continua no fim")
    # Sem nenhum cartão, o Baixar PDF fica desligado (baixava uma folha vazia); mostrar um liga de novo
    pdf = "(b => [b.tagName, b.disabled === true, b.textContent.trim()])(document.querySelector('.rep-pdf'))"
    r.eq(await pg.evaluate(pdf), ["BUTTON", True, "Baixar PDF"], "o Baixar PDF desligado")
    await dialog(pg)
    await pg.click('dialog[open] input[data-mostrar="kpis"]')
    await pg.wait_for_selector("a.rep-pdf[href]")
    r.eq((await pg.evaluate(pdf))[:2], ["A", False], "com um à vista, o Baixar PDF volta")
    await ctx.close()
    r.api("PUT", "api/settings", {"relatorio_ocultos": []})

    # o espelho do graficos.py e o erro ao gravar (a API trocada por dentro)
    ctx, pg = await r.page(b, "cel", "dark", without_csp=True)
    await r.on_the_inside(pg, "#/relatorio", ".report")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")
    r.eq(await pg.evaluate("window.INV_T.REL_IDS"), IDS, "os mesmos cartões do relatorio.py, na mesma ordem")
    for aj in ({}, {"relatorio_ordem": ["valor", "x", "valor", "kpis"], "relatorio_ocultos": ["acaba", "y"], "graficos_ocultos": ["kpis"]}, {"relatorio_ordem": IDS[::-1]}):
        r.eq(await pg.evaluate("a => window.INV_T.chartsToShow(a, window.INV_T.REL_IDS, 'relatorio')", aj), G.charts_to_show(aj, IDS, "relatorio"), f"a mesma conta dos dois lados ({aj})")
    await pg.evaluate("window.F('PUT', '^api/settings', { __erro: 'Não consegui gravar a ordem. Tente de novo.' })")
    await dialog(pg)
    await pg.click('dialog[open] input[data-mostrar="valor"]')
    await pg.wait_for_function("document.querySelector('dialog[open] input[data-mostrar=\"valor\"]').checked")
    r.eq(await pg.evaluate("window.ultimo()"), "Não consegui gravar a ordem. Tente de novo.", "o erro ao gravar aparece")
    r.check(await pg.locator("#rg-valor").count() == 1 and server() == ([], []), "e tudo volta como estava")
    await ctx.close()
    await b.close()


if __name__ == "__main__":
    main("e2e_report_order", body)

"""Gráficos › Ordem dos cartões, a do ResolvIA 2.165.3 e do GerencIA: o botão no fim da tela Gráficos (nada em Configurações), a janela com o ícone,
o nome, a alça e a chave Mostrar de cada cartão, arrastar (o mouse, como o dedo; e as setas na alça) e abrir de novo com a mesma ordem, desligar
um cartão (sai dos Gráficos e fica apagado na janela), o Voltar à ordem de sempre (desativado na ordem de sempre; volta só a ordem), os cartões em
mosaico entre os da largura toda, todos escondidos, o erro ao gravar e o espelho do graficos.py. Prints da janela em 390 e 1280 px (com
E2E_PRINTS, também nessa pasta). Casa e nomes inventados (Ana, Beto)."""
import os
import shutil
import sys
import time
from datetime import date, timedelta

from e2e_lib import INV_FAKE, OVERFLOW, main
import support as helpers

sys.path.insert(0, helpers.APP)
from services import charts_inventaria as G  # noqa: E402
from shared.card_order import charts_order  # noqa: E402

IDS = list(G.CARD_GRAPHS)
NAMES = {"kpis": "Resumo", "acaba": "O que acaba e quando", "garantias": "Garantias vencendo", "valiosos": "Valiosos sem foto",
         "deprec": "Valor dos bens daqui a um ano", "time": "Patrimônio mês a mês", "valor": "Onde está o valor"}
SCREEN = "[...document.querySelectorAll('.mscreen.charts section.panel')].map(s => s.id.slice(2))"
ROWS = "[...document.querySelectorAll('dialog[open] .ord-linha')].map(l => l.dataset.id)"
# a tela por blocos: um mosaico (a lista dos cartões dele) ou um cartão na largura toda
BLOCKS = """[...document.querySelectorAll('.mscreen.charts > *')].map(e => e.classList.contains('chart-pair') ? [...e.children].map(c => c.id.slice(2))
  : e.matches('section.panel') ? e.id.slice(2) : e.className)"""
GO_BACK = """(b => [b.disabled, b.textContent.trim(), b.querySelector('use').getAttribute('href'), getComputedStyle(b).opacity, b.classList.contains('btn'),
  b === b.parentElement.lastElementChild, Math.abs(b.getBoundingClientRect().width - document.querySelector('dialog[open] .ord-lista').getBoundingClientRect().width) < 1,
  parseFloat(getComputedStyle(b).borderTopWidth) > 0])(document.querySelector('dialog[open] .ord-voltar'))"""


def move(order, src, to):
    """O move_chart do app.js: o cartão solto no lugar do outro."""
    o = list(order)
    j = o.index(to)
    o.remove(src)
    o.insert(j, src)
    return o


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "garantia": True})
    cons = r.api("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"]
    pill_el = r.api("POST", "api/items", {"room": cons, "name": "Pilhas da Ana", "cat": "c-limpeza", "dur": 7})["item"]
    r.app.request("POST", f"api/items/{pill_el['id']}/gosto", {"gosto": "amei"})
    r.api("POST", "api/items", {"room": cons, "name": "Sabão do Beto", "cat": "c-limpeza", "dur": 60})
    tv = next(i for i in r.data()["items"] if i["id"] == "sal-001")
    r.api("PUT", "api/items/sal-001", {"warranty": (date.today() + timedelta(days=40)).isoformat(), "_base": tv["updatedAt"]})
    prints = os.environ.get("E2E_PRINTS")

    def server():
        s = r.data()["settings"]
        return s["graficos_ordem"], s["graficos_ocultos"]

    def wait_server(wants, label):
        end = time.time() + 5
        while server() != wants and time.time() < end:
            time.sleep(0.1)
        r.eq(server(), wants, label)

    async def dialog(pg):
        await pg.click(".mscreen.charts > .ordem-fim")
        await pg.wait_for_selector("dialog[open] .ord-lista li")
        await pg.wait_for_timeout(300)

    async def photo(pg, name):
        await r.shot(pg, name)
        if prints:
            os.makedirs(prints, exist_ok=True)
            shutil.copyfile(r.shot_path(name), os.path.join(prints, f"inventaria-{name}.png"))

    b = await r.browser(p)
    ctx, pg = await r.page(b, "cel", "dark")
    await pg.set_viewport_size({"width": 390, "height": 844})
    await r.open(pg, "#/graficos", ".mscreen.charts")
    screen = await pg.evaluate(SCREEN)
    CARDS = [x for x in IDS if x in screen]
    r.eq(screen, CARDS, "de início, a ordem de sempre")
    r.check({"kpis", "acaba", "garantias", "valiosos", "valor"} <= set(screen), f"a casa com cinco cartões ou mais ({screen})")
    r.eq(await pg.evaluate(BLOCKS), ["dobrar-linha", "kpis", ["acaba", "garantias", "valiosos"], *[x for x in CARDS if x not in ("kpis", "acaba", "garantias", "valiosos")], "ordem-fim"],
         "na ordem de sempre, a tela de antes: o Resumo, os três em mosaico, os outros na largura toda e, no fim, o botão")
    r.eq(await pg.evaluate("""(b => [b.tagName, b.textContent.trim(), b.querySelector('use').getAttribute('href'), b === b.parentElement.lastElementChild,
      getComputedStyle(b).minHeight])(document.querySelector('.mscreen.charts .ordem-fim'))"""),
         ["BUTTON", "Ordem dos cartões", "#i-sliders-horizontal", True, "50px"], "o botão Ordem dos cartões no fim da própria tela, com o ícone")
    for h in ("#/config", "#/config/dados", "#/config/aparencia", "#/config/opcoes"):  # O Agora tem a dele
        await r.open(pg, h, ".tag, .more-tabs")
        r.check("Ordem dos cartões" not in await pg.evaluate("document.querySelector('#view').innerText"), f"nada da Ordem dos cartões em {h}")

    # a janela
    await r.open(pg, "#/graficos", ".mscreen.charts")
    await dialog(pg)
    button_icon = await pg.evaluate("document.querySelector('.mscreen.charts > .ordem-fim use').getAttribute('href')")
    r.eq(await pg.evaluate("(h => [h.textContent.trim(), h.querySelector('.dlg-ic use').getAttribute('href')])(document.querySelector('dialog[open] .dlg-h h2'))"),
         ["Ordem dos cartões", button_icon], "o título com o ícone do botão")
    r.eq((await pg.text_content("dialog[open] .ord-nota")).strip(), "A ordem dos Gráficos e quais cartões aparecem, para todos da casa.", "a frase do ResolvIA")
    r.eq(await pg.evaluate(ROWS), CARDS, "uma linha por cartão da tela, na ordem dela")
    rows = await pg.evaluate("""[...document.querySelectorAll('dialog[open] .ord-linha')].map(l => {
      const g = l.querySelector('.grip'), s = l.querySelector('input[data-mostrar]');
      return [l.querySelector('.ord-nome').textContent, !!l.querySelector('.sec-ic svg'), g.getAttribute('tabindex'), g.getAttribute('aria-label'), g.title,
        g.querySelector('use').getAttribute('href'), s.getAttribute('role'), s.getAttribute('aria-label'), s.checked, l.classList.contains('off')]; })""")
    for c, l in zip(CARDS, rows):
        n = NAMES[c]
        r.eq(l, [n, True, "-1", f"Arrastar {n}", "Arrastar para mudar a ordem", "#i-grip", "switch", f"Mostrar {n}", True, False], f"a linha de {n}")
    r.eq(await pg.evaluate(GO_BACK), [True, "Voltar à ordem de sempre", "#i-rotate-ccw", "0.5", True, True, True, True],
         "Voltar à ordem de sempre: no fim, de contorno, na largura toda; na ordem de sempre, desativado e apagado")
    r.check(await pg.evaluate(OVERFLOW), "nada passa da largura")
    await photo(pg, "ordem-390")

    # arrastar para cima: o Onde está o valor no lugar do O que acaba e quando
    await r.drag(pg, 'dialog[open] .ord-linha[data-id="valor"] .grip', 'dialog[open] .ord-linha[data-id="acaba"]')
    order = move(IDS, "valor", "acaba")
    seen_items = [x for x in order if x in CARDS]
    r.eq(await pg.evaluate(ROWS), seen_items, "arrastar e soltar: a linha vai para o lugar da outra")
    r.eq(await pg.evaluate(SCREEN), seen_items, "a tela atrás já na ordem nova")
    wait_server((order, []), "a ordem inteira no servidor; os cartões que a tela não tem ficam no lugar deles")
    r.eq((await pg.evaluate(GO_BACK))[0], False, "fora da ordem de sempre, o Voltar à ordem de sempre vale")
    # as setas na alça: o Resumo desce uma linha, e o foco fica na alça dele
    await pg.focus('dialog[open] .ord-linha[data-id="kpis"] .grip')
    await pg.keyboard.press("ArrowDown")
    await pg.wait_for_timeout(200)
    order = move(order, "kpis", "valor")
    seen_items = [x for x in order if x in CARDS]
    r.eq(await pg.evaluate(ROWS), seen_items, "a seta para baixo na alça desce o cartão uma linha")
    r.eq(await pg.evaluate("document.activeElement.closest('.ord-linha').dataset.id"), "kpis", "o foco continua na alça do cartão que andou")
    wait_server((order, []), "a ordem do teclado no servidor")
    await pg.keyboard.press("Escape")
    await pg.wait_for_selector("dialog[open]", state="detached")
    # abrir de novo (como em outro aparelho): a mesma ordem
    await r.open(pg, "#/graficos", ".mscreen.charts")
    r.eq(await pg.evaluate(SCREEN), seen_items, "ao abrir de novo, a tela na ordem guardada")
    r.eq(await pg.evaluate(BLOCKS), ["dobrar-linha", "valor", "kpis", ["acaba", "garantias", "valiosos"], *[x for x in seen_items if x not in ("valor", "kpis", "acaba", "garantias", "valiosos")], "ordem-fim"],
         "os da largura toda no lugar deles, os três ainda em mosaico")
    await dialog(pg)
    r.eq(await pg.evaluate(ROWS), seen_items, "e a janela também")

    # desligar um cartão: sai dos Gráficos e fica apagado na janela
    await pg.click('dialog[open] input[data-mostrar="valiosos"]')
    await pg.wait_for_timeout(200)
    r.eq(await pg.locator("#g-valiosos").count(), 0, "o Valiosos sem foto saiu dos Gráficos")
    r.eq(await pg.evaluate(ROWS), seen_items, "e continua na janela, no lugar dele")
    sub = 'dialog[open] .ord-linha[data-id="valiosos"]'
    r.eq(await pg.evaluate(f"(l => [l.classList.contains('off'), l.querySelector('input').checked])(document.querySelector('{sub}'))"), [True, False], "a linha desligada")
    color = "(s => getComputedStyle(document.querySelector(s)).color)"
    deleted = await pg.evaluate("""(() => { const e = document.createElement('b'); e.style.color = 'var(--muted)'; document.querySelector('dialog[open]').append(e);
      const c = getComputedStyle(e).color; e.remove(); return c; })()""")
    r.eq(await pg.evaluate(f"{color}('{sub} .ord-nome')"), deleted, "o nome apagado")
    r.check(await pg.evaluate(f"{color}('{sub} .ord-nome')") != await pg.evaluate(f"{color}('dialog[open] .ord-linha[data-id=\"acaba\"] .ord-nome')"), "diferente dos ligados")
    wait_server((order, ["valiosos"]), "o escondido no servidor")
    r.eq((await pg.evaluate(GO_BACK))[0], False, "esconder não mexe no Voltar à ordem de sempre")
    await photo(pg, "ordem-390-desligado")
    # o Voltar à ordem de sempre volta só a ordem: o escondido continua escondido
    await pg.click("dialog[open] .ord-voltar")
    await pg.wait_for_timeout(200)
    r.eq(await pg.evaluate(ROWS), CARDS, "Voltar à ordem de sempre: a janela na ordem de sempre")
    r.eq(await pg.evaluate(SCREEN), [x for x in CARDS if x != "valiosos"], "a tela também, ainda sem o escondido")
    r.eq(await pg.evaluate(f"document.querySelector('{sub} input').checked"), False, "o escondido continua desligado")
    wait_server(([], ["valiosos"]), "no servidor, a ordem vazia (a de sempre) e o escondido")
    r.eq((await pg.evaluate(GO_BACK))[0], True, "de novo desativado")
    r.eq(await pg.locator("dialog[open] .ord-lista").count(), 1, "a janela continua aberta")
    await pg.click(f"{sub} input")
    wait_server(([], []), "ligado de novo")
    r.eq(await pg.evaluate(SCREEN), CARDS, "e o cartão volta para o lugar dele")
    await ctx.close()

    # no computador: a janela no meio; um da largura toda entre os do mosaico os separa em dois
    ctx, pg = await r.page(b, "pc", "light")
    await r.open(pg, "#/graficos", ".mscreen.charts")
    await dialog(pg)
    await r.drag(pg, 'dialog[open] .ord-linha[data-id="valor"] .grip', 'dialog[open] .ord-linha[data-id="garantias"]')
    order = move(IDS, "valor", "garantias")
    seen_items = [x for x in order if x in CARDS]
    r.eq(await pg.evaluate(ROWS), seen_items, "[1280] arrastar com o mouse")
    wait_server((order, []), "[1280] a ordem no servidor")
    await r.open(pg, "#/graficos", ".mscreen.charts")
    blocks = await pg.evaluate(BLOCKS)
    r.eq(blocks[:5], ["dobrar-linha", "kpis", ["acaba"], "valor", ["garantias", "valiosos"]], "[1280] o Onde está o valor entre dois mosaicos")
    await pg.wait_for_timeout(300)
    r.eq(await pg.evaluate("[...document.querySelectorAll('.mscreen.charts .chart-pair')].map(m => m.classList.contains('mos-on'))"), [True, True], "[1280] os dois em mosaico")
    r.check(await pg.evaluate(OVERFLOW), "[1280] nada passa da largura")
    await dialog(pg)
    r.eq(await pg.evaluate("(d => { const r = d.getBoundingClientRect(); return Math.abs((r.left + r.right) / 2 - innerWidth / 2) < 2 && r.width <= 461; })(document.querySelector('dialog[open]'))"),
         True, "[1280] a janela estreita, no meio")
    await photo(pg, "ordem-1280")
    await ctx.close()

    # todos escondidos: a frase e o botão para mostrar algum
    r.api("PUT", "api/settings", {"graficos_ordem": [], "graficos_ocultos": IDS})
    ctx, pg = await r.page(b, "cel", "light")
    await r.open(pg, "#/graficos", ".mscreen.charts")
    r.eq(await pg.evaluate(SCREEN), [], "todos escondidos: nenhum cartão")
    r.eq((await pg.text_content(".mscreen.charts .ordem-vazio")).strip(), "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.", "a frase diz o que fazer")
    r.eq(await pg.locator(".mscreen.charts > .ordem-fim").count(), 1, "e o botão continua no fim")
    await ctx.close()
    r.api("PUT", "api/settings", {"graficos_ocultos": []})

    # o espelho do graficos.py e o erro ao gravar (a API trocada por dentro)
    ctx, pg = await r.page(b, "cel", "dark", without_csp=True)
    await r.on_the_inside(pg, "#/graficos", ".mscreen.charts")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")
    r.eq(await pg.evaluate("window.INV_T.GRAPH_IDS"), IDS, "os mesmos cartões do graficos.py, na mesma ordem")
    cases = [{}, {"graficos_ordem": ["valor", "x", "valor", "kpis"], "graficos_ocultos": ["acaba", "y"]},
             {"graficos_ordem": "valor", "graficos_ocultos": None}, {"graficos_ordem": IDS[::-1]}]
    for aj in cases:
        r.eq(await pg.evaluate("a => window.INV_T.chartsToShow(a)", aj), G.charts_to_show(aj), f"graficosAMostrar = graficos_a_mostrar ({aj})")
        r.eq(await pg.evaluate("a => window.INV_T.chartsSortOrder(a.graficos_ordem)", aj), charts_order(aj.get("graficos_ordem"), G.CARD_GRAPHS), f"ordemGraficos = ordem_graficos ({aj})")
    all_items = IDS + ["novo"]
    r.eq(await pg.evaluate("a => window.INV_T.chartsToShow(a[0], a[1])", [cases[1], all_items]), G.charts_to_show(cases[1], all_items), "um cartão novo no fim, nos dois")
    r.eq(await pg.evaluate("window.INV_T.moveChart(['a', 'b', 'c'], 'a', 'x')"), ["a", "b", "c"], "soltar num que não está: nada muda")
    await pg.evaluate("window.F('PUT', '^api/settings', { __erro: 'Não consegui gravar a ordem. Tente de novo.' })")
    await dialog(pg)
    await pg.click('dialog[open] input[data-mostrar="acaba"]')
    await pg.wait_for_function("document.querySelector('dialog[open] input[data-mostrar=\"acaba\"]').checked")
    r.eq(await pg.evaluate("window.ultimo()"), "Não consegui gravar a ordem. Tente de novo.", "o erro ao gravar aparece")
    r.check(await pg.locator("#g-acaba").count() == 1 and server() == ([], []), "e tudo volta como estava")
    await ctx.close()
    await b.close()


if __name__ == "__main__":
    main("e2e_card_order", body)

# O teclado no computador (o page/keyboard-keys.js, igual em todos os apps; PADROES.md, «Teclado no computador» e «O contorno
# do foco só com o teclado»), na página sozinha (o modo exemplo do ec_example, sem servidor nem porta) a 1280 px, sem
# toque: o data-focus, o F2 e o F4, as setas nas escolhas em botões, o Tab preso na janela, o Esc, a dica «Salvar (F4)» e
# a busca com a lista de resultados (data-results).
import asyncio

from playwright.async_api import async_playwright

from base_e2e import open_have, open_more, check, waits, close_dialog, new_entry, summary
from ec_example import open_

FOCUS = "() => { const a = document.activeElement; return a ? (a.id || (a.textContent || '').trim()) : null; }"
TOAST = "() => { const t = document.getElementById('toast'); return t.hidden ? '' : t.textContent; }"
# a janela aberta, depois da animação: a largura, o meio (a diferença do meio da tela), se cabe e se é a do Falar
MEASURE_JS = """() => { const j = document.querySelector('#window .window'), r = j.getBoundingClientRect(), W = document.documentElement.clientWidth;
  return { w: Math.round(r.width), meio: Math.round((r.left + r.right) / 2 - W / 2), falar: j.classList.contains('speak'),
           dentro: r.left >= -0.5 && r.right <= W + 0.5 && r.top >= -0.5 && r.bottom <= innerHeight + 0.5 }; }"""
# a janela parada: só contam as animações do tempo (a linha do pé anda com a rolagem, e essa nunca acaba)
STOP_POINT = """() => { const j = document.querySelector('#window .window'); return !document.getElementById('window').hidden
  && !j.getAnimations({subtree: true}).some((a) => a.playState === 'running' && a.timeline === document.timeline && a.effect.getTiming().iterations !== Infinity); }"""


async def main():
    async with async_playwright() as p:
        b, pg = await open_(p, width=1280, height=900, tap=False)
        focus = lambda: pg.evaluate(FOCUS)  # noqa: E731

        # ----- o contorno do foco: o teclado marca «teclado», o mouse «ponteiro» -----
        await pg.keyboard.press("Tab")
        check(await pg.evaluate("document.documentElement.dataset.focus") == "teclado", "o Tab marca o data-focus «teclado»")
        await pg.click('#sidebar [data-lado="lista"]')
        check(await pg.evaluate("document.documentElement.dataset.focus") == "ponteiro", "o clique marca «ponteiro»")
        # (no Agora: nas Ofertas, com a IA, o Adicionar é o Encarte ou print de preços,)

        # ----- o F2: a janela Novo item, com o foco no campo do produto novo -----
        await pg.keyboard.press("F2")
        await waits(pg, "() => document.activeElement && document.activeElement.id === 'new-item'")
        check(await pg.text_content("#window-heading-txt") == "Novo item", "o F2 abre o Novo item com o foco no produto novo")
        await close_dialog(pg)

        # ----- as setas numa escolha em botões (as Paradas do Roteiro) -----
        await pg.click('#sidebar [data-lado="roteiro"]')
        await pg.focus("#route-stops button >> nth=0")
        await pg.keyboard.press("ArrowRight")
        check(await focus() == "2", "a seta para o lado vai à opção do lado")
        await pg.keyboard.press("End")
        check(await focus() == "4", "o End vai à última")
        await pg.keyboard.press("Home")
        check(await focus() == "1", "o Home vai à primeira")
        await pg.keyboard.press("ArrowLeft")
        check(await focus() == "1", "na primeira, a seta para trás fica nela")
        await pg.keyboard.press("ArrowDown")
        check(await focus() == "1", "sem linha embaixo e fora de uma janela, a seta para baixo não sai da escolha")
        await pg.keyboard.press("ArrowRight")
        await pg.keyboard.press("ArrowRight")
        await pg.keyboard.press("Space")
        check(await pg.get_attribute("#route-stops button >> nth=2", "aria-pressed") == "true", "o Espaço escolhe a opção com o foco (3 paradas)")

        # ----- o F4 sem janela: o botão verde do cartão onde está o foco -----
        # (o Onde não tem mais o Salvar; o cartão do Nunca mostrar tem o Adicionar verde)
        await open_more(pg, "casa", computer=True)
        await pg.fill("#never-prod-in", "Produto Exemplo")
        await pg.keyboard.press("F4")
        await waits(pg, "() => document.getElementById('household-never-prod').textContent.indexOf('Produto Exemplo') >= 0")
        check(await pg.input_value("#never-prod-in") == "", "o F4 no campo toca no Adicionar do cartão")

        # ----- numa janela: o foco nela, o Tab preso, a dica do F4, o F4 e o Esc -----
        await open_more(pg, "reposicao", computer=True)
        # Mesmo com a lista vazia, só o do alto
        check(await pg.locator("#restock-items button:not(.fold-btn)").count() == 0, "a lista vazia sem a Nova reposição no fim")
        await pg.click('.top-acts [data-acao="adicionar"]')
        await waits(pg, "() => !document.getElementById('window').hidden")
        check(await focus() == "restock-name", "a janela abre com o foco no nome (no computador)")
        stops = []
        for _ in range(4):
            await pg.keyboard.press("Tab")
            stops.append(await focus())
        check(stops == ["restock-every", "Dias", "restock-other", "restock-save"], f"o Tab anda só dentro da janela, com uma parada nos botões da unidade (1.144.0) ({stops})")
        await pg.keyboard.press("Tab")
        check(await focus() == "restock-name", "do último, o Tab volta ao começo")
        await pg.keyboard.press("Shift+Tab")
        check(await focus() == "restock-save", "o Shift+Tab do primeiro vai ao último")
        await pg.hover("#restock-save")
        check(await pg.get_attribute("#restock-save", "title") == "Adicionar (F4)", "passando o mouse, o Adicionar diz a tecla (1.87.3)")
        await pg.focus("#restock-name")
        await pg.keyboard.press("F4")
        await waits(pg, "() => document.getElementById('restock-name').getAttribute('aria-invalid') === 'true'")
        check(await pg.locator("#window").is_visible(), "o F4 com o nome vazio: a borda vermelha e a janela continua")
        await pg.fill("#restock-name", "Filtro de água")
        await pg.fill("#restock-every", "3")
        await pg.keyboard.press("F4")
        await waits(pg, "() => document.getElementById('window').hidden")
        check("Filtro de água" in await pg.text_content("#restock-items"), "o F4 salva e a reposição entra na lista")
        # com uma reposição na lista, também o Adicionar do alto
        await pg.click('.top-acts [data-acao="adicionar"]')
        await waits(pg, "() => !document.getElementById('window').hidden")
        await pg.keyboard.press("Escape")
        await waits(pg, "() => document.getElementById('window').hidden")
        check(True, "o Esc fecha a janela")

        # ----- a busca com a lista de resultados (data-results), como nos outros apps, numa janela -----
        await pg.click('.top-acts [data-acao="adicionar"]')
        await waits(pg, "() => !document.getElementById('window').hidden")
        await pg.evaluate("""() => document.getElementById('window-body').insertAdjacentHTML('afterbegin',
            '<input type="search" id="tQ" aria-label="Procurar"><ul data-results><li><button type="button">Ana</button></li>'
            + '<li><button type="button">Beto</button></li><li><button type="button">Caio</button></li></ul>')""")
        await pg.focus("#tQ")
        await pg.keyboard.press("ArrowDown")
        check(await focus() == "Ana", "na busca, a seta para baixo vai ao primeiro resultado")
        await pg.keyboard.press("ArrowDown")
        check(await focus() == "Beto", "as setas descem nos resultados")
        await pg.keyboard.press("End")
        check(await focus() == "Caio", "o End vai ao último resultado")
        await pg.keyboard.press("ArrowDown")
        check(await focus() == "Caio", "no último, a seta para baixo fica nele")
        await pg.keyboard.press("Home")
        await pg.keyboard.press("ArrowUp")
        check(await focus() == "tQ", "no primeiro, a seta para cima volta ao campo")
        await pg.keyboard.press("ArrowDown")
        await pg.keyboard.press("Tab")
        check(await focus() == "restock-name", "de um resultado, o Tab pula a lista")
        await pg.focus("#tQ")
        await pg.keyboard.press("Tab")
        check(await focus() == "restock-name", "do campo, o Tab também pula a lista")
        await pg.focus("#tQ")
        await pg.keyboard.press("ArrowDown")
        await pg.keyboard.press("Shift+Tab")
        check(await focus() == "tQ", "de um resultado, o Shift+Tab volta ao campo")
        await pg.keyboard.press("Escape")
        if await pg.locator("#leave-window").is_visible():
            await pg.click("#leave-discard-button")
        await waits(pg, "() => document.getElementById('window').hidden")

        # ----- as cores da Aparência, 4 por linha: para baixo e para cima, a da mesma coluna -----
        await open_more(pg, "aparencia", computer=True)
        await pg.focus('#colors [data-v="vermelho"]')
        # a posição dentro do quadro das cores: o foco pode rolar a página entre uma medida e outra (o GitHub pegou)
        POS = ("() => { const a = document.activeElement, r = a.getBoundingClientRect(), c = document.getElementById('colors').getBoundingClientRect();"
               " return [a.dataset.v, Math.round(r.left - c.left + r.width / 2), Math.round(r.top - c.top)]; }")
        v0, x0, y0 = await pg.evaluate(POS)
        await pg.keyboard.press("ArrowDown")
        v1, x1, y1 = await pg.evaluate(POS)
        check(v1 == "verde" and y1 > y0 and abs(x1 - x0) < 30, f"nas cores (4 por linha, o PADROES.md), a seta para baixo vai à da linha de baixo, na mesma coluna ({v0} → {v1})")
        await pg.keyboard.press("ArrowUp")
        v2, x2, y2 = await pg.evaluate(POS)
        check(y2 < y1 and abs(x2 - x1) < 30, f"e a seta para cima, à da linha de cima, na mesma coluna ({v1} → {v2})")

        # ----- uma escolha em botões numa janela (o Desconto de uma loja) -----
        await open_more(pg, "lojas", computer=True)
        await (await open_have(pg, "azul")).locator('[data-have-part="discount"]').click()
        await waits(pg, "() => !document.getElementById('window').hidden && !!document.getElementById('discount-pcts')")
        await pg.focus("#discount-pcts button >> nth=0")
        await pg.keyboard.press("ArrowDown")
        check(await focus() == "discount-how-to", "numa janela, sem linha embaixo, a seta para baixo vai ao campo seguinte")
        await pg.keyboard.press("Shift+Tab")
        check(await pg.evaluate("() => !!document.activeElement.closest('#discount-pcts')"), "o Shift+Tab volta à escolha do desconto (uma parada só)")
        await pg.keyboard.press("Escape")
        await pg.wait_for_selector("#window .have-form")  # a janela do desconto volta para o que a casa tem ali
        await pg.keyboard.press("Escape")
        await waits(pg, "() => document.getElementById('window').hidden")

        # ----- o que as teclas não fazem -----
        await open_more(pg, "reposicao", computer=True)
        await pg.click('.top-acts [data-acao="adicionar"]')
        await waits(pg, "() => !document.getElementById('window').hidden")
        await pg.evaluate("() => document.querySelector('#sidebar button').focus()")
        await pg.keyboard.press("Tab")
        check(await pg.evaluate("() => !!document.activeElement.closest('#window')"), "com a janela aberta, o Tab da tela de trás entra na janela")
        await pg.keyboard.press("F2")
        check(await pg.locator("#window").is_visible() and await pg.text_content("#screenTitle") == "Reposição", "com a janela aberta, o F2 não faz nada")
        await pg.keyboard.press("Escape")
        await waits(pg, "() => document.getElementById('window').hidden")
        await pg.keyboard.press("Shift+F2")
        check(await pg.text_content("#screenTitle") == "Reposição", "o Shift+F2 não abre o Adicionar")
        await pg.evaluate("() => document.activeElement && document.activeElement.blur()")
        await pg.keyboard.press("F4")
        check(await pg.locator("#window").is_hidden() and pg.errors == [], "o F4 sem cartão nem janela não faz nada")
        # uma busca com a lista de resultados fora de uma janela; o Tab sai da lista
        await pg.evaluate("""() => document.getElementById('v-mais').insertAdjacentHTML('afterbegin',
            '<input type="search" id="tQ2" aria-label="Procurar"><ul data-results id="tRes"><li><button type="button">Ana</button></li>'
            + '<li><button type="button">Beto</button></li></ul><button type="button" id="tDepois">Depois</button>')""")
        await pg.focus("#tQ2")
        await pg.keyboard.press("ArrowDown")
        await pg.keyboard.press("ArrowDown")
        await pg.keyboard.press("ArrowUp")
        check(await focus() == "Ana", "fora de uma janela, as setas andam nos resultados")
        await pg.keyboard.press("Tab")
        check(not await pg.evaluate("() => !!document.activeElement.closest('#tRes')"), "e o Tab sai da lista")
        await pg.evaluate("() => { const i = document.createElement('input'); i.type = 'search'; i.id = 'tSemLista'; document.body.appendChild(i); i.focus(); }")
        await pg.keyboard.press("ArrowDown")
        check(await focus() == "tSemLista", "numa busca sem a lista embaixo, a seta para baixo fica no campo")
        await pg.evaluate("() => { for (const id of ['tQ2', 'tRes', 'tDepois', 'tSemLista']) document.getElementById(id)?.remove(); }")

        # -----: em toda tela com o Procurar, a seta anda na lista de verdade -----
        WHICH = "(sel) => { const a = document.activeElement, l = [...document.querySelectorAll(sel)].filter((x) => x.getClientRects().length); return [l.indexOf(a.closest(sel)), l.length]; }"
        for name, menu, field, row, text in (
                ("Ofertas", '[data-lado="ofertas"]', "#of-search", "#deals > li", "a"), ("Reposição", '[data-lado="reposicao"]', "#restock-search", "#restock-items li", "filtro"),
                ("Lojas", "lojas", "#store-search", "#stores-cats li.row", "pet"),  # (os Combustíveis no ec_fuel e as marcas no ec_brands, com servidor)
                ("barra lateral", '[data-lado="lista"]', "#side-search-in", "#side-items .side-item", "a")):
            if menu.startswith("["):
                await pg.click("#sidebar " + menu)
            else:
                await open_more(pg, menu, computer=True)
            await pg.fill(field, text)
            await pg.keyboard.press("ArrowDown")
            i, n = await pg.evaluate(WHICH, row)
            check(i == 0 and n > 0, f"{name}: escrever e apertar a seta para baixo vai ao primeiro resultado ({i} de {n})")
            await pg.keyboard.press("ArrowDown")
            check((await pg.evaluate(WHICH, row))[0] == min(1, n - 1), f"{name}: a seta desce para o próximo item ({n})")
            await pg.keyboard.press("Home")
            await pg.keyboard.press("ArrowUp")
            check(await focus() == field[1:], f"{name}: para cima no primeiro, volta ao campo")
            await pg.fill(field, "")
        # nas Ofertas, os cupons vêm depois das ofertas, na mesma caminhada, no Copiar (e não no link da fonte)
        await pg.click('#sidebar [data-lado="ofertas"]')
        await pg.focus("#of-search")
        await pg.keyboard.press("ArrowDown")
        await pg.keyboard.press("End")
        check(await pg.evaluate("() => { const a = document.activeElement; return !!a.closest('#tickets .stub') && a.tagName === 'BUTTON'; }"), f"Ofertas: o End vai ao botão do último cupom ({await focus()})")

        # -----: o F3 abre a Conversa e, com ela aberta, fecha pelo mesmo caminho do X -----
        await pg.evaluate("() => document.activeElement && document.activeElement.blur()")
        n = await pg.evaluate("history.length")
        await pg.keyboard.press("F3")
        await waits(pg, "() => !document.getElementById('chat').hidden")
        await pg.keyboard.press("F3")  # com o foco na caixa de escrever da Conversa
        await waits(pg, "() => document.getElementById('chat').hidden")
        check(await pg.evaluate("document.getElementById('chat-backdrop').hidden && !document.documentElement.classList.contains('chat-open')"), "o F3 de novo fecha a Conversa, como o X")
        await pg.keyboard.press("F3")
        await waits(pg, "() => !document.getElementById('chat').hidden")
        check(await pg.evaluate("history.length") == n, "abre de novo sem entrada nova no histórico")
        await pg.click("#chat-close")
        await waits(pg, "() => document.getElementById('chat').hidden")

        # ----- No computador, o Falar tem até
        # 440 px, no meio; o Novo item, que volta depois dele, a largura de sempre. Na Reposição, o Adicionar do alto é a
        # Nova reposição: volta à lista antes -----
        await pg.click('#sidebar .side-link[data-lado="lista"]')
        await new_entry(pg)
        await pg.click("#speak-btn")
        await waits(pg, "() => document.getElementById('speech-mic-button').getAttribute('aria-label') === 'Pronto: enviar o que falei'")
        await waits(pg, STOP_POINT)
        m = await pg.evaluate(MEASURE_JS)
        check([m["w"], abs(m["meio"]) <= 2, m["dentro"], m["falar"]] == [440, True, True, True], f"o Falar com 440 px, no meio, tudo dentro ({m})")
        # o X do Falar volta ao Novo item, de onde ele abriu
        await pg.click("#window-x")
        await waits(pg, "() => document.getElementById('window-heading-txt').textContent === 'Novo item' && !!document.querySelector('#window-body #new-item')")
        await waits(pg, STOP_POINT)
        m = await pg.evaluate(MEASURE_JS)
        check(m["w"] == 960 and not m["falar"], f"o Novo item depois dele: a largura de sempre, a da janela larga ({m})")
        await close_dialog(pg)
        check(pg.errors == [], f"sem erros na página ({pg.errors})")
        await b.close()
    summary()


if __name__ == "__main__":
    asyncio.run(main())

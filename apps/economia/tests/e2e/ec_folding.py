# Abrir tudo e Fechar tudo (o page/fold-all.js, igual em todos os apps), na
# página sozinha (o modo exemplo do ec_example, sem servidor nem porta): nos cartões do Agora (já com um) e nas
# Configurações, onde vale para os cartões das quatro abas; o nome muda com o que está aberto, o aparelho lembra e o Tab
# não para nele.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import open_more, check, waits, summary
from ec_example import open_

NOW = "#v-lista .panel.fold > .sec-head .fold-btn"
OPEN_ITEMS = "(sel) => [...document.querySelectorAll(sel)].filter((h) => h.getClientRects().length).map((h) => h.getAttribute('aria-expanded'))"


async def main():
    async with async_playwright() as p:
        b, pg = await open_(p)
        bt = pg.locator(".now-fold-all .fold-all-button")

        # ----- os cartões do Agora -----
        check(await bt.is_visible() and (await bt.text_content()).strip() == "Fechar tudo", "no Agora, o Fechar tudo dos cartões")
        check(await bt.get_attribute("tabindex") == "-1", "o Tab não para nele")
        n = len(await pg.evaluate(OPEN_ITEMS, NOW))
        await bt.click()
        await waits(pg, f"() => [...document.querySelectorAll({NOW!r})].filter((h) => h.getClientRects().length).every((h) => h.getAttribute('aria-expanded') === 'false')")
        check((await bt.text_content()).strip() == "Abrir tudo" and await bt.get_attribute("title") == "Abrir tudo",
              f"fecha os cartões ({n}), e o botão vira Abrir tudo")
        await pg.reload()
        await waits(pg, "() => !document.getElementById('banner').hidden")
        check(set(await pg.evaluate(OPEN_ITEMS, NOW)) == {"false"} and (await bt.text_content()).strip() == "Abrir tudo", "o aparelho lembra os cartões fechados")
        await bt.click()
        await waits(pg, f"() => [...document.querySelectorAll({NOW!r})].filter((h) => h.getClientRects().length).every((h) => h.getAttribute('aria-expanded') === 'true')")
        check((await bt.text_content()).strip() == "Fechar tudo", "o Abrir tudo abre todos e volta a ser Fechar tudo")
        # No Agora, as listas e as oportunidades também são cartões; fechado um pelo título, o botão fica Fechar tudo enquanto outro está aberto, e
        # vira Abrir tudo quando o último fecha
        hdrs = pg.locator(NOW + ":visible")
        await hdrs.first.click()
        if await hdrs.count() > 1:
            check((await bt.text_content()).strip() == "Fechar tudo", "com um cartão ainda aberto, o botão continua Fechar tudo")
        for i in range(await hdrs.count()):
            if await hdrs.nth(i).get_attribute("aria-expanded") == "true":
                await hdrs.nth(i).click()
        await waits(pg, "() => document.querySelector('.now-fold-all .fold-all-button').textContent.trim() === 'Abrir tudo'")
        check(True, "fechar os cartões pelo título também muda o botão para Abrir tudo")
        await bt.click()

        # ----- as Configurações: os cartões das quatro abas -----
        await open_more(pg, "integracoes")
        cfg = pg.locator("#cfg-fold-all")
        await waits(pg, "() => document.getElementById('cfg-fold-all').textContent.trim() === 'Fechar tudo'")
        check(await cfg.get_attribute("data-todas") is not None, "nas Configurações, o Fechar tudo vale para todas as abas")
        await cfg.click()
        await waits(pg, "() => document.getElementById('cfg-fold-all').textContent.trim() === 'Abrir tudo'")
        every_one = await pg.evaluate("() => ['integracoes', 'dados', 'aparencia', 'opcoes'].map((x) => { const mp = document.getElementById('mp-' + x); return [...mp.querySelectorAll('.panel > .set-head .fold-btn, .panel > .sec-head .fold-btn')].filter((h) => { for (let n = h; n && n !== mp; n = n.parentElement) if (n.hidden) return false; return true; }).map((h) => h.getAttribute('aria-expanded')); })")
        check(all(t and set(t) == {"false"} for t in every_one), f"fecha os cartões das quatro abas ({[len(t) for t in every_one]})")
        check(await pg.evaluate("() => ['integracoes', 'dados', 'aparencia', 'opcoes'].map((x) => document.getElementById('mp-' + x).hidden)") == [False, True, True, True],
              "e continua na aba de antes (Integrações)")
        await pg.click("#tab-dados")
        check(set(await pg.evaluate(OPEN_ITEMS, "#mp-dados .panel > .set-head .fold-btn")) == {"false"} and (await cfg.text_content()).strip() == "Abrir tudo",
              "em Dados, os cartões já estão fechados")
        await cfg.click()
        await waits(pg, "() => document.getElementById('cfg-fold-all').textContent.trim() === 'Fechar tudo'")
        every_one = await pg.evaluate("() => ['integracoes', 'dados', 'aparencia', 'opcoes'].map((x) => { const mp = document.getElementById('mp-' + x); return [...mp.querySelectorAll('.panel > .set-head .fold-btn, .panel > .sec-head .fold-btn')].filter((h) => { for (let n = h; n && n !== mp; n = n.parentElement) if (n.hidden) return false; return true; }).map((h) => h.getAttribute('aria-expanded')); })")
        check(all(set(t) == {"true"} for t in every_one), "o Abrir tudo abre os cartões das quatro abas")
        # um app que desenha as outras abas depois (Lit) diz quando terminou (detail.espera): o botão espera
        await pg.evaluate("""() => document.addEventListener('dobrartudo-todas', (e) => { window.__esperou = (window.__esperou || 0) + 1;
            e.detail.espera = new Promise((ok) => setTimeout(ok, 60)); })""")
        await cfg.click()
        await waits(pg, "() => document.getElementById('cfg-fold-all').textContent.trim() === 'Abrir tudo'")
        check(await pg.evaluate("() => window.__esperou") == 2, "o botão espera o app desenhar as abas (e voltar)")
        await cfg.click()
        await waits(pg, "() => document.getElementById('cfg-fold-all').textContent.trim() === 'Fechar tudo'")

        # ----- numa janela com dois campos que fecham: o botão no cabeçalho, logo antes do X -----
        await open_more(pg, "reposicao")
        await pg.click("#tabAdd")  # Nem com a lista vazia há a Nova reposição no fim
        await waits(pg, "() => !document.getElementById('window').hidden")
        # Com um campo só que fecha, já aparece
        await waits(pg, "() => { const b = document.querySelector('#window .window-header > .fold-all-button.dt-header'); return b && !b.hidden; }")
        check(await pg.locator("#window .window-header > .fold-all-button.dt-header").is_visible(), "com um campo só que fecha, a janela já tem o botão")
        await pg.evaluate("""() => { const c = document.createElement('div'); c.className = 'window-field foldable';
            c.innerHTML = '<div class="window-heading" role="button" aria-expanded="true">Observação</div>';
            c.firstChild.addEventListener('click', (e) => { const t = e.currentTarget; t.setAttribute('aria-expanded', t.getAttribute('aria-expanded') === 'true' ? 'false' : 'true'); });
            document.querySelector('#window .window-body').appendChild(c); }""")
        bj = pg.locator("#window .window-header > .fold-all-button.dt-header")
        await waits(pg, "() => { const b = document.querySelector('#window .window-header > .fold-all-button.dt-header'); return b && !b.hidden && b.textContent.trim() === 'Fechar tudo'; }")
        check(await bj.is_visible(), "com dois, o Fechar tudo aparece no cabeçalho da janela")
        place = await pg.evaluate("() => { const b = document.querySelector('#window .window-header > .fold-all-button.dt-header'); return [b.nextElementSibling && b.nextElementSibling.id, b.getAttribute('aria-label'), document.querySelectorAll('#window .dt-window').length]; }")
        check(place == ["window-x", "Fechar tudo", 0], f"logo antes do X, com o nome, e sem a linha fina embaixo do cabeçalho ({place})")
        speakers = await pg.evaluate("() => { const r = (s) => document.querySelector(s).getBoundingClientRect(); const b = r('#window .window-header > .fold-all-button.dt-header'), t = r('#jnTit'), x = r('#window-x'); return [b.left >= t.right - 1, b.right <= x.left + 1, Math.abs((b.top + b.bottom) / 2 - (x.top + x.bottom) / 2) < 3]; }")
        check(speakers == [True, True, True], f"à direita do título, antes do X, na mesma linha ({speakers})")
        await bj.click()
        await waits(pg, "() => [...document.querySelectorAll('#window .window-field.foldable > [aria-expanded]')].every((h) => h.getAttribute('aria-expanded') === 'false')")
        check((await bj.text_content()).strip() == "Abrir tudo", "fecha os dois campos da janela, e vira Abrir tudo")
        await bj.click()
        await waits(pg, "() => [...document.querySelectorAll('#window .window-field.foldable > [aria-expanded]')].every((h) => h.getAttribute('aria-expanded') === 'true')")
        check(True, "o Abrir tudo abre os dois")
        await pg.keyboard.press("Escape")
        await waits(pg, "() => document.getElementById('window').hidden")
        # um botão sem nenhum título para abrir fica escondido (o lugar que não existe vale a tela toda; com um título, já aparece)
        await pg.evaluate("""() => document.getElementById('v-lista').insertAdjacentHTML('afterbegin',
            '<div class="fold-all-line"><button type="button" class="fold-all-button" id="tNada" data-cabecas=".nada-disso" data-escopo="#naoExiste"></button></div>')""")
        await pg.click('.tabbar [data-view="lista"]')
        await pg.wait_for_timeout(200)
        check(await pg.locator("#tNada").is_hidden(), "um Abrir tudo sem nada para abrir fica escondido")
        check(pg.errors == [], f"sem erros na página ({pg.errors})")
        await b.close()
    summary()


if __name__ == "__main__":
    asyncio.run(main())
